"""X100F 2.12 post-visibility caller boundary; offline synthetic arena only.
No device I/O, stock mutation, renderer stubs or hardware claim.
"""
import argparse,json,struct,sys,itertools
from collections import Counter
from pathlib import Path
from tools import x100f_native_visibility_audit as native
from tools import x100f_menu_visibility_audit as vis
from tools import x100f_film_policy_audit as base
from tools import x100f_film_callback_audit as callbacks
from tools import x100f_film_setting_audit as locks

POST_RANGES=((vis.RETURN,0x136653c),(0x13669cc,0x13669d4),
             (0x14c9248,0x14c9264),(0x14c92c8,0x14c92d4),
             (0xc036c0,0xc036fc),(0xc03650,0xc036c0),(0xbecfe4,0xbecff8))
WRAPPER_RETURN=0x1363af0
NOTIFY=0x14c9248
NOTIFY_GATE=0xc036c0
LOCAL_GATE=0xc03650
CONTEXT_GET=0xbecfe4
COPY_ENTRY=0xcce3c0
COPY_RETURN=0xbecff4
COPY_SRC=base.SHADOW
COPY_SIZE=0x524
COPY_DST=COPY_SRC+COPY_SIZE
COPY_RANGE=(COPY_ENTRY,0xcce57c)
NEXT_DISPATCH=0x1366f10
# These are explicit STOP BEFORE targets, not callbacks we execute.
BOUNDARIES={WRAPPER_RETURN:"root_return_to_wrapper",0xb51088:"unqualified_notification_dispatch",
            0xc03688:"notification_owner_read_a",0xc036b0:"notification_owner_read_b",0xc035b0:"unqualified_notification_side_effect_a",
            0xc03510:"unqualified_notification_side_effect_b",0xbecff8:"unqualified_notification_copy",
            0xbfe9a4:"unqualified_notification_publish",NEXT_DISPATCH:"next_dispatch_entry"}
LIMIT=4096
FLAG=vis.ROOT+0x82c
REPRESENTATIVES=((0,4,0,0),(0,4,0,5),(29,4,0,0),(29,4,0,5),(29,4,1,0),(29,4,1,5))

def allowed_code(a,copy=False):
    return type(a) is int and a%4==0 and callbacks.within(a,4,(COPY_RANGE,) if copy else POST_RANGES)

def allowed_write(a,z,r0,copy=False):
    return (type(a) is int and type(z) is int and z in (1,2,4,8)
            and (base.STACK<=a and a+z<=base.SP or
                 (r0==0 and (a,z)==(FLAG,1)) or (copy and COPY_DST<=a and a+z<=COPY_DST+COPY_SIZE)))

def allowed_read(a,z,copy=False):
    if type(a) is not int or type(z) is not int or z not in (1,2,4,8):return False
    return (COPY_SRC<=a and 0<z and a+z<=COPY_SRC+COPY_SIZE) if copy else (a,z)==(vis.ROOT,4)

