"""Bounded exact X100F stock mailbox -> root descriptor audit. No device I/O."""
import argparse,json,struct,sys
from pathlib import Path
from tools.x100f_memory_ownership_audit import DAT_SHA,IMAGE_SHA,digest,memory_map,require
from tools.x100f_menu_table_audit import SECTION5,CAT_SHA,descriptor
from tools.x100f_menu_resolver_audit import registry,TABLE
from tools.x100f_fn_route_audit import static_check,run as emit,MAILBOX,ASSIGNMENTS

CONSUMER=0x1425c74
REJECT=0x1425e3c
ROOT=0x1114ec0
SNAPSHOT=0x111a6b0
STOP=0x1366470
PREPARED_STOP=0x13664d4
CLEAR_SPANS=((0x111561c,0xa0),(ROOT+8,0x10),(0x11156c4,0x28))
PREP_WRITES={(ROOT+0x18,4),(ROOT+8,4)} | {(a+i,4) for a,n in CLEAR_SPANS for i in range(0,n,4)}
PREP_RANGES=((STOP,PREPARED_STOP),(0xcce57c,0xcce5f4),(0x136557c,0x1365664),
             (0x1365664,0x13657ec))
STACK=0x50000000
SP=STACK+0x3000
CODE=((0xb51000,0xf63000),(0x135c000,0x19cb000),(0x59000,0x5a000))
RAM=((0x1114000,0x1116000),(0x111a000,0x111b000),(0x112f000,0x1130000),
     (0x119d000,0x119e000),(0x11a7000,0x11a9000),(STACK,STACK+0x4000))
ROOT_WRITES={(ROOT+0x82c,1),(ROOT,4),(ROOT+4,2),(ROOT+0x7fc,4)}
RANGES=((CONSUMER,0x1425cbc),(0xb522c4,0xb522e8),
        (0x14ba8d4,0x14bb2e8),(0x14b9ce0,0x14b9d18),
        (0xb515b8,0xb515d8),(0xb525e8,0xb52644),
        (0x1363ae4,0x1363af0),(0x1366298,0x13662c4),
        (0x1366418,STOP),(0xbec034,0xbec0b0))
# These side-effectful/scene-state calls are intercepted, NEVER invoked.
STUBS={0xb520fc:0,0xbeea5c:0,0xb521e0:0,0xc03e48:0,
       0xb5222c:1,0xc03ed4:0}
KEYS=frozenset(ASSIGNMENTS.values())

def validate_packet(packet):
    require(len(packet)==20,"request size")
    tag=struct.unpack_from("<H",packet)[0]
    command,key,p2,p3=struct.unpack_from("<4I",packet,4)
    require(tag==0x1f and command==1 and key in KEYS and p2==p3==0,"request out of bounded scope")
    return key

def root_state(image,reg,key):
    require(key in KEYS and key in reg,"unknown root")
    ptr=reg[key];d=descriptor(image,SECTION5,ptr)
    require(d and d["parent"]==0,"not a root descriptor")
    require(struct.unpack_from("<H",image,ptr+0x18)[0]==key,"descriptor kind mismatch")
    return ptr,d["property"],len(d["entries"])

