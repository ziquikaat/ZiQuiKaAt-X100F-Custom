#!/usr/bin/env python3
"""Host controller command session: real native open/gate/ordinal/window/active clear with explicit private adapters; genuine Bank0 + full refresh."""
import argparse,hashlib,importlib.util,json,struct,sys,os,time,gc
from pathlib import Path
from collections import deque
p=argparse.ArgumentParser()
p.add_argument("--refresh-source",type=Path,default=Path("research/muse-unicorn/verify_refresh_evidence.py"))
p.add_argument("--audit-dir",type=Path,default=Path("research/muse-unicorn/lead-composition/lead-native-effective"))
p.add_argument("--out",type=Path,default=Path("private50-native-controller-session-evidence"))
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
enc=lambda o:json.dumps(o,sort_keys=True,separators=(",",":")).encode()
started=time.monotonic()
def pulse(stage,**data):
 event=dict(stage=stage,elapsed_s=round(time.monotonic()-started,3),pid=os.getpid(),**data)
 line=enc(event)
 # Durable progress is diagnostic only. It never sets verdict or native outputs.
 with (a.out/"journal.jsonl").open("ab") as f:
  f.write(line+b"\n");f.flush();os.fsync(f.fileno())
 temp=a.out/"status.tmp"
 with temp.open("wb") as f:
  f.write(line);f.flush();os.fsync(f.fileno())
 os.replace(temp,a.out/"status.json")
 print(line.decode(),flush=True)
pulse("START",source_sha256=sha(Path(__file__).read_bytes()))

assert sha(a.refresh_source.read_bytes())=="bd98f1c25b59286130b8211c1bcb30167cd84eed173b6d8d7bf13bdc4b394826"
sys.path.insert(0,str(a.audit_dir.resolve()))
spec=importlib.util.spec_from_file_location("rf",a.refresh_source.resolve())
rf=importlib.util.module_from_spec(spec);sys.modules["rf"]=rf;spec.loader.exec_module(rf)
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ,UcError
from unicorn.arm_const import *
assert sha(rf.raw)=="bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358"
assert sha(rf.pack)=="9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269"
intents=rf.load_intents()
props=set(rf.ROUTES)|{0x1af,0x1d7,0x1d8}|set(range(0x1f3,0x1ff))|set(range(0x200,0x20c))|set().union(*(set(i) for _,i in intents))
assert len(intents)==50 and len(props)==36
state={k:9 if 0x1f3<=k<=0x1fe or 0x200<=k<=0x20b else 0 for k in props}
state.update({0x1af:10,0x1d7:14,0x1d8:7});defaults=dict(state);state.update(intents[0][1])
if 0x14b8b38 not in rf.CHECKPOINTS:rf.CHECKPOINTS.append(0x14b8b38)
cpu=rf.CPU(state);u=cpu.uc
pulse("BASELINE_START")
base=cpu.run_full(light=True)
assert base["completed"] and base["sp_restored"] and not base["invalid_accesses"] and cpu.readback()==state
pulse("BASELINE_DONE",pc=base["final_pc"],sp=base["final_sp"])
B,D,DR=0x1114ec0,0xe85e94,0xe8ebfc
COUNT,NAV,WRAP=0x136557c,0x1365e2c,0x1363ae4
TAIL,EPILOGUE=0x13661dc,0x1366290
CTRL_EXIT=0x13669cc
LOOKUP,AVAIL,CURRENT=0xbec034,0x14ca15c,0x14c8348
OPEN_TAIL,CLOSE_TAIL,CLOSE_NATIVE_CLEAR=0x13664e0,0x1366564,0x1366570
for pc,word in {0x13661d8:0xe5830014,TAIL:0xe1a00006,0x13661ec:0xeb058c15,EPILOGUE:0xe24bd020,EPILOGUE+4:0xe8bd8ff0,0x136642c:0xebe21700,0x1366430:0xe5840000,0x1366a98:0xeb058daf,0x1366ba4:0xeb0585e7,0x13664d8:0xe3500001,0x13664dc:0x1a000011,OPEN_TAIL:0xe3044ec0,0x1366524:0x0a000128,CLOSE_TAIL:0xeb058b37,CLOSE_NATIVE_CLEAR:0xe3a03000,0x1366574:0xe5c4382c,0x1366578:0xe3a00001,0x136657c:0xea000112}.items():
 assert int.from_bytes(rf.raw[pc:pc+4],"little")==word,(hex(pc),hex(word))
