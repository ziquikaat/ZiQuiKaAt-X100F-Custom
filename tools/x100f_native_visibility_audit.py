"""Run stock Film row policy inside the stock visibility orchestrator.
Offline synthetic RAM only; no firmware changes or device I/O.
The upstream mailbox preparation retains its previously documented stubs.
"""
import argparse
import itertools
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from tools import x100f_menu_visibility_audit as vis
from tools import x100f_film_policy_audit as base
from tools import x100f_film_callback_audit as callbacks
from tools import x100f_film_setting_audit as locks
from tools import x100f_film_eligibility_audit as eligible
from tools.x100f_menu_consumer_audit import STUBS

POLICY_RANGES = (base.POLICY_RANGES + base.TAIL_RANGES + base.NESTED_RANGES
                 + eligible.INNER_RANGES + eligible.UNWIND_RANGES
                 + callbacks.CALLBACK_RANGES + callbacks.POST_RANGES
                 + locks.RETURN_RANGES + locks.OUTER_RANGES
                 + ((locks.THIRD_CALLBACK, locks.THIRD_END),))
REGS = ("CPSR", *("R"+str(i) for i in range(13)), "SP", "LR", "PC")
ROW_LIMIT = 250000
LIMIT = vis.NROWS * ROW_LIMIT + vis.LIMIT
CALLBACK_ENTRIES = (callbacks.CALLBACK, callbacks.POST_CALLBACK, locks.THIRD_CALLBACK)


def code_allowed(address, phase):
    ranges = vis.VIS_RANGES if phase == "visibility" else POLICY_RANGES if phase == "policy" else ()
    return type(address) is int and address % 4 == 0 and callbacks.within(address,4,ranges)


def write_allowed(address, size, footprint, phase, in_callback=False):
    if phase == "visibility":
        return vis.bounded_write(address,size)
    if phase == "policy":
        if in_callback:
            return callbacks.allowed_write(address,size)
        return base.write_allowed(address,size,footprint,"policy")
    return False


def expected_root(prepared, values, status, active):
    """Existing independent selection oracle, applied to observed returns."""
    remembered = struct.unpack_from("<I",prepared,8)[0]
    rc,selected,displayed,compressed = vis.oracle(values,status,active,remembered)
    want = bytearray(prepared)
    want[0x20:0x408] = bytes(status) + bytes(vis.STATUS_CAP-vis.NROWS)
    struct.pack_into("<II",want,0x18,vis.NROWS,displayed)
    if rc:
        struct.pack_into("<IIII",want,8,selected,compressed,displayed,0)
        original = values.index(active) if active in values else 0
        adjusted = status[original]>=2 and selected<vis.NROWS-1
        snapshot_c = compressed if adjusted or original==selected else (
            sum(s!=3 for s in status[:original]) if active in values else 0)
        snapshot_count = displayed if adjusted else struct.unpack_from("<I",prepared,16)[0]
        struct.pack_into("<IIII",want,0x408,selected,snapshot_c,snapshot_count,0)
    return bytes(want),rc,selected,displayed


