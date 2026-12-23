#!/usr/bin/env python3
"""Lead native availability + stock picker helper diagnostic on qualified Bank0 fixture."""
import argparse,hashlib,importlib.util,json,sys
from collections import deque
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--refresh-source",type=Path,default=Path("research/muse-unicorn/verify_refresh_evidence.py"))
p.add_argument("--audit-dir",type=Path,default=Path("research/muse-unicorn/lead-composition/lead-native-effective"))
p.add_argument("--out",type=Path,default=Path("native-menu-availability-evidence"))
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
enc=lambda x:json.dumps(x,sort_keys=True,separators=(",",":")).encode()
assert sha(a.refresh_source.read_bytes())=="bd98f1c25b59286130b8211c1bcb30167cd84eed173b6d8d7bf13bdc4b394826"
sys.path.insert(0,str(a.audit_dir.resolve()))
spec=importlib.util.spec_from_file_location("rf",a.refresh_source.resolve())
rf=importlib.util.module_from_spec(spec);sys.modules["rf"]=rf;spec.loader.exec_module(rf)
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_WRITE,UcError
from unicorn.arm_const import *
assert sha(rf.raw)=="bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
assert sha(rf.pack)=="9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269"
intents=[v for _,v in rf.load_intents()]
props=set(rf.ROUTES)|{0x1af,0x1d7,0x1d8}|set(range(0x1f3,0x1ff))|set(range(0x200,0x20c))|set().union(*(set(i) for i in intents))
assert len(intents)==50 and len(props)==36
state1={k:9 if 0x1f3<=k<=0x1fe or 0x200<=k<=0x20b else 0 for k in props}
state1.update({0x1af:10,0x1d7:14,0x1d8:7});state1.update(intents[0])
cpu=rf.CPU(state1);u=cpu.uc
baseline=cpu.run_full(light=True)
base_ok=baseline["completed"] and baseline["sp_restored"] and not baseline["invalid_accesses"] and baseline["final_pc"]==hex(rf.SENTINEL)
base_doc={k:baseline[k] for k in ("completed","sp_restored","final_pc","final_r0_r3","invalid_accesses")}
base_doc["readback_equals_recipe1"]=cpu.readback()==state1
(a.out/"baseline.json").write_bytes(enc(base_doc))
assert base_ok and base_doc["readback_equals_recipe1"],base_doc
W=lambda pc:int.from_bytes(rf.raw[pc:pc+4],"little")
HELP,AV,BASE,OUT=0x14AC8DC,0x14CA15C,0x1114EC0,0x41000000
assert W(0x14AC904)==0xebfadc76 and W(0x14AC920)==0xebfadc6f
assert W(0x1366A98)==0xeb058daf and W(0x1366B10)==0x9a00007e
u.mem_map(OUT,0x1000);u.mem_write(OUT,b"\xA5"*16)
RG=(UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_SP,UC_ARM_REG_LR)
def rr(k):return u.reg_read(k)
def regs():return [hex(rr(k)) for k in RG]
def rd(p,n=4):return int.from_bytes(u.mem_read(p,n),"little")
def menu():
 return {"active":rd(BASE+0x82c,1),"desc":hex(rd(BASE)),"index":rd(BASE+8),
         "window":rd(BASE+0x14),"field18":rd(BASE+0x18),"flags_first9":list(u.mem_read(BASE+0x20,9))}
rows=[];current=None;pending={};check=[];tail=deque(maxlen=24);writes=[];nw=0;cnt=0
WATCH={HELP,0x14AC904,0x14AC908,0x14AC920,0x14AC924,0x14AC930,0x14AC938,0x14AC94C,0x14AC950,0x1366418,0x13664D8,0x1366B10,0x1366B54,0x1366B88,0x1366D10,0x1366D50,0x136651C,0x1366520,0x1366534}
def code(uc,pc,size,d):
 global cnt,current
 cnt+=1;tail.append(hex(pc))
 if pc==AV and rr(UC_ARM_REG_LR)==0x1366A9C:
  current={"property":hex(rr(UC_ARM_REG_R0)),"option":hex(rr(UC_ARM_REG_R1)),"getters":[]}
  rows.append(current);pending.clear()
 if current is not None:
  if pc in pending:
   pending.pop(pc)["return"]=hex(rr(UC_ARM_REG_R0))
  if pc==0xB510B8 and len(current["getters"])<24:
   item={"property":hex(rr(UC_ARM_REG_R0)),"caller_lr":hex(rr(UC_ARM_REG_LR))}
   current["getters"].append(item);pending[rr(UC_ARM_REG_LR)]=item
  if pc==0x1366A9C:
   current["availability"]=rr(UC_ARM_REG_R0);current=None;pending.clear()
 if pc in WATCH and len(check)<32:check.append({"pc":hex(pc),"regs":regs(),"menu":menu()})
def write(uc,ac,addr,size,val,d):
 global nw
 if not rf.STACK_TOP-0x4000<=addr<=rf.STACK_TOP-size:
  nw+=1
  if len(writes)<24:writes.append([hex(addr),size,hex(val & ((1<<(8*size))-1))])
hk=[u.hook_add(UC_HOOK_CODE,code),u.hook_add(UC_HOOK_MEM_WRITE,write)]
before=menu();cpu.invalid=[]
for r,v in zip(RG,(0xd,4,OUT,OUT+4,rf.STACK_TOP,rf.SENTINEL)):u.reg_write(r,v)
cpu.stop_at=rf.SENTINEL;err=None
try:u.emu_start(HELP,rf.SENTINEL,count=2000000)
except UcError as e:err=str(e)
finally:
 cpu.stop_at=None
 for h in hk:u.hook_del(h)
pc=rr(UC_ARM_REG_PC);after=menu()
summary={"scope":"qualified Bank0 host fixture, actual stock helper action 4, NOT physical key/OK/BACK or framebuffer",
 "image_sha256":sha(rf.raw),"pack_sha256":sha(rf.pack),"source_sha256":sha(Path(__file__).read_bytes()),
 "returned":pc==rf.SENTINEL,"final_pc":hex(pc),"regs":regs(),"before":before,"after":after,
 "error":err,"invalid":cpu.invalid,"instructions":cnt,"nonstack_writes":nw,"first_nonstack_writes":writes,
 "lab_output":bytes(u.mem_read(OUT,16)).hex(),"tail":list(tail),"rows":[{k:v for k,v in r.items() if k!="getters"} for r in rows]}
parts=[]
def emit(name,obj):
 b=enc(obj)
 if len(b)>=5800:
  assert isinstance(obj,list) and len(obj)>1
  n=len(obj)//2;emit(name+"a",obj[:n]);emit(name+"b",obj[n:]);return
 f=name+".json";(a.out/f).write_bytes(b);parts.append({"file":f,"bytes":len(b),"sha256":sha(b)})
emit("availability-getters",rows);emit("actual-checkpoints",check)
summary["parts"]=parts+ [{"file":"baseline.json","bytes":len(enc(base_doc)),"sha256":sha(enc(base_doc))}]
(a.out/"summary.json").write_bytes(enc(summary));print(json.dumps(summary))
