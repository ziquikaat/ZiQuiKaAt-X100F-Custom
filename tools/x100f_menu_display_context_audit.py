"""Bounded stock Film caller display-context synchronization; synthetic RAM only."""
import argparse,itertools,json,sys
from collections import Counter
from pathlib import Path
from tools import x100f_menu_dispatch_audit as dispatch
from tools import x100f_menu_mode3_audit as mode3
from tools import x100f_film_policy_audit as base
from tools import x100f_menu_record_audit as record

STOP=0x14b91c0
PROPERTY=0x112306e
PROPERTY_ID=895
DISPLAY_SHADOW=0x11aad0a # synthetic destination; physical ownership unverified
OWNER_A=mode3.owner.OWNER_A
GUARDS=(0x11ace26,0x11b4cd5,0x11ace25)
CALLS=((0xc03510,0x14b91ac),(0xb510b8,0x14b91b8),(0xc06a1c,STOP))
RANGES=((0xb510b8,0xb510c8),(0xbe2500,0xbe2518),(0xbe9020,0xbe9040),(0xbeb0d8,0xbeb104),(0xc03510,0xc03560),(0xc0359c,0xc035b0),(0xc06a1c,0xc06a6c),(0xc06aa8,0xc06abc),(0xc18e24,0xc18e3c),(0x14b90e0,0x14b9100),(0x14b9160,0x14b9168),(0x14b919c,0x14b91c4))
LIMIT=128
def expected_reads(guards):
    g0,g1,g2=guards
    base.require(not (not g0&4 and g1&1 and g2),"active callback not admitted")
    out=[(0x14b91a4,base.SHADOW,1)]
    for idx,pcs in enumerate(((0xc03528,0xc0353c,0xc03554),(0xc06a34,0xc06a48,0xc06a60))):
        if idx:out.append((0xbe9038,PROPERTY,1))
        out.append((pcs[0],GUARDS[0],1))
        if not g0&4:
            out.append((pcs[1],GUARDS[1],1))
            if g1&1:out.append((pcs[2],GUARDS[2],1))
    return tuple(out)
def expected_writes(film,display):
    base.require(0<=film<256 and 0<=display<256,"byte shape")
    return ((0xc035a8,OWNER_A,1,film),(0xc06ab4,DISPLAY_SHADOW,1,display))
def static_check(image,capstone):
    dispatch.static_check(image,capstone)
    cs=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);cs.detail=True;ca=capstone.arm
    def one(pc):return next(cs.disasm(image[pc:pc+4],pc))
    for target,ret in CALLS:
        i=one(ret-4);base.require(i.id==ca.ARM_INS_BL and i.operands[0].imm==target,"native context call identity")
    i=one(0x14b90fc)
    base.require(i.id==ca.ARM_INS_LDR and i.operands[0].reg==ca.ARM_REG_PC and i.operands[1].mem.base==ca.ARM_REG_PC,"native context branch")
    literal=0x14b9104+i.operands[1].mem.disp
    base.require(int.from_bytes(image[literal:literal+4],"little")==0x14b9160,"context branch destination")
    for pc in (0xc035a8,0xc06ab4):
        base.require(one(pc).id==ca.ARM_INS_STRB,"byte store identity")

class ContextArena(dispatch.SnapshotArena):
    def __init__(self,*args):
        self.context_active=False;super().__init__(*args)
    def audit_read(self,uc,access,address,size,value,data):
        if not self.context_active:return super().audit_read(uc,access,address,size,value,data)
        event=(self.reg("PC"),address,size)
        base.require(len(self.context_reads)<len(self.want_reads) and event==self.want_reads[len(self.context_reads)],"context BSS read sequence")
        self.context_reads.append(event)
    def on_write(self,uc,access,address,size,value,data):
        if not self.context_active:return super().on_write(uc,access,address,size,value,data)
        if mode3.stack_access(address,size):return
        event=(self.reg("PC"),address,size,value)
        base.require(len(self.context_writes)<len(self.want_writes) and event==self.want_writes[len(self.context_writes)],"context BSS write sequence/value")
        self.context_writes.append(event)
    def on_code(self,uc,address,size,data):
        if not self.context_active:return super().on_code(uc,address,size,data)
        self.context_steps+=1
        base.require(size==4 and self.context_steps<=LIMIT and dispatch.within(address,RANGES),"unqualified context PC "+hex(address))
        if address==0x14b9160:
            base.require(not self.branch_seen_context,"repeated context dispatch");self.branch_seen_context=True
        if address in tuple(x[0] for x in CALLS):
            idx=len(self.context_entries);base.require(self.branch_seen_context and idx<3 and (address,self.reg("LR"))==CALLS[idx] and len(self.context_returns)==idx,"context call order/LR")
            base.require(self.reg("R0")==[self.film,PROPERTY_ID,self.display][idx],"context argument identity")
            if idx==1:base.require(self.reg("R1")==0,"property getter R1")
            self.context_entries.append((address,self.reg("SP")))
        if address in tuple(x[1] for x in CALLS):
            idx=len(self.context_returns)
            base.require(idx<3 and len(self.context_entries)==idx+1 and address==CALLS[idx][1] and self.reg("SP")==self.context_entries[idx][1],"context native return/stack")
            if idx==1:base.require(self.reg("R0")==self.display,"property getter return value")
            self.context_returns.append(address)
        if address==STOP:
            base.require(tuple(self.context_reads)==self.want_reads and tuple(self.context_writes)==self.want_writes and len(self.context_returns)==3,"context completion")
            self.context_stopped=True;uc.emu_stop()
    def run_context(self,guard,canary=None):
        rd=lambda a,n:bytes(self.m.mem_read(a,n))
        base.require(self.reg("PC")==dispatch.NEXT and [self.reg("R"+str(i)) for i in range(4)]==[1,13,0,470],"caller context entry")
        base.require(tuple(rd(x,1)[0] for x in GUARDS)==tuple(guard),"guard fixture preserved")
        if canary is not None:
            base.require(canary in (1,2,3),"synthetic property canary")
            self.m.mem_write(PROPERTY,bytes([canary]))
        self.film=rd(base.SHADOW,1)[0];self.display=rd(PROPERTY,1)[0]
        self.want_reads=expected_reads(guard);self.want_writes=expected_writes(self.film,self.display)
        baseline={lo:rd(lo,hi-lo) for lo,hi in base.BSS}
        self.context_reads=[];self.context_writes=[];self.context_entries=[];self.context_returns=[]
        self.context_steps=0;self.context_stopped=self.branch_seen_context=False
        self.context_active=True
        try:self.m.emu_start(dispatch.NEXT,base.RET,count=LIMIT)
        finally:self.context_active=False
        base.require(self.context_stopped and self.reg("PC")==STOP,"context stop before next operation")
        for lo,hi in base.BSS:
            expected=bytearray(baseline[lo])
            for _,addr,_,v in self.want_writes:
                if lo<=addr<hi:expected[addr-lo]=v
            base.require(rd(lo,hi-lo)==expected,"full synthetic BSS mutation")
        base.require(rd(OWNER_A,1)==bytes([self.film]) and rd(DISPLAY_SHADOW,1)==bytes([self.display]),"context writeback")
        return dict(context_reached=True,context_steps=self.context_steps,context_native_returns=len(self.context_returns),context_reads=len(self.context_reads),context_writes=len(self.context_writes),film_shadow=self.film,display_property_id=PROPERTY_ID,display_property_value=self.display,display_canary=canary,context_stop=hex(STOP))