class NativeArena(base.Arena):
    def __init__(self,image,u,arm,footprint):
        super().__init__(image,u,arm,footprint)
        for lo,hi in base.BSS:
            self.m.hook_add(u.UC_HOOK_MEM_READ,self.audit_read,begin=lo,end=hi-1)

    def reg(self,name):
        return self.m.reg_read(getattr(self.arm,"UC_ARM_REG_"+name))

    def audit_read(self,uc,access,address,size,value,data):
        self.bss_reads.add((address,size))
        if self.frames:
            base.require(callbacks.allowed_bss_read(address,size) or
                locks.allowed_lock_read("post",address,size,self.lock) or
                locks.allowed_rec_read("post",address,size,self.lock,self.rec) or
                locks.allowed_family_read("post",address,size,self.lock,self.family),
                "unqualified callback read "+hex(address)+"/"+str(size))

    def on_read(self,uc,access,address,size,value,data):
        # The full BSS read hook records scratch reads as well.
        pass

    def on_write(self,uc,access,address,size,value,data):
        base.require(write_allowed(address,size,self.footprint,self.phase,bool(self.frames)),
                     "unqualified "+self.phase+" write "+hex(address))
        if not base.STACK<=address<base.SP:
            self.writes.append((address,size,int(value)))

    def on_code(self,uc,address,size,data):
        if address == vis.RETURN:
            uc.emu_stop()
            return
        self.steps+=1
        base.require(size==4 and self.steps<=LIMIT,"instruction bound")
        if self.phase=="policy":
            if self.frames and address==self.frames[-1][0]:
                base.require(self.reg("SP")==self.frames[-1][1],"callback stack balance")
                self.frames.pop()
                self.callback_returns+=1
            if address==self.row_return:
                base.require(not self.frames and self.reg("SP")==self.row_sp,"row stack balance")
                base.require(self.steps-self.row_start<=ROW_LIMIT,"row instruction bound")
                status=self.reg("R0")
                base.require(status in (0,1,2,3),"native status domain")
                self.status.append(status)
                self.phase="visibility"
        if address==base.POLICY:
            args=(self.reg("R0"),self.reg("R1"))
            if self.phase=="visibility":
                i=len(self.status)
                base.require(i<vis.NROWS and args==(470,self.values[i]),"unexpected row call")
                self.row_return=self.reg("LR")
                self.row_sp=self.reg("SP")
                self.row_start=self.steps
                base.require(code_allowed(self.row_return,"visibility"),"row return target")
                self.phase="policy"
                self.row_calls.append(args[1])
            else:
                base.require(args in ((6,24),(470,20)),"unqualified recursion")
                self.recursive[args]+=1
        if self.phase=="policy":
            base.require(self.steps-self.row_start<ROW_LIMIT,"row instruction bound")
        else:
            self.visibility_steps+=1
            base.require(self.visibility_steps<=vis.LIMIT,"visibility instruction bound")
        base.require(code_allowed(address,self.phase),"unqualified "+self.phase+" execution "+hex(address))
        if self.phase=="policy" and address in CALLBACK_ENTRIES:
            self.frames.append((self.reg("LR"),self.reg("SP")))
            self.callback_entries+=1
        if self.phase=="policy" and address==base.PRODUCER:
            ptr=self.reg("R0")
            base.require(ptr==base.SCRATCH or base.STACK<=ptr and ptr+base.EXTENT<=base.SP,
                         "unqualified producer buffer")

    def exercise(self,consumer,shooting,mode,context,raw,lock=0,rec=0,pattern=0,scene=0):
        # Transfer the exact prepared mailbox CPU context and pages; only
        # explicitly identified synthetic fixture fields are initialized below.
        for lo,hi in base.BSS:
            self.m.mem_write(lo,bytes(hi-lo))
        for lo,data in consumer.saved_pages.items():
            self.m.mem_write(lo,data)
        consumer.m.context_restore(consumer.saved_context)
        for name in REGS:
            reg=getattr(self.arm,"UC_ARM_REG_"+name)
            self.m.reg_write(reg,consumer.m.reg_read(reg))
        self.values=consumer.values
        self.lock,self.rec=lock,rec
        flags=bytearray([pattern]*39)
        flags[locks.LOCK2_TARGET-locks.FAMILY_FIRST]=rec
        self.family={locks.FAMILY_FIRST+i:v for i,v in enumerate(flags)}
        self.m.mem_write(locks.TARGET,bytes([lock]))
        self.m.mem_write(locks.FAMILY_FIRST,bytes(flags))
        self.m.mem_write(callbacks.PROBE,b"\0")
        self.m.mem_write(callbacks.SCENE_STATE,struct.pack("<I",scene))
        self.m.mem_write(base.SHADOW,bytes([shooting]))
        self.m.mem_write(base.SHADOW+3,bytes([context,mode]))
        self.m.mem_write(base.FILM_STATE,bytes([raw]))
        self.m.mem_write(base.FLAG,b"\xa5")
        remembered=struct.unpack_from("<I",consumer.prepared,8)[0]
        self.m.mem_write(vis.ROOT+0x408,struct.pack("<IIII",remembered,remembered,vis.NROWS,0))
        prepared=bytes(self.m.mem_read(vis.ROOT,0x830))
        baseline={lo:bytearray(self.m.mem_read(lo,hi-lo)) for lo,hi in base.BSS}
        self.phase="visibility"
        self.frames=[]
        self.row_calls=[]
        self.status=[]
        self.recursive=Counter()
        self.callback_entries=self.callback_returns=self.steps=self.visibility_steps=0
        self.writes=[]
        self.bss_reads=set()
        self.m.emu_start(vis.PREPARED_STOP,vis.RETURN,count=LIMIT)
        base.require(self.phase=="visibility" and self.reg("PC")==vis.RETURN,f"orchestrator return pc={hex(self.reg('PC'))} steps={self.steps} status={self.status}")
        base.require(self.reg("SP")==consumer.saved_sp and not self.frames,"orchestrator stack balance")
        base.require(tuple(self.row_calls)==self.values and len(self.status)==vis.NROWS,"native row coverage")
        base.require(self.callback_entries==self.callback_returns,"callback coverage")
        active,err=vis.expected_value(consumer.tables,raw,1,13)
        base.require(not err,"active input conversion")
        want,rc,selected,displayed=expected_root(prepared,self.values,self.status,active)
        base.require(self.reg("R0")==rc,"native result differs from selection oracle")
        got=bytes(self.m.mem_read(vis.ROOT,len(want)))
        base.require(got==want,"native root differs from selection oracle")
        # Full BSS reconstruction from only guarded, observed writes.
        for address,size,value in self.writes:
            lo=next(lo for lo,hi in base.BSS if lo<=address and address+size<=hi)
            baseline[lo][address-lo:address-lo+size]=(value&((1<<(size*8))-1)).to_bytes(size,"little")
        for lo,hi in base.BSS:
            base.require(bytes(self.m.mem_read(lo,hi-lo))==baseline[lo],"synthetic BSS canary")
        return dict(shooting=shooting,mode=mode,context=context,raw=raw,lock=lock,rec=rec,pattern=pattern,
                    scene=scene,statuses=self.status,rc=rc,selected=selected,displayed=displayed,
                    steps=self.steps,callback_returns=self.callback_returns,
                    recursive_calls=sum(self.recursive.values()),bss_read_spans=len(self.bss_reads))


