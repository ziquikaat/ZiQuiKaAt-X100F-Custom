"""Compare original C publication guard on host and synthetic ARM emulation
against the Python reference. Does not load firmware, camera APIs or SD files.
ELF is an isolated test link at a synthetic address, never a bootable image.
"""
import argparse,ctypes as ct,hashlib,itertools,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.x100f_preload_transaction_model import State,CacheReceipt,Receipt,transact
OK,REJECT,UNKNOWN=0,1,2
REFUSED,UNCERTAIN,RESTORED,READY=1,2,3,4
RESULT={"REFUSED":REFUSED,"UNCERTAIN_STOP":UNCERTAIN,"REJECTED_RESTORED":RESTORED,"MODEL_READY":READY}
OWNER,LEASE=77,19
def demand(ok,msg):
    if not ok:raise AssertionError(msg)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def ident(owner,lease):return (owner<<32)|lease if owner and lease else 0
class Fixture:
    def __init__(self,mask,core,faults):
        self.state=[OWNER,LEASE,mask,core,1]
        self.calls=[];self.faults=faults;self.token=None
    def fault(self,operation):
        self.calls.append(operation)
        return self.faults.get(len(self.calls))
    def observe(self):
        f=self.fault("observe");s=self.state.copy()
        if f in ("unknown","reject","badstatus"):return {"unknown":2,"reject":1,"badstatus":9}[f],None
        if f=="missing":return OK,None
        if f=="wrong_mask":s[2]=3 if s[2]!=3 else 1
        if f=="wrong_core":s[3]=1-s[3]
        if f=="owner":s[0]+=1
        if f=="lease":s[1]+=1
        if f=="noowner":s[0]=0
        if f=="nolease":s[1]=0
        if f=="invalidmask":s[2]=0
        if f=="invalidcore":s[3]=2
        if f=="uncontrolled":s[4]=0
        if self.token is None:self.token=tuple(s[:2])
        return OK,s
    def set(self,owner,lease,mask):
        f=self.fault("set:"+str(mask))
        if f=="lease_expired":self.state[1]+=1
        if f=="owner_expired":self.state[0]+=1
        if [owner,lease]!=self.state[:2]:return REJECT
        if f=="reject":return REJECT
        if f=="unknown":return UNKNOWN
        if f=="badstatus":return 9
        if f!="no_effect":
            self.state[2]=mask;self.state[3]=0 if mask&1 else 1
        if f=="partial_reject":return REJECT
        if f=="unknown_apply":return UNKNOWN
        return OK
    def cache(self,owner,lease,core):
        f=self.fault("cache:"+str(core))
        if f=="lease_expired":self.state[1]+=1
        if f=="owner_expired":self.state[0]+=1
        proof=[*self.state[:2],self.state[3],1]
        if [owner,lease]!=self.state[:2]:return REJECT,proof
        if f=="missing":return OK,None
        if f=="owner":proof[0]+=1
        if f=="lease":proof[1]+=1
        if f=="wrong_core":proof[2]=1-core
        if f=="no_barrier":proof[3]=0
        if f=="bad_barrier":proof[3]=2
        if f=="unknown":return UNKNOWN,proof
        if f=="badstatus":return 9,proof
        if f=="reject" or self.state[2] != 1<<core or self.state[3]!=core:return REJECT,proof
        return OK,proof
def summary(result,out,fixture):
    demand(result==out[0],"return/result mismatch")
    demand(out[4]==0,"actual handoff must never be permitted")
    demand(out[3]==(1 if result==READY else 0),"model complete flag mismatch")
    demand(out[2]==(1 if result in (READY,RESTORED) else 0),"restored flag mismatch")
    return dict(result=result,reason=out[1],restored=out[2],complete=out[3],handoff=out[4],
                calls=fixture.calls,final_state=fixture.state)
def ref_run(fixture):
    class Wrapped:
        def observe(self):
            def valid(status,s):
                return status==OK and s is not None and s[0]>0 and s[1]>0 and s[2] in (1,2,3) and s[3] in (0,1) and s[4]==1
            status,s=fixture.observe()
            if not valid(status,s):return None
            status,t=fixture.observe()
            if not valid(status,t) or s!=t:return None
            return State(ident(*s[:2]),s[2],s[3],s[4]==1)
        def set_affinity(self,mask):
            return {OK:Receipt.OK,REJECT:Receipt.REJECTED}.get(fixture.set(*fixture.token,mask),Receipt.UNKNOWN)
        def publish_cache(self,core):
            status,p=fixture.cache(*fixture.token,core)
            if p is None:return None
            return CacheReceipt({OK:Receipt.OK,REJECT:Receipt.REJECTED}.get(status,Receipt.UNKNOWN),
                                ident(*p[:2]),p[2],p[3]==1)
    r=transact(Wrapped())
    return dict(result=RESULT[r.result],restored=int(r.original_mask_restored),
                complete=int(r.modeled_publication_complete),handoff=int(r.actual_handoff_permitted),
                calls=fixture.calls,final_state=fixture.state)
