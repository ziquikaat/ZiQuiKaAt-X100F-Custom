"""Bounded X100F 2.12 affinity-chain emulation on a synthetic thread object.
Executes exact stock function slices, never a camera boot or image builder.
Hardware current-context/lock/core, scheduler and cache operations are stubs.
"""
import argparse, hashlib, itertools, json, struct, sys
from pathlib import Path

RAM_SHA="0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5"
HELPER_SHA="f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9"
HELPER=0x100000
FLAGS=0x400000
RETURN=0x500000
STACK=0x600000
SP=STACK+0x800
THREAD=0x700000
WRAPPER=0xccd8d4
DISPATCH=0xccd6a0
CALLBACK=0xccd830
INIT=0x56618
STEP=0x566d8
GET=0x48bdc
SET=0x48af0
LOOKUP=0x5573c
VALIDATE=0x556d0
CACHE=0x58f84
LOCK=0x48dc4
UNLOCK=0x48e48
CURRENT=0x48d2c
BUSY=0x48d00
CORE=0x48cd8
RECALC=0x4860c
SCHEDULE=0x4021c
MAX_ID=0x5bac4
THREAD_TABLE=0x7a548
SCHED_PENDING=0x5bf8c
SCHED_BUSY=0x5bf38
SCHED_OLD=0x5bf90
SCHED_NEW=0x5bfb4
SIGNATURE=0x54485244
AFF=0x98
OTHER=0xA5A50000
SPANS=[(WRAPPER,48),(DISPATCH,152),(CALLBACK,28),
       (INIT,0xc0),(STEP,0xdc),(GET,0x50),(SET,0xec),
       (LOOKUP,0x30),(VALIDATE,0x6c)]
STUBS=[CACHE,LOCK,UNLOCK,CURRENT,BUSY,CORE,RECALC,SCHEDULE]
INIT_RET=0x566d4
STEP_RETS={0x56788,0x56790,0x56798,0x567a0,0x567a8,0x567b0}
PAGE=0x1000