class Consumer:
    def __init__(self,image,u,arm,prepare_rows=False):
        self.image=image;self.u=u;self.arm=arm;self.prepare_rows=prepare_rows
        self.reg=registry(image,SECTION5,TABLE)
        self.expected={k:root_state(image,self.reg,k) for k in KEYS}
        self.row_values={k:tuple(v for v,_ in descriptor(image,SECTION5,self.reg[k])["entries"]) for k in KEYS}
        self.selection_coverage={k:set() for k in KEYS}
        self.m=u.Uc(u.UC_ARCH_ARM,u.UC_MODE_ARM)
        for lo,hi in CODE:
            self.m.mem_map(lo,hi-lo)
            self.m.mem_write(lo,image[lo:hi])
            self.m.mem_protect(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_EXEC)
        for lo,hi in RAM:self.m.mem_map(lo,hi-lo,u.UC_PROT_READ|u.UC_PROT_WRITE)
        self.m.hook_add(u.UC_HOOK_MEM_WRITE,self.on_write)
        self.m.hook_add(u.UC_HOOK_CODE,self.on_code)
        self.reset_trace()
    def reset_trace(self):
        self.writes=[];self.calls=[];self.route=[];self.steps=0;self.stopped=None;self.copy_count=0
    def args(self):
        return tuple(self.m.reg_read(r) for r in
                     (self.arm.UC_ARM_REG_R0,self.arm.UC_ARM_REG_R1,
                      self.arm.UC_ARM_REG_R2,self.arm.UC_ARM_REG_R3))
    def on_write(self,uc,access,address,size,value,data):
        if STACK<=address and address+size<=SP:return
        require((address,size) in ROOT_WRITES or (self.prepare_rows and (address,size) in PREP_WRITES),"unapproved synthetic write "+hex(address))
        self.writes.append((address,size,value))
    def on_code(self,uc,address,size,data):
        self.steps+=1
        require(self.steps<=2500 and size==4,"execution bound")
        if address in (PREPARED_STOP if self.prepare_rows else STOP,REJECT):
            self.stopped=address;uc.emu_stop();return
        if address==0x593e0:
            # Stock caller executed; exact memcpy contract modeled, not native copy.
            dst,src,n,_=self.args()
            require((dst,src,n)==(SNAPSHOT,ROOT,0x830),"unexpected snapshot copy")
            require(self.copy_count==0,"duplicate snapshot")
            self.copy_count+=1
            uc.mem_write(dst,bytes(uc.mem_read(src,n)))
            uc.reg_write(self.arm.UC_ARM_REG_R0,dst)
            uc.reg_write(self.arm.UC_ARM_REG_PC,uc.reg_read(self.arm.UC_ARM_REG_LR))
            return
        if address in STUBS:
            self.calls.append((address,self.args()))
            uc.reg_write(self.arm.UC_ARM_REG_R0,STUBS[address])
            uc.reg_write(self.arm.UC_ARM_REG_PC,uc.reg_read(self.arm.UC_ARM_REG_LR))
            return
        require(any(lo<=address<hi for lo,hi in RANGES+(PREP_RANGES if self.prepare_rows else ())),"unapproved stock execution "+hex(address))
        if address in (0x14ba8d4,0x1363ae4,0x1366298,0xbec034):
            self.route.append((address,self.args()))
    def run(self,packet,mode,state,submode):
        require(0<=mode<=9 and state in (0,0x31) and submode in (0,3,4),"synthetic context bound")
        # Tag-negative control only; never pass arbitrary keys/commands to firmware.
        reject=struct.unpack_from("<H",packet)[0]!=0x1f
        if reject:
            require(len(packet)==20 and validate_packet(b"\x1f\x00"+packet[2:]) in KEYS,"negative control")
            key=None
        else:key=validate_packet(packet)
        self.reset_trace()
        for lo,hi in RAM:self.m.mem_write(lo,b"\0"*(hi-lo))
        baseline=bytearray((i*13+7)&255 for i in range(0x830))
        selection=0
        if self.prepare_rows and key is not None:
            values=self.row_values[key]
            selection=(mode*6+int(state!=0)*3+(0,3,4).index(submode))%(len(values)+1)
            remembered=values[selection] if selection<len(values) else 0xdeadbeef
            struct.pack_into('<I',baseline,(0x106+key)*4,remembered)
            self.selection_coverage[key].add(selection)
        baseline=bytes(baseline)
        self.m.mem_write(ROOT,baseline)
        self.m.mem_write(SNAPSHOT,b"\xa5"*0x830)
        self.m.mem_write(MAILBOX,packet)
        self.m.mem_write(0x119d998,struct.pack("<I",state))
        self.m.mem_write(0x112f564,bytes([mode]))
        self.m.mem_write(0x112fa28,bytes([submode]))
        for r in (self.arm.UC_ARM_REG_R0,self.arm.UC_ARM_REG_R1,self.arm.UC_ARM_REG_R2,self.arm.UC_ARM_REG_R3,
                  self.arm.UC_ARM_REG_R4,self.arm.UC_ARM_REG_R5,self.arm.UC_ARM_REG_R6,self.arm.UC_ARM_REG_R7,
                  self.arm.UC_ARM_REG_R8,self.arm.UC_ARM_REG_R9,self.arm.UC_ARM_REG_R10,self.arm.UC_ARM_REG_R11,self.arm.UC_ARM_REG_R12):
            self.m.reg_write(r,0)
        self.m.reg_write(self.arm.UC_ARM_REG_SP,SP)
        self.m.reg_write(self.arm.UC_ARM_REG_LR,0x60000000)
        self.m.emu_start(CONSUMER,0x60000000,count=2500)
        require(bytes(self.m.mem_read(MAILBOX,20))==packet,"mailbox mutation")
        if reject:
            require(self.stopped==REJECT and not self.writes and not self.calls and not self.route
                    and self.copy_count==0 and bytes(self.m.mem_read(ROOT,0x830))==baseline,"bad tag consumed")
            return self.steps
        ptr,prop,nrows=self.expected[key]
        require(self.stopped==(PREPARED_STOP if self.prepare_rows else STOP),"root boundary not reached")
        require([a for a,_ in self.route]==[0x14ba8d4,0x1363ae4,0x1366298,0xbec034],"route mismatch")
        require(all(args==(1,key,0,0) for _,args in self.route[:3])
                and self.route[3][1][0]==key,"request changed")
        require([a for a,_ in self.calls]==list(STUBS),"unexpected callback sequence")
        require(self.calls[1][1][0]==9,"pre-open side effect call")
        require(self.copy_count==1 and bytes(self.m.mem_read(SNAPSHOT,0x830))==baseline,"snapshot mismatch")
        if self.prepare_rows:
            require(len(self.writes)==60 and {(a,z) for a,z,_ in self.writes}==ROOT_WRITES|PREP_WRITES,"prepared writes mismatch")
            require(self.args()==(1,1,key,0x1d),"row visibility command mismatch")
        else:require(len(self.writes)==4 and {(a,z) for a,z,_ in self.writes}==ROOT_WRITES,"root writes mismatch")
        want=bytearray(baseline)
        struct.pack_into("<I",want,0,ptr)
        struct.pack_into("<H",want,4,key)
        struct.pack_into("<I",want,0x7fc,1)
        want[0x82c]=1
        if self.prepare_rows:
            for addr,n in CLEAR_SPANS:want[addr-ROOT:addr-ROOT+n]=b'\0'*n
            struct.pack_into('<I',want,0x18,nrows)
            struct.pack_into('<I',want,8,selection if selection<nrows else 0)
        require(bytes(self.m.mem_read(ROOT,0x830))==want,"root initialization mismatch")
        return self.steps