U32=ct.c_uint32
class CState(ct.Structure):
    _fields_=[(f,U32) for f in ("owner","lease","mask","core","controllable")]
class CProof(ct.Structure):
    _fields_=[(f,U32) for f in ("owner","lease","core","barriers_verified")]
class COutcome(ct.Structure):
    _fields_=[(f,U32) for f in ("result","reason","restored","complete","handoff")]
OBS=ct.CFUNCTYPE(U32,ct.c_void_p,ct.POINTER(CState))
SET=ct.CFUNCTYPE(U32,ct.c_void_p,U32,U32,U32)
CACHE=ct.CFUNCTYPE(U32,ct.c_void_p,U32,U32,U32,ct.POINTER(CProof))
class CAdapter(ct.Structure):
    _fields_=[("abi",U32),("bytes",U32),("ctx",ct.c_void_p),("observe",OBS),("set_mask",SET),("cache",CACHE)]
def host_function(dll):
    lib=ct.CDLL(str(dll.resolve()))
    run=lib.zqpg_run;run.argtypes=[ct.POINTER(CAdapter),ct.POINTER(COutcome)];run.restype=U32
    def fixture_run(f):
        @OBS
        def obs(ctx,out):
            status,s=f.observe()
            if s is not None:out[0]=CState(*s)
            return status
        @SET
        def setmask(ctx,o,l,m):return f.set(o,l,m)
        @CACHE
        def cache(ctx,o,l,c,out):
            status,p=f.cache(o,l,c)
            if p is not None:out[0]=CProof(*p)
            return status
        a=CAdapter(1,ct.sizeof(CAdapter),None,obs,setmask,cache)
        out=COutcome(*([0xdeadbeef]*5))
        r=run(ct.byref(a),ct.byref(out))
        return summary(r,[getattr(out,k) for k,_ in COutcome._fields_],f)
    return fixture_run
def descriptor_checks(dll):
    run=ct.CDLL(str(dll.resolve())).zqpg_run
    run.argtypes=[ct.POINTER(CAdapter),ct.POINTER(COutcome)];run.restype=U32
    calls=[]
    @OBS
    def obs(ctx,out):calls.append("observe");return UNKNOWN
    @SET
    def setmask(ctx,o,l,m):calls.append("set");return UNKNOWN
    @CACHE
    def cache(ctx,o,l,c,out):calls.append("cache");return UNKNOWN
    rows=[]
    for case in ("null_adapter","null_out","bad_abi","bad_bytes","null_observe","null_set","null_cache","overlap"):
        a=CAdapter(1,ct.sizeof(CAdapter),None,obs,setmask,cache)
        out=COutcome(*([0xdeadbeef]*5))
        if case=="bad_abi":a.abi=2
        if case=="bad_bytes":a.bytes-=1
        if case=="null_observe":a.observe=OBS()
        if case=="null_set":a.set_mask=SET()
        if case=="null_cache":a.cache=CACHE()
        ap=None if case=="null_adapter" else ct.byref(a)
        op=None if case=="null_out" else ct.cast(ct.byref(a),ct.POINTER(COutcome)) if case=="overlap" else ct.byref(out)
        prior=bytes(a)
        result=run(ap,op)
        demand(result==REFUSED and not calls,"invalid descriptor accepted: "+case)
        if case=="overlap":demand(bytes(a)==prior,"overlap mutation")
        elif case!="null_out":demand(out.result==REFUSED and out.handoff==0,"invalid descriptor outcome")
        rows.append(case)
    return rows
def get_text(path):
    raw=path.read_bytes()
    demand(raw[:6]==b"\x7fELF\x01\x01","not ELF32 little endian")
    h=struct.unpack_from("<HHIIIIIHHHHHH",raw,16)
    demand(h[:2]==(2,40),"not synthetic linked ARM ELF")
    sh=[struct.unpack_from("<10I",raw,h[5]+i*h[10]) for i in range(h[11])]
    st=sh[h[12]];names=raw[st[4]:st[4]+st[5]]
    text=[x for x in sh if names[x[0]:names.index(0,x[0])]==b".text"]
    demand(len(text)==1 and text[0][3]==0x100000,"unexpected synthetic text")
    x=text[0];b=raw[x[4]:x[4]+x[5]]
    demand((h[3]&1 or h[3]%4==0) and x[3]<=(h[3]&~1)<x[3]+len(b) and len(b)<=4096,"unexpected ARM/Thumb entry/text")
    return h[3],x[3],b
