import sys,hashlib
sys.path.insert(0,'/home/hatch/workspace/fujios-fj086/deps')
sys.path.insert(0,'/home/hatch/workspace/fujios-fj051/checkout')
import unicorn as u
from unicorn import arm_const as a
from tools.x100f_color_route_audit import RouteSandbox,MODES,policy_tables
from tools.x100f_property_dispatch_audit import location,SHADOW,LOWER
raw=open('/home/hatch/workspace/private-inputs/fujios-fj062-owner-full/sd/ffboot.bin','rb').read()
assert hashlib.sha256(raw).hexdigest()=='bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358'
tables=policy_tables(raw)
class S(RouteSandbox):
 def run_overlay(self,mode,stored,effective):
  self.seed(mode,False);self.property(0x1d6,0,7,stored)
  dest=SHADOW+LOWER[0x1d6][1];self.m.mem_write(dest,b'\xa5')
  def hook(uc,addr,size,data):
   if addr==0xc154b8 and effective is not None:uc.reg_write(a.UC_ARM_REG_R0,effective)
  h=self.m.hook_add(u.UC_HOOK_CODE,hook,begin=0xc154b8,end=0xc154b8)
  try:self.run(0xc15458,[mode,0,0,0],[(dest,1),(0xfae7cc,1)])
  finally:self.m.hook_del(h)
  assert not self.calls
  assert self.m.mem_read(location(0x1d6,0,7)[0],1)==bytes([stored])
  return self.m.mem_read(dest,1)[0],tuple(self.writes)
m=S(raw,u,a);cases=0
for mode in (*MODES,0x2d,0xff):
 for stored,effective in [(0,14),(14,0),(13,13),(0,None),(14,None),(0,255)]:
  got,w=m.run_overlay(mode,stored,effective)
  ref,_=m.run_overlay(mode,effective if effective is not None else stored,None)
  assert got==ref,(mode,stored,effective,got,ref)
  cases+=1
print('PASS',cases)
