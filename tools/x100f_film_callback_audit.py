"""X100F 2.12 Film caller callback: offline synthetic RAM, fail closed."""
import argparse
import itertools
import json
import sys
import struct
from collections import Counter
from pathlib import Path

from tools import x100f_film_eligibility_audit as eligibility
from tools import x100f_film_policy_audit as base
from tools.x100f_menu_consumer_audit import ROOT, root_state

CALLBACK=0xb52064
CALLBACK_RANGES=((0xb52064,0xb520b0),(0xb51848,0xb51998),
                 (0xb51530,0xb51720),(0xb51720,0xb51848),
                 (0xb51238,0xb512bc),(0xb512bc,0xb51530),(0xbec034,0xbec0b0),(0xcce3c0,0xcce57c))
POST_CALLBACK=0xc1446c
POST_RANGES=((POST_CALLBACK,0xc14adc),)
PROBE=0x11a8b38
SCENE_STATE=0x119d998
BLOCKED_SETTING=0x1122ecb
READ_RANGES=((ROOT,ROOT+4),(ROOT+4,ROOT+6),(ROOT+8,ROOT+0x1c),
             (ROOT+0x408,ROOT+0x418),(ROOT+0x7fc,ROOT+0x800),(ROOT+0x82c,ROOT+0x82d),(PROBE,PROBE+1),(SCENE_STATE,SCENE_STATE+4))
PROBE_VALUES=(0,1,255)
MAX_STEPS=250000

def within(address,size,ranges):
    return type(address) is int and type(size) is int and size>0 and any(lo<=address and address+size<=hi for lo,hi in ranges)

def allowed_code(address,phase):
    ranges=CALLBACK_RANGES if phase=="callback" else eligibility.UNWIND_RANGES+POST_RANGES if phase=="post" else ()
    return type(address) is int and address%4==0 and within(address,4,ranges)

def allowed_write(address,size):
    return eligibility.permitted_unwind_write(address,size)

def allowed_bss_read(address,size):
    return within(address,size,READ_RANGES)

def static_check(image,capstone):
    from capstone import arm
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM)
    d.detail=True
    expected=({0xb51848:1},{0xb51530:1,0xb51720:1},
              {0xb51238:1,0xb512bc:1,0xb51268:1,0xcce3c0:3},
              {0xb51238:1,0xb51618:1,0xb51684:1},
              {0xbec034:1,0xb51238:1},{},{},{})
    count=0
    for (lo,hi),want in zip(CALLBACK_RANGES,expected):
        seq=list(d.disasm(image[lo:hi],lo))
        base.require(len(seq)*4==hi-lo,"callback static extent")
        actual=Counter(i.operands[0].imm for i in seq if i.id==arm.ARM_INS_BL and i.operands[0].type==arm.ARM_OP_IMM)
        base.require(actual==Counter(want),"callback static call graph")
        count+=len(seq)
    post=list(d.disasm(image[POST_CALLBACK:0xc14adc],POST_CALLBACK))
    base.require(len(post)==412 and Counter(i.operands[0].imm for i in post if i.id==arm.ARM_INS_BL and i.operands[0].type==arm.ARM_OP_IMM)==Counter({0xc0efa0:3}),"post callback static graph")
    return dict(instructions=count,qualified_initial_ranges=len(expected),post_callback_instructions=len(post))

