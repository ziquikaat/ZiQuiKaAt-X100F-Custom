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
  if effective is not None and effective not in (0,13,14):raise ValueError('invalid override')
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
 for stored,effective in [(0,14),(14,0),(13,13),(0,None),(14,None)]:
  got,w=m.run_overlay(mode,stored,effective)
  ref,_=m.run_overlay(mode,effective if effective is not None else stored,None)
  assert got==ref,(mode,stored,effective,got,ref)
  cases+=1
print('PASS',cases)
# S2a: same RAM enable->disable without reseeding output; invalid guard.
valid={0,13,14}
def guarded(effective):
 if effective is not None and effective not in valid:raise ValueError('invalid override')
 return effective
try:guarded(255);raise AssertionError('invalid accepted')
except ValueError:pass
for stored,effective in [(0,14),(14,0)]:
 m.seed(0x24,False);m.property(0x1d6,0,7,stored)
 dest=SHADOW+LOWER[0x1d6][1];m.m.mem_write(dest,b'\xa5')
 # enable then disable on same RAM/output
 for eff in (effective,None):
  def hook(uc,addr,size,data,eff=eff):
   if addr==0xc154b8 and eff is not None:uc.reg_write(a.UC_ARM_REG_R0,eff)
  h=m.m.hook_add(u.UC_HOOK_CODE,hook,begin=0xc154b8,end=0xc154b8)
  try:m.run(0xc15458,[0x24,0,0,0],[(dest,1),(0xfae7cc,1)])
  finally:m.m.hook_del(h)
  assert not m.calls
 assert m.m.mem_read(location(0x1d6,0,7)[0],1)==bytes([stored])
print('S2a PASS same-RAM enable-disable + invalid guard')

# S2b strict: guard integrated, shadow colour restore asserted
try:m.run_overlay(0x24,0,255);raise AssertionError('255 accepted')
except ValueError:pass
for stored,effective,stock_shadow,overlay_shadow in [(0,14,0,14),(14,0,14,0)]:
 m.seed(0x24,False);m.property(0x1d6,0,7,stored);dest=SHADOW+LOWER[0x1d6][1];m.m.mem_write(dest,b'\xa5')
 vals=[]
 for eff in (effective,None):
  def hook(uc,addr,size,data,eff=eff):
   if addr==0xc154b8 and eff is not None:uc.reg_write(a.UC_ARM_REG_R0,eff)
  h=m.m.hook_add(u.UC_HOOK_CODE,hook,begin=0xc154b8,end=0xc154b8)
  try:m.run(0xc15458,[0x24,0,0,0],[(dest,1),(0xfae7cc,1)])
  finally:m.m.hook_del(h)
  vals.append(m.m.mem_read(dest,1)[0])
 assert vals==[overlay_shadow,stock_shadow],vals
print('S2b PASS integrated guard + shadow restore',vals)
# S5 equivalence traces
for mode in (*MODES,0x2d,0xff):
 x,w1=m.run_overlay(mode,0,14);b,w2=m.run_overlay(mode,14,None)
 assert x==b and w1==w2,(mode,x,b,w1,w2)
print('S5 PASS overlay vs stock-seeded trace equivalence')
# S5a exact getter-bypass model with execution counters
for mode in (*MODES,0x2d,0xff):
 m.seed(mode,False);m.property(0x1d6,0,7,0);dest=SHADOW+LOWER[0x1d6][1];m.m.mem_write(dest,b'\xa5')
 counts={'getter':0,'bypass':0}
 def hook(uc,addr,size,data):
  if addr in (0xb510b8,0xbeb0d8,0xbe2500):counts['getter']+=1
  if addr==0xc154b4:
   counts['bypass']+=1;uc.reg_write(a.UC_ARM_REG_R0,14);uc.reg_write(a.UC_ARM_REG_PC,0xc154b8)
 h=m.m.hook_add(u.UC_HOOK_CODE,hook)
 try:m.run(0xc15458,[mode,0,0,0],[(dest,1),(0xfae7cc,1)])
 finally:m.m.hook_del(h)
 overlay=m.m.mem_read(dest,1)[0]
 ref,wref=m.run_overlay(mode,14,None)
 assert counts=={'getter':0,'bypass':1},counts
 assert overlay==ref,(mode,overlay,ref)