def arm_function(elf,deps):
    sys.path.insert(0,str(deps))
    import unicorn as u
    from unicorn import arm_const as a
    entry,base,text=get_text(elf)
    A,O,S,CB,RET=0x200000,0x210000,0x300000,0x400000,0x500000
    SP=S+0x800;OBSADDR,SETADDR,CACHEADDR=CB,CB+4,CB+8
    context=0x11223344
    def fixture_run(f):
        m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM|u.UC_MODE_LITTLE_ENDIAN)
        m.ctl_set_cpu_model(a.UC_CPU_ARM_CORTEX_A7)
        for page in (base,A,O,S,CB,RET):m.mem_map(page,4096)
        m.mem_write(base,text);m.mem_write(CB,b"\x1e\xff\x2f\xe1"*3)
        m.mem_write(A,struct.pack("<6I",1,24,context,OBSADDR,SETADDR,CACHEADDR))
        m.mem_write(O,b"\xef\xbe\xad\xde"*5)
        m.mem_write(SP-520,b"\xa5"*8);m.mem_write(SP,b"\x5a"*8)
        for page in (base,CB,RET):m.mem_protect(page,4096,u.UC_PROT_READ|u.UC_PROT_EXEC)
        m.mem_protect(A,4096,u.UC_PROT_READ)
        saved=[a.UC_ARM_REG_R4,a.UC_ARM_REG_R5,a.UC_ARM_REG_R6,a.UC_ARM_REG_R7,
               a.UC_ARM_REG_R8,a.UC_ARM_REG_R9,a.UC_ARM_REG_R10,a.UC_ARM_REG_R11]
        for i,r in enumerate(saved):m.reg_write(r,0x12345670+i)
        m.reg_write(a.UC_ARM_REG_SP,SP);m.reg_write(a.UC_ARM_REG_LR,RET)
        m.reg_write(a.UC_ARM_REG_R0,A);m.reg_write(a.UC_ARM_REG_R1,O)
        errors=[];seen=[]
        def reg(r):return m.reg_read(r)
        def ret(n):m.reg_write(a.UC_ARM_REG_R0,n)
        def bounds(addr,size,at,n):return at<=addr and addr+size<=at+n
        def code_cb(em,addr,size,data):
            seen.append(reg(a.UC_ARM_REG_SP))
            if addr in (OBSADDR,SETADDR,CACHEADDR):
                demand(reg(a.UC_ARM_REG_R0)==context,"adapter context corruption")
                demand(reg(a.UC_ARM_REG_SP)%8==0,"callback stack alignment")
                if addr==OBSADDR:
                    ptr=reg(a.UC_ARM_REG_R1);demand(bounds(ptr,20,SP-512,512),"observe pointer")
                    status,s=f.observe()
                    if s is not None:m.mem_write(ptr,struct.pack("<5I",*s))
                    ret(status)
                elif addr==SETADDR:ret(f.set(reg(a.UC_ARM_REG_R1),reg(a.UC_ARM_REG_R2),reg(a.UC_ARM_REG_R3)))
                else:
                    ptr=struct.unpack("<I",m.mem_read(reg(a.UC_ARM_REG_SP),4))[0]
                    demand(bounds(ptr,16,SP-512,512),"cache receipt pointer")
                    status,p=f.cache(reg(a.UC_ARM_REG_R1),reg(a.UC_ARM_REG_R2),reg(a.UC_ARM_REG_R3))
                    if p is not None:m.mem_write(ptr,struct.pack("<4I",*p))
                    ret(status)
            elif not bounds(addr,size,base,len(text)):
                errors.append(("unexpected execution",hex(addr)));em.emu_stop()
        def mem_cb(em,access,addr,size,value,data):
            ok=bounds(addr,size,SP-512,512) or bounds(addr,size,O,20)
            if access==u.UC_MEM_READ:ok=ok or bounds(addr,size,A,24) or bounds(addr,size,base,len(text))
            if not ok:errors.append(("unexpected memory",hex(addr),size));em.emu_stop()
        m.hook_add(u.UC_HOOK_CODE,code_cb);m.hook_add(u.UC_HOOK_MEM_READ|u.UC_HOOK_MEM_WRITE,mem_cb)
        try:m.emu_start(entry,RET,count=8192)
        except u.UcError as exc:raise RuntimeError(f"execution failed entry={entry:#x} PC={reg(a.UC_ARM_REG_PC):#x} LR={reg(a.UC_ARM_REG_LR):#x} SP={reg(a.UC_ARM_REG_SP):#x} CPSR={reg(a.UC_ARM_REG_CPSR):#x} calls={f.calls} errors={errors}") from exc
        demand(not errors and reg(a.UC_ARM_REG_PC)==RET,"ARM bounds/return: "+str(errors))
        demand(reg(a.UC_ARM_REG_SP)==SP and all(reg(r)==0x12345670+i for i,r in enumerate(saved)),"ARM ABI restore")
        demand(m.mem_read(SP-520,8)==b"\xa5"*8 and m.mem_read(SP,8)==b"\x5a"*8,"ARM canaries")
        result=summary(reg(a.UC_ARM_REG_R0),struct.unpack("<5I",m.mem_read(O,20)),f)
        result["stack_high_water"]=SP-min(seen)
        return result
    return fixture_run,len(text)
