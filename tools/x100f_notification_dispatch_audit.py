"""Native forward notification copy chain: exact X100F 2.12, offline CPU.
No device I/O, live owner proof, deployment, native renderer or forced return.
"""
import argparse
import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from tools import x100f_notification_owner_audit as owner
from tools import x100f_post_visibility_audit as post
from tools import x100f_film_policy_audit as base
from tools import x100f_menu_visibility_audit as vis

DISPATCH=owner.DISPATCH
DISPATCH_INNER=0xbb65c0
SECOND=0xbecff8
PUBLISH=0xbfe9a4
ROM_COPY=0x593e0
NEXT=post.NEXT_DISPATCH
COPY_RANGES={post.COPY_ENTRY:post.COPY_RANGE,ROM_COPY:(ROM_COPY,0x59584)}
# entry, return PC, destination, source, extent
PLAN=((post.COPY_ENTRY,0xbb65f0,0x1124554,0x1122e2c,0x1728),
      (post.COPY_ENTRY,0xbed028,0x1125c98,0x1125c7c,0x1c),
      (ROM_COPY,0xbfe9cc,0x11a9670,0x11a9574,0xfc))
RANGES=((DISPATCH,0xb51098),(DISPATCH_INNER,0xbb65f4),
        (SECOND,0xbed02c),(0xc036d8,0xc036fc),(PUBLISH,0xbfe9d0),
        (0x14c92d0,0x14c92d4),(0x13664fc,0x1366520))
# Caller entry/return pairs in the real forward notification.
FRAMES={DISPATCH:0xc036d8,DISPATCH_INNER:0xb51094,SECOND:0xc036e0,PUBLISH:0xc036f8}
ROOT_READ_PC=0x13664fc
LIMIT=16000

def within(a,n,lo,hi):
    return type(a) is int and type(n) is int and n in (1,2,4,8) and lo<=a and a+n<=hi
def allowed_code(pc,copy=None):
    if type(pc) is not int or pc%4:return False
    if copy is not None:
        lo,hi=COPY_RANGES[copy[0]]
        return lo<=pc and pc+4<=hi
    return any(lo<=pc and pc+4<=hi for lo,hi in RANGES)
def allowed_read(pc,a,n,copy=None):
    if copy is None:return (pc,a,n)==(ROOT_READ_PC,vis.ROOT,4)
    return within(a,n,copy[3],copy[3]+copy[4]) and allowed_code(pc,copy)
def allowed_write(pc,a,n,copy=None):
    if within(a,n,base.STACK,base.SP):return True
    return copy is not None and within(a,n,copy[2],copy[2]+copy[4]) and allowed_code(pc,copy)
def span_coverage(events,lo,n):
    return {x for a,z in events for x in range(a,a+z)}==set(range(lo,lo+n))
def static_check(image,capstone):
    from capstone import arm as ca
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);d.detail=True
    def one(pc):
        seq=list(d.disasm(image[pc:pc+4],pc))
        base.require(len(seq)==1 and seq[0].size==4,"instruction boundary")
        return seq[0]
    calls=((0xb51090,DISPATCH_INNER),(0xbb65ec,post.COPY_ENTRY),(0xc036dc,SECOND),
           (0xbed024,post.COPY_ENTRY),(0xc036f4,PUBLISH),(0xbfe9c8,ROM_COPY),
           (0x136651c,NEXT))
    for pc,target in calls:
        i=one(pc)
        base.require(i.id==ca.ARM_INS_BL and i.cc==ca.ARM_CC_AL and i.operands[0].type==ca.ARM_OP_IMM and i.operands[0].imm==target,"direct call identity")
    # Both forward branch choices must be exact equality to zero.
    for pc,target in ((0xbb65cc,0xbb65dc),(0xbed004,0xbed014)):
        i=one(pc)
        base.require(i.id==ca.ARM_INS_B and i.cc==ca.ARM_CC_EQ and i.operands[0].imm==target,"zero branch identity")
        j=one(pc-4);base.require(j.id==ca.ARM_INS_CMP and j.operands[0].reg==ca.ARM_REG_R0 and j.operands[1].imm==0,"zero predicate")
    for i,(entry,ret,dst,src,n) in enumerate(PLAN):
        base.require(any(lo<=dst<dst+n<=hi and lo<=src<src+n<=hi for lo,hi in base.BSS),"copy ranges outside synthetic RAM")
        base.require(dst+n<=src or src+n<=dst,"copy overlap")
        base.require(ret%4==0 and entry in COPY_RANGES,"copy boundary")
    for pc,value in ((0xbb6618,PLAN[0][2]),(0xbed048,PLAN[1][2]),(0xc036fc,PLAN[2][3]),(0xc03700,PLAN[2][2])):
        base.require(int.from_bytes(image[pc:pc+4],"little")==value,"literal pointer identity")
    # Copy routine ranges are pinned and native; all dynamically reached PCs
    # and source/destination spans are checked separately.
    return dict(direct_calls=len(calls),zero_branches=2,literal_pointers=4,copy_extents=[p[4] for p in PLAN],scope="forward copy chain only; synthetic RAM")

