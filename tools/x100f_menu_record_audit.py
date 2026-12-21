"""Bounded native Film menu publication audit; synthetic RAM only."""
import argparse,itertools,json,sys
from collections import Counter
from pathlib import Path
from tools import x100f_menu_mode3_audit as mode3
from tools import x100f_film_policy_audit as base
ROOT=mode3.vis.ROOT
RECORD=0x1074208
PROBE=0x11a8b38
STOP=0x1363b0c
LIMIT=2048
READS=((0x1363afc,ROOT,4),(0xb51544,ROOT,4),(0xb51570,ROOT+8,4),(0xb518a0,ROOT,4),(0xb51544,ROOT,4),(0xb51570,ROOT+8,4),(0xb518bc,ROOT,4),(0xb518ec,ROOT,4),(0xb517cc,PROBE,1),(0xb51900,ROOT,4),(0xb5190c,ROOT,4),(0xb5192c,ROOT+8,4),(0xb51938,ROOT+0x408,4),(0xb51950,ROOT+8,4),(0xb51958,ROOT+12,4),(0xb51960,ROOT+16,4),(0xb51978,ROOT+20,4))
FIELDS=((0,1),(1,1),(4,4),(2,1),(8,2),(12,4),(16,4),(20,4),(24,4),(28,4),(32,4),(36,4))
INITIAL=(0xb5185c,0xb51864,0xb5186c,0xb51874,0xb51878,0xb5187c,0xb51880,0xb51884,0xb51888,0xb5188c,0xb51890,0xb51894)
PUBLISH=(0xb518b0,0xb518c4,0xb518f4,0xb51908,0xb51914,0xb51934,0xb51944,0xb51954,0xb5195c,0xb51964,0xb51974,0xb5197c)
WRITES=tuple((pc,off,n) for seq in (INITIAL,PUBLISH) for pc,(off,n) in zip(seq,FIELDS))
RANGES=((0x1363af0,0x1363b10),(0xb51998,0xb51a10),(0xb51530,0xb515b8),(0xb51238,0xb512bc),(0xb512bc,0xb51530),(0xbec034,0xbec0b0),(0xb51848,0xb51998),(0xb51720,0xb51848))
def allowed_code(pc):
    return pc%4==0 and any(lo<=pc and pc+4<=hi for lo,hi in RANGES)
def expected_record(before,descriptor,rows,root,aux_index):
    base.require(len(before)==40 and len(descriptor)>=20 and len(root)==4 and 0<=root[0]<len(rows) and 0<=aux_index<len(rows),"record oracle input")
    base.require(descriptor[0]==13 and descriptor[1]==3 and int.from_bytes(descriptor[4:8],"little")==11 and int.from_bytes(descriptor[2:4],"little")==470,"Film descriptor identity")
    out=bytearray(before)
    for off,n,value in ((0,1,2),(1,1,descriptor[0]),(2,1,descriptor[1]),(4,4,0),(8,2,int.from_bytes(descriptor[2:4],"little")),(12,4,rows[root[0]]),(16,4,rows[aux_index]),(20,4,root[0]),(24,4,root[1]),(28,4,root[2]),(32,4,1),(36,4,root[3])):
        out[off:off+n]=value.to_bytes(n,"little")
    return bytes(out)