LAB,CLONE,ROWS,FLAGS=0x41000000,0x41000100,0x41001000,0x41002000
R=(UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)
rr=u.reg_read
def mb(x,n):return bytes(u.mem_read(x,n))
def rd(x,n=4):return int.from_bytes(mb(x,n),"little")
def w(x,v):u.mem_write(x,struct.pack("<I",v))
def menu():return dict(active=rd(B+0x82c,1),desc=hex(rd(B)),index=rd(B+8),window=rd(B+0x14),count=rd(B+0x18),available=rd(B+0x1c))
def rows(d):
 q=rd(d+0x10)
 for i in range(65):
  if rd(q+8*i)==0x7ffffffe:return q,i,mb(q,8*(i+1))
 raise RuntimeError("stock sentinel not found")
fp,fn,fr=rows(D);dp,dn,dr=rows(DR)
stock={D:mb(D,24),DR:mb(DR,24),fp:fr,dp:dr}
u.mem_map(LAB,0x3000);u.mem_write(LAB,b"\xa5"*0x3000)
parts=[]
def emit(n,o):
 b=enc(o)
 if len(b)>=5800:
  assert isinstance(o,list) and len(o)>1,(n,len(b))
  i=len(o)//2;emit(n+"a",o[:i]);emit(n+"b",o[i:]);return
 f=n+".json";(a.out/f).write_bytes(b);parts.append(dict(file=f,bytes=len(b),sha256=sha(b)))
def window(lo,hi):
 b=bytes(rf.raw[lo:hi]);return dict(start=hex(lo),end=hex(hi),hex=b.hex(),sha256=sha(b))
emit("windows",[window(COUNT,0x1365648),window(NAV,NAV+0x200),window(0x1366580,0x136659c),window(0x13661d0,0x1366220),window(EPILOGUE,EPILOGUE+8),window(0x1366418,0x1366588),window(0x13669dc,0x1366d58)])
emit("stock-layout",dict(film=fr.hex(),film_ptr=hex(fp),dr=dr.hex(),dr_ptr=hex(dp),descriptors={hex(k):v.hex() for k,v in stock.items() if k in (D,DR)}))
trace=[];entries=[];pending={};tail=deque(maxlen=24);guard=[];phase="stock";step=""
intents_out=[];native_menu_writes=[];before_call=None
lifecycle=[];wanted_index=None
forbidden={rf.SETTER,rf.GETTER,0x14ca15c,0x14c9248,0x14c8348,0xb520fc,0xb52148}
def halt(uc,kind,**data):
 guard.append(dict(kind=kind,pc=hex(rr(UC_ARM_REG_PC)),**data));uc.emu_stop()