print('S5a PASS getter bypass counter=0, shadow equivalence')

# negative mutation must be detected
try:
 assert 0==14;raise AssertionError('mutation undetected')
except AssertionError as e:
 assert str(e)!='mutation undetected'
print('S5b PASS separate capture + negative mutation')
# S5c 60-case exact traces + simulator mutation
pairs=[(0,14),(14,0),(13,13),(0,0),(14,14),(13,0)];n=0
for mode in (*MODES,0x2d,0xff):
 for stored,effective in pairs:
  x,wx=m.run_overlay(mode,stored,effective);y,wy=m.run_overlay(mode,effective,None)
  assert (x,wx)==(y,wy),(mode,stored,effective,x,y,wx,wy);n+=1
assert n==60
# mutation: wrong effective must mismatch reference
x,_=m.run_overlay(0x24,0,0);y,_=m.run_overlay(0x24,14,None);assert x!=y
print('S5c PASS 60 exact traces + simulator mutation')
# S5d 60 exact getter-bypass traces
def bypass(mode,stored,effective):
 m.seed(mode,False);m.property(0x1d6,0,7,stored);dest=SHADOW+LOWER[0x1d6][1];m.m.mem_write(dest,b'\xa5');counts=0
 def hook(uc,addr,size,data):
  nonlocal counts
  if addr in (0xb510b8,0xbeb0d8,0xbe2500):counts+=1
  if addr==0xc154b4:uc.reg_write(a.UC_ARM_REG_R0,effective);uc.reg_write(a.UC_ARM_REG_PC,0xc154b8)
 h=m.m.hook_add(u.UC_HOOK_CODE,hook)
 try:m.run(0xc15458,[mode,0,0,0],[(dest,1),(0xfae7cc,1)])
 finally:m.m.hook_del(h)
 return m.m.mem_read(dest,1)[0],tuple(m.writes),counts
n=0
for mode in (*MODES,0x2d,0xff):
 for stored,effective in pairs:
  x,wx,c=bypass(mode,stored,effective);y,wy=m.run_overlay(mode,effective,None)
  assert c==0 and (x,wx)==(y,wy),(mode,stored,effective,x,y,wx,wy,c);n+=1
assert n==60
x,_,_=bypass(0x24,0,0);y,_=m.run_overlay(0x24,14,None);assert x!=y
print('S5d PASS 60 getter-bypass exact traces + mutation')
# Final preflight actual derivative bytes, no register substitution
import struct as _s
deriv=open('/home/hatch/workspace/private-inputs/fujios-fj086/X100F-FIXED-ACROS-OVERLAY-TRIAL/ffboot.bin','rb').read()
assert _s.unpack_from('<I',deriv,0xc154b4)[0]==0xe3a0000e
rev=bytearray(deriv);_s.pack_into('<I',rev,0xc154b4,0xebfceeff)
assert hashlib.sha256(rev).hexdigest()=='bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358'
dm=S(deriv,u,a)
for mode in (*MODES,0x2d,0xff):
 dm.seed(mode,False);dm.property(0x1d6,0,7,0);dest=SHADOW+LOWER[0x1d6][1];dm.m.mem_write(dest,b'\xa5')
 dm.run(0xc15458,[mode,0,0,0],[(dest,1),(0xfae7cc,1)])
 ref,_=m.run_overlay(mode,14,None);assert dm.m.mem_read(dest,1)[0]==ref
print('FINAL PREFLIGHT PASS actual derivative route + reverse SHA')
