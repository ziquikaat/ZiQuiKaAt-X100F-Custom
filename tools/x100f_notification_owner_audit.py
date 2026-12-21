"""Offline native notification-owner transfer: bounded synthetic RAM only.
The two byte fields are paired shooting-context candidates, not proven live owners.
No callback result stubs, persistent writes, physical camera, or renderer claim.
"""
import argparse
import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from tools import x100f_post_visibility_audit as post
from tools import x100f_native_visibility_audit as native
from tools import x100f_film_policy_audit as base
from tools import x100f_menu_visibility_audit as vis

OWNER_A=0x11ac3e1
OWNER_B=0x11ac3e2
CHECKS=(0x11ace26,0x11b4cd5,0x11ace25)
READ_PC=0xc03688
SETTER=0xc035b0
SETTER_RETURN=0xc03690
GATE_RETURN=0xc036d0
DISPATCH=0xb51088
SIDE_EFFECT=0xb58394
LIMIT=256
DOMAIN=(0,)+base.MODES
GUARDS=((0,0,0),(4,1,1),(0,1,0),(0,1,1))
RANGES=((READ_PC,0xc03694),(SETTER,0xc03650),(GATE_RETURN,0xc036d8))
STATIC_REFS={
    0xc0356c:(OWNER_A,False),0xc035a8:(OWNER_A,True),
    0xc0360c:(OWNER_B,False),0xc03648:(OWNER_B,True),
    0xc03688:(OWNER_A,False),0xc036b0:(OWNER_B,False),
    0xc035c8:(CHECKS[0],False),0xc035dc:(CHECKS[1],False),0xc035f4:(CHECKS[2],False),
    0x14ba0a4:(base.SHADOW,False),0x14ba0ac:(OWNER_A,False),
    0x14ba384:(base.SHADOW,False),0x14ba38c:(OWNER_A,False),
}
def qualified_fixture(a,b,g):
    return type(a) is int and type(b) is int and a in DOMAIN and b in DOMAIN and type(g) is tuple and len(g)==3 and all(type(x) is int for x in g) and g in GUARDS
def expected_route(g):
    base.require(type(g) is tuple and g in GUARDS,"unqualified guard fixture")
    return SIDE_EFFECT if (g[0]&4)==0 and (g[1]&1)!=0 and g[2]!=0 else DISPATCH
def expected_reads(g):
    expected_route(g)
    reads=[(READ_PC,OWNER_A,1),(0xc035c8,CHECKS[0],1)]
    if g[0]&4:return reads
    reads.append((0xc035dc,CHECKS[1],1))
    if not g[1]&1:return reads
    reads.append((0xc035f4,CHECKS[2],1))
    if not g[2]:return reads
    return reads+[(0xc0360c,OWNER_B,1)]
def code_allowed(a):
    return type(a) is int and a%4==0 and any(lo<=a and a+4<=hi for lo,hi in RANGES)
def read_allowed(pc,a,n):
    return type(n) is int and n==1 and (pc,a) in ((READ_PC,OWNER_A),(0xc035c8,CHECKS[0]),(0xc035dc,CHECKS[1]),(0xc035f4,CHECKS[2]),(0xc0360c,OWNER_B))
def write_allowed(pc,a,n,route):
    return type(a) is int and type(n) is int and n in (1,2,4,8) and (base.STACK<=a and a+n<=base.SP or (route==DISPATCH and (pc,a,n)==(0xc03648,OWNER_B,1)))
