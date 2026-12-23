#!/usr/bin/env python3
"""Lead: diagnose real native open gate through its stock wrapper; no firmware modifications."""
import argparse,array,hashlib,json,sys
from collections import deque
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--image",type=Path,default=Path.home()/"workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin")
p.add_argument("--out",type=Path,default=Path("native-menu-gate-evidence"))
a=p.parse_args()
raw=a.image.read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)=="bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
sys.path.insert(0,str(Path.home()/"workspace/fujios-fj086/deps"))
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE,UC_HOOK_MEM_INVALID,UcError
from unicorn.arm_const import *
a.out.mkdir(parents=True,exist_ok=False)
enc=lambda x:json.dumps(x,sort_keys=True,separators=(",",":")).encode()
W=lambda pc:int.from_bytes(raw[pc:pc+4],"little")
WRAP,CTRL,GATE,BASE,DESC=0x1363AE4,0x1366298,0x13669DC,0x1114EC0,0xE85E94
SP,SENT=0x30004000,0x40000000
assert W(0x1363AEC)==0xeb0009e9 and W(0x13664D4)==0xeb000140
assert W(0x1366B60)==0xe593300c and W(0x1366B64)==0xe3530000
assert W(DESC+0xc)==0
def target(pc,v):
 if v>>28==15 or v&0x0e000000!=0x0a000000:return None
 t=v&0xffffff
 return pc+8+4*(t-(1<<24) if t&0x800000 else t)
# Code windows across exact observed gate and wrapper entry. Raw evidence, no assumptions.
refs={WRAP:[],GATE:[]}
w=array.array("I");w.frombytes(raw)
if sys.byteorder!="little":w.byteswap()
for i,v in enumerate(w):
 pc=4*i;dst=target(pc,v)
 if dst in refs:refs[dst].append(["BL" if v&0x1000000 else "B",hex(pc),hex(v)])
 if v in refs:refs[v].append(["pointer",hex(pc),hex(v)])
parts=[]
def emit(name,obj):
 b=enc(obj)
 if len(b)>=5800:
  assert isinstance(obj,list) and len(obj)>1,(name,len(b))
  n=len(obj)//2;emit(name+"a",obj[:n]);emit(name+"b",obj[n:]);return
 f=name+".json";(a.out/f).write_bytes(b);parts.append({"file":f,"bytes":len(b),"sha256":sha(b)})
def window(label,lo,hi):
 b=raw[max(lo,0):min(hi,len(raw))]
 return {"label":label,"start":hex(max(lo,0)),"hex":b.hex(),"sha256":sha(b)}
for k,r in refs.items():
 emit("refs-"+hex(k),r)
 emit("caller-windows-"+hex(k),[window(t+":"+pc,int(pc,16)-64,int(pc,16)+64) for t,pc,_ in r[:24]])
emit("gate-windows",[window("gate",GATE,0x1366bc0),window("gate-cont",0x1366bc0,0x1366d58),
 window("wrapper",WRAP,0x1363b10),window("1365648",0x1365648,0x1365688)])
u=Uc(UC_ARCH_ARM,UC_MODE_ARM);u.mem_map(0,(len(raw)+4095)&~4095);u.mem_write(0,raw)
u.mem_map(SP-0x4000,0x4000);u.mem_map(SENT,0x1000)
R=(UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_CPSR)
def regs():return [hex(u.reg_read(r)) for r in R]
def read32(addr):return int.from_bytes(u.mem_read(addr,4),"little")
def state():return {"desc":hex(read32(BASE)),"active":u.mem_read(BASE+0x82c,1)[0],"field18":read32(BASE+0x18)}
watch={WRAP,0x1363AEC,0x1363AF0,CTRL,0x1366418,0x13664D4,0x13664D8,0x1366528,0x1366534,0x13669CC,
 GATE,0x1366B58,0x1366B5C,0x1366B60,0x1366B64,0x1366B68,0x1366B6C,0x1366D50}
gate_trace=[];rds=[];trace=[];bad=[];tail=deque(maxlen=32);n=0;writes=0
def code(uc,pc,size,d):
 global n
 n+=1;tail.append(hex(pc))
 if pc in watch and len(trace)<32:trace.append({"pc":hex(pc),"regs":regs(),"state":state()})
 if GATE<=pc<0x1366d58:
  if len(gate_trace)<256:gate_trace.append({"pc":hex(pc),"word":hex(int.from_bytes(uc.mem_read(pc,4),"little")),"regs":regs()})
def read(uc,ac,addr,size,val,d):
 pc=u.reg_read(UC_ARM_REG_PC)
 if GATE<=pc<0x1366d58 and len(rds)<64:
  rds.append({"pc":hex(pc),"addr":hex(addr),"size":size,"data":bytes(uc.mem_read(addr,size)).hex()})
def write(uc,ac,addr,size,val,d):
 global writes
 if not SP-0x4000<=addr<=SP-size:writes+=1
def invalid(uc,ac,addr,size,val,d):
 bad.append([hex(u.reg_read(UC_ARM_REG_PC)),hex(addr),ac,size]);return False
u.hook_add(UC_HOOK_CODE,code);u.hook_add(UC_HOOK_MEM_READ,read)
u.hook_add(UC_HOOK_MEM_WRITE,write);u.hook_add(UC_HOOK_MEM_INVALID,invalid)
# Diagnostic input context as before, NOT a claimed physical event producer.
for reg,v in zip(R,(1,0xd,0,0,SP,SENT)):u.reg_write(reg,v)
err=None
try:u.emu_start(WRAP,SENT,count=200000)
except UcError as e:err=str(e)
pc=u.reg_read(UC_ARM_REG_PC)
emit("gate-executed",gate_trace);emit("gate-memory-reads",rds);emit("wrapper-checkpoints",trace)
summary={"scope":"unmodified stock wrapper/Film command-1 exploratory context; no fake success or physical key",
 "image_sha256":sha(raw),"source_sha256":sha(Path(__file__).read_bytes()),"returned":pc==SENT,
 "pc":hex(pc),"regs":regs(),"state":state(),"error":err,"invalid":bad,"instructions":n,"nonstack_writes":writes,
 "gate_trace_count":len(gate_trace),"gate_read_count":len(rds),"tail":list(tail),
 "xref_counts":{hex(k):len(v) for k,v in refs.items()},"parts":parts}
(a.out/"summary.json").write_bytes(enc(summary));print(json.dumps(summary))