class CallbackArena(eligibility.EligibilityArena):
    def __init__(self,image,u,arm,footprint):
        super().__init__(image,u,arm,footprint)
        for lo,hi in base.BSS:
            self.m.hook_add(u.UC_HOOK_MEM_READ,self.audit_read,begin=lo,end=hi-1)

    def audit_read(self,uc,access,address,size,value,data):
        if self.phase not in ("callback","post"):
            return
        if not allowed_bss_read(address,size):
            self.boundary=("unqualified_read",address,size)
            uc.emu_stop()
            return
        self.bss_reads.add((address,size))

    def on_code(self,uc,address,size,data):
        if self.phase not in ("callback","post"):
            return super().on_code(uc,address,size,data)
        if self.phase=="post":
            if self.post_frames and address==self.post_frames[-1][0]:
                base.require(uc.reg_read(self.arm.UC_ARM_REG_SP)==self.post_frames[-1][1],"post callback stack balance")
                self.post_frames.pop()
                self.post_returns+=1
            if address==POST_CALLBACK:
                self.post_entries+=1
                self.post_frames.append((uc.reg_read(self.arm.UC_ARM_REG_LR),uc.reg_read(self.arm.UC_ARM_REG_SP)))
        if address==self.stop_pc:
            uc.emu_stop()
            return
        self.steps+=1
        base.require(size==4 and self.steps<=MAX_STEPS,"callback instruction bound")
        if not allowed_code(address,self.phase):
            self.boundary=("unqualified_call",address,4)
            uc.emu_stop()
            return

    def on_write(self,uc,access,address,size,value,data):
        if self.phase not in ("callback","post"):
            return super().on_write(uc,access,address,size,value,data)
        base.require(allowed_write(address,size),"unqualified callback write "+hex(address))
        self.stack_writes+=1

    def segment(self,phase,stop_pc):
        u=self.m
        a=self.arm
        pc=lambda: u.reg_read(a.UC_ARM_REG_PC)
        self.phase=phase
        self.stop_pc=stop_pc
        self.boundary=None
        self.steps=self.stack_writes=0
        self.post_entries=self.post_returns=0
        self.post_frames=[]
        self.bss_reads=set()
        scratch=bytes(u.mem_read(base.SCRATCH,base.EXTENT))
        shadow=bytes(u.mem_read(base.SHADOW,16))
        film=bytes(u.mem_read(base.FILM_STATE,1))
        flag=bytes(u.mem_read(base.FLAG,1))
        probe=bytes(u.mem_read(PROBE,1))
        scene=bytes(u.mem_read(SCENE_STATE,4))
        sp=u.reg_read(a.UC_ARM_REG_SP)
        u.emu_start(pc(),stop_pc,count=MAX_STEPS)
        base.require(bytes(u.mem_read(base.SCRATCH,base.EXTENT))==scratch and
                     bytes(u.mem_read(base.SHADOW,16))==shadow and
                     bytes(u.mem_read(base.FILM_STATE,1))==film and
                     bytes(u.mem_read(base.FLAG,1))==flag and bytes(u.mem_read(PROBE,1))==probe and
                     bytes(u.mem_read(SCENE_STATE,4))==scene,"non-stack state changed")
        if self.boundary is None:
            base.require(pc()==stop_pc,"bounded callback return")
            if phase=="callback":
                base.require(u.reg_read(a.UC_ARM_REG_SP)==sp,"callback stack balanced")
            else:
                base.require(u.reg_read(a.UC_ARM_REG_SP)==base.SP,"outer stack balanced")
            outcome="returned"
        else:
            kind,addr,width=self.boundary
            outcome=kind+"_"+hex(addr)+("_"+str(width) if kind=="unqualified_read" else "")
        return outcome,self.steps,self.stack_writes,len(self.bss_reads)

    def callback_case(self):
        a=self.arm
        base.require(self.m.reg_read(a.UC_ARM_REG_PC)==CALLBACK,"callback start")
        return self.segment("callback",self.m.reg_read(a.UC_ARM_REG_LR))

    def post_case(self):
        return self.segment("post",base.RET)

def root_fixture(image,registry,rows,row,prepared,snapshot=False):
    data=bytearray(0x830)
    if prepared:
        pointer,_,count=root_state(image,registry,13)
        base.require(count==len(rows) and row in rows,"Film root fixture shape")
        struct.pack_into("<I",data,0,pointer)
        struct.pack_into("<H",data,4,13)
        struct.pack_into("<I",data,8,rows.index(row))
        struct.pack_into("<I",data,0x18,count)
        if snapshot:
            idx=rows.index(row)
            struct.pack_into("<IIII",data,0x408,idx,idx,count,0)
        struct.pack_into("<I",data,0x7fc,1)
        data[0x82c]=1
    return bytes(data)