def static_check(image,capstone):
    from capstone import arm as ca
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);d.detail=True
    def one(pc):
        ins=list(d.disasm(image[pc:pc+4],pc))
        base.require(len(ins)==1 and ins[0].size==4,"invalid instruction boundary")
        return ins[0]
    def ref(pc):
        # Register constant propagation over a small preceding window.
        # Never export image bytes or instruction listing.
        state={}
        for ins in d.disasm(image[pc-24:pc+4],pc-24):
            ops=ins.operands
            if ins.address==pc:
                base.require(ins.id in (ca.ARM_INS_LDRB,ca.ARM_INS_STRB) and ops[-1].type==ca.ARM_OP_MEM,"byte access identity")
                m=ops[-1].mem
                lhs=state.get(m.base);rhs=state.get(m.index) if m.index else 0
                base.require(type(lhs) is int and type(rhs) is int,"unresolved constant byte access")
                return (lhs+rhs+m.disp,ins.id==ca.ARM_INS_STRB)
            # Invalidate each explicitly modified register before tracking constant writes.
            old=state.copy()
            _,written=ins.regs_access()
            for r in written:state.pop(r,None)
            if ins.id in (ca.ARM_INS_MOV,ca.ARM_INS_MOVW) and len(ops)==2 and ops[0].type==ca.ARM_OP_REG:
                if ops[1].type==ca.ARM_OP_IMM:state[ops[0].reg]=ops[1].imm
                elif ops[1].type==ca.ARM_OP_REG and ops[1].reg in old:state[ops[0].reg]=old[ops[1].reg]
            if ins.id==ca.ARM_INS_MOVT and len(ops)==2 and ops[0].reg in old:
                state[ops[0].reg]=(old[ops[0].reg]&0xffff)|(ops[1].imm<<16)
        raise RuntimeError("missing byte reference")
    for pc,want in STATIC_REFS.items():
        base.require(ref(pc)==want,"byte reference mismatch "+hex(pc))
    for pc,target,cc in ((0xc0368c,SETTER,ca.ARM_CC_AL),(0xc036b4,0xc03510,ca.ARM_CC_AL),
                         (0xc035d0,0xc0363c,ca.ARM_CC_NE),(0xc035e4,0xc0363c,ca.ARM_CC_EQ),
                         (0xc035fc,0xc0363c,ca.ARM_CC_EQ),(0xc03610,SIDE_EFFECT,ca.ARM_CC_AL),
                         (0xc036d4,DISPATCH,ca.ARM_CC_AL)):
        i=one(pc)
        base.require(i.id in (ca.ARM_INS_B,ca.ARM_INS_BL) and i.cc==cc and i.operands[0].type==ca.ARM_OP_IMM and i.operands[0].imm==target,"branch identity")
    for pc,constant,kind in ((0xc035cc,4,ca.ARM_INS_TST),(0xc035e0,1,ca.ARM_INS_TST),(0xc035f8,0,ca.ARM_INS_CMP)):
        i=one(pc)
        base.require(i.id==kind and i.operands[1].type==ca.ARM_OP_IMM and i.operands[1].imm==constant,"guard predicate identity")
    for pc in (0x14ba0b0,0x14ba390):
        i=one(pc)
        base.require(i.id==ca.ARM_INS_CMP and all(o.type==ca.ARM_OP_REG for o in i.operands),"paired shadow comparison")
    return dict(exact_byte_references=len(STATIC_REFS),branch_sites=7,guard_comparisons=3,shadow_comparison_sites=2,scope="candidate paired shooting-context byte; no live ownership proof")

