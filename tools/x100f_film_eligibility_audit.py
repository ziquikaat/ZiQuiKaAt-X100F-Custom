"""Resume the exact-stock Film eligibility gate, in an offline synthetic arena only."""
import argparse
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

from tools import x100f_film_policy_audit as base

GATE_END = 0x14ca158
WRAPPERS = ((0xb54148,0xb541a8),(0xb54360,0xb543c0),(0xb546b0,0xb5473c))
INNER_RANGES = ((0x14c95d0,GATE_END),) + WRAPPERS + base.PRODUCER_RANGES + base.MATRIX_RANGES + base.TAIL_RANGES

UNWIND_RANGES = ((0x14cdfcc,base.RECURSIVE_GATE),(0x14d345c,0x14d34f4),(0xc0eee4,0xc0f03c)) + base.TAIL_RANGES + base.PRODUCER_RANGES

def permitted_unwind_code(address):
    return any(lo <= address < hi for lo,hi in UNWIND_RANGES)

def permitted_unwind_write(address,size):
    return type(address) is int and type(size) is int and size in (1,2,4,8) and base.STACK<=address and address+size<=base.SP

def permitted_code(address):
    return any(lo <= address < hi for lo,hi in INNER_RANGES)

def permitted_write(address,size,footprint):
    return base.write_allowed(address,size,footprint,"policy")

class EligibilityArena(base.Arena):
    def on_code(self,uc,address,size,data):
        if self.phase=="unwind":
            self.steps+=1
            base.require(size==4 and self.steps<=250000,"unwind instruction bound")
            if address==0x14d345c:
                self.unwind_statuses.append(uc.reg_read(self.arm.UC_ARM_REG_R4))
            if not permitted_unwind_code(address):
                self.boundary=("unqualified_call",address)
                uc.emu_stop()
            return
        if self.phase != "inner":
            return super().on_code(uc,address,size,data)
        # Unicorn can deliver the end-address hook from a cached translation block.
        if address==self.inner_return_pc:
            uc.emu_stop()
            return
        self.steps += 1
        base.require(size==4 and self.steps<=250000,"inner instruction bound")
        if not permitted_code(address):
            self.boundary = ("unqualified_call",address)
            uc.emu_stop()
            return
        if address==base.PRODUCER:
            pointer=uc.reg_read(self.arm.UC_ARM_REG_R0)
            if pointer!=base.SCRATCH and not (base.STACK<=pointer and pointer+base.EXTENT<=base.SP):
                self.boundary=("unqualified_buffer",pointer)
                uc.emu_stop()
                return
            self.producer_entries+=1
        if address in (base.MATRIX,)+tuple(lo for lo,_ in WRAPPERS):
            self.matrix_entries+=1

    def on_write(self,uc,access,address,size,value,data):
        if self.phase=="unwind":
            base.require(permitted_unwind_write(address,size),"unwind non-stack write")
            return
        if self.phase != "inner":
            return super().on_write(uc,access,address,size,value,data)
        base.require(permitted_write(address,size,self.footprint),"unqualified inner write "+hex(address))
        if not base.STACK<=address<base.SP:
            self.writes.append((address,size,value))

    def inner_case(self):
        a=self.arm
        uc=self.m
        pc=lambda: uc.reg_read(a.UC_ARM_REG_PC)
        base.require(pc()==base.INNER_GATE,"inner start")
        target=uc.reg_read(a.UC_ARM_REG_LR)
        self.inner_return_pc=target
        sp=uc.reg_read(a.UC_ARM_REG_SP)
        film=bytes(uc.mem_read(base.FILM_STATE,1))
        shadow=bytes(uc.mem_read(base.SHADOW,16))
        page=base.SCRATCH&~0xfff
        initial=bytes(uc.mem_read(page,0x1000))
        self.phase="inner"
        self.boundary=None
        self.steps=0
        self.writes=[]
        self.producer_entries=self.matrix_entries=0
        self.reads=[]
        uc.emu_start(base.INNER_GATE,target,count=250000)
        if self.boundary is None:
            base.require(pc()==target and uc.reg_read(a.UC_ARM_REG_SP)==sp,"inner bounded balanced return")
            value=uc.reg_read(a.UC_ARM_REG_R0)
            base.require(value in (0,1),"inner return domain")
            outcome="returned_"+str(value)
        else:
            outcome=self.boundary[0]+"_"+hex(self.boundary[1])
        expected=bytearray(initial)
        for address,size,value in self.writes:
            if page<=address and address+size<=page+0x1000:
                expected[address-page:address-page+size]=value.to_bytes(size,"little")
        base.require(bytes(uc.mem_read(page,0x1000))==expected,"inner scratch canary")
        base.require(bytes(uc.mem_read(base.FILM_STATE,1))==film and bytes(uc.mem_read(base.SHADOW,16))==shadow,
                     "inner synthetic setting changed")
        return outcome,self.steps,self.producer_entries,self.matrix_entries

    def unwind_case(self):
        a=self.arm
        uc=self.m
        pc=lambda: uc.reg_read(a.UC_ARM_REG_PC)
        base.require(pc()==0x14cdfcc,"unwind start")
        self.phase="unwind"
        self.steps=0
        self.boundary=None
        self.unwind_statuses=[]
        initial=bytes(uc.mem_read(base.SCRATCH,base.EXTENT))
        uc.emu_start(pc(),base.RET,count=250000)
        if self.boundary is None:
            base.require(pc()==base.RET and uc.reg_read(a.UC_ARM_REG_SP)==base.SP,"unwind return")
            outcome="returned_"+str(uc.reg_read(a.UC_ARM_REG_R0))
        else:
            outcome=self.boundary[0]+"_"+hex(self.boundary[1])
        base.require(bytes(uc.mem_read(base.SCRATCH,base.EXTENT))==initial,"unwind scratch mutation")
        return outcome,self.steps,tuple(self.unwind_statuses)