def run(image,u,arm,capstone,grid=False):
    static_check(image,capstone);mode3.static_check(image,capstone);mode3.dispatch.static_check(image,capstone);mode3.owner.static_check(image,capstone)
    mode3.post.callbacks.static_check(image,capstone);mode3.post.locks.static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone);packets=[]
    def observe(event,index,assignment,key,data):
        if index==2 and assignment==9 and key==13:base.require(event==4,"Fn3 event");packets.append(data)
    mode3.vis.emit(image,u,arm,on_request=observe);base.require(len(packets)==1,"Fn3 mailbox")
    c=mode3.NativeSnapshotConsumer(image,u,arm);c.prepare(packets[0]);c.saved_sp=c.m.reg_read(arm.UC_ARM_REG_SP)
    base.require(c.snap_returned and c.copy_count==1,"native snapshot")
    a=ContextArena(image,u,arm,footprint);cases=[]
    fixtures=list(itertools.product(mode3.owner.DOMAIN,(4,7),(0,1),(0,5))) if grid else list(mode3.post.REPRESENTATIVES)
    def trial(f,g,pattern=False):
        src=f[0];dst=29 if src!=29 else 44
        try:
            r=a.run_mode3(c,f,(src,dst,g),pattern)
            if r["boundary"]=="root_wrapper_return":
                r.update(a.publish(image,pattern));r.update(a.run_caller(pattern));r.update(a.run_context(g,((len(cases)%3)+1) if pattern else None))
            else:r["caller_reached"]=False;r["context_reached"]=False
            cases.append(r)
        except Exception as exc:raise RuntimeError(f"fixture={f},guard={g},pattern={pattern},complete={len(cases)},pc={hex(a.reg('PC'))}: {exc}") from exc
    for f in fixtures:trial(f,mode3.owner.GUARDS[0])
    for f in mode3.post.REPRESENTATIVES[2:]:
        for g in mode3.owner.GUARDS[1:]:trial(f,g)
        trial(f,mode3.owner.GUARDS[0],True)
    ok=[r for r in cases if r["caller_reached"]]
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),downstream_reached=len(ok),outer_returns=len(ok),native_copy_returns=sum(x["native_copy_returns"] for x in ok),native_copy_bytes=sum(x["copy_bytes"] for x in ok),native_getter_returns=sum(x["native_getter_returns"] for x in ok),native_stack_producer_returns=sum(x["native_stack_producer_returns"] for x in ok),canary_cases=sum(x["canary"] for x in ok),block_size=108,preserved_gap_bytes=2,getter_bss_reads=len(dispatch.GET_READS),max_steps=max(x["steps"] for x in ok),downstream_target=hex(dispatch.NEXT),downstream_executed=True,context_reached=len(ok),native_context_returns=sum(x["context_native_returns"] for x in ok),native_context_writes=sum(x["context_writes"] for x in ok),display_property_reads=len(ok),display_property_canaries=[x["display_canary"] for x in ok if x["display_canary"] is not None],display_property_name="UI_SETP_PLAY_DISPMODE",context_stop=hex(STOP),context_max_steps=max(x["context_steps"] for x in ok),physical_display_shadow_ownership_verified=False,synthetic_copy_source_ownership_verified=False,synthetic_probe_owner_verified=False,upstream_preopen_stubs=6,renderer_executed=False,actual_camera=False,firmware_modified=False,boot_authorized=False,cases=cases)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--grid",action="store_true");a=p.parse_args()
    base.require(base.digest(a.dat)==base.DAT_SHA and base.digest(a.catalog)==base.CAT_SHA,"input identity")
    image=a.image.read_bytes();mm=base.memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    base.require(base.SECTION5 in mm["initialized_intervals"],"section identity");base.static_check(image)
    sys.path.insert(0,str(a.deps));import unicorn as u,capstone
    from unicorn import arm_const
    result=run(image,u,arm_const,capstone,a.grid)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
if __name__=="__main__":main()
