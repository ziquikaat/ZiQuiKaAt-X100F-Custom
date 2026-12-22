import ctypes as C, json, struct, subprocess, tempfile, hashlib
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *
import sys
sys.path.insert(0,'src')
from audit_recipes import ROUTES, SHADOW, ERR, addr, seed, read_stock, Intent, convert

IMG=Path('/home/hatch/workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin')
PACK=Path('FujiOS-V4/build/catalog50.zqf')
SRC=Path('standalone')
raw=read_stock(IMG); pack=PACK.read_bytes()

class UCPU:
    def __init__(self):
        self.uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
        self.uc.mem_map(0,0x2d00000)
        self.uc.mem_write(0,bytes(raw))
        for a,b in [(0x1121000,0x1129000),(0x112f000,0x1130000),(0xfad000,0xfb2000),(0x11ac000,0x11ad000),(0x11b4000,0x11b5000),(0x11a9000,0x11aa000),(0x11bd000,0x11be000)]:
            self.uc.mem_write(a,b'\xa5'*(b-a))
        self.uc.mem_map(0x30000000,0x4000)
        self.uc.mem_map(0x40000000,0x1000)
        self.ram={}
        self.writes=[];self.hits=[];self.pending=[];self.overrides={};self.resolver=None;self.allowed=set()
        self.uc.hook_add(UC_HOOK_CODE,self.hook_code)
        self.uc.hook_add(UC_HOOK_MEM_WRITE,self.hook_write)
    def seed(self,a,v,n=1):
        self.uc.mem_write(a,v.to_bytes(n,'little'))
    def read(self,a,n):
        return int.from_bytes(self.uc.mem_read(a,n),'little')
    def hook_write(self,uc,access,address,size,value,data):
        if 0x30000000<=address<0x30004000:return
        if (address,size) not in self.allowed:
            raise RuntimeError(f'non-whitelisted write {address:x}/{size}={value:x}')
        self.writes.append((address,size,value))
    def hook_code(self,uc,address,size,data):
        if self.pending and address==self.pending[-1][0]:
            ret,prop,expected=self.pending.pop();old=uc.reg_read(UC_ARM_REG_R0)
            if self.resolver is not None:expected=self.resolver(ret-4,prop,old)
            self.hits.append((ret,prop,old,expected));uc.reg_write(UC_ARM_REG_R0,expected)
        if address==0xb510b8:
            prop=uc.reg_read(UC_ARM_REG_R0);bank=uc.reg_read(UC_ARM_REG_R1)
            if prop in self.overrides and bank==0:
                self.pending.append((uc.reg_read(UC_ARM_REG_LR),prop,self.overrides[prop]))
    def run(self,entry,args,allowed,overrides=None,resolver=None):
        self.allowed=set(allowed);self.writes=[];self.hits=[];self.pending=[]
        self.overrides=overrides or {};self.resolver=resolver
        for i,v in enumerate(args):self.uc.reg_write(UC_ARM_REG_R0+i,v)
        self.uc.reg_write(UC_ARM_REG_SP,0x30004000)
        self.uc.reg_write(UC_ARM_REG_LR,0x40000000)
        self.uc.emu_start(entry,0x40000000,count=30000)
        assert self.uc.reg_read(UC_ARM_REG_SP)==0x30004000
        assert not self.pending
        return self.uc.reg_read(UC_ARM_REG_R0)

# compile projection + native_effective
with tempfile.TemporaryDirectory() as t:
    lib=Path(t)/'projection.so'
    subprocess.run(['cc','-shared','-fPIC','-O2','-DZQ_EXTENDED_FORMAT=1',str(SRC/'recipe_core.c'),str(SRC/'x100f_recipe_projection.c'),'-I',str(SRC),'src/native_effective.c','-o',str(lib)],check=True)
    c=C.CDLL(str(lib));c.zq_validate.argtypes=[C.c_void_p,C.c_size_t];c.zqx100f_project_record.argtypes=[C.c_void_p,C.POINTER(Intent)]
    assert c.zq_validate(pack,len(pack))==0
    n=struct.unpack_from('<H',pack,8)[0]
    intents=[];records=[];names=[]
    for i in range(n):
        a=Intent();r=pack[16+96*i:16+96*(i+1)];assert c.zqx100f_project_record(r,C.byref(a))==0
        intents.append({x.property:x.storage for x in a.value[:a.count]});records.append(r);names.append(r[15:15+r[14]].decode())
    c.zqn_effective.argtypes=[C.c_void_p]+[C.c_uint32]*8;c.zqn_effective.restype=C.c_uint32
    mode=0x24
    baseline={p:0 for p in ROUTES};baseline.update({0x1af:10,0x1d7:14,0x1d8:7})
    baseline.update({p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))})
    baseline.update({p:v for p,v in intents[0].items() if p in baseline})
    live=UCPU();seed(live,mode,baseline)
    def protected(cpu):
        return (bytes(cpu.uc.mem_read(0x1122000,0x7000)),bytes(cpu.uc.mem_read(0xfad000,0x1000)))
    original=protected(live)
    offsets=sorted(set(x[1] for x in ROUTES.values())|set(range(0x40,0x48)))
    def paths(cpu,overrides,record=None):
        resolver=None if record is None else lambda site,prop,stock:c.zqn_effective(record,1,mode,0,site,prop,0,7,stock)
        log=[]
        for prop,(entry,off,_) in ROUTES.items():
            cpu.run(entry,[mode,0,0,0],[(ERR,1),(SHADOW+off,1)],overrides,resolver)
            log.extend(cpu.writes)
        wb=cpu.read(SHADOW+0x3e,1)
        cpu.run(0xc151c0,[mode,wb,0,0],[(ERR,1)]+[(SHADOW+i,1) for i in range(0x40,0x48)],overrides,resolver)
        log.extend(cpu.writes)
        return tuple(cpu.read(SHADOW+i,1) for i in offsets),log
    stock,_=paths(live,{})
    passes=0;related=[]
    for i,o in enumerate(intents):
        if 0x1d7 in o or 0x1d8 in o:related.append((i,names[i],{hex(k):v for k,v in o.items() if k in (0x1d6,0x1d7,0x1d8)}))
        reference=UCPU();seed(reference,mode,baseline|o)
        expect,trace=paths(reference,{})
        actual,actual_trace=paths(live,o,records[i])
        assert actual==expect and actual_trace==trace,(i,names[i],'mismatch')
        assert protected(live)==original,(i,'protected changed')
        assert paths(live,{})[0]==stock,(i,'disable restore fail')
        assert protected(live)==original
        passes+=1
    report=dict(engine='Unicorn',records=n,select_disable_cycles=passes,related_film_recipes=len(related),related=related,protected_unchanged=True,stock_sha=hashlib.sha256(raw).hexdigest(),pack_sha=hashlib.sha256(pack).hexdigest(),whole_refresh='NOT_EXECUTED',camera='NOT_RUN')
    Path('unicorn-results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='related'},indent=2))
    print('related',related)
