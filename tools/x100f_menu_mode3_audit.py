"""Native initial snapshot and mode-3 Film dispatch audit, X100F 2.12.
Only the pinned offline ARM arena. No physical input, LCD, ISP, or deploy.
"""
import argparse
import itertools
import json
import struct
import sys
from collections import Counter
from pathlib import Path
from tools import x100f_notification_dispatch_audit as dispatch
from tools import x100f_notification_owner_audit as owner
from tools import x100f_post_visibility_audit as post
from tools import x100f_film_policy_audit as base
from tools import x100f_menu_visibility_audit as vis
from tools import x100f_menu_consumer_audit as consumer

SNAP=(dispatch.ROM_COPY,0xb522e4,consumer.SNAPSHOT,consumer.ROOT,0x830)
MODE3=dispatch.NEXT
MODE3_RETURN=0x1366520
MODE3_PROPERTY=0xb520fc
PROPERTY_RETURN=0x13671f0
GETTER=0xb51848
GETTER_RETURN=0xb5213c
WRAPPER_RETURN=post.WRAPPER_RETURN
LIMIT=4096
# Exact branches after (1,13,3,37), zero first stack selector.
RANGES=((MODE3,0x1366f38),(0x1366f7c,0x1366f88),(0x1366fe4,0x1366ff4),
        (0x13671d8,0x13671e4),(0x136721c,0x1367228),
        (MODE3_RETURN,0x1366528),(0x13669cc,0x13669d4))
# This Film default route must make zero BSS reads.
ROOT_READS={}
STOP_BEFORE={MODE3_PROPERTY:"unexpected_other_menu_property",0x1366d5c:"unexpected_alternate_mode",0x1365e2c:"unexpected_alternate_row"}
def allowed_mode_code(pc):
    return type(pc) is int and pc%4==0 and any(lo<=pc and pc+4<=hi for lo,hi in RANGES)
def allowed_root_read(pc,a,n):
    return type(a) is int and type(n) is int and ROOT_READS.get(pc)==(a,n)
def stack_access(a,n):
    return dispatch.within(a,n,base.STACK,base.SP)
def snapshot_read(a,n):
    return dispatch.within(a,n,SNAP[3],SNAP[3]+SNAP[4])
def snapshot_write(a,n):
    return dispatch.within(a,n,SNAP[2],SNAP[2]+SNAP[4])