def run(image,u,arm,capstone,grid=False):
    callbacks.static_check(image,capstone)
    locks.static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone)
    packets=[]
    def request(event,index,assignment,key,packet):
        if index==2 and assignment==9 and key==13:
            base.require(event==4,"Fn3 logical route")
            packets.append(packet)
    vis.emit(image,u,arm,on_request=request)
    base.require(len(packets)==1,"Fn3 mailbox")
    c=vis.VisibilityConsumer(image,u,arm)
    c.prepare(packets[0])
    c.saved_sp=c.m.reg_read(arm.UC_ARM_REG_SP)
    a=NativeArena(image,u,arm,footprint)
    contexts=itertools.product((0,)+base.MODES,(4,7),(0,1),(0,5)) if grid else [(base.MODES[0],4,0,0)]
    cases=[]
    for shooting,mode,context,raw in contexts:
        try:
            cases.append(a.exercise(c,shooting,mode,context,raw))
        except Exception as exc:
            raise RuntimeError(f"case shooting={shooting} mode={mode} context={context} raw={raw}; prior completions={len(cases)}; row count={len(a.status)}; stage={a.phase}: {exc}") from exc
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,
                cases=cases,case_count=len(cases),native_row_calls=sum(len(x["statuses"]) for x in cases),
                actual_status_counts=dict(Counter(s for x in cases for s in x["statuses"])),
                upstream_preopen_stubs=len(STUBS),upstream_snapshot_copy_modeled=True,
                row_policy_result_modeled=False,synthetic_context=True,physical_camera=False,
                renderer_started=False,firmware_modified=False,boot_authorized=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--grid",action="store_true")
    a=p.parse_args()
    base.require(base.digest(a.dat)==base.DAT_SHA and base.digest(a.catalog)==base.CAT_SHA,"input identity")
    image=a.image.read_bytes()
    m=base.memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    base.require(base.SECTION5 in m["initialized_intervals"],"section identity")
    base.static_check(image)
    sys.path.insert(0,str(a.deps))
    import unicorn as u,capstone
    from unicorn import arm_const
    result=run(image,u,arm_const,capstone,a.grid)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))


if __name__=="__main__":
    main()