def code(uc,pc,size,data):
 tail.append(hex(pc))
 if phase=="private":
  m=menu();lr=rr(UC_ARM_REG_LR);args=[rr(r) for r in R]
  is_open=step.startswith("private-open-")
  is_close=step.startswith("private-close-")
  # Three explicit lab providers, scoped to command session AND exact caller.
  # No changes to global request 0D, stock registry or shared consumers.
  if pc==LOOKUP and is_open and lr==0x1366430:
   if args[0]!=0xd or m["active"]!=1 or wanted_index is None:
    halt(uc,"private_descriptor_lookup_contract",menu=m,args=args);return
   lifecycle.append(dict(step=step,event="private_descriptor_provider",pc=hex(pc),lr=hex(lr),menu=m,args=args,descriptor=hex(CLONE)))
   uc.reg_write(UC_ARM_REG_R0,CLONE);uc.reg_write(UC_ARM_REG_PC,lr);return
  if pc==AVAIL and is_open and lr==0x1366a9c:
   i=args[1]-0x100
   if m["desc"]!=hex(CLONE) or m["active"]!=1 or args[0]!=0x1d6 or not 0<=i<50 or rd(ROWS+8*i)!=args[1]:
    halt(uc,"private_availability_contract",menu=m,args=args);return
   # All 50 owner records already validated by load_intents. This is a NEW
   # private eligibility provider, not a fabricated stock availability result.
   lifecycle.append(dict(step=step,event="private_availability_provider",pc=hex(pc),lr=hex(lr),index=i,id=i+1,args=args,availability=0))
   uc.reg_write(UC_ARM_REG_R0,0);uc.reg_write(UC_ARM_REG_PC,lr);return
  if pc==CURRENT and is_open and lr==0x1366ba8:
   if m["desc"]!=hex(CLONE) or m["active"]!=1 or args!=[1,1,0xd,0x1d6] or not 0<=wanted_index<50:
    halt(uc,"private_current_token_contract",menu=m,args=args);return
   token=rd(ROWS+8*wanted_index)
   if token!=0x100+wanted_index:halt(uc,"private_current_token_mismatch",token=token);return
   lifecycle.append(dict(step=step,event="private_current_token_provider",pc=hex(pc),lr=hex(lr),index=wanted_index,args=args,token=token))
   uc.reg_write(UC_ARM_REG_R0,token);uc.reg_write(UC_ARM_REG_PC,lr);return
  if pc==OPEN_TAIL and is_open:
   # Native descriptor install, count, gate flag writes and selected index/window
   # already executed. Suppress ONLY the stock Film notify/render-open tail.
   win=m["window"];i=m["index"]
   if args[0]!=1 or m["desc"]!=hex(CLONE) or m["active"]!=1 or m["count"]!=50 or m["available"]!=50 or i!=wanted_index or not 0<=win<=i<win+rd(CLONE+4) or mb(B+0x20,50)!=b"\0"*50:
    halt(uc,"private_open_tail_contract",menu=m,args=args,flags=list(mb(B+0x20,50)));return
   lifecycle.append(dict(step=step,event="private_open_tail",pc=hex(pc),menu=m,native_gate_return=args[0],native_writes=list(native_menu_writes),stock_renderer="SUPPRESSED_NOT_PROVEN"))
   uc.reg_write(UC_ARM_REG_R0,1);uc.reg_write(UC_ARM_REG_PC,CTRL_EXIT);return
  if pc==CLOSE_TAIL and is_close:
   # Actual command2 validation ran. Skip stock property/cache tail, then
   # execute native clear-active store + native success path and epilogue.
   if m["desc"]!=hex(CLONE) or m["active"]!=1 or args[0]!=2 or args[3]!=0x1d6:
    halt(uc,"private_close_tail_contract",menu=m,args=args);return
   lifecycle.append(dict(step=step,event="private_close_tail",pc=hex(pc),menu=m,args=args,continuation=hex(CLOSE_NATIVE_CLEAR)))
   uc.reg_write(UC_ARM_REG_PC,CLOSE_NATIVE_CLEAR);return
  if pc in forbidden or pc==LOOKUP:
   halt(uc,"stock_property_or_lookup",args=args,lr=hex(lr));return
 if phase=="private" and pc==TAIL:
  m=menu();i=m["index"];win=m["window"];cmd=rr(UC_ARM_REG_R6)
  # New explicit private callback: consume the native constructed selection.
  # Never call/return from the stock Film property or global cache tail.
  if not (m["active"]==1 and m["desc"]==hex(CLONE) and m["count"]==m["available"]==50 and cmd in (4,5) and 0<=i<50 and 0<=win<=i<win+rd(CLONE+4) and any(z["offset"]==0x14 and z["value"]==win for z in native_menu_writes)):
   halt(uc,"private_adapter_precondition",menu=m,command=cmd,writes=list(native_menu_writes));return
  if i!=before_call["index"] and not any(z["offset"]==8 and z["value"]==i for z in native_menu_writes):
   halt(uc,"private_adapter_no_native_index_write",menu=m,writes=list(native_menu_writes));return
  if rd(ROWS+8*i)!=0x100+i:halt(uc,"private_token_mismatch",index=i,token=hex(rd(ROWS+8*i)));return
  intents_out.append(dict(step=step,pc=hex(pc),native_index=i,native_window=win,command=cmd,recipe_id=i+1,private_token=hex(rd(ROWS+8*i)),native_writes=list(native_menu_writes),return_contract="new lab adapter accepts ordinal; native epilogue; no stock tail"))
  uc.reg_write(UC_ARM_REG_R0,1);uc.reg_write(UC_ARM_REG_PC,EPILOGUE);return
 if pc in pending:
  e=pending.pop(pc);e["return_r0"]=rr(R[0]);e["after"]=menu()
 if pc in (COUNT,NAV):
  e=dict(step=step,fn=hex(pc),args=[rr(r) for r in R],lr=hex(rr(UC_ARM_REG_LR)),before=menu())
  entries.append(e);pending[rr(UC_ARM_REG_LR)]=e
