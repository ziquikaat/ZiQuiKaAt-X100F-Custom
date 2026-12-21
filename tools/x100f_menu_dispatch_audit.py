"""Bounded stock Film caller snapshot/getter audit; synthetic RAM only."""
import argparse,itertools,json,sys
from pathlib import Path
from collections import Counter
from tools import x100f_menu_record_audit as record
from tools import x100f_menu_mode3_audit as mode3
from tools import x100f_film_policy_audit as base
OUTER=0x14bb13c
NEXT=0x14b90e0
BLOCK=0x11a7e8c
COPY_ENTRY=0xcce3c0
COPIES=((BLOCK,0x119d998,80,0x14bb160),(BLOCK+80,0x11a7e64,20,0x14bb170))
GETTERS=((0xb520fc,0x14bb174,0xb5213c,8,2),(0xb52148,0x14bb180,0xb52188,12,4),(0xb520fc,0x14bb204,0xb5213c,8,2))
STORES=((0x14bb178,BLOCK+100,2),(0x14bb184,BLOCK+104,4))
GET_READS=record.READS[3:]*3
LIMIT=2048
CALLER_RANGES=((0x14bb13c,0x14bb198),(0x14bb200,0x14bb218))
GET_RANGES=((0xb520fc,0xb52194),(0xb51848,0xb51998),(0xb51530,0xb515b8),(0xb51238,0xb51530),(0xb51720,0xb51848),(0xbec034,0xbec0b0))
def within(pc,ranges):return pc%4==0 and any(lo<=pc<hi for lo,hi in ranges)
def expected_block(prior,first,second,published):
    base.require(len(prior)==108 and len(first)==80 and len(second)==20 and len(published)==40,"block oracle shape")
    out=bytearray(prior);out[:80]=first;out[80:100]=second
    out[100:102]=published[8:10];out[104:108]=published[12:16]
    return bytes(out)
def stack_record(published):
    base.require(len(published)==40,"published shape")
    result=bytearray(published)
    for i in (3,10,11):result[i]=0
    return bytes(result)
def static_check(image,capstone):
    cs=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_ARM);cs.detail=True;ca=capstone.arm
    def one(pc):return next(cs.disasm(image[pc:pc+4],pc))
    for pc,target in ((0x14bb15c,COPY_ENTRY),(0x14bb16c,COPY_ENTRY),(0x14bb170,GETTERS[0][0]),(0x14bb17c,GETTERS[1][0]),(0x14bb200,GETTERS[2][0]),(0x14bb214,NEXT),(0xb52138,0xb51848),(0xb52184,0xb51848)):
        i=one(pc);base.require(i.id==ca.ARM_INS_BL and i.operands[0].imm==target,"native call identity "+hex(pc))
    for pc,kind in ((0x14bb178,ca.ARM_INS_STRH),(0x14bb184,ca.ARM_INS_STR)):
        i=one(pc);base.require(i.id==kind,"native caller store width")
    i=one(0x14bb190)
    base.require(i.id==ca.ARM_INS_LDR and i.cc==ca.ARM_CC_LS and i.operands[0].reg==ca.ARM_REG_PC and i.operands[1].mem.base==ca.ARM_REG_PC,"native branch dispatch")
    literal=0x14bb198+i.operands[1].mem.disp
    base.require(int.from_bytes(image[literal:literal+4],"little")==0x14bb200,"native next target")