def demand(ok,msg):
    if not ok: raise AssertionError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def run(image,asset,deps):
    sys.path.insert(0,str(deps))
    import unicorn as u
    from unicorn import arm_const as a
    stock=image.read_bytes(); helper=asset.read_bytes()
    demand(len(stock)==44969984 and sha(stock)==RAM_SHA,"wrong stock image")
    demand(len(helper)==80 and sha(helper)==HELPER_SHA,"wrong public asset")
    def fixture(name, initial_mask, fault_phase=0, fault=None, route="no-scheduler", core=0, flags=(1,1)):
        m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM|u.UC_MODE_LITTLE_ENDIAN)
        ep={HELPER,RETURN,*[addr&~0xfff for addr,n in SPANS],*[addr&~0xfff for addr in STUBS]}
        for page in sorted(ep):m.mem_map(page,PAGE)
        for page in (FLAGS,STACK,THREAD,MAX_ID&~0xfff,THREAD_TABLE&~0xfff):m.mem_map(page,PAGE)
        def put(addr,value):m.mem_write(addr,struct.pack("<I",value&0xffffffff))
        def get(addr):return struct.unpack("<I",m.mem_read(addr,4))[0]
        code=bytearray(helper)
        struct.pack_into("<4I",code,64,HELPER+68,WRAPPER,FLAGS,FLAGS+1)
        m.mem_write(HELPER,bytes(code));m.mem_write(FLAGS,bytes(flags))
        for at,n in SPANS:m.mem_write(at,stock[at:at+n])
        for at in STUBS:put(at,0xe12fff1e)
        for page in ep:m.mem_protect(page,PAGE,u.UC_PROT_READ|u.UC_PROT_EXEC)
        m.mem_protect(FLAGS,PAGE,u.UC_PROT_READ)
        put(MAX_ID,3);put(THREAD_TABLE,THREAD)
        put(THREAD,SIGNATURE);put(THREAD+0xcc,1)
        put(THREAD+0x30,1 if route=="no-scheduler" else 0)
        put(THREAD+AFF,OTHER|((~initial_mask)&3))
        put(SCHED_OLD+core*4,THREAD)
        put(SCHED_NEW+core*4, THREAD if route!="request" else THREAD+0x100)
        put(SCHED_BUSY+core*4,0);put(SCHED_PENDING,0)
        phase=-1; lock_depth=0; lock_calls=0; statuses=[]; requested=[]; cache_masks=[]; recalc=0;schedules=0; data_writes=[]; errors=[]
        regs=[a.UC_ARM_REG_R3,a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11]
        def reg(n):return m.reg_read(n)
        def ret(n):m.reg_write(a.UC_ARM_REG_R0,n)
        def mask():return (~get(THREAD+AFF))&3
        def code_cb(emu,addr,size,data):
            nonlocal phase,lock_depth,lock_calls,recalc,schedules
            if addr==INIT:
                phase=0
                if fault_phase==phase and fault=="max":put(MAX_ID,0xffffffff)
                if fault_phase==phase and fault=="signature":put(THREAD,0)
                if fault_phase==phase and fault=="table":put(THREAD_TABLE,0)
            elif addr==STEP:
                phase+=1;requested.append(reg(a.UC_ARM_REG_R1))
                if phase==fault_phase and fault=="signature":put(THREAD,0)
                if phase==fault_phase and fault=="table":put(THREAD_TABLE,0)
            elif addr==INIT_RET or addr in STEP_RETS:
                statuses.append([phase,reg(a.UC_ARM_REG_R0)])
            if addr==CACHE:
                demand(reg(a.UC_ARM_REG_R0)==reg(a.UC_ARM_REG_R1)==0,name+" cache arguments")
                cache_masks.append(mask());ret(0)
            elif addr==LOCK:
                demand(lock_depth==0,name+" unexpected lock nesting")
                lock_depth=1;lock_calls+=1;ret(0x13)
            elif addr==UNLOCK:
                demand(lock_depth==1 and reg(a.UC_ARM_REG_R0)==0x13,name+" lock contract")
                lock_depth=0
            elif addr==CURRENT:
                ret(0x5c088 if phase==fault_phase and fault=="forbidden" else
                    0 if phase==fault_phase and fault=="missing" else THREAD)
            elif addr==BUSY:ret(1 if phase==fault_phase and fault=="busy" else 0)
            elif addr==CORE:ret(core)
            elif addr==RECALC:
                recalc+=1;ret(0)
            elif addr==SCHEDULE:
                demand(lock_depth==0,name+" scheduler called locked")
                schedules+=1;ret(0)
            ok=HELPER<=addr<HELPER+64 or addr in STUBS or any(at<=addr<at+n for at,n in SPANS)
            if not ok:errors.append(["unexpected execution",hex(addr)]);emu.emu_stop()
        def mem_cb(emu,access,addr,size,value,data):
            within=lambda start,n:start<=addr and addr+size<=start+n
            if access==u.UC_MEM_WRITE:
                ok=within(SP-256,256) or within(THREAD+AFF,4) or within(SCHED_PENDING,4)
                if not within(SP-256,256):data_writes.append([hex(addr),size,hex(value&0xffffffff)])
            else:
                ok=(within(SP-256,256) or within(HELPER+64,16) or within(FLAGS,2)
                    or any(within(x,4) for x in (MAX_ID,THREAD_TABLE,THREAD,THREAD+0xcc,
                        THREAD+AFF,THREAD+0x30,SCHED_NEW+core*4,SCHED_OLD+core*4,SCHED_BUSY+core*4,SCHED_PENDING)))
            if not ok:errors.append(["unexpected data access",hex(addr),size]);emu.emu_stop()
        m.hook_add(u.UC_HOOK_CODE,code_cb)
        m.hook_add(u.UC_HOOK_MEM_READ|u.UC_HOOK_MEM_WRITE,mem_cb)
        m.mem_write(SP-264,b"\xa5"*8);m.mem_write(SP,b"\x5a"*8)
        for i,r in enumerate(regs):m.reg_write(r,0x12345670+i)
        m.reg_write(a.UC_ARM_REG_SP,SP);m.reg_write(a.UC_ARM_REG_LR,RETURN)
        m.emu_start(HELPER,RETURN,count=1024)
        demand(not errors and reg(a.UC_ARM_REG_PC)==RETURN,name+" bounds/return "+str(errors))
        demand(reg(a.UC_ARM_REG_SP)==SP and all(reg(r)==0x12345670+i for i,r in enumerate(regs)),name+" ABI")
        demand(m.mem_read(SP-264,8)==b"\xa5"*8 and m.mem_read(SP,8)==b"\x5a"*8,name+" canaries")
        demand(lock_depth==0,name+" lock imbalance")
        demand((get(THREAD+AFF)&~3)==OTHER,name+" unexpected affinity flag change")
        good=flags==(1,1)
        err={"max":0xffffffee,"signature":0xffffffd7,"table":0xffffffd6,"missing":0xffffffd6,
             "forbidden":0xffffffe7,"busy":0xffffffe7}
        exp_status=[];exp_requested=[];exp_cache=[];exp_mask=initial_mask
        if good:
            exp_status.append([0,err[fault] if fault is not None and fault_phase==0 else 0])
            if exp_status[-1][1]==0:
                for phase_number,arg in enumerate((1,2,initial_mask),1):
                    exp_requested.append(arg)
                    status=0xffffffef if not arg else err[fault] if fault is not None and fault_phase==phase_number else 0
                    exp_status.append([phase_number,status])
                    if status:break
                    exp_mask=arg
                    if phase_number<3:exp_cache.append(arg)
        demand(statuses==exp_status,name+" status "+str(statuses))
        demand(requested==exp_requested and cache_masks==exp_cache and mask()==exp_mask,name+" mask/callback contract")
        demand(reg(a.UC_ARM_REG_R0)==(0 if good else 0xffffff01),name+" helper return")
        success_steps=sum(phase_number>0 and status==0 for phase_number,status in exp_status)
        demand(recalc==(success_steps if route!="no-scheduler" else 0),name+" scheduler recalc count")
        demand(schedules==(1 if route=="request" and success_steps else 0),name+" scheduler request count")
        demand(get(SCHED_PENDING)==schedules,name+" pending count")
        return dict(scenario=name,initial_mask=initial_mask,fault=fault,fault_phase=fault_phase,
                    scheduler_route=route,synthetic_core=core,flags=flags,statuses=[[x,hex(y)] for x,y in statuses],
                    helper_result=hex(reg(a.UC_ARM_REG_R0)),requested_masks=requested,cache_masks=cache_masks,
                    final_mask=mask(),data_writes=data_writes,lock_calls=lock_calls,recalc_stub_calls=recalc,
                    schedule_stub_calls=schedules,abi_and_memory_bounds="PASS")
    rows=[]
    for mask,route,core in itertools.product(range(4),("no-scheduler","no-change","request"),(0,1)):
        rows.append(fixture(f"initial{mask}_{route}_core{core}",mask,route=route,core=core))
    for fault in ("max","signature","table","missing"):
        rows.append(fixture("init_"+fault,3,0,fault))
    for phase,fault in itertools.product((1,2,3),("signature","table","missing","forbidden","busy")):
        rows.append(fixture(f"step{phase}_{fault}",3,phase,fault))
    rows.append(fixture("disabled",3,flags=(0,1)))
    rows.append(fixture("not_preloaded",3,flags=(1,0)))
    demand(sha(image.read_bytes())==RAM_SHA and sha(asset.read_bytes())==HELPER_SHA,"input modified")
    residual=[x["scenario"] for x in rows if x["helper_result"]=="0x0" and x["final_mask"]!=x["initial_mask"]]
    failed_zero=[x["scenario"] for x in rows if x["helper_result"]=="0x0" and any(y!="0x0" for _,y in x["statuses"])]
    return dict(result="PASS_BOUNDED_AFFINITY_CHAIN",cases=len(rows),actual_stock_functions=len(SPANS),
                rows=rows,helper_success_with_nested_error=failed_zero,
                helper_success_with_unrestored_synthetic_affinity=residual,
                scope="actual stock ARM software chain, synthetic thread table/object/global state; hardware/context/locks/core/scheduler/cache stubbed",
                real_multicore_or_cp15=False,actual_camera_boot=False,boot_files_generated=False,
                camera_io=False,sd_io=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--analysis-image",type=Path,required=True)
    ap.add_argument("--asset",type=Path,required=True)
    ap.add_argument("--dep-dir",type=Path,required=True)
    opt=ap.parse_args()
    print(json.dumps(run(opt.analysis_image,opt.asset,opt.dep_dir),indent=2))
if __name__=="__main__":main()