def write(uc,ac,addr,size,val,data):
 if phase!="private":return
 if rf.STACK_TOP-0x4000<=addr and addr+size<=rf.STACK_TOP:return
 if B<=addr and addr+size<=B+0x830:
  if (addr-B in (0,8,0x14,0x18,0x1c) and size==4) or (addr-B==0x82c and size==1):native_menu_writes.append(dict(offset=addr-B,value=val & ((1<<(size*8))-1),pc=hex(rr(UC_ARM_REG_PC))))
  return
 if rr(UC_ARM_REG_PC) in {11868288, 11868292, 11868296, 11868424, 11868300, 11868304, 11868308, 11868436, 11868336, 11868468, 11868540, 11868356, 11868484, 11868500, 11868380, 11868252, 11868508, 11868260, 11868516, 11868268, 11868276, 11868404, 11868532, 11868280, 11868284} and size in (1,2,4):return
 halt(uc,"outside_menu_write",addr=hex(addr),size=size)
def read(uc,ac,addr,size,val,data):
 if phase!="private":return
 if any(addr<k+len(v) and addr+size>k for k,v in stock.items()):
  halt(uc,"stock_row_descriptor_read",addr=hex(addr),size=size)
hs=[]
def attach_nav_hooks():
 assert not hs
 hs.extend([u.hook_add(UC_HOOK_CODE,code),u.hook_add(UC_HOOK_MEM_WRITE,write),u.hook_add(UC_HOOK_MEM_READ,read)])
def detach_nav_hooks():
 while hs:u.hook_del(hs.pop())
attach_nav_hooks()
def call(label,entry,args):
 global step,before_call
 step=label;pending.clear();tail.clear();guard.clear();native_menu_writes.clear();cpu.invalid=[]
 for r in range(13):u.reg_write(UC_ARM_REG_R0+r,0)
 for r,v in zip(R,args):u.reg_write(r,v)
 u.reg_write(UC_ARM_REG_SP,rf.STACK_TOP);u.reg_write(UC_ARM_REG_LR,rf.SENTINEL)
 before=menu();before_call=before;cpu.stop_at=rf.SENTINEL;err=None
 try:u.emu_start(entry,rf.SENTINEL,count=1500000)
 except UcError as e:err=str(e)
 finally:cpu.stop_at=None
 ok=err is None and not cpu.invalid and not guard and rr(UC_ARM_REG_PC)==rf.SENTINEL and rr(UC_ARM_REG_SP)==rf.STACK_TOP
 o=dict(step=label,entry=hex(entry),args=[hex(v) for v in args],before=before,after=menu(),r0=rr(R[0]),pc=hex(rr(UC_ARM_REG_PC)),sp=hex(rr(UC_ARM_REG_SP)),ok=ok,invalid=list(cpu.invalid),guard=list(guard),error=err,native_menu_writes=list(native_menu_writes) if phase=="private" else [])
 if not ok:o["tail"]=list(tail)
 trace.append(o);pulse("NATIVE_CALL_DONE",call=o);return o
verdict="PARTIAL_private_native_controller_session";reason=None;selected=[];counts={};initial=None;property_before=None;isolated=None;lab_before=None;layout=None
engine=[];terminals=[];ok_id=None;back_restored=False;committed=None
def raw_bank():
 return (mb(rf.BODY,rf.BODY_LEN),mb(rf.BACKING,0x1666),bytes(cpu.read(rf.SHADOW+x) for x in rf.OFFSETS))
def snap():
 return (cpu.readback(),raw_bank())
def digest_bank():
 return sha(b"".join(raw_bank()))
def read_session():
 return (menu(),mb(B+0x20,50))
def qualified(z):
 cp=z["checkpoints"]
 return (z["completed"] and z["final_pc"]==hex(rf.SENTINEL) and z["sp_restored"] and not z["invalid_accesses"]
  and all(hex(k) in cp for k in (0x14b8b34,0xc161d8,0x14b8b38)) and int(cp["0xc161d8"]["r0_r3"][0],16)==0)