def static_check(image,capstone):
    from capstone import arm as ca
    d=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);d.detail=True
    def one(pc):
        seq=list(d.disasm(image[pc:pc+4],pc))
        base.require(len(seq)==1 and seq[0].size==4,"instruction boundary")
        return seq[0]
    for pc,target in ((0xb522e0,SNAP[0]),(0x136651c,MODE3),(0x13671ec,MODE3_PROPERTY),(0xb52138,GETTER)):
        i=one(pc)
        base.require(i.id==ca.ARM_INS_BL and i.cc==ca.ARM_CC_AL and i.operands[0].type==ca.ARM_OP_IMM and i.operands[0].imm==target,"direct call identity")
    for pc,target in ((0x1366ff0,0x13671d8),(0x13671e0,0x136721c),(0x13671e8,0x136721c),(0x13671f4,0x136721c)):
        i=one(pc)
        base.require(i.id==ca.ARM_INS_B and i.operands[0].imm==target,"branch identity")
    for pc,reg,imm in ((0x1366f7c,ca.ARM_REG_R0,1),(0x1366fe4,ca.ARM_REG_R7,22)):
        i=one(pc)
        base.require(i.id==ca.ARM_INS_SUB and i.operands[0].reg==ca.ARM_REG_R3 and i.operands[1].reg==reg and i.operands[2].imm==imm,"jump table index identity")
    for pc,imm in ((0x1366f80,21),(0x1366fe8,10)):
        i=one(pc)
        base.require(i.id==ca.ARM_INS_CMP and i.operands[0].reg==ca.ARM_REG_R3 and i.operands[1].imm==imm,"table bound identity")
    for pc in (0x1366f84,0x1366fec):
        i=one(pc);m=i.operands[1].mem
        base.require(i.id==ca.ARM_INS_LDR and i.cc==ca.ARM_CC_LS and i.operands[0].reg==ca.ARM_REG_PC and m.base==ca.ARM_REG_PC and m.index==ca.ARM_REG_R3 and i.operands[1].shift.value==2,"bounded table identity")
    base.require(int.from_bytes(image[0x1366f8c:0x1366f90],"little")==0x1366fe4,"first mode-table pointer")
    # The observed key is 13, not the special key 76. Native default
    # returns 1 directly; property getter is intentionally not executed.
    for pc,reg,imm in ((0x13671d8,ca.ARM_REG_R6,1),):
        i=one(pc);base.require(i.id==ca.ARM_INS_MOV and i.operands[0].reg==reg and i.operands[1].imm==imm,"native default return value")
    i=one(0x13671dc)
    base.require(i.id==ca.ARM_INS_CMP and i.operands[0].reg==ca.ARM_REG_R5 and i.operands[1].imm==76,"special key predicate")
    i=one(0x13671e0)
    base.require(i.id==ca.ARM_INS_B and i.cc==ca.ARM_CC_NE and i.operands[0].imm==0x136721c,"special key branch")
    i=one(0x1366524)
    base.require(i.id==ca.ARM_INS_B and i.cc==ca.ARM_CC_EQ and i.operands[0].imm==0x13669cc,"successful root return branch")
    return dict(snapshot_call_site=hex(0xb522e0),mode_table_entry=hex(0x1366fe4),
                selector_default_target=hex(0x13671d8),special_key=76,actual_key=13,
                default_return=1,scope="native default route only; no property getter or display claim")

class NativeSnapshotConsumer(vis.VisibilityConsumer):
    def __init__(self,*args):
        self.snapshot_active=False
        super().__init__(*args)
        self.m.hook_add(self.u.UC_HOOK_MEM_READ,self.snapshot_on_read)
    def reset_trace(self):
        super().reset_trace()
        self.snapshot_active=False
        self.snap_reads=[];self.snap_writes=[];self.snap_steps=0
        self.snap_returned=False
    def snapshot_on_read(self,uc,access,address,size,value,data):
        if not self.snapshot_active:return
        base.require(stack_access(address,size) or snapshot_read(address,size),"unqualified initial snapshot read "+hex(address))
        if not stack_access(address,size):self.snap_reads.append((address,size))
    def on_write(self,uc,access,address,size,value,data):
        if not self.snapshot_active:return super().on_write(uc,access,address,size,value,data)
        base.require(stack_access(address,size) or snapshot_write(address,size),"unqualified initial snapshot write "+hex(address))
        if not stack_access(address,size):self.snap_writes.append((address,size))
    def on_code(self,uc,address,size,data):
        if self.snapshot_active and address==SNAP[1]:
            base.require(uc.reg_read(self.arm.UC_ARM_REG_SP)==self.snap_sp,"initial snapshot stack balance")
            base.require(dispatch.span_coverage(self.snap_reads,SNAP[3],SNAP[4]) and dispatch.span_coverage(self.snap_writes,SNAP[2],SNAP[4]),"initial snapshot coverage")
            base.require(bytes(uc.mem_read(SNAP[2],SNAP[4]))==self.snap_source and bytes(uc.mem_read(SNAP[3],SNAP[4]))==self.snap_source,"initial snapshot readback/source")
            base.require(uc.reg_read(self.arm.UC_ARM_REG_R0)==SNAP[2],"native initial snapshot return")
            self.snapshot_active=False;self.snap_returned=True;self.copy_count+=1
        if address==SNAP[0]:
            base.require(not self.snapshot_active and self.copy_count==0 and self.args()[:3]==SNAP[2:] and uc.reg_read(self.arm.UC_ARM_REG_LR)==SNAP[1],"initial snapshot call identity")
            self.snap_sp=uc.reg_read(self.arm.UC_ARM_REG_SP)
            self.snap_source=bytes(uc.mem_read(SNAP[3],SNAP[4]))
            self.snapshot_active=True
        if self.snapshot_active:
            self.steps+=1;self.snap_steps+=1
            base.require(self.steps<=2500 and self.snap_steps<=1800 and size==4 and dispatch.allowed_code(address,SNAP),"initial snapshot code bound")
            return
        return super().on_code(uc,address,size,data)