class DispatchArena(owner.OwnerArena):
    def __init__(self,*args):
        self.dispatch_active=False
        super().__init__(*args)
    def audit_read(self,uc,access,address,size,value,data):
        if not self.dispatch_active:return super().audit_read(uc,access,address,size,value,data)
        pc=self.reg("PC")
        base.require(allowed_read(pc,address,size,self.copy_plan),"unqualified dispatch BSS read "+hex(pc)+"/"+hex(address))
        if self.copy_plan is not None:self.copy_reads.append((address,size))
        else:self.tail_reads.append((pc,address,size))
    def on_write(self,uc,access,address,size,value,data):
        if not self.dispatch_active:return super().on_write(uc,access,address,size,value,data)
        pc=self.reg("PC")
        base.require(allowed_write(pc,address,size,self.copy_plan),"unqualified dispatch write "+hex(pc)+"/"+hex(address))
        if not base.STACK<=address<base.SP:
            self.dispatch_writes.append((address,size,int(value)))
            self.copy_writes.append((address,size))
    def on_code(self,uc,address,size,data):
        if not self.dispatch_active:return super().on_code(uc,address,size,data)
        self.dispatch_steps+=1
        base.require(size==4 and self.dispatch_steps<=LIMIT,"dispatch instruction cap")
        # Return must be the literal call-site LR with the entry stack.
        if self.copy_plan is not None and address==self.copy_plan[1]:
            entry,ret,dst,src,n=self.copy_plan
            base.require(self.reg("SP")==self.copy_sp,"copy stack balance")
            base.require(span_coverage(self.copy_reads,src,n) and span_coverage(self.copy_writes,dst,n),"copy full read/write coverage")
            base.require(bytes(self.m.mem_read(src,n))==self.copy_source and bytes(self.m.mem_read(dst,n))==self.copy_source,"copy exact readback and source canary")
            self.completed.append(dict(extent=n,entry=hex(entry),writes=len(self.copy_writes),reads=len(self.copy_reads)))
            self.copy_plan=None
        if address==NEXT:
            base.require(len(self.completed)==len(PLAN) and not self.frames_now and self.notify_returned and self.gate_returned_now,"next dispatch before all native returns")
            self.dispatch_stop=address;uc.emu_stop();return
        if address in (x[0] for x in PLAN):
            idx=len(self.completed)
            base.require(self.copy_plan is None and idx<len(PLAN) and PLAN[idx][0]==address,"unexpected copy call")
            spec=PLAN[idx]
            base.require(self.reg("LR")==spec[1] and tuple(self.reg("R"+str(j)) for j in range(3))==spec[2:],"copy argument identity "+str(idx))
            self.copy_plan=spec
            self.copy_sp=self.reg("SP")
            self.copy_source=bytes(self.m.mem_read(spec[3],spec[4]))
            self.copy_reads=[];self.copy_writes=[]
        base.require(allowed_code(address,self.copy_plan),"unqualified dispatcher code "+hex(address))
        if self.copy_plan is not None:return
        if self.frames_now and address==self.frames_now[-1][0]:
            ret,sp,entry=self.frames_now.pop()
            base.require(self.reg("SP")==sp,"native wrapper frame imbalance "+hex(entry))
            self.returned.append(entry)
        if address in FRAMES:
            base.require(self.reg("LR")==FRAMES[address],"wrapper return target")
            base.require(self.reg("R0")== (1 if address==PUBLISH else 0),"unexpected native selector")
            if address==PUBLISH:base.require(self.reg("R1")==PLAN[2][3],"publish source identity")
            self.frames_now.append((self.reg("LR"),self.reg("SP"),address))
            self.entered.append(address)
        if address==0x14c92d0:
            frame=next(x for x in self.calls if x[0]==post.NOTIFY_GATE)
            base.require(self.reg("SP")==frame[2] and frame[3]==address,"notification gate return frame")
            self.gate_returned_now=True
        if address==ROOT_READ_PC:
            frame=next(x for x in self.calls if x[0]==post.NOTIFY)
            base.require(self.gate_returned_now and self.reg("SP")==frame[2] and frame[3]==address,"notification return frame")
            self.notify_returned=True
    def run_dispatch(self,c,f,seed,pattern=False):
        before=super().run_case(c,f,seed)
        if before["boundary"]!="next_notification_dispatch":
            return dict(fixture=list(f),guard=list(seed[2]),pattern=False,boundary=before["boundary"],dispatch_steps=0,copies=[],notification_returned=False,next_dispatch_reached=False,renderer_executed=False)
        base.require(self.reg("PC")==DISPATCH,"prior native boundary")
        # Additional separate synthetic canary controls, not live settings:
        # seed sources and destinations only after proven prior owner transfer.
        if pattern:
            for k,(_,_,dst,src,n) in enumerate(PLAN):
                self.m.mem_write(src,bytes((i*11+k*39+17)&255 for i in range(n)))
                self.m.mem_write(dst,bytes((i*19+k*23+83)&255 for i in range(n)))
        baseline={lo:bytearray(self.m.mem_read(lo,hi-lo)) for lo,hi in base.BSS}
        root_before=bytes(self.m.mem_read(vis.ROOT,0x830))
        self.copy_plan=None;self.completed=[];self.frames_now=[];self.entered=[];self.returned=[]
        self.dispatch_writes=[];self.tail_reads=[]
        self.dispatch_steps=0;self.dispatch_stop=None;self.notify_returned=self.gate_returned_now=False
        self.dispatch_active=True
        try:self.m.emu_start(DISPATCH,base.RET,count=LIMIT)
        finally:self.dispatch_active=False
        base.require(self.dispatch_stop==NEXT and self.reg("PC")==NEXT,"next dispatch not reached")
        base.require(self.entered==[DISPATCH,DISPATCH_INNER,SECOND,PUBLISH] and self.returned==[DISPATCH_INNER,DISPATCH,SECOND,PUBLISH],"native wrapper order")
        base.require(self.tail_reads==[(ROOT_READ_PC,vis.ROOT,4)],"unexpected caller root read order")
        base.require(bytes(self.m.mem_read(vis.ROOT,0x830))==root_before,"root changed")
        for addr,n,v in self.dispatch_writes:
            lo=next(lo for lo,hi in base.BSS if lo<=addr and addr+n<=hi)
            baseline[lo][addr-lo:addr-lo+n]=(v&((1<<(8*n))-1)).to_bytes(n,"little")
        for lo,hi in base.BSS:base.require(bytes(self.m.mem_read(lo,hi-lo))==baseline[lo],"dispatch full BSS canary")
        args=[self.reg("R"+str(i)) for i in range(4)]
        stack_args=[int.from_bytes(self.m.mem_read(self.reg("SP")+i,4),"little") for i in (0,4)]
        return dict(fixture=list(f),guard=list(seed[2]),pattern=pattern,boundary="next_dispatch_entry",boundary_pc=hex(NEXT),dispatch_steps=self.dispatch_steps,copies=self.completed,notification_returned=True,next_dispatch_reached=True,next_args=args,next_stack_args=stack_args,renderer_executed=False)