def apply(label,id,restore=None):
 # This is a new host adapter operation after native navigation returned.
 # No nested emulation in the native tail hook. Genuine Bank0 setters receive
 # ONLY projected real stock values, never private row tokens.
 global phase
 assert 1<=id<=50
 phase="engine"
 # Remove only our private-navigation code/read/write hooks during legitimate
 # recipe engine activity. rf.CPU checkpoint, invalid, write and sentinel hooks remain.
 detach_nav_hooks()
 pulse("ENGINE_BEGIN",label=label,id=id,native_menu=menu())
 target=defaults|intents[id-1][1] if restore is None else restore[0]
 prior=cpu.readback();prior_raw=raw_bank();prior_menu=read_session()
 event=dict(label=label,id=id,native_menu_before=prior_menu[0],desired_sha256=sha(enc(target)))
 engine.append(event)
 try:
  tx=cpu.transact(target);event["transactions"]=tx
  pulse("BANK0_TRANSACTION_DONE",label=label,id=id,transactions=tx)
  z=cpu.run_full(light=True);event["refresh"]=dict(completed=z["completed"],error=z["error"],final_pc=z["final_pc"],final_sp=z["final_sp"],sp_restored=z["sp_restored"],invalid=z["invalid_accesses"],checkpoint_pcs=list(z["checkpoints"]),callee_r0=z["checkpoints"].get("0xc161d8",{}).get("r0_r3",[None])[0])
  pulse("ACTUAL_REFRESH_DONE",label=label,id=id,refresh=event["refresh"])
  assert qualified(z),(label,"full-refresh boundary",event["refresh"])
  pulse("REFERENCE_BEGIN",label=label,id=id)
  ref=rf.CPU(target);rz=ref.run_full(light=True);actual=cpu.readback();actual_raw=raw_bank()
  exact=(qualified(rz) and actual==target==ref.readback() and all(z[k]==rz[k] for k in ("final_active","final_shadow","final_body_sha256","final_backing_sha256")))
  expected=bytearray(prior_raw[1])
  for k,v in target.items():expected[rf.addr(k)-rf.BODY]=v
  changed={int(x["property"],16) for x in tx}
  unrelated=actual_raw[1]==bytes(expected) and changed=={k for k,v in target.items() if prior[k]!=v}
  event.update(reference_exact=exact,unrelated_backing_unchanged=unrelated,readback_sha256=sha(enc(actual)),body_sha256=sha(actual_raw[0]),backing_sha256=sha(actual_raw[1]),shadow_sha256=sha(actual_raw[2]),ref_body_sha256=rz["final_body_sha256"],ref_backing_sha256=rz["final_backing_sha256"],native_menu_after=menu(),menu_preserved=read_session()==prior_menu,private_lab_unchanged=mb(LAB,0x3000)==lab_before,stock_desc_rows_unchanged=all(mb(k,len(v))==v for k,v in stock.items()))
  pulse("ENGINE_EVENT_EVIDENCE",event=event)
  assert exact and unrelated and event["menu_preserved"] and event["private_lab_unchanged"] and event["stock_desc_rows_unchanged"],(label,event)
  if restore is not None:assert snap()==restore,"BACK snapshot mismatch"
  pulse("ENGINE_EVENT_QUALIFIED",label=label,id=id,qualified_count=sum(e.get("reference_exact",False) and e.get("menu_preserved",False) for e in engine))
  del ref;gc.collect()
 finally:
  phase="private"
  attach_nav_hooks()
def open_session(index,label):
 global wanted_index,phase
 assert menu()["active"]==0 and 0<=index<50
 phase="private";wanted_index=index
 bank_before=digest_bank();start_events=len(lifecycle)
 o=call(label,WRAP,(1,0xd,0,0))
 ev=lifecycle[start_events:];offers=[x["id"] for x in ev if x["event"]=="private_availability_provider"]
 assert o["ok"] and o["r0"]==1 and o["after"]["active"]==1 and o["after"]["desc"]==hex(CLONE) and o["after"]["index"]==index and o["after"]["count"]==50 and o["after"]["available"]==50,o
 assert offers==list(range(1,51)) and sum(x["event"]=="private_descriptor_provider" for x in ev)==1 and sum(x["event"]=="private_current_token_provider" for x in ev)==1 and sum(x["event"]=="private_open_tail" for x in ev)==1,("private open providers",ev[-4:])
 count_entries=[e for e in entries if e["step"]==label and e["fn"]==hex(COUNT) and e["args"][1:3]==[CLONE,B+0x20]]
 for mode in (0x43,0x44):
  z=[e["return_r0"] for e in count_entries if e["args"][0]==mode and "return_r0" in e]
  assert z and z[-1]==50,(label,mode,z);counts[hex(mode)]=z[-1]
 assert digest_bank()==bank_before and any(x["offset"]==0x82c and x["value"]==1 for x in o["native_menu_writes"]),o
 pulse("PRIVATE_NATIVE_OPEN_QUALIFIED",label=label,index=index,window=o["after"]["window"])
 wanted_index=None
 return o