class Mode3Arena(dispatch.DispatchArena):
    def __init__(self,*args):
        self.mode_active=False
        super().__init__(*args)
    def audit_read(self,uc,access,address,size,value,data):
        if not self.mode_active:return super().audit_read(uc,access,address,size,value,data)
        pc=self.reg("PC")
        base.require(allowed_root_read(pc,address,size),"unqualified mode-3 BSS read "+hex(pc)+"/"+hex(address))
        self.mode_reads.append((pc,address,size))
    def on_write(self,uc,access,address,size,value,data):
        if not self.mode_active:return super().on_write(uc,access,address,size,value,data)
        base.require(stack_access(address,size),"unqualified mode-3 write "+hex(self.reg("PC"))+"/"+hex(address))
    def on_code(self,uc,address,size,data):
        if not self.mode_active:return super().on_code(uc,address,size,data)
        self.mode_steps+=1
        base.require(size==4 and self.mode_steps<=LIMIT,"mode-3 instruction cap")
        if address in STOP_BEFORE:
            self.mode_stop=address;uc.emu_stop();return
        if address==WRAPPER_RETURN:
            base.require(self.mode_returned and self.default_seen,"root wrapper return before native mode3 frame")
            self.mode_stop=address;uc.emu_stop();return
        base.require(allowed_mode_code(address),"unqualified mode-3 code "+hex(address))
        if address==0x1366fe4:
            base.require(self.reg("R3")==0,"first table index")
            self.table_seen=True
        if address==0x13671d8:
            base.require(self.table_seen and self.reg("R7")==0 and self.reg("R3")==0xffffffea,"second table default index")
            self.default_seen=True
        if address==MODE3_RETURN:
            base.require(self.default_seen and self.reg("SP")==self.mode_sp and self.reg("R0")==1,"mode-3 native default return oracle")
            self.mode_returned=True
    def run_mode3(self,c,f,seed,pattern=False):
        prior=super().run_dispatch(c,f,seed,pattern)
        if not prior["next_dispatch_reached"]:
            return dict(fixture=list(f),guard=list(seed[2]),pattern=pattern,boundary=prior["boundary"],mode_steps=0,mode_returned=False,property_returned=False,renderer_executed=False)
        base.require(prior["next_args"]==[1,13,3,37] and prior["next_stack_args"]==[0,0],"mode-3 actual arguments")
        self.mode_sp=self.reg("SP")
        base.require(self.reg("LR")==MODE3_RETURN,"mode-3 return identity")
        baseline={lo:bytes(self.m.mem_read(lo,hi-lo)) for lo,hi in base.BSS}
        self.mode_reads=[];self.mode_steps=0;self.mode_stop=None
        self.table_seen=self.default_seen=self.mode_returned=False
        self.output=None
        self.mode_active=True
        try:self.m.emu_start(MODE3,base.RET,count=LIMIT)
        finally:self.mode_active=False
        base.require(self.mode_stop is not None and self.reg("PC")==self.mode_stop,"mode-3 bounded stop")
        for lo,hi in base.BSS:base.require(bytes(self.m.mem_read(lo,hi-lo))==baseline[lo],"mode-3 full synthetic BSS mutation")
        if self.mode_stop==WRAPPER_RETURN:
            base.require(self.reg("SP")==self.mode_sp+32 and self.reg("R0")==1,"outer root frame return")
        return dict(fixture=list(f),guard=list(seed[2]),pattern=pattern,boundary="root_wrapper_return" if self.mode_stop==WRAPPER_RETURN else STOP_BEFORE[self.mode_stop],
                    mode_steps=self.mode_steps,mode_returned=self.mode_returned,property_returned=False,
                    getter_returned=False,first_table=self.table_seen,selector_default=self.default_seen,
                    root_reads=len(self.mode_reads),root_return=self.reg("R0") if self.mode_stop==WRAPPER_RETURN else None,
                    renderer_executed=False)

