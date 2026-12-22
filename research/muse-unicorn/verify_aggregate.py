import ctypes as C,json,struct,subprocess,tempfile,hashlib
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
 def make():
  cpu=UCPU();cpu.uc.mem_map(0xfff1a000,0x1000)
  cpu.run(0x58ccc,[0,0,0,0],[]);cpu.uc.reg_write(UC_ARM_REG_SP,0x30004000);cpu.uc.emu_start(0x59228,0x59230,count=10)
  baseline={p:0 for p in ROUTES};baseline.update({0x1af:10,0x1d7:14,0x1d8:7})
  baseline.update({p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))})
  seed(cpu,0x24,baseline)
  cpu.backend=Counter()
  def hook(uc,address,size,data):
   if address in (0xb51098,0xbb6ffc,0xcd431c,0xcd42f0,0xcc5310,0xcc59ac,0xcc78ac):cpu.backend[hex(address)]+=1
  cpu.uc.hook_add(UC_HOOK_CODE,hook)
  return cpu
 def shadow(cpu):return bytes(cpu.uc.mem_read(SHADOW,0x600))
 def protected(cpu):return (bytes(cpu.uc.mem_read(0x1122000,0x7000)),bytes(cpu.uc.mem_read(0xfad000,0x1000)))
 stock_cpu=make();stock_before=protected(stock_cpu);stock_cpu.run(0xc18110,[0,0,0,0],[]);stock_shadow=shadow(stock_cpu);stock_writes=len(stock_cpu.writes);stock_backend=dict(stock_cpu.backend)
 passes=0;results=[]
 for i,o in enumerate(intents):
  ref=make();seed(ref,0x24,{p:0 for p in ROUTES}|{0x1af:10,0x1d7:14,0x1d8:7}|{p:9 for p in (*range(0x1f3,0x1ff),*range(0x200,0x20c))}|o)
  ref.run(0xc18110,[0,0,0,0],[]);expect=shadow(ref)
  live=make();before=protected(live)
  resolver=lambda site,prop,stock,rec=records[i]:c.zqn_effective(rec,1,0x24,0,site,prop,0,7,stock)
  live.run(0xc18110,[0,0,0,0],[],o,resolver);actual=shadow(live)
  live.run(0xc18110,[0,0,0,0],[],{});restored=shadow(live)
  ok=actual==expect and restored==stock_shadow
  results.append(dict(i=i,ok=ok,writes=len(live.writes),backend=dict(live.backend),mirror_unchanged=protected(live)[1]==before[1]))
  passes+=ok
 report=dict(records=50,aggregate_pass=passes,stock_writes=stock_writes,stock_backend=stock_backend,results=results,camera='NOT_RUN')
 Path('aggregate-results.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))
 print('fails',[r for r in results if not r['ok']][:10])