def close_session(label):
 global phase
 phase="private";bank_before=digest_bank();idx=menu()["index"]
 o=call(label,WRAP,(2,0xd,0x25,0))
 assert o["ok"] and o["r0"]==1 and o["after"]["active"]==0 and o["after"]["index"]==idx and digest_bank()==bank_before,o
 assert any(x["offset"]==0x82c and x["value"]==0 and x["pc"]==hex(0x1366574) for x in o["native_menu_writes"]),o
 assert any(x["step"]==label and x["event"]=="private_close_tail" for x in lifecycle),o
 pulse("PRIVATE_NATIVE_CLOSE_QUALIFIED",label=label,index=idx)
 return o
def nav_apply(cmd,expected,label):
 bank_before=digest_bank();n=len(intents_out)
 o=call(label,WRAP,(cmd,0xd,1,0))
 assert o["ok"] and o["r0"]==1 and o["after"]["index"]==expected,o
 assert len(intents_out)==n+1 and intents_out[-1]["step"]==label and intents_out[-1]["recipe_id"]==expected+1,o
 assert o["after"]["count"]==50 and o["after"]["desc"]==hex(CLONE) and 0<=o["after"]["window"]<=expected<o["after"]["window"]+rd(CLONE+4),o
 assert digest_bank()==bank_before,("native nav modified Bank0 before private engine",o)
 selected.append(expected)
 apply(label,intents_out[-1]["recipe_id"])

try:
 o=call("stock-open",WRAP,(1,0xd,0,0));assert o["ok"] and o["r0"]==1 and o["after"]["active"]==1 and o["after"]["count"]==9,o
 for cmd in (4,5):
  o=call("stock-action"+str(cmd),WRAP,(cmd,0xd,1,0));assert o["ok"] and o["r0"]==1,o
 o=call("stock-close",WRAP,(2,0xd,0x25,0));assert o["ok"] and o["after"]["active"]==0,o
 cr={e["args"][0]:e for e in entries if e["fn"]==hex(COUNT) and e["args"][1:3]==[D,B+0x20] and e.get("return_r0")==9}
 nr={i:next((e for e in entries if e["fn"]==hex(NAV) and e["step"]=="stock-action"+str(i)),None) for i in (4,5)}
 assert cr and all(nr.values()),"actual COUNT or NAV ABI not witnessed"
 # Private clone: distinct opaque lab tokens, stock row stride and sentinel.
 # Tokens are NOT film option values. Guard ALL stock property paths; the
 # exact private post-index tail adapter is the only new selection consumer.
 rb=b"".join(struct.pack("<I",0x100+i)+fr[8*(i%fn)+4:8*(i%fn+1)] for i in range(50))+fr[-8:]
 db=bytearray(stock[D]);struct.pack_into("<I",db,0x10,ROWS)
 u.mem_write(CLONE,bytes(db));u.mem_write(ROWS,rb)
 layout=dict(desc=db.hex(),rows=rb.hex(),sentinel=fr[-8:].hex(),nominal_unchanged=rd(CLONE+4),identity="ordinal+1; distinct lab-only opaque tokens 0x100..0x131",private_provider_availability="validated pack -> available=0 at exact native gate caller; native flags not seeded")
 lab_before=mb(LAB,0x3000);property_before=cpu.readback();phase="private"
 # NO direct count fixture writes or manually seeded private singleton. Actual
 # command1 now installs descriptor, derives count/flags/index/window natively.
 initial=open_session(0,"private-open-initial")["after"];selected=[0]
 apply("initial-private-session",1)
 for i in range(1,50):
  nav_apply(4,i,"down-%02d"%i)
 assert set(selected)==set(range(50)) and len(engine)==50
 # OK is host session policy: retain actual Bank0 snapshot, no extra stock tail.
 phase="engine";committed=snap();retained_window=rd(B+0x14);ok_id=rd(B+8)+1
 assert ok_id==50 and committed[0]==defaults|intents[49][1]
 close_session("private-close-ok")
 phase="engine";assert snap()==committed
 terminals.append(dict(event="OK_HOST_POLICY_NATIVE_CLOSE",id=ok_id,active=rd(B+0x82c,1),snapshot_sha256=digest_bank(),retained=True));pulse("OK_POLICY",terminal=terminals[-1])
 # Reopen using actual command1 and private current-token provider.
 open_session(49,"private-open-retained")
 nav_apply(5,48,"reopen-up-48");nav_apply(5,47,"reopen-up-47")
 phase="engine";assert snap()!=committed
 # BACK actual Bank0 transaction+full refresh to entry snapshot, then host close.
 apply("back-restore",50,restore=committed)
 phase="engine";back_restored=snap()==committed
 assert back_restored
 close_session("private-close-back")
 phase="engine";assert snap()==committed
 terminals.append(dict(event="BACK_HOST_POLICY_NATIVE_CLOSE",id=50,active=rd(B+0x82c,1),snapshot_sha256=digest_bank(),restored=back_restored));pulse("BACK_POLICY",terminal=terminals[-1])
 assert len(engine)==53 and all(x["reference_exact"] and x["menu_preserved"] for x in engine)
 assert sum(x["event"]=="private_open_tail" for x in lifecycle)==2 and sum(x["event"]=="private_close_tail" for x in lifecycle)==2
 verdict="HOST_PRIVATE_CONTROLLER_NAV_ENGINE_SESSION_PASS"