def run(image,u,arm,capstone,grid=False):
    static=static_check(image,capstone)
    dispatch.static_check(image,capstone);owner.static_check(image,capstone)
    post.callbacks.static_check(image,capstone);post.locks.static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone)
    packet=[]
    def observe(event,index,assignment,key,data):
        if index==2 and assignment==9 and key==13:
            base.require(event==4,"logical Fn3 route")
            packet.append(data)
    vis.emit(image,u,arm,on_request=observe)
    base.require(len(packet)==1,"Fn3 mailbox")
    c=NativeSnapshotConsumer(image,u,arm)
    prep=[]
    for mode,state,submode in itertools.product(range(10),(0,0x31),(0,3,4)):
        c.run(packet[0],mode,state,submode)
        base.require(c.snap_returned and c.copy_count==1,"missing actual initial snapshot")
        prep.append(dict(mode=mode,state=state,submode=submode,snapshot_steps=c.snap_steps,reads=len(c.snap_reads),writes=len(c.snap_writes),snapshot_bytes=SNAP[4]))
    for tag in (0,0x1e,0x20,0xffff):
        c.run(struct.pack("<H",tag)+packet[0][2:],0,0,0)
        base.require(not c.snap_returned and c.copy_count==0,"rejected tag copied snapshot")
    c.prepare(packet[0]);c.saved_sp=c.m.reg_read(arm.UC_ARM_REG_SP)
    base.require(c.snap_returned and c.copy_count==1,"integration native snapshot")
    a=Mode3Arena(image,u,arm,footprint)
    fixtures=list(itertools.product(owner.DOMAIN,(4,7),(0,1),(0,5))) if grid else list(post.REPRESENTATIVES)
    cases=[]
    def trial(f,g,pattern=False):
        src=f[0];dst=29 if src!=29 else 44
        try:cases.append(a.run_mode3(c,f,(src,dst,g),pattern))
        except Exception as exc:raise RuntimeError(f"fixture={f},guard={g},pattern={pattern},complete={len(cases)},pc={hex(a.reg('PC'))}: {exc}") from exc
    for f in fixtures:trial(f,owner.GUARDS[0])
    for f in post.REPRESENTATIVES[2:]:
        for g in owner.GUARDS[1:]:trial(f,g)
        trial(f,owner.GUARDS[0],True)
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,static=static,
                initial_snapshot_cases=prep,initial_snapshot_returns=len(prep),invalid_mailbox_tags=4,
                initial_snapshot_max_steps=max(x["snapshot_steps"] for x in prep),
                integration_snapshot_native=True,cases=cases,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),
                mode3_returns=sum(x["mode_returned"] for x in cases),property_returns=sum(x["property_returned"] for x in cases),
                max_mode_steps=max(x["mode_steps"] for x in cases),synthetic_context=True,upstream_preopen_stubs=6,
                upstream_snapshot_copy_modeled=False,new_callback_stubs=0,physical_camera=False,renderer_executed=False,
                firmware_modified=False,boot_authorized=False)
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
    print(json.dumps({k:v for k,v in result.items() if k not in ("cases","initial_snapshot_cases")},indent=2))
if __name__=="__main__":main()