def run(image,u,arm):
    c=Consumer(image,u,arm,prepare_rows=True)
    seen=[];counts={str(k):0 for k in sorted(KEYS)};max_steps=0
    def downstream(event,index,assignment,request,packet):
        nonlocal max_steps
        require(validate_packet(packet)==request,"upstream identity")
        seen.append((event,index,assignment))
        # Each actual mailbox is consumed in 60 synthetic contexts.
        for mode in range(10):
            for state in (0,0x31):
                for submode in (0,3,4):
                    max_steps=max(max_steps,c.run(packet,mode,state,submode))
                    counts[str(request)]+=1
        for tag in (0,0x1e,0x20,0xffff):
            c.run(struct.pack("<H",tag)+packet[2:],0,0,0)
    up=emit(image,u,arm,on_request=downstream)
    require(len(seen)==32 and all(n==480 for n in counts.values()),"coverage")
    require(all(c.selection_coverage[k]==set(range(len(c.row_values[k])+1)) for k in KEYS),"selection coverage")
    return dict(upstream_dispatch=up["valid_route_cases"],actual_mailboxes=len(seen),
                stock_consumer_root_prefix_cases=sum(counts.values()),stock_row_preparation_cases=sum(counts.values()),by_kind=counts,
                selection_coverage={str(k):len(v) for k,v in c.selection_coverage.items()},
                invalid_tag_cases=len(seen)*4,max_instructions=max_steps,
                root_descriptors={str(k):dict(address=v[0],property=v[1],rows=v[2]) for k,v in c.expected.items()},
                native_stock_consumer_prefix=True,stock_root_registry_lookup=True,
                synthetic_context=True,snapshot_copy_modeled=True,side_effect_callbacks_stubbed=len(STUBS),
                stock_row_count=True,stock_remembered_selection=True,row_visibility_run=False,
                renderer_started=False,physical_key_verified=False,physical_camera=False,
                camera_jpeg=False,firmware_modified=False,boot_authorized=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("image","dat","recipe","locator","catalog","deps","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    require(digest(a.dat)==DAT_SHA and digest(a.catalog)==CAT_SHA,"input identity")
    b=a.image.read_bytes()
    m=memory_map(b,json.loads(a.recipe.read_text()),json.loads(a.locator.read_text()))
    require(SECTION5 in m["initialized_intervals"],"section identity")
    static_check(b)
    sys.path.insert(0,str(a.deps))
    import unicorn as u
    from unicorn import arm_const
    result=run(b,u,arm_const)
    result.update(model="X100F",version="2.12",image_sha256=IMAGE_SHA,source_sha256=DAT_SHA)
    with a.out.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2);f.write("\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()