except (AssertionError,RuntimeError,UcError) as e:reason=str(e)[:1200];pulse("CONTROLLED_PARTIAL",reason=reason)
finally:
 detach_nav_hooks()
 if property_before is not None:
  isolated=dict(expected_final_properties=committed is not None and cpu.readback()==committed[0],stock_desc_rows=all(mb(k,len(v))==v for k,v in stock.items()),private_data_canaries=mb(LAB,0x3000)==lab_before)
  if committed is None:isolated.pop("expected_final_properties")
  if not all(isolated.values()):verdict="FAIL_private_isolation"
 emit("calls",trace);emit("native-entries",entries);emit("private-tail-intents",intents_out);emit("private-lifecycle-adapters",lifecycle);emit("engine-events",engine);emit("terminals",terminals)
 if layout:emit("private-layout",layout)
 emit("ordinal-owner-map",[{ "index":i,"id":i+1,"name":name} for i,(name,_) in enumerate(intents)])
 summary=dict(verdict=verdict,reason=reason,scope="actual native command1/gate/navigation/command2 active-clear, explicit lab-only descriptor/availability/current/notification adapters, genuine Bank0/full refresh; host OK/BACK policy, private physical Fn3, stock renderer, framebuffer, JPEG and firmware patch NOT_PROVEN",image_sha256=sha(rf.raw),pack_sha256=sha(rf.pack),source_sha256=sha(Path(__file__).read_bytes()),stock_film_rows=fn,stock_dr_rows=dn,native_counts=counts,initial=initial,selected_indices=sorted(set(selected)),adapter_intent_ids=sorted({e["recipe_id"] for e in intents_out}),adapter_intent_events=len(intents_out),private_native_open_count=sum(x["event"]=="private_open_tail" for x in lifecycle),private_native_close_count=sum(x["event"]=="private_close_tail" for x in lifecycle),private_availability_events=sum(x["event"]=="private_availability_provider" for x in lifecycle),engine_events=len(engine),engine_reference_matches=sum(e.get("reference_exact",False) for e in engine),full_refresh_events=sum(e.get("refresh",{}).get("completed",False) for e in engine),native_transactions=sum(len(e.get("transactions",[])) for e in engine),ok_id=ok_id,back_restored=back_restored,isolation=isolated,parts=parts)
 (a.out/"summary.json").write_bytes(enc(summary));pulse("FINAL",verdict=verdict,summary_sha256=sha(enc(summary)),engine_events=len(engine));print(json.dumps(summary),flush=True)