def run(image,u,arm,capstone):
    static=static_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone)
    a=CallbackArena(image,u,arm,footprint)
    reg=base.registry(image,base.SECTION5,base.TABLE)
    desc=base.descriptor(image,base.SECTION5,reg[13])
    rows=[v for v,_ in desc["entries"]]
    base.require(len(rows)==9,"Film shortcut shape")
    variants=(("null_root",False,0,False,0),)+tuple(("prepared_"+str(value),True,value,False,0) for value in PROBE_VALUES)+(("prepared_snapshot",True,0,True,0),("prepared_scene_31",True,0,True,0x31))
    stats={label:dict(outcomes=Counter(),post=Counter(),by_mode={},steps=0,writes=0,reads=0,post_steps=0,post_entries=0,post_returns=0,read_spans=set(),post_read_spans=set())
           for label,_,_,_,_ in variants}
    prefixes=0
    for shooting,mode,context,row in itertools.product((0,)+base.MODES,(4,7),(0,1),rows):
        a.m.mem_write(base.STACK,bytes(0x4000))
        a.m.mem_write(ROOT,bytes(0x830))
        a.m.mem_write(PROBE,b"\x00")
        a.m.mem_write(SCENE_STATE,bytes(4))
        status,_,_=a.policy_case(mode,context,0,row,shooting)
        outcome,_=a.tail_case(shooting,context,row,status)
        if outcome!="nested_gate_reached":
            continue
        a.nested_case()
        outcome,_,_,_=a.inner_case()
        base.require(outcome=="returned_1","inner eligibility changed")
        outcome,_,seen=a.unwind_case()
        base.require(outcome=="unqualified_call_0xb52064" and seen==(0,),"prior callback boundary changed")
        prefixes+=1
        # Identical actual prefix registers and stack restored before each
        # controlled callback replay. Only the explicitly synthetic fixtures vary.
        ctx=a.m.context_save()
        stack=bytes(a.m.mem_read(base.STACK,0x4000))
        for label,prepared,value,snapshot,scene in variants:
            a.m.context_restore(ctx)
            a.m.mem_write(base.STACK,stack)
            root=root_fixture(image,reg,rows,row,prepared,snapshot)
            a.m.mem_write(ROOT,root)
            a.m.mem_write(PROBE,bytes([value]))
            a.m.mem_write(SCENE_STATE,struct.pack("<I",scene))
            outcome,steps,writes,reads=a.callback_case()
            base.require(bytes(a.m.mem_read(ROOT,len(root)))==root,"root fixture mutated")
            st=stats[label]
            st["outcomes"][outcome]+=1
            st["by_mode"].setdefault(hex(shooting),Counter())[outcome]+=1
            st["steps"]=max(st["steps"],steps)
            st["writes"]=max(st["writes"],writes)
            st["reads"]=max(st["reads"],reads)
            st["read_spans"].update(a.bss_reads)
            if outcome=="returned":
                outcome,steps,_,_=a.post_case()
                st["post"][outcome]+=1
                st["post_steps"]=max(st["post_steps"],steps)
                st["post_read_spans"].update(a.bss_reads)
                st["post_entries"]+=a.post_entries
                st["post_returns"]+=a.post_returns
                base.require(bytes(a.m.mem_read(ROOT,len(root)))==root,"post mutated root")
    base.require(prefixes==174 and all(sum(st["outcomes"].values())==174 for st in stats.values()),"same input grid")
    base.require(all(st["outcomes"]==Counter({"returned":174}) and
                     st["post"]==Counter({"unqualified_read_"+hex(BLOCKED_SETTING)+"_1":174}) and
                     st["post_entries"]==174 and st["post_returns"]==0 for st in stats.values()),
                 "callback continuation outcome changed")
    result={}
    for label,prepared,value,snapshot,scene in variants:
        st=stats[label]
        result[label]=dict(root_fixture="prepared" if prepared else "zero",
                           synthetic_probe_value=value,synthetic_snapshot_populated=snapshot,synthetic_scene_state=scene,callback_cases=sum(st["outcomes"].values()),
                           callback_outcomes=dict(st["outcomes"]),
                           callback_by_mode={k:dict(v) for k,v in st["by_mode"].items()},
                           callback_max_instructions=st["steps"],callback_max_stack_writes=st["writes"],
                           callback_max_unique_bss_read_spans=st["reads"],post_outcomes=dict(st["post"]),
                           post_max_instructions=st["post_steps"],post_callback_entries=st["post_entries"],
                           post_callback_returns=st["post_returns"],
                           callback_bss_read_spans=[[hex(addr),n] for addr,n in sorted(st["read_spans"])],
                           post_bss_read_spans=[[hex(addr),n] for addr,n in sorted(st["post_read_spans"])])
    return dict(model="X100F",version="2.12",image_sha256=base.IMAGE_SHA,
                source_sha256=base.DAT_SHA,static=static,actual_prefixes=prefixes,variants=result,
                fixture_is_synthetic=True,root_pointer_resolved_from_stock_registry=True,
                probe_runtime_owner_qualified=False,blocked_setting_runtime_owner_qualified=False,
                blocked_setting_read_permitted=False,callback_replays=sum(sum(st["outcomes"].values()) for st in stats.values()),
                callbacks_stubbed=0,nonstack_writes_allowed=False,
                full_policy_return_qualified=False,native_visibility_qualified=False,physical_camera=False,
                camera_jpeg=False,firmware_modified=False,boot_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("image","dat","recipe","locator","catalog","deps","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    base.require(base.digest(a.dat)==base.DAT_SHA and base.digest(a.catalog)==base.CAT_SHA,"input identity")
    image=a.image.read_bytes()
    m=base.memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    base.require(base.SECTION5 in m["initialized_intervals"] and all(r in m["bss_intervals"] for r in base.BSS)
                 and all(within(lo,n,base.BSS) for lo,n in ((ROOT,0x830),(PROBE,1),(SCENE_STATE,4),(BLOCKED_SETTING,1))),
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
