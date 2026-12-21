"""Bounded execution of stock cache wrapper/dispatch/callback, not hardware.

Reads the exact unmodified X100F 2.12 private analysis image; copies only three
function bodies into an isolated synthetic ARM emulator. All low-level
coordination and CP15 operations are stubbed; no bootable image, MMIO or I/O.
"""
import argparse,hashlib,json,struct,sys
from pathlib import Path
RAM_SHA="0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
HELPER_SHA="f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9"
HELPER=0x00100000
FLAGS=0x00400000
RETURN=0x00500000
STACK=0x00600000
SP=STACK+0x800
WRAPPER=0x00ccd8d4
DISPATCH=0x00ccd6a0
CALLBACK=0x00ccd830
INIT=0x00056618
STEP=0x000566d8
CACHE=0x00058f84
PAGE=0x1000
def demand(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def run(image,asset,dep_dir):
    sys.path.insert(0,str(dep_dir))
    import unicorn as uc
    from unicorn import arm_const as a
    stock=image.read_bytes(); helper=asset.read_bytes()
    demand(sha(stock)==RAM_SHA and len(stock)==44969984,"wrong analysis image")
    demand(sha(helper)==HELPER_SHA and len(helper)==80,"wrong public helper")
    spans=[(WRAPPER,12*4),(DISPATCH,38*4),(CALLBACK,7*4)]
    expected=(b"\x18\x48\x2d\xe9",) # unused: identity enforced by complete image SHA
    def fixture(name,flags,mask,fail_at):
        m=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_ARM|uc.UC_MODE_LITTLE_ENDIAN)
        exec_pages=sorted({HELPER,WRAPPER&~0xfff,DISPATCH&~0xfff,CALLBACK&~0xfff,
                           INIT&~0xfff,STEP&~0xfff,CACHE&~0xfff,RETURN})
        for page in exec_pages:m.mem_map(page,PAGE,uc.UC_PROT_ALL)
        m.mem_map(FLAGS,PAGE,uc.UC_PROT_READ)
        m.mem_map(STACK,PAGE,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
        code=bytearray(helper)
        struct.pack_into("<4I",code,64,HELPER+68,WRAPPER,FLAGS,FLAGS+1)
        m.mem_write(HELPER,bytes(code));m.mem_write(FLAGS,bytes(flags))
        for addr,size in spans:m.mem_write(addr,stock[addr:addr+size])
        for addr in (INIT,STEP,CACHE):m.mem_write(addr,struct.pack("<I",0xe12fff1e))
        for page in exec_pages:m.mem_protect(page,PAGE,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        calls=[]; errors=[]; steps=[]
        def hook_init(emu,addr,size,_):
            r0=emu.reg_read(a.UC_ARM_REG_R0);ptr=emu.reg_read(a.UC_ARM_REG_R1)
            if r0!=0 or not SP-128<=ptr<=SP-4:
                errors.append("init ABI");emu.emu_stop();return
            calls.append("init")
            status=0xffffffd6 if fail_at=="init" else 0
            if status==0:emu.mem_write(ptr,struct.pack("<I",mask))
            emu.reg_write(a.UC_ARM_REG_R0,status)
        def hook_step(emu,addr,size,_):
            r0=emu.reg_read(a.UC_ARM_REG_R0);arg=emu.reg_read(a.UC_ARM_REG_R1)
            if r0!=0:
                errors.append("step ABI");emu.emu_stop();return
            steps.append(arg);calls.append("step:"+str(arg))
            ordinal=len(steps)
            status=0xffffffd7 if fail_at=="step"+str(ordinal) else (0xffffffef if arg&3==0 else 0)
            emu.reg_write(a.UC_ARM_REG_R0,status)
        def hook_cache(emu,addr,size,_):
            args=(emu.reg_read(a.UC_ARM_REG_R0),emu.reg_read(a.UC_ARM_REG_R1))
            if args!=(0,0):
                errors.append("cache ABI");emu.emu_stop();return
            calls.append("cache")
            emu.reg_write(a.UC_ARM_REG_R0,0xffffffd7 if fail_at=="cache" else 0)
        def mem_cb(emu,access,address,size,value,_):
            ok=SP-128<=address and address+size<=SP
            if access==uc.UC_MEM_READ:
                ok=ok or HELPER+64<=address and address+size<=HELPER+80 or FLAGS<=address and address+size<=FLAGS+2
            if not ok:
                errors.append("unexpected data memory");emu.emu_stop()
        def code_cb(emu,address,size,_):
            ok=(HELPER<=address<HELPER+64 or any(at<=address<at+n for at,n in spans)
                or address in (INIT,STEP,CACHE))
            if not ok:
                errors.append("unexpected code");emu.emu_stop()
        m.hook_add(uc.UC_HOOK_CODE,hook_init,begin=INIT,end=INIT)
        m.hook_add(uc.UC_HOOK_CODE,hook_step,begin=STEP,end=STEP)
        m.hook_add(uc.UC_HOOK_CODE,hook_cache,begin=CACHE,end=CACHE)
        m.hook_add(uc.UC_HOOK_CODE,code_cb)
        m.hook_add(uc.UC_HOOK_MEM_READ|uc.UC_HOOK_MEM_WRITE,mem_cb)
        m.mem_write(SP-136,b"\xa5"*8);m.mem_write(SP,b"\x5a"*8)
        regs=[a.UC_ARM_REG_R3,a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11]
        for i,reg in enumerate(regs):m.reg_write(reg,0x12345678+i)
        m.reg_write(a.UC_ARM_REG_SP,SP);m.reg_write(a.UC_ARM_REG_LR,RETURN)
        m.emu_start(HELPER,RETURN,timeout=0,count=256)
        demand(not errors and m.reg_read(a.UC_ARM_REG_PC)==RETURN,name+" bounds/return failure "+str(errors))
        demand(m.reg_read(a.UC_ARM_REG_SP)==SP and all(m.reg_read(reg)==0x12345678+i for i,reg in enumerate(regs)),name+" ABI restoration")
        demand(m.mem_read(SP-136,8)==b"\xa5"*8 and m.mem_read(SP,8)==b"\x5a"*8,name+" stack canary")
        ret=m.reg_read(a.UC_ARM_REG_R0)
        good=flags==(1,1)
        demand(ret==(0 if good else 0xffffff01),name+" helper return differs")
        if not good: expected=[]
        elif fail_at=="init":expected=["init"]
        elif fail_at=="step1":expected=["init","step:1"]
        elif fail_at=="step2":expected=["init","step:1","cache","step:2"]
        else:expected=["init","step:1","cache","step:2","cache","step:"+str(mask)]
        demand(calls==expected,name+" call sequence "+str(calls))
        return {"scenario":name,"flags":list(flags),"initial_mask":mask,"injected_stub_failure":fail_at,
                "helper_status":hex(ret),"calls":calls,"memory_bounds":"PASS","stack_registers":"PASS"}
    cases=[("gate_disabled",(0,1),3,None),("gate_not_preloaded",(1,0),3,None),
           ("normal_mask_3",(1,1),3,None),("normal_mask_1",(1,1),1,None),("normal_mask_2",(1,1),2,None),
           ("zero_restore_mask",(1,1),0,None),("coord_init_failure",(1,1),3,"init"),
           ("coord_first_step_failure",(1,1),3,"step1"),("coord_second_step_failure",(1,1),3,"step2"),
           ("coord_restore_failure",(1,1),3,"step3"),("cache_callback_status",(1,1),3,"cache")]
    rows=[fixture(*c) for c in cases]
    demand(sha(image.read_bytes())==RAM_SHA and sha(asset.read_bytes())==HELPER_SHA,"original files modified")
    return {"tool":"Unicorn "+uc.__version__,"cases":len(rows),"rows":rows,
            "stock_firmware_function_bodies_executed":3,"real_cp15_or_multicore_scheduler_executed":False,
            "finding":"helper returns zero for valid flags even when stubbed coordination fails before or midway through callback sequence",
            "hardware_safety":"NOT PROVEN","boot_image_created":False,"camera_io":False,"sd_io":False,
            "result":"PASS_BOUNDED_WRAPPER_SCENARIOS"}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--analysis-image",type=Path,required=True);p.add_argument("--asset",type=Path,required=True);p.add_argument("--dep-dir",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.analysis_image,a.asset,a.dep_dir),indent=2))
if __name__=="__main__": main()
