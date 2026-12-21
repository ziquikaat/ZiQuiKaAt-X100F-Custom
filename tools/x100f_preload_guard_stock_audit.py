"""Two isolated emulators: original guard ARM code and exact stock
affinity software routines. This is *not* a native camera adapter.
No real core migration, CP15, locks, scheduler or barriers are executed.
Historical synthetic cases are rerun with the guard checking raw statuses.
"""
import argparse,hashlib,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.x100f_preload_guard_audit import arm_function,READY,OK,REJECT,UNKNOWN,OWNER,LEASE,demand
from tools import x100f_preload_affinity_emulation as stockdef

def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--elf",type=Path,required=True)
    ap.add_argument("--dep-dir",type=Path,required=True)
    ap.add_argument("--analysis-image",type=Path,required=True)
    ap.add_argument("--historical",type=Path,required=True)
    opt=ap.parse_args()
    arm,text_bytes=arm_function(opt.elf,opt.dep_dir)
    import unicorn as u
    from unicorn import arm_const as a
    stock=opt.analysis_image.read_bytes()
    demand(len(stock)==44969984 and sha(stock)==stockdef.RAM_SHA,"wrong private stock input")
    history=json.loads(opt.historical.read_text(encoding="utf-8-sig"))
    demand(history["result"]=="PASS_BOUNDED_AFFINITY_CHAIN" and len(history["rows"])==45,"prior evidence mismatch")
    spans=[x for x in stockdef.SPANS if x[0] in (stockdef.INIT,stockdef.STEP,stockdef.GET,stockdef.SET,stockdef.LOOKUP,stockdef.VALIDATE)]
    stubs=[stockdef.LOCK,stockdef.UNLOCK,stockdef.CURRENT,stockdef.BUSY,stockdef.CORE,stockdef.RECALC,stockdef.SCHEDULE]
    class StockFixture:
        def __init__(self,row,mode):
            self.row=row;self.mode=mode;self.calls=[];self.low_level=[]
            self.current_core=row["synthetic_core"];self.phase=0;self.obs_count=0
            self.active=None;self.lock_depth=0;self.errors=[];self.max_stack=0
            self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM|u.UC_MODE_LITTLE_ENDIAN)
            m=self.m;d=stockdef
            ep={d.RETURN,*[addr&~0xfff for addr,n in spans],*[addr&~0xfff for addr in stubs]}
            for page in ep:m.mem_map(page,d.PAGE)
            for page in (d.STACK,d.THREAD,d.MAX_ID&~0xfff,d.THREAD_TABLE&~0xfff):m.mem_map(page,d.PAGE)
            for at,n in spans:m.mem_write(at,stock[at:at+n])
            for at in stubs:self.put(at,0xe12fff1e)
            for page in ep:m.mem_protect(page,d.PAGE,u.UC_PROT_READ|u.UC_PROT_EXEC)
            self.output=d.STACK+0x900
            self.put(d.MAX_ID,3);self.put(d.THREAD_TABLE,d.THREAD);self.put(d.THREAD,d.SIGNATURE)
            self.put(d.THREAD+0xcc,1);self.put(d.THREAD+0x30,1 if row["scheduler_route"]=="no-scheduler" else 0)
            self.put(d.THREAD+d.AFF,d.OTHER|((~row["initial_mask"])&3))
            for core in (0,1):
                self.put(d.SCHED_OLD+4*core,d.THREAD)
                self.put(d.SCHED_NEW+4*core,d.THREAD+0x100 if row["scheduler_route"]=="request" else d.THREAD)
                self.put(d.SCHED_BUSY+4*core,0)
            self.put(d.SCHED_PENDING,0)
            def code_cb(em,addr,size,data):
                self.max_stack=max(self.max_stack,d.SP-em.reg_read(a.UC_ARM_REG_SP))
                if addr==d.LOCK:
                    demand(self.lock_depth==0,"nested stock lock");self.lock_depth=1;self.ret(0x13)
                elif addr==d.UNLOCK:
                    demand(self.lock_depth==1 and em.reg_read(a.UC_ARM_REG_R0)==0x13,"stock lock mismatch")
                    self.lock_depth=0
                elif addr==d.CURRENT:
                    self.ret(0x5c088 if self.active=="forbidden" else 0 if self.active=="missing" else d.THREAD)
                elif addr==d.BUSY:self.ret(1 if self.active=="busy" else 0)
                elif addr==d.CORE:self.ret(self.current_core)
                elif addr==d.RECALC:self.ret(0)
                elif addr==d.SCHEDULE:
                    demand(self.lock_depth==0,"stock schedule while locked");self.ret(0)
                elif not any(at<=addr<at+n for at,n in spans):
                    self.errors.append(("execution",hex(addr)));em.emu_stop()
            def mem_cb(em,access,addr,size,value,data):
                within=lambda start,n:start<=addr and addr+size<=start+n
                if access==u.UC_MEM_WRITE:
                    ok=(within(d.SP-256,256) or within(self.output,4) or within(d.THREAD+d.AFF,4) or within(d.SCHED_PENDING,4))
                else:
                    ok=(within(d.SP-256,256) or within(self.output,4) or any(within(x,4) for x in
                        (d.MAX_ID,d.THREAD_TABLE,d.THREAD,d.THREAD+0xcc,d.THREAD+d.AFF,d.THREAD+0x30,
                         d.SCHED_NEW,d.SCHED_NEW+4,d.SCHED_OLD,d.SCHED_OLD+4,d.SCHED_BUSY,d.SCHED_BUSY+4,d.SCHED_PENDING)))
                if not ok:self.errors.append(("memory",hex(addr),size));em.emu_stop()
            m.hook_add(u.UC_HOOK_CODE,code_cb);m.hook_add(u.UC_HOOK_MEM_READ|u.UC_HOOK_MEM_WRITE,mem_cb)
        def put(self,at,v):self.m.mem_write(at,struct.pack("<I",v&0xffffffff))
        def get(self,at):return struct.unpack("<I",self.m.mem_read(at,4))[0]
        def ret(self,v):self.m.reg_write(a.UC_ARM_REG_R0,v)
        @property
        def state(self):return [OWNER,LEASE,(~self.get(stockdef.THREAD+stockdef.AFF))&3,self.current_core,1]
        def call(self,entry,arg,fault=None):
            d=stockdef;m=self.m
            self.active=fault
            if fault=="max":self.put(d.MAX_ID,0xffffffff)
            if fault=="signature":self.put(d.THREAD,0)
            if fault=="table":self.put(d.THREAD_TABLE,0)
            regs=[a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11]
            for i,r in enumerate(regs):m.reg_write(r,0x12345670+i)
            m.reg_write(a.UC_ARM_REG_SP,d.SP);m.reg_write(a.UC_ARM_REG_LR,d.RETURN)
            m.reg_write(a.UC_ARM_REG_R0,0);m.reg_write(a.UC_ARM_REG_R1,arg)
            m.mem_write(d.SP-264,b"\xa5"*8);m.mem_write(d.SP,b"\x5a"*8)
            m.emu_start(entry,d.RETURN,count=512)
            demand(not self.errors and m.reg_read(a.UC_ARM_REG_PC)==d.RETURN,"stock execution bounds "+str(self.errors))
            demand(m.reg_read(a.UC_ARM_REG_SP)==d.SP and all(m.reg_read(r)==0x12345670+i for i,r in enumerate(regs)),"stock ABI")
            demand(m.mem_read(d.SP-264,8)==b"\xa5"*8 and m.mem_read(d.SP,8)==b"\x5a"*8 and self.lock_depth==0,"stock canaries/lock")
            self.active=None
            result=m.reg_read(a.UC_ARM_REG_R0)
            self.low_level.append([("observe" if entry==d.INIT else "set"),hex(result),fault])
            demand((self.get(d.THREAD+d.AFF)&~3)==d.OTHER,"stock mask high bits modified")
            return result
        def observe(self):
            self.calls.append("observe");self.obs_count+=1
            if self.row["flags"]!=[1,1]:return REJECT,None
            f=self.row["fault"] if self.obs_count==1 and self.row["fault_phase"]==0 else None
            self.put(self.output,0xffffffff)
            r=self.call(stockdef.INIT,self.output,f)
            if r:return REJECT,None
            mask=self.get(self.output)
            demand(mask==self.state[2],"stock mask readback mismatch")
            # Synthetic core/lease only, not hardware proof.
            return OK,[OWNER,LEASE,mask,self.current_core,1]
        def set(self,owner,lease,mask):
            self.calls.append("set:"+str(mask))
            demand((owner,lease)==(OWNER,LEASE),"guard token changed")
            self.phase+=1
            f=self.row["fault"] if self.phase==self.row["fault_phase"] else None
            r=self.call(stockdef.STEP,mask,f)
            if r:return REJECT
            if self.mode!="no-migration" and not(mask&(1<<self.current_core)):
                self.current_core=0 if mask&1 else 1
            return OK
        def cache(self,owner,lease,core):
            self.calls.append("cache:"+str(core))
            demand((owner,lease)==(OWNER,LEASE),"guard token changed")
            if self.mode=="no-cache-proof":return UNKNOWN,None
            if self.current_core!=core or self.state[2]!=(1<<core):return REJECT,[OWNER,LEASE,self.current_core,0]
            # Deliberately synthetic cache proof: no CP15 executed.
            return OK,[OWNER,LEASE,core,1]
    rows=[]
    for prior in history["rows"]:
        for mode in ("synthetic-proofs","no-cache-proof","no-migration"):
            f=StockFixture(prior,mode)
            result=arm(f)
            old_error=any(s!="0x0" for _,s in prior["statuses"])
            if old_error or prior["flags"]!=[1,1] or mode!="synthetic-proofs":
                demand(result["result"]!=READY,"invalid prior/fault/proofless case passed: "+prior["scenario"]+" "+mode)
            if result["result"]==READY:
                demand(f.state[2]==prior["initial_mask"] and result["calls"].count("cache:0")==result["calls"].count("cache:1")==1,"guard restore invariant")
            rows.append(dict(scenario=prior["scenario"],mode=mode,prior_helper_status=prior["helper_result"],
                             prior_nested_error=old_error,prior_final_mask=prior["final_mask"],
                             prior_initial_mask=prior["initial_mask"],stock_calls=f.low_level,
                             stock_stack_depth=f.max_stack,**result))
    demand(sha(opt.analysis_image.read_bytes())==stockdef.RAM_SHA,"stock input changed")
    model=[x for x in rows if x["mode"]=="synthetic-proofs"]
    print(json.dumps(dict(result="PASS_ISOLATED_GUARD_WITH_STOCK_SOFTWARE",cases=len(rows),
          prior_cases=len(history["rows"]),actual_stock_functions=len(spans),guard_arm_text_bytes=text_bytes,
          prior_helper_zero_nested_errors_blocked=sum(x["prior_helper_status"]=="0x0" and x["prior_nested_error"] and x["result"]!=READY for x in model),
          synthetic_model_ready=sum(x["result"]==READY for x in model),
          proofless_ready=sum(x["result"]==READY for x in rows if x["mode"]!="synthetic-proofs"),
          actual_handoff_permitted=False,real_multicore=False,real_cp15=False,camera_io=False,sd_io=False,boot_file=False,
          analysis_sha256=stockdef.RAM_SHA,rows=rows),indent=2))
if __name__=="__main__":main()
