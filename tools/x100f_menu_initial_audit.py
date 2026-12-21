"""Actual stock film initial value reader / row lookup. Isolated CPU only."""
import argparse,json,struct,sys
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA,IMAGE_SHA,digest,memory_map,require
from tools.x100f_menu_table_audit import SECTION5,CAT_SHA,descriptor
from tools.x100f_fn_route_audit import static_check
from tools.x100f_property_dispatch_audit import conversion_rows,convert_ref
from tools.x100f_menu_resolver_audit import registry,TABLE
from tools.x100f_menu_consumer_audit import ROOT,SP,STACK
FILM_STATE=0x112f5b7
FLAG=0xfae7cc
RET=0x60000000
RANGES=((0x14c8348,0x14c9248),(0x14c47b0,0x14c8318),
        (0xb524d8,0xb524e8),(0xbebe64,0xbebfe0),(0x1365664,0x13657ec))
COMMANDS=(1,0x16,0x17,0x1b,2,0x13)
KINDS=(3,13)

def expected_value(tables,raw,command,kind):
    require(0<=raw<=255 and command in COMMANDS and kind in KINDS,"test domain")
    prop=472 if 7<=raw<=10 else 471 if 14<=raw<=17 else 470
    value,err=convert_ref(tables[prop],raw,3,0)
    if kind!=3 and command in (1,0x16,0x17,0x1b):
        if 8<=value<=11:value=7
        elif 16<=value<=19:value=15
    return value,err

def run(image,u,arm):
    reg=registry(image,SECTION5,TABLE)
    d=descriptor(image,SECTION5,reg[13])
    require(d and d["property"]==470 and len(d["entries"])==9,"film root")
    values=[v for v,_ in d["entries"]]
    tables={p:conversion_rows(image,p)[1] for p in (470,471,472)}
    m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
    for lo,hi in ((0xb51000,0xf63000),(0x135c000,0x19cb000)):
        m.mem_map(lo,hi-lo);m.mem_write(lo,image[lo:hi]);m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
    for lo,hi in ((0x112f000,0x1130000),(0xfae000,0xfaf000),(0x1114000,0x1116000),(STACK,STACK+0x4000)):
        m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE)
    steps=[];writes=[]
    def on_code(uc,a,z,data):
        require(z==4 and any(lo<=a<hi for lo,hi in RANGES),"unexpected execution "+hex(a))
        steps.append(a)
    def on_write(uc,access,a,z,v,data):
        if STACK<=a and a+z<=SP:return
        require((a,z)==(FLAG,1),"unexpected write "+hex(a))
        writes.append((a,z,v))
    m.hook_add(u.UC_HOOK_CODE,on_code);m.hook_add(u.UC_HOOK_MEM_WRITE,on_write)
    regs=(arm.UC_ARM_REG_R0,arm.UC_ARM_REG_R1,arm.UC_ARM_REG_R2,arm.UC_ARM_REG_R3)
    max_steps=0
    def call(addr,args):
        nonlocal max_steps
        steps.clear();writes.clear()
        for r,v in zip(regs,args+(0,)*(4-len(args))):m.reg_write(r,v)
        m.reg_write(arm.UC_ARM_REG_SP,SP);m.reg_write(arm.UC_ARM_REG_LR,RET)
        m.emu_start(addr,RET,count=2000)
        require(m.reg_read(arm.UC_ARM_REG_PC)==RET and m.reg_read(arm.UC_ARM_REG_SP)==SP,"bounded return")
        max_steps=max(max_steps,len(steps))
        return m.reg_read(arm.UC_ARM_REG_R0)
    count=unsupported=selection_cases=missing_native_row=0
    for raw in range(256):
        m.mem_write(FILM_STATE,bytes([raw]))
        for command in COMMANDS:
            for kind in KINDS:
                want,err=expected_value(tables,raw,command,kind)
                m.mem_write(FLAG,b"\xa5")
                got=call(0x14c8348,(1,command,kind,470))
                require((got,m.mem_read(FLAG,1)[0])==(want,err),"initial film read mismatch")
                require(bytes(m.mem_read(FILM_STATE,1))==bytes([raw]),"active film mutated")
                count+=1;unsupported+=err
                if command==1 and kind==13:
                    # Native open computes row lookup from current film value.
                    m.mem_write(ROOT,struct.pack("<I",reg[13]))
                    m.mem_write(ROOT+8,b"\0"*4)
                    idx=call(0x13657cc,(got,0))
                    require(idx==(values.index(want) if want in values else 0) and not writes,"film row mismatch")
                    missing_native_row+=int(not err and want not in values)
                    selection_cases+=1
    return dict(stock_initial_value_cases=count,unsupported_conversion_cases=unsupported,
                stock_selection_lookup_cases=selection_cases,convertible_without_native_row=missing_native_row,
                native_film_rows=len(values),max_instructions=max_steps,
                stock_active_film_read=True,no_callbacks_stubbed=True,synthetic_active_film_state=True,
                no_active_setting_mutation=True,physical_camera=False,renderer_started=False,
                camera_jpeg=False,boot_authorized=False)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA and digest(a.catalog)==CAT_SHA,"input identity")
    b=a.image.read_bytes();m=memory_map(b,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"],"section identity");static_check(b)
    sys.path.insert(0,str(a.deps));import unicorn as u
    from unicorn import arm_const
    r=run(b,u,arm_const);r.update(model="X100F",version="2.12",image_sha256=IMAGE_SHA,source_sha256=DAT_SHA)
    with a.out.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2);f.write("\n")
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()