class PostArena(native.NativeArena):
    def __init__(self,*a):
        self.post=False
        super().__init__(*a)
    def audit_read(self,uc,access,address,size,value,data):
        if not self.post:return super().audit_read(uc,access,address,size,value,data)
        self.post_reads.add((address,size))
        base.require(allowed_read(address,size,self.copy_active),"unqualified post-visibility BSS read "+hex(address)+"/"+str(size))
    def on_write(self,uc,access,address,size,value,data):
        if not self.post:return super().on_write(uc,access,address,size,value,data)
        base.require(allowed_write(address,size,self.rc,self.copy_active),"unqualified post-visibility write "+hex(address))
        if not base.STACK<=address<base.SP:
            self.post_writes.append((address,size,value))
    def on_code(self,uc,address,size,data):
        if not self.post:return super().on_code(uc,address,size,data)
        self.post_steps+=1
        base.require(size==4 and self.post_steps<=LIMIT,"post instruction bound")
        if address==COPY_ENTRY:
            base.require(not self.copy_active and self.rc==1,"unexpected copy")
            base.require(tuple(self.reg("R"+str(i)) for i in range(3))==(COPY_DST,COPY_SRC,COPY_SIZE),"copy scope")
            self.copy_active=True
            self.copy_sp=self.reg("SP")
        if address==COPY_RETURN:
            base.require(self.copy_active and self.reg("SP")==self.copy_sp,"copy return stack")
            self.copy_active=False
            self.copy_completed=True
        if address in BOUNDARIES:
            self.stop=address
            uc.emu_stop()
            return
        base.require(allowed_code(address,self.copy_active),"unqualified post-visibility execution "+hex(address))
        if address in (NOTIFY,NOTIFY_GATE,LOCAL_GATE,CONTEXT_GET):
            self.calls.append((address,tuple(self.reg("R"+str(i)) for i in range(4)),self.reg("SP"),self.reg("LR")))
    def continue_case(self,c,*fixture):
        prior=self.exercise(c,*fixture)
        self.rc=prior["rc"]
        self.post=True
        self.post_reads=set()
        self.post_writes=[]
        self.post_steps=0
        self.stop=None
        self.copy_active=False
        self.copy_sp=None
        self.copy_completed=False
        self.calls=[]
        orig_sp=self.reg("SP")
        before={lo:bytearray(self.m.mem_read(lo,hi-lo)) for lo,hi in base.BSS}
        root_before=bytes(self.m.mem_read(vis.ROOT,0x830))
        try:
            self.m.emu_start(vis.RETURN,0x60000000,count=LIMIT)
        finally:self.post=False
        base.require(self.stop is not None and self.reg("PC")==self.stop,"not stopped at bounded boundary")
        if self.rc==0:
            base.require(self.stop==WRAPPER_RETURN and not self.calls,"empty root must return without notify")
            base.require(self.reg("R0")==0 and self.reg("SP")==orig_sp+32,"root unsuccessful return frame")
            base.require(self.post_writes==[(FLAG,1,0)],"empty root flag clear")
            expect=bytearray(root_before);expect[0x82c]=0
        else:
            base.require(self.stop!=WRAPPER_RETURN,"selectable branch did not request callback")
            base.require([q[0] for q in self.calls]==[NOTIFY,NOTIFY_GATE,LOCAL_GATE,CONTEXT_GET],"notify path")
            base.require(self.calls[0][1]==(1,13,0x25,470),"notify arguments")
            base.require(self.calls[1][1][0]==self.calls[2][1][0]==0,"notify gate argument")
            base.require(self.stop in (0xc03688,0xc036b0) and self.copy_completed and not self.copy_active,"copy did not return balanced")
            base.require(self.reg("R3")+self.reg("R2")==0x11ac3e1,"unexpected owner byte address")
            written=set()
            for addr,size,value in self.post_writes:
                base.require(COPY_DST<=addr and addr+size<=COPY_DST+COPY_SIZE,"unexpected copy mutation")
                written.update(range(addr,addr+size))
            base.require(written==set(range(COPY_DST,COPY_DST+COPY_SIZE)),"copy coverage")
            base.require(bytes(self.m.mem_read(COPY_DST,COPY_SIZE))==bytes(self.m.mem_read(COPY_SRC,COPY_SIZE)),"copy readback")
            expect=root_before
        base.require(bytes(self.m.mem_read(vis.ROOT,0x830))==expect,"post root mismatch")
        for a,z,v in self.post_writes:
            lo=next(lo for lo,hi in base.BSS if lo<=a and a+z<=hi)
            before[lo][a-lo:a-lo+z]=(v&((1<<(z*8))-1)).to_bytes(z,"little")
        for lo,hi in base.BSS:
            base.require(bytes(self.m.mem_read(lo,hi-lo))==before[lo],"post synthetic BSS mutation")
        return dict(fixture=list(fixture),status=prior["statuses"],visibility_rc=self.rc,
                    displayed=prior["displayed"],selected=prior["selected"],visibility_steps=prior["steps"],
                    boundary=BOUNDARIES[self.stop],boundary_pc=hex(self.stop),
                    boundary_args=[self.reg("R"+str(i)) for i in range(4)],
                    sp_delta=self.reg("SP")-orig_sp,post_steps=self.post_steps,
                    root_write_count=sum(a==FLAG for a,_,_ in self.post_writes),copy_write_count=sum(COPY_DST<=a<COPY_DST+COPY_SIZE for a,_,_ in self.post_writes),post_read_count=len(self.post_reads),
                    blocked_read_address=hex(self.reg("R3")+self.reg("R2")) if self.copy_completed else None,
                    notify_entered=bool(self.calls),notify_returned=False,context_copy_returned=self.copy_completed,
                    copy_bytes=COPY_SIZE if self.copy_completed else 0,renderer_executed=False)

def run(image,u,arm,capstone,grid):
    callbacks.static_check(image,capstone)
    locks.static_return_check(image,capstone)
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
    a=PostArena(image,u,arm,footprint)
    fixtures=itertools.product((0,)+base.MODES,(4,7),(0,1),(0,5)) if grid else REPRESENTATIVES
    cases=[]
    for f in fixtures:
        try:cases.append(a.continue_case(c,*f))
        except Exception as exc:
            raise RuntimeError(f"fixture={f}, completed={len(cases)}, post={getattr(a,'post_steps',None)}, pc={hex(a.reg('PC'))}: {exc}") from exc
    return dict(model="X100F",version="2.12",source_sha256=base.DAT_SHA,image_sha256=base.IMAGE_SHA,
                cases=cases,case_count=len(cases),boundaries=dict(Counter(x["boundary"] for x in cases)),
                no_selectable_returns=sum(x["visibility_rc"]==0 for x in cases),
                selectable_notification_prefixes=sum(x["visibility_rc"]==1 for x in cases),
                max_post_instructions=max(x["post_steps"] for x in cases),
                context_copy_returns=sum(x["context_copy_returned"] for x in cases),copy_extent=COPY_SIZE,
                blocked_read_addresses=sorted({x["blocked_read_address"] for x in cases if x["blocked_read_address"]}),
                synthetic_context=True,upstream_visibility_policy_stubbed=False,
                upstream_preopen_stubs=6,upstream_snapshot_copy_modeled=True,
                post_callback_stubs=0,physical_camera=False,renderer_executed=False,
                boot_authorized=False,firmware_modified=False)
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
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
if __name__=="__main__":main()

