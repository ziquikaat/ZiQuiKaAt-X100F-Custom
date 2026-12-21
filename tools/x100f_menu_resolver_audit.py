"""Isolated X100F 2.12 stock descriptor lookup (read-only except synthetic stack)."""
import argparse
import json
import struct
import sys
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA,IMAGE_SHA,digest,memory_map,require
from tools.x100f_menu_table_audit import SECTION5,inside
TABLE=0xea2b04
ENTRY=0xbec034
RETURN=0xbec0b0
STACK=0x50000000

def registry(image,span,table):
    result={}
    for i in range(257):
        a=table+i*8
        require(inside(span,a,8),"truncated registry")
        k,p=struct.unpack_from("<II",image,a)
        if p==0:
            require(k==0xff and result,"bad registry sentinel")
            return result
        require(k<255 and k not in result and inside(span,p,28),"bad registry pair")
        result[k]=p
    raise ValueError("missing registry sentinel")

def run(image,registry_map,u,arm):
    m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    code_page=ENTRY&~0xfff;data_page=TABLE&~0xfff
    for page in (code_page,data_page):
        m.mem_map(page,0x1000)
        m.mem_write(page,image[page:page+0x1000])
    m.mem_protect(code_page,0x1000,u.UC_PROT_READ|u.UC_PROT_EXEC)
    m.mem_protect(data_page,0x1000,u.UC_PROT_READ)
    m.mem_map(STACK,0x1000,u.UC_PROT_READ|u.UC_PROT_WRITE)
    sp=STACK+0x800;fp=0x12345678
    writes=[];executed=[]
    def on_write(uc,access,address,size,value,data):
        require(address==sp-4 and size==4 and value==fp,"unexpected memory write")
        writes.append(address)
    def on_code(uc,address,size,data):
        require(ENTRY<=address<RETURN and size==4,"unexpected instruction")
        executed.append(address)
    m.hook_add(u.UC_HOOK_MEM_WRITE,on_write)
    m.hook_add(u.UC_HOOK_CODE,on_code)
    max_steps=0
    for k in range(256):
        writes.clear();executed.clear()
        m.reg_write(arm.UC_ARM_REG_R0,k)
        m.reg_write(arm.UC_ARM_REG_FP,fp)
        m.reg_write(arm.UC_ARM_REG_SP,sp)
        m.reg_write(arm.UC_ARM_REG_LR,RETURN)
        m.emu_start(ENTRY,RETURN,count=1500)
        require(m.reg_read(arm.UC_ARM_REG_PC)==RETURN,"bounded return")
        require(m.reg_read(arm.UC_ARM_REG_R0)==registry_map.get(k,0),"lookup mismatch")
        require(m.reg_read(arm.UC_ARM_REG_SP)==sp and m.reg_read(arm.UC_ARM_REG_FP)==fp and writes==[sp-4],"stack mismatch")
        max_steps=max(max_steps,len(executed))
    return {"tested":256,"mapped":len(registry_map),"unmapped":256-len(registry_map),
            "max_instructions":max_steps,"stock_lookup_executed":True,
            "stack_only_writes":True,"physical_hardware":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ("image","dat","recipe","locator","deps","out"):p.add_argument("--"+x,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA,"DAT identity")
    b=a.image.read_bytes()
    m=memory_map(b,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"],"section identity")
    r=registry(b,SECTION5,TABLE)
    require(len(r)==133 and r.get(4)==0xe8bf00 and r.get(3)==0xf4eb4c,"registry anchors")
    sys.path.insert(0,str(a.deps))
    import unicorn as u
    from unicorn import arm_const as arm
    result=run(b,r,u,arm)
    result.update(model="X100F",version="2.12",source_sha256=DAT_SHA,image_sha256=IMAGE_SHA,menu_dispatch_qualified=False,boot_authorized=False)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":main()