def run(image,u,arm,capstone):
    footprint,_=base.static_footprint(image,capstone)
    a=EligibilityArena(image,u,arm,footprint)
    desc=base.descriptor(image,base.SECTION5,base.registry(image,base.SECTION5,base.TABLE)[13])
    rows=[v for v,_ in desc["entries"]]
    base.require(len(rows)==9,"Film shortcut shape")
    outcomes=Counter()
    by_mode={}
    unwind=Counter()
    statuses=Counter()
    maximum=producers=matrices=unwind_max=0
    for shooting,mode,context,row in itertools.product((0,)+base.MODES,(4,7),(0,1),rows):
        # Isolate synthetic stack: no stale local state from previous continuation.
        a.m.mem_write(base.STACK,bytes(0x4000))
        status,_,_=a.policy_case(mode,context,0,row,shooting)
        outcome,_=a.tail_case(shooting,context,row,status)
        if outcome!="nested_gate_reached":
            continue
        a.nested_case()
        outcome,steps,p,m=a.inner_case()
        outcomes[outcome]+=1
        by_mode.setdefault(hex(shooting),Counter())[outcome]+=1
        maximum=max(maximum,steps)
        producers+=p
        matrices+=m
        if outcome=="returned_1":
            continuation,steps,seen=a.unwind_case()
            unwind[continuation]+=1
            unwind_max=max(unwind_max,steps)
            statuses.update(seen)
    base.require(outcomes==Counter({"returned_1":174}),"same case set or gate return changed: "+str(dict(outcomes)))
    base.require(unwind==Counter({"unqualified_call_0xb52064":174}) and statuses==Counter({0:174}),
                 "unexpected continuation outcome")
    return dict(model="X100F",version="2.12",image_sha256=base.IMAGE_SHA,
                source_sha256=base.DAT_SHA,inner_cases=sum(outcomes.values()),inner_outcomes=dict(outcomes),
                inner_by_mode={k:dict(v) for k,v in by_mode.items()},inner_max_instructions=maximum,
                inner_producer_entries=producers,inner_matrix_wrapper_entries=matrices,
                unwind_outcomes=dict(unwind),unwind_shared_status_counts=dict(statuses),unwind_max_instructions=unwind_max,
                shared_zero_status_before_unexecuted_callback=174,callback_0xb52064_executed=False,
                isolated_synthetic_stack_per_case=True,inner_return_stack_balanced=True,
                callbacks_stubbed=0,active_setting_mutated=False,full_policy_return_qualified=False,
                full_native_visibility_qualified=False,physical_camera=False,camera_jpeg=False,
                firmware_modified=False,boot_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("image","dat","recipe","locator","catalog","deps","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    base.require(base.digest(a.dat)==base.DAT_SHA and base.digest(a.catalog)==base.CAT_SHA,"input identity")
    image=a.image.read_bytes()
    m=base.memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    base.require(base.SECTION5 in m["initialized_intervals"] and all(r in m["bss_intervals"] for r in base.BSS),
                 "memory identity")
    base.static_check(image)
    sys.path.insert(0,str(a.deps))
    import unicorn
    from unicorn import arm_const
    import capstone
    result=run(image,unicorn,arm_const,capstone)
    with a.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
