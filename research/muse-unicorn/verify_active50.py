import ctypes as C,json,struct,subprocess,tempfile
from pathlib import Path
from collections import Counter
exec(open('verify_unicorn.py').read().split("# compile projection")[0].replace("self.allowed=set(allowed)","self.allowed=set(allowed) if allowed else AllSet()").replace("count=30000","count=10000000").join(["class AllSet(set):\n def __contains__(self,x):return True\n",""]))
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
pack=Path('FujiOS-V4/build/catalog50.zqf').read_bytes()
with tempfile.TemporaryDirectory() as t:
 lib=Path(t)/'p.so';subprocess.run(['cc','-shared','-fPIC','-O2','-DZQ_EXTENDED_FORMAT=1','standalone/recipe_core.c','standalone/x100f_recipe_projection.c','-I','standalone','src/native_effective.c','-o',str(lib)],check=True)
 c=C.CDLL(str(lib));c.zq_validate.argtypes=[C.c_void_p,C.c_size_t];c.zqx100f_project_record.argtypes=[C.c_void_p,C.POINTER(Intent)]
 assert c.zq_validate(pack,len(pack))==0
 intents=[];records=[]
 for i in range(50):
  a=Intent();r=pack[16+96*i:16+96*(i+1)];assert c.zqx100f_project_record(r,C.byref(a))==0
  intents.append({x.property:x.storage for x in a.value[:a.count]});records.append(r)
 c.zqn_effective.argtypes=[C.c_void_p]+[C.c_uint32]*8;c.zqn_effective.restype=C.c_uint32
 def make(values):
  cpu=UCPU();cpu.uc.mem_map(0xfff1a000,0x1000)
  cpu.run(0x58ccc,[0,0,0,0],[]);cpu.uc.reg_write(UC_ARM_REG_SP,0x30004000);cpu.uc.emu_start(0x59228,0x59230,count=10)
  seed(cpu,0x24,values);cpu.backend=Counter();cpu.consumers=Counter()
  def hook(uc,address,size,data):
   if address in (0xb51098,0xbb6ffc,0xcd431c,0xcd42f0):cpu.backend[hex(address)]+=1
   if address in (0x14c6ae0,0x14c6b64,0x14c6b88,0x14cdb44,0xc0fc64):cpu.consumers[hex(address)]+=1
  cpu.uc.hook_add(UC_HOOK_CODE,hook);return cpu
 def run_slice(cpu,overrides=None,record=None):
  cpu.allowed={(ERR,1)}|{(SHADOW+o,1) for o in [x[1] for x in ROUTES.values()]+list(range(0x40,0x48))};cpu.writes=[];cpu.hits=[];cpu.pending=[];cpu.overrides=overrides or {}
  cpu.resolver=None if record is None else lambda site,prop,stock:c.zqn_effective(record,1,0x24,0,site,prop,0,7,stock)
  for i in range(4):cpu.uc.reg_write(UC_ARM_REG_R0+i,0)
  cpu.uc.reg_write(UC_ARM_REG_SP,0x30004000);cpu.uc.reg_write(UC_ARM_REG_LR,0x40000000)
  cpu.uc.emu_start(0x14b8ac0,0x14b8b34,count=1000000)
 def shadow(cpu):return bytes(cpu.uc.mem_read(SHADOW,0x600))
 baseline={p:0 for p in ROUTES}|{0x1af:10,0x1d7:14,0x1d8:7}|{p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))}
 stock=make(baseline);run_slice(stock);stock_shadow=shadow(stock)
 passes=0;results=[];live=make(baseline);mirror_before=bytes(live.uc.mem_read(0xfad000,0x1000))
 for i,o in enumerate(intents):
  ref=make(baseline|o);run_slice(ref);expect=shadow(ref)
  seed(live,0x24,baseline|o);run_slice(live);actual=shadow(live)
  seed(live,0x24,baseline);run_slice(live);restored=shadow(live)
  ok=actual==expect and restored==stock_shadow
  passes+=ok;results.append(dict(i=i,ok=ok,writes=len(live.writes),backend=dict(live.backend),consumers=dict(live.consumers),mirror_unchanged=bytes(live.uc.mem_read(0xfad000,0x1000))==mirror_before))
 report=dict(entry='0x14B8AC0',stop='0x14B8B34',records=50,pass_count=passes,stock_writes=len(stock.writes),results=results,camera='NOT_RUN')
 Path('14b8ac0-results.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2));print('fails',[r for r in results if not r['ok']][:5])
