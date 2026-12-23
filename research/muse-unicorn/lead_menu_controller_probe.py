#!/usr/bin/env python3
"""Read-only X100F 2.12 stock menu-controller diagnostic; no patch or hardware."""
import argparse,array,hashlib,json,sys
from collections import deque
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--image",type=Path,default=Path.home()/"workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin")
p.add_argument("--out",type=Path,default=Path("native-menu-controller-evidence"))
a=p.parse_args()
raw=a.image.read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(raw)=="bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
sys.path.insert(0,str(Path.home()/"workspace/fujios-fj086/deps"))
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_WRITE,UC_HOOK_MEM_INVALID,UcError
from unicorn.arm_const import *
a.out.mkdir(parents=True,exist_ok=False)
ENC=lambda v:json.dumps(v,sort_keys=True,separators=(",",":")).encode()
W=lambda pc:int.from_bytes(raw[pc:pc+4],"little")
CTRL,LOOK,NAV,BASE=0x1366298,0xBEC034,0x1365E2C,0x1114EC0
SP,SENT=0x30004000,0x40000000
REGS=(UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_SP,UC_ARM_REG_LR)
def br(pc,v):
    if v>>28==15 or v&0x0e000000!=0x0a000000:return None
    x=v&0xffffff
    return pc+8+4*(x-(1<<24) if x&0x800000 else x)
# New dispatcher proof was decoded by lead from exact earlier windows.
assert [W(x) for x in (CTRL+0x1c,CTRL+0x20,CTRL+0x24)]==[0xe240c001,0xe35c0054,0x979ff10c]
assert W(0x13662c4)==0x1366418 and W(0x13662c8)==0x136653c
kinds={CTRL:[],NAV:[]}
w=array.array("I");w.frombytes(raw)
if sys.byteorder!="little":w.byteswap()
for i,v in enumerate(w):
    pc=i*4;dst=br(pc,v)
    if dst in kinds:kinds[dst].append(["BL" if v&0x1000000 else "B",hex(pc),hex(v)])
    if v in kinds:kinds[v].append(["pointer",hex(pc),hex(v)])
def newcpu():
    uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    uc.mem_map(0,(len(raw)+4095)&~4095);uc.mem_write(0,raw)
    uc.mem_map(SP-0x4000,0x4000);uc.mem_map(SENT,0x1000)
    return uc
def rd(uc,reg): return uc.reg_read(reg)
def word(uc,p):return int.from_bytes(uc.mem_read(p,4),"little")
def state(uc):
    return {"descriptor":hex(word(uc,BASE)),"index08":word(uc,BASE+8),
     "window14":word(uc,BASE+0x14),"field18":word(uc,BASE+0x18),
     "active":uc.mem_read(BASE+0x82c,1)[0]}
WATCH={CTRL,LOOK,NAV,0x1366418,0x1366430,0x1366434,0x1366498,0x13664d4,
 0x13664d8,0x13664f8,0x136651c,0x1366520,0x136653c,0x1366574,
 0x13669cc,0x13661d8,0x1366200,0x136620c,0x1366f10}
def run(uc,entry,args,label):
    tail=deque(maxlen=24);calls=deque(maxlen=24);check=[];writes=[];bad=[];n=[0];wc=[0];prev=[None]
    def regs():return [hex(rd(uc,x)) for x in REGS]
    def code(u,pc,size,d):
        n[0]+=1;tail.append(hex(pc))
        old=prev[0]
        if old is not None:
            target=br(old,word(u,old))
            if target==pc and word(u,old)&0x01000000:calls.append([hex(old),hex(pc)])
        prev[0]=pc
        if pc in WATCH and len(check)<16:check.append({"pc":hex(pc),"regs":regs(),"state":state(u)})
    def write(u,ac,addr,size,value,d):
        if not SP-0x4000<=addr<=SP-size:
            wc[0]+=1
            if len(writes)<16:writes.append([hex(addr),size,hex(value & ((1<<(8*size))-1))])
    def invalid(u,ac,addr,size,value,d):
        bad.append([hex(rd(u,UC_ARM_REG_PC)),hex(addr),ac,size]);return False
    hooks=[uc.hook_add(UC_HOOK_CODE,code),uc.hook_add(UC_HOOK_MEM_WRITE,write),uc.hook_add(UC_HOOK_MEM_INVALID,invalid)]
    for reg,val in zip(REGS,(*args,SP,SENT)):uc.reg_write(reg,val)
    before=state(uc);err=None
    try:uc.emu_start(entry,SENT,count=200000)
    except UcError as e:err=str(e)
    finally:
        for h in hooks:uc.hook_del(h)
    pc=rd(uc,UC_ARM_REG_PC)
    return {"label":label,"entry":hex(entry),"args":list(args),"before":before,
     "after":state(uc),"returned":pc==SENT,"final_pc":hex(pc),"regs":regs(),
     "sp_balanced":rd(uc,UC_ARM_REG_SP)==SP,"instruction_count":n[0],
     "error":err,"invalid":bad,"last_pc":list(tail),"last_calls":list(calls),
     "checkpoints":check,"nonstack_write_count":wc[0],"first_nonstack_writes":writes}
parts=[]
def emit(name,records):
    b=ENC(records)
    if len(b)>=6000:
        if isinstance(records,dict):
            assert "checkpoints" in records
            c=records.pop("checkpoints");emit(name+"-core",records);emit(name+"-checkpoints",c);return
        assert len(records)>1
        m=len(records)//2;emit(name+"-a",records[:m]);emit(name+"-b",records[m:]);return
    f=name+".json";(a.out/f).write_bytes(b);parts.append({"file":f,"sha256":sha(b),"bytes":len(b)})
for target,refs in kinds.items():
    emit("xref-"+hex(target),refs)
    windows=[]
    for typ,pc_s,v in refs[:24]:
        pc=int(pc_s,16);lo=max(pc-40,0);hi=min(pc+40,len(raw))
        windows.append({"site":pc_s,"kind":typ,"start":hex(lo),"hex":raw[lo:hi].hex()})
    emit("callers-"+hex(target),windows)
results=[]
for kind,expected in ((0x0d,0xe85e94),(0x0c,0xe8ebfc)):
    x=run(newcpu(),LOOK,(kind,0,0,0),"LOOKUP")
    emit("lookup-"+hex(kind),x)
    ok=x["returned"] and x["sp_balanced"] and int(x["regs"][0],16)==expected
    results.append({"menu":hex(kind),"lookup_matches_descriptor":ok})
    if ok:
        # Explicit exploratory context zeros, NOT physical event producer.
        uc=newcpu();y=run(uc,CTRL,(1,kind,0,0),"COMMAND_1_OPEN_EXPLORATORY_CONTEXT")
        emit("open-"+hex(kind),y)
        results[-1].update(open_returned=y["returned"],open_pc=y["final_pc"],open_state=y["after"])
        if y["returned"] and y["sp_balanced"] and y["after"]["active"]==1:
            z=run(uc,CTRL,(2,kind,0x22,0),"COMMAND_2_CLOSE_NOT_PHYSICAL_BACK")
            emit("close-"+hex(kind),z)
            results[-1].update(close_returned=z["returned"],close_pc=z["final_pc"])
summary={"scope":"stock native controller diagnostic; exploratory command args, physical events and actual UI output not proven",
 "image_sha256":sha(raw),"source_sha256":sha(Path(__file__).read_bytes()),
 "results":results,"xref_counts":{hex(k):len(v) for k,v in kinds.items()},"parts":parts}
(a.out/"summary.json").write_bytes(ENC(summary))
print(json.dumps(summary))