class SnapshotArena(record.PublicationArena):
    def __init__(self,*args):
        self.cont=False;super().__init__(*args)
    def audit_read(self,uc,access,address,size,value,data):
        if not self.cont:return super().audit_read(uc,access,address,size,value,data)
        if self.copy_active:
            dst,src,n,ret=COPIES[self.copy_index]
            base.require(src<=address and address+size<=src+n and 0xcce3c0<=self.reg("PC")<0xcce554,"copy read bound")
            self.copy_reads.append((address,size));return
        event=(self.reg("PC"),address,size)
        base.require(self.producer_active and len(self.get_reads)<len(GET_READS) and event==GET_READS[len(self.get_reads)],"getter BSS read order")
        self.get_reads.append(event)
    def on_write(self,uc,access,address,size,value,data):
        if not self.cont:return super().on_write(uc,access,address,size,value,data)
        pc=self.reg("PC")
        if mode3.stack_access(address,size):
            if self.producer_active and self.producer_out<=address<self.producer_out+40:
                event=(pc,address-self.producer_out,size)
                base.require(len(self.producer_writes)<len(record.WRITES) and event==record.WRITES[len(self.producer_writes)],"getter stack record write order")
                self.producer_writes.append(event)
            return
        if self.copy_active:
            dst,src,n,ret=COPIES[self.copy_index]
            base.require(dst<=address and address+size<=dst+n and 0xcce3c0<=pc<0xcce554,"copy write bound")
            self.copy_writes.append((address,size));return
        event=(pc,address,size)
        base.require(len(self.stores)<len(STORES) and event==STORES[len(self.stores)],"caller store order")
        expected=int.from_bytes(self.published[8:10] if len(self.stores)==0 else self.published[12:16],"little")
        base.require(value&((1<<(size*8))-1)==expected,"caller store independent oracle")
        self.stores.append(event)
    def on_code(self,uc,address,size,data):
        if not self.cont:return super().on_code(uc,address,size,data)
        self.steps_caller+=1
        base.require(size==4 and self.steps_caller<=LIMIT,"caller step bound")
        if address==NEXT:
            base.require(self.branch_seen and len(self.get_results)==3 and len(self.copy_results)==2 and tuple(self.stores)==STORES,"arrival after full native continuations")
            base.require(self.reg("LR")==0x14bb218 and self.reg("SP")==self.outer_sp and [self.reg("R"+str(i)) for i in range(4)]==[1,13,0,470],"downstream actual arguments")
            self.stopped=True;uc.emu_stop();return
        base.require(address==record.STOP or within(address,CALLER_RANGES) or self.copy_active and within(address,((COPY_ENTRY,0xcce554),)) or address in (COPY_ENTRY,0xb520fc,0xb52148) or self.get_active and within(address,GET_RANGES),"unqualified caller PC "+hex(address))
        if address==OUTER:
            base.require(self.reg("SP")==self.outer_sp and self.reg("R0")==1 and [self.reg(x) for x in ("R3","R4","R11")]==self.saved_regs[:3],"actual outer native return")
            self.outer_returned=True
        if address==COPY_ENTRY:
            self.copy_index+=1;base.require(self.outer_returned and self.copy_index<2 and not self.copy_active,"copy index")
            dst,src,n,ret=COPIES[self.copy_index]
            base.require([self.reg("R"+str(i)) for i in range(3)]==[dst,src,n] and self.reg("LR")==ret,"copy call identity")
            self.copy_active=True;self.copy_sp=self.reg("SP");self.copy_source=bytes(self.m.mem_read(src,n));self.copy_reads=[];self.copy_writes=[]
        if self.copy_active and address==COPIES[self.copy_index][3]:
            dst,src,n,ret=COPIES[self.copy_index];rd=lambda a:bytes(self.m.mem_read(a,n))
            base.require(self.reg("SP")==self.copy_sp and rd(dst)==self.copy_source and rd(src)==self.copy_source,"native copy return/readback")
            base.require(mode3.dispatch.span_coverage(self.copy_reads,src,n) and mode3.dispatch.span_coverage(self.copy_writes,dst,n),"native copy coverage")
            base.require(len(self.copy_reads)==len(self.copy_writes)==n//4,"aligned copy trace")
            self.copy_results.append(n);self.copy_active=False
        if address in (0xb520fc,0xb52148):
            self.get_index+=1;base.require(self.get_index<3 and not self.get_active and len(self.copy_results)==2,"getter index")
            fn,ret,inner,offset,n=GETTERS[self.get_index]
            base.require(address==fn and self.reg("LR")==ret,"getter call identity")
            self.get_active=True;self.get_sp=self.reg("SP");self.producer_returned=False
        if self.get_active and address==0xb51848:
            fn,ret,inner,offset,n=GETTERS[self.get_index]
            self.producer_out=self.reg("R0");self.producer_sp=self.reg("SP")
            base.require(self.reg("LR")==inner and self.producer_out==self.producer_sp and all(mode3.stack_access(self.producer_out+i,4) for i in range(0,40,4)),"stack producer call identity")
            self.producer_writes=[];self.producer_active=True
        if self.get_active and address==GETTERS[self.get_index][2]:
            base.require(self.producer_active and self.reg("SP")==self.producer_sp and tuple(self.producer_writes)==record.WRITES,"stack producer actual return")
            base.require(bytes(self.m.mem_read(self.producer_out,40))==stack_record(self.published),"stack producer vs independently qualified publication")
            self.producer_active=False;self.producer_returned=True
        if self.get_active and address==GETTERS[self.get_index][1]:
            fn,ret,inner,offset,n=GETTERS[self.get_index]
            want=int.from_bytes(self.published[offset:offset+n],"little")
            base.require(self.producer_returned and self.reg("SP")==self.get_sp and self.reg("R0")==want,"native getter return value")
            self.get_results.append(want);self.get_active=False
        if address==0x14bb200:
            base.require(len(self.get_results)==2 and tuple(self.stores)==STORES,"route selection before prior completion")
            self.branch_seen=True
    def run_caller(self,pattern=False):
        rd=lambda a,n:bytes(self.m.mem_read(a,n))
        self.published=rd(record.RECORD,40)
        sp=self.reg("SP");self.saved_regs=[int.from_bytes(rd(sp+i*4,4),"little") for i in range(4)]
        base.require(self.saved_regs[3]==OUTER,"outer saved caller identity")
        self.outer_sp=sp+16
        if pattern:
            for a,n,seed in ((COPIES[0][1],80,31),(COPIES[1][1],20,71),(BLOCK,108,113)):
                self.m.mem_write(a,bytes((seed+i*19)%256 for i in range(n)))
        first=rd(COPIES[0][1],80);second=rd(COPIES[1][1],20)
        want=expected_block(rd(BLOCK,108),first,second,self.published)
        baseline={lo:rd(lo,hi-lo) for lo,hi in base.BSS}
        self.copy_index=self.get_index=-1
        self.copy_active=self.get_active=self.producer_active=self.outer_returned=self.branch_seen=self.stopped=False
        self.copy_results=[];self.get_results=[];self.get_reads=[];self.stores=[];self.steps_caller=0
        self.cont=True
        try:self.m.emu_start(record.STOP,base.RET,count=LIMIT)
        finally:self.cont=False
        base.require(self.stopped and self.reg("PC")==NEXT and tuple(self.get_reads)==GET_READS,"bounded downstream call")
        base.require(rd(BLOCK,108)==want and rd(COPIES[0][1],80)==first and rd(COPIES[1][1],20)==second,"independent caller snapshot oracle")
        for lo,hi in base.BSS:
            expected=bytearray(baseline[lo])
            if lo<=BLOCK<hi:expected[BLOCK-lo:BLOCK-lo+108]=want
            base.require(rd(lo,hi-lo)==expected,"full synthetic BSS mutation")
        return dict(caller_reached=True,outer_native_return=True,native_copy_returns=len(self.copy_results),copy_bytes=sum(self.copy_results),native_stack_producer_returns=len(self.get_results),native_getter_returns=len(self.get_results),getters=self.get_results,steps=self.steps_caller,canary=pattern,downstream_args=[1,13,0,470],downstream_target=hex(NEXT),downstream_executed=False)
def run(image,u,arm,capstone,grid=False):
    static_check(image,capstone);mode3.static_check(image,capstone);mode3.dispatch.static_check(image,capstone);mode3.owner.static_check(image,capstone)
    mode3.post.callbacks.static_check(image,capstone);mode3.post.locks.static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone);packets=[]
    def observe(event,index,assignment,key,data):
        if index==2 and assignment==9 and key==13:base.require(event==4,"Fn3 event");packets.append(data)
    mode3.vis.emit(image,u,arm,on_request=observe);base.require(len(packets)==1,"Fn3 mailbox")
    c=mode3.NativeSnapshotConsumer(image,u,arm);c.prepare(packets[0]);c.saved_sp=c.m.reg_read(arm.UC_ARM_REG_SP)
    base.require(c.snap_returned and c.copy_count==1,"native snapshot")
    a=SnapshotArena(image,u,arm,footprint);cases=[]
    fixtures=list(itertools.product(mode3.owner.DOMAIN,(4,7),(0,1),(0,5))) if grid else list(mode3.post.REPRESENTATIVES)
    def trial(f,g,pattern=False):
        src=f[0];dst=29 if src!=29 else 44
        try:
            r=a.run_mode3(c,f,(src,dst,g),pattern)
            if r["boundary"]=="root_wrapper_return":
                r.update(a.publish(image,pattern));r.update(a.run_caller(pattern))
            else:r["caller_reached"]=False
            cases.append(r)
        except Exception as exc:raise RuntimeError(f"fixture={f},guard={g},pattern={pattern},complete={len(cases)},pc={hex(a.reg('PC'))}: {exc}") from exc
    for f in fixtures:trial(f,mode3.owner.GUARDS[0])
    for f in mode3.post.REPRESENTATIVES[2:]:
        for g in mode3.owner.GUARDS[1:]:trial(f,g)
        trial(f,mode3.owner.GUARDS[0],True)
    ok=[r for r in cases if r["caller_reached"]]
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),downstream_reached=len(ok),outer_returns=len(ok),native_copy_returns=sum(x["native_copy_returns"] for x in ok),native_copy_bytes=sum(x["copy_bytes"] for x in ok),native_getter_returns=sum(x["native_getter_returns"] for x in ok),native_stack_producer_returns=sum(x["native_stack_producer_returns"] for x in ok),canary_cases=sum(x["canary"] for x in ok),block_size=108,preserved_gap_bytes=2,getter_bss_reads=len(GET_READS),max_steps=max(x["steps"] for x in ok),downstream_target=hex(NEXT),downstream_executed=False,synthetic_copy_source_ownership_verified=False,synthetic_probe_owner_verified=False,upstream_preopen_stubs=6,renderer_executed=False,actual_camera=False,firmware_modified=False,boot_authorized=False,cases=cases)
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
