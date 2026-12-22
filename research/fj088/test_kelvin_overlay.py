import os,sys
sys.path.insert(0,os.environ.get('FJ088_DEPS','/home/hatch/workspace/fujios-fj086/deps'))
sys.path.insert(0,os.environ.get('FJ088_CHECKOUT','/home/hatch/workspace/fujios-fj051/checkout'))
import unicorn as u
from unicorn import arm_const as a
from tools.x100f_color_route_audit import RouteSandbox
from tools.x100f_property_dispatch_audit import SHADOW,LOWER,location
import hashlib
raw=open(os.environ.get('FJ088_OWNER_FULL','/home/hatch/workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin'),'rb').read()
assert hashlib.sha256(raw).hexdigest()=='bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358'
m=RouteSandbox(raw,u,a)
def run(stored,effective):
 m.seed(0x24,False);m.property(0x1af,0,7,stored);dest=SHADOW+LOWER[0x1af][1];counts=0
 def hook(uc,addr,size,data):
  nonlocal counts
  if addr in (0xb510b8,0xbeb0d8,0xbe2500):counts+=1
  if addr==0xc0bc18 and effective is not None:uc.reg_write(a.UC_ARM_REG_R0,effective);uc.reg_write(a.UC_ARM_REG_PC,0xc0bc1c)
 h=m.m.hook_add(u.UC_HOOK_CODE,hook)
 try:m.run(0xc0bbbc,[0x24,0,0,0],[(dest,1),(0xfae7cc,1)])
 finally:m.m.hook_del(h)
 assert m.m.mem_read(location(0x1af,0,7)[0],1)==bytes([stored])
 return m.m.mem_read(dest,1)[0],tuple(m.writes),counts,tuple(m.calls)
n=0
for stored in (30,10,5):
 for eff in (30,10,5):
  x=run(stored,eff);y=run(eff,None)
  assert x[0]=={30:0,10:20,5:25}[eff] and x[0]==y[0] and x[1]==y[1] and x[2]==0 and not x[3]
  n+=1
x=run(10,30);y=run(10,10);assert x[0]!=y[0]
print('PASS',n,'+ mutation')