class OwnerArena(post.PostArena):
    def __init__(self,*args):
        self.owner_active=False
        super().__init__(*args)
    def exercise(self,c,*fixture):
        result=super().exercise(c,*fixture)
        a,b,g=self.owner_fixture
        base.require(qualified_fixture(a,b,g),"fixture domain")
        # Explicit fixture seeds after the verified visibility result, before
        # native notification continuation. No inference about live values.
        for addr,v in zip((OWNER_A,OWNER_B)+CHECKS,(a,b)+g):
            self.m.mem_write(addr,bytes([v]))
        return result
    def audit_read(self,uc,access,address,size,value,data):
        if not self.owner_active:return super().audit_read(uc,access,address,size,value,data)
        pc=self.reg("PC")
        base.require(read_allowed(pc,address,size),"unqualified owner BSS read "+hex(pc)+"/"+hex(address))
        self.owner_reads.append((pc,address,size))
    def on_write(self,uc,access,address,size,value,data):
        if not self.owner_active:return super().on_write(uc,access,address,size,value,data)
        pc=self.reg("PC")
        base.require(write_allowed(pc,address,size,self.want),"unqualified owner write "+hex(pc)+"/"+hex(address))
        if not base.STACK<=address<base.SP:self.owner_writes.append((address,size,int(value)))
    def on_code(self,uc,address,size,data):
        if not self.owner_active:return super().on_code(uc,address,size,data)
        self.owner_steps+=1
        base.require(size==4 and self.owner_steps<=LIMIT,"owner bound")
        if address in (DISPATCH,SIDE_EFFECT):
            self.owner_stop=address
            uc.emu_stop()
            return
        base.require(code_allowed(address),"unqualified owner execution "+hex(address))
        if address==SETTER:
            base.require(self.setter_sp is None and self.reg("R0")==self.owner_fixture[0],"setter received actual source byte")
            self.setter_sp=self.reg("SP")
        if address==SETTER_RETURN:
            base.require(self.setter_sp is not None and self.reg("SP")==self.setter_sp,"setter return stack")
            self.setter_returned=True
        if address==GATE_RETURN:
            local=next(x for x in self.calls if x[0]==post.LOCAL_GATE)
            base.require(self.setter_returned and self.reg("SP")==local[2],"local gate return stack")
            self.gate_returned=True
    def run_case(self,c,f,seed):
        self.owner_fixture=seed
        prior=self.continue_case(c,*f)
        a,b,g=seed
        if prior["visibility_rc"]==0:
            base.require(self.m.mem_read(OWNER_A,2)==bytes((a,b)),"hidden owner mutation")
            return dict(fixture=list(f),owner_seed=[a,b],guard=list(g),visibility_rc=0,boundary=prior["boundary"],owner_steps=0,setter_returned=False,gate_returned=False,owner_writes=0,owner_reads=0,renderer_executed=False)
        base.require(self.stop==READ_PC,"unexpected direction; reverse gate unqualified")
        self.want=expected_route(g)
        self.owner_reads=[]
        self.owner_writes=[]
        self.owner_steps=0
        self.setter_sp=None
        self.setter_returned=self.gate_returned=False
        self.owner_stop=None
        baseline={lo:bytearray(self.m.mem_read(lo,hi-lo)) for lo,hi in base.BSS}
        self.owner_active=True
        try:self.m.emu_start(READ_PC,base.RET,count=LIMIT)
        finally:self.owner_active=False
        base.require(self.owner_stop==self.want and self.reg("PC")==self.want,"owner branch disagrees with oracle")
        base.require(self.owner_reads==expected_reads(g),"owner read order disagrees with guard oracle")
        if self.want==DISPATCH:
            base.require(self.setter_returned and self.gate_returned,"missing native frame return")
            base.require(self.owner_writes==[(OWNER_B,1,a)],"exact paired owner mutation")
            base.require(bytes(self.m.mem_read(OWNER_A,2))==bytes((a,a)),"paired owner readback")
        else:
            base.require(not self.setter_returned and not self.gate_returned and not self.owner_writes,"side-effect boundary changed owner or returned")
            base.require(self.reg("R0")==b and bytes(self.m.mem_read(OWNER_A,2))==bytes((a,b)),"first side-effect argument/canary")
        for addr,n,v in self.owner_writes:
            lo=next(lo for lo,hi in base.BSS if lo<=addr and addr+n<=hi)
            baseline[lo][addr-lo:addr-lo+n]=(v&((1<<(8*n))-1)).to_bytes(n,"little")
        for lo,hi in base.BSS:
            base.require(bytes(self.m.mem_read(lo,hi-lo))==baseline[lo],"owner full BSS canary")
        return dict(fixture=list(f),owner_seed=[a,b],guard=list(g),visibility_rc=1,boundary="next_notification_dispatch" if self.want==DISPATCH else "first_notification_side_effect",boundary_pc=hex(self.want),owner_steps=self.owner_steps,setter_returned=self.setter_returned,gate_returned=self.gate_returned,owner_writes=len(self.owner_writes),owner_reads=len(self.owner_reads),renderer_executed=False)

def run(image,u,arm,capstone,grid=False):
    static=static_check(image,capstone)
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
    arena=OwnerArena(image,u,arm,footprint)
    fixtures=list(itertools.product(DOMAIN,(4,7),(0,1),(0,5))) if grid else list(post.REPRESENTATIVES)
    cases=[]
    def trial(f,g):
        a=f[0]
        b=29 if a!=29 else 44
        try:cases.append(arena.run_case(c,f,(a,b,g)))
        except Exception as exc:raise RuntimeError(f"fixture={f},guard={g},complete={len(cases)},pc={hex(arena.reg('PC'))}: {exc}") from exc
    for f in fixtures:trial(f,GUARDS[0])
    for f in post.REPRESENTATIVES[2:]:
        for g in GUARDS[1:]:trial(f,g)
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,
                static=static,cases=cases,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),
                gate_returns=sum(x["gate_returned"] for x in cases),setter_returns=sum(x["setter_returned"] for x in cases),
                max_owner_steps=max(x["owner_steps"] for x in cases),synthetic_context=True,upstream_preopen_stubs=6,
                upstream_snapshot_copy_modeled=True,owner_callback_stubs=0,physical_camera=False,renderer_executed=False,firmware_modified=False,boot_authorized=False)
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