def run(image,u,arm,capstone,grid=False):
    static=static_check(image,capstone)
    owner.static_check(image,capstone)
    post.callbacks.static_check(image,capstone)
    post.locks.static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone)
    packet=[]
    def observe(event,index,assignment,key,data):
        if index==2 and assignment==9 and key==13:
            base.require(event==4,"logical Fn3 route")
            packet.append(data)
    vis.emit(image,u,arm,on_request=observe)
    base.require(len(packet)==1,"Fn3 mailbox")
    c=vis.VisibilityConsumer(image,u,arm);c.prepare(packet[0])
    c.saved_sp=c.m.reg_read(arm.UC_ARM_REG_SP)
    a=DispatchArena(image,u,arm,footprint)
    fixtures=list(itertools.product(owner.DOMAIN,(4,7),(0,1),(0,5))) if grid else list(post.REPRESENTATIVES)
    cases=[]
    def trial(f,g,pattern=False):
        src=f[0];dst=29 if src!=29 else 44
        try:cases.append(a.run_dispatch(c,f,(src,dst,g),pattern))
        except Exception as exc:raise RuntimeError(f"fixture={f},guard={g},pattern={pattern},complete={len(cases)},pc={hex(a.reg('PC'))}: {exc}") from exc
    for f in fixtures:trial(f,owner.GUARDS[0])
    for f in post.REPRESENTATIVES[2:]:
        for g in owner.GUARDS[1:]:trial(f,g)
        trial(f,owner.GUARDS[0],True)
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,
                static=static,cases=cases,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),
                notification_returns=sum(x["notification_returned"] for x in cases),
                native_copy_returns=sum(len(x["copies"]) for x in cases),
                copy_bytes=sum(z["extent"] for x in cases for z in x["copies"]),
                canary_pattern_cases=sum(x["pattern"] for x in cases),
                max_dispatch_steps=max(x["dispatch_steps"] for x in cases),synthetic_context=True,
                upstream_preopen_stubs=6,upstream_snapshot_copy_modeled=True,dispatch_callback_stubs=0,
                physical_camera=False,renderer_executed=False,firmware_modified=False,boot_authorized=False)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):p.add_argument("--"+k,type=Path,required=True)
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
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
if __name__=="__main__":main()