class PublicationArena(mode3.Mode3Arena):
    def __init__(self,*args):
        self.publishing=False
        super().__init__(*args)
    def audit_read(self,uc,access,address,size,value,data):
        if not self.publishing:return super().audit_read(uc,access,address,size,value,data)
        event=(self.reg("PC"),address,size)
        base.require(len(self.reads)<len(READS) and event==READS[len(self.reads)],"publication read order/site")
        self.reads.append(event)
    def on_write(self,uc,access,address,size,value,data):
        if not self.publishing:return super().on_write(uc,access,address,size,value,data)
        if mode3.stack_access(address,size):return
        event=(self.reg("PC"),address-RECORD,size)
        base.require(len(self.writes)<len(WRITES) and event==WRITES[len(self.writes)],"publication write order/site "+str(event))
        self.writes.append(event)
    def on_code(self,uc,address,size,data):
        if not self.publishing:return super().on_code(uc,address,size,data)
        self.steps_pub+=1
        base.require(size==4 and self.steps_pub<=LIMIT and allowed_code(address),"publication code bound "+hex(address))
        if address==0xb51998:
            base.require(self.reg("R0")==13 and self.reg("LR")==0x1363b08 and self.publication_sp is None,"record wrapper call")
            self.publication_sp=self.reg("SP")
        if address==0xb51848:
            base.require(self.reg("R0")==RECORD and self.reg("LR")==0xb51a0c and self.getter_sp is None,"record producer call")
            self.getter_sp=self.reg("SP")
        if address==0xb51a0c:
            base.require(self.getter_sp is not None and self.reg("SP")==self.getter_sp,"record producer native return")
            self.getter_returned=True
        if address==0x1363b08:
            base.require(self.getter_returned and self.reg("SP")==self.publication_sp,"actual publication wrapper return")
            self.wrapper_returned=True
        if address==STOP:
            base.require(self.wrapper_returned and self.reg("R0")==1,"outer wrapper continuation")
            self.stopped=True;uc.emu_stop()
    def publish(self,image,pattern=False):
        read=lambda a,n:bytes(self.m.mem_read(a,n))
        word=lambda a:int.from_bytes(read(a,4),"little")
        descriptor=word(ROOT)
        base.require(descriptor==0xe85e94 and read(PROBE,1)==b"\x00","synthetic descriptor/probe identity")
        header=image[descriptor:descriptor+20]
        # Row-table length comes from the already-qualified synthetic root row count.
        roots=[word(ROOT+i) for i in (8,12,16,20)]
        base.require(roots[2]==9,"Film row count")
        aux=int.from_bytes(header[16:20],"little")
        base.require(aux!=0 and aux+roots[2]*8<=len(image),"descriptor auxiliary range")
        rows=[int.from_bytes(image[aux+i*8:aux+i*8+4],"little") for i in range(roots[2])]
        if pattern:self.m.mem_write(RECORD,bytes((73+19*i)%256 for i in range(40)))
        record_before=read(RECORD,40)
        oracle=expected_record(record_before,header,rows,roots,word(ROOT+0x408))
        baseline={lo:read(lo,hi-lo) for lo,hi in base.BSS}
        self.reads=[];self.writes=[];self.steps_pub=0
        self.publication_sp=self.getter_sp=None
        self.getter_returned=self.wrapper_returned=self.stopped=False
        self.publishing=True
        try:self.m.emu_start(mode3.WRAPPER_RETURN,base.RET,count=LIMIT)
        finally:self.publishing=False
        base.require(self.stopped and self.reg("PC")==STOP,"publication bounded stop")
        base.require(tuple(self.reads)==READS and tuple(self.writes)==WRITES,"complete memory trace")
        base.require(read(RECORD,40)==oracle,"independent record field oracle")
        for lo,hi in base.BSS:
            want=bytearray(baseline[lo])
            if lo<=RECORD<hi:
                base.require(RECORD+40<=hi,"record interval")
                want[RECORD-lo:RECORD-lo+40]=oracle
            base.require(read(lo,hi-lo)==want,"full synthetic BSS mutation")
        return dict(record_published=True,steps=self.steps_pub,read_sites=len(self.reads),write_sites=len(self.writes),producer_returned=self.getter_returned,wrapper_returned=self.wrapper_returned,canary=pattern,selection=roots[0],snapshot_selection=word(ROOT+0x408),selected_code=rows[roots[0]],snapshot_code=rows[word(ROOT+0x408)],untouched_gap_bytes=3)
def run(image,u,arm,capstone,grid=False):
    mode3.static_check(image,capstone)
    mode3.dispatch.static_check(image,capstone);mode3.owner.static_check(image,capstone)
    mode3.post.callbacks.static_check(image,capstone);mode3.post.locks.static_return_check(image,capstone)
    footprint,_=base.static_footprint(image,capstone)
    packets=[]
    def observe(event,index,assignment,key,data):
        if index==2 and assignment==9 and key==13:
            base.require(event==4,"logical Fn3 route");packets.append(data)
    mode3.vis.emit(image,u,arm,on_request=observe)
    base.require(len(packets)==1,"Fn3 mailbox")
    c=mode3.NativeSnapshotConsumer(image,u,arm)
    c.prepare(packets[0]);c.saved_sp=c.m.reg_read(arm.UC_ARM_REG_SP)
    base.require(c.snap_returned and c.copy_count==1,"native initial snapshot")
    a=PublicationArena(image,u,arm,footprint)
    fixtures=list(itertools.product(mode3.owner.DOMAIN,(4,7),(0,1),(0,5))) if grid else list(mode3.post.REPRESENTATIVES)
    cases=[]
    def trial(f,g,pattern=False):
        src=f[0];dst=29 if src!=29 else 44
        try:
            r=a.run_mode3(c,f,(src,dst,g),pattern)
            if r["boundary"]=="root_wrapper_return":r.update(a.publish(image,pattern))
            else:r["record_published"]=False
            cases.append(r)
        except Exception as exc:raise RuntimeError(f"fixture={f},guard={g},pattern={pattern},complete={len(cases)},pc={hex(a.reg('PC'))}: {exc}") from exc
    for f in fixtures:trial(f,mode3.owner.GUARDS[0])
    for f in mode3.post.REPRESENTATIVES[2:]:
        for g in mode3.owner.GUARDS[1:]:trial(f,g)
        trial(f,mode3.owner.GUARDS[0],True)
    published=[x for x in cases if x["record_published"]]
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),records_published=len(published),native_producer_returns=sum(x["producer_returned"] for x in published),native_publication_returns=sum(x["wrapper_returned"] for x in published),output_canary_cases=sum(x["canary"] for x in published),max_steps=max(x["steps"] for x in published),read_sites=len(READS),write_sites=len(WRITES),record_size=40,untouched_gap_bytes=3,native_initial_snapshot=True,upstream_preopen_stubs=6,synthetic_probe_zero=True,synthetic_probe_owner_verified=False,renderer_executed=False,physical_camera=False,firmware_modified=False,boot_authorized=False,cases=cases)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--grid",action="store_true");a=p.parse_args()
    base.require(base.digest(a.dat)==base.DAT_SHA and base.digest(a.catalog)==base.CAT_SHA,"input identity")
    image=a.image.read_bytes()
    mm=base.memory_map(image,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    base.require(base.SECTION5 in mm["initialized_intervals"],"section identity")
    base.static_check(image)
    sys.path.insert(0,str(a.deps))
    import unicorn as u,capstone
    from unicorn import arm_const
    result=run(image,u,arm_const,capstone,a.grid)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
if __name__=="__main__":main()