def scenarios():
    valid=[(1,0),(2,1),(3,0),(3,1)]
    for mask,core in valid+[(0,0),(4,0),(1,1),(2,0),(3,2),(0xffffffff,0)]:
        yield mask,core,{}
    modes={
        "observe":("unknown","reject","badstatus","missing","wrong_mask","wrong_core","owner","lease","noowner","nolease","invalidmask","invalidcore","uncontrolled"),
        "set":("reject","partial_reject","unknown","unknown_apply","badstatus","no_effect","lease_expired","owner_expired"),
        "cache":("reject","unknown","badstatus","missing","wrong_core","no_barrier","bad_barrier","owner","lease","lease_expired","owner_expired")}
    ops=["observe","observe","set","observe","observe","cache","set","observe","observe","cache","set","observe","observe"]
    for mask,core in valid:
        for phase,op in enumerate(ops,1):
            for fault in modes[op]:yield mask,core,{phase:fault}
    # Cache failure after first publication request forces ownership-qualified restore.
    for phase,op in [(7,"observe"),(8,"observe"),(9,"set"),(10,"observe"),(11,"observe")]:
        for fault in modes[op]:yield 3,0,{6:"reject",phase:fault}
    # Second-core rejection and subsequent rollback.
    for phase,op in [(11,"observe"),(12,"observe"),(13,"set"),(14,"observe"),(15,"observe")]:
        for fault in modes[op]:yield 3,0,{10:"reject",phase:fault}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dll",type=Path,required=True);ap.add_argument("--elf",type=Path,required=True)
    ap.add_argument("--dep-dir",type=Path,required=True)
    opt=ap.parse_args();host=host_function(opt.dll);arm,text_bytes=arm_function(opt.elf,opt.dep_dir)
    rows=[];counts={};maximum=0
    for mask,core,faults in scenarios():
        ref=ref_run(Fixture(mask,core,faults))
        h=host(Fixture(mask,core,faults));a=arm(Fixture(mask,core,faults));maximum=max(maximum,a.pop("stack_high_water"))
        demand(h==a,"host/ARM mismatch: "+str((mask,core,faults,h,a)))
        cmp={k:v for k,v in h.items() if k!="reason"}
        demand(cmp==ref,"reference mismatch: "+str((mask,core,faults,cmp,ref)))
        if h["result"]==READY:
            demand(h["final_state"][2]==mask and h["calls"].count("cache:0")==h["calls"].count("cache:1")==1,"ready invariant: "+str((mask,core,faults,h)))
        counts[str(h["result"])]=counts.get(str(h["result"]),0)+1
        rows.append(dict(mask=mask,core=core,faults=faults,**h))
    # A consistently false adapter can still lie about the initial state.
    # This deliberate counterexample bounds the model, rather than granting a boot.
    f1=Fixture(1,0,{1:"wrong_mask",2:"wrong_mask"})
    f2=Fixture(1,0,{1:"wrong_mask",2:"wrong_mask"})
    f3=Fixture(1,0,{1:"wrong_mask",2:"wrong_mask"})
    ch=host(f1);ca=arm(f2);ca.pop("stack_high_water");cr=ref_run(f3)
    demand(ch==ca and {k:v for k,v in ch.items() if k!="reason"}==cr,"correlated receipt counterexample disagreement")
    demand(ch["result"]==READY and ch["final_state"][2]!=1 and ch["handoff"]==0,"counterexample scope")
    invalid=descriptor_checks(opt.dll)
    print(json.dumps(dict(result="PASS_HOST_ARM_REFERENCE_EQUIVALENCE",cases=len(rows),
          host_invalid_descriptor_cases=invalid,correlated_false_receipt_counterexample=ch,
          outcome_counts=counts,isa=("thumb" if get_text(opt.elf)[0]&1 else "arm"),arm_text_bytes=text_bytes,arm_stack_high_water_bytes=maximum,
          host_dll_sha256=sha(opt.dll),synthetic_elf_sha256=sha(opt.elf),
          real_camera_callbacks=False,physical_cache=False,boot_file=False,actual_handoff_permitted=False,
          camera_io=False,sd_io=False,rows=rows),indent=2))
if __name__=="__main__":main()
