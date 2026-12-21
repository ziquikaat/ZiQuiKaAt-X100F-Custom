import unittest
VALID={10000,9100,8300,7700,7100,6700,6300,5900,5600,5300,5000,4800,4500,4300,4200,4000,3800,3700,3600,3400,3300,3200,3100,3000,2950,2850,2800,2700,2650,2550,2500}
class MockNative:
 def __init__(self):self.active=6700;self.persistent=[];self.fail=None;self.readback_override=None
 def read(self):return self.active if self.readback_override is None else self.readback_override
 def apply(self,k):
  if k not in VALID:raise ValueError('rejected')
  if self.fail=='apply':raise RuntimeError('apply')
  self.active=k
  if self.fail=='refresh':raise RuntimeError('refresh')
class Session:
 def __init__(self,n):self.n=n;self.original=n.read();self.state='open';self.selected=None
 def _require(self,*states):
  if self.state not in states:raise RuntimeError(f'blocked:{self.state}')
 def _apply_verified(self,k):
  self.n.apply(k)
  if self.n.read()!=k:raise RuntimeError('readback')
 def _fail(self,exc):
  self.state='error'
  try:self._apply_verified(self.original)
  except Exception:pass
  raise exc
 def preview(self,k):
  self._require('open','preview')
  if k not in VALID:raise ValueError('rejected')
  try:self._apply_verified(k)
  except Exception as e:self._fail(e)
  self.selected=k;self.state='preview'
 def cancel(self):
  self._require('open','preview')
  try:self._apply_verified(self.original)
  except Exception as e:self._fail(e)
  self.state='cancelled'
 def confirm(self):
  self._require('preview')
  if self.n.read()!=self.selected:self._fail(RuntimeError('readback'))
  self.state='confirmed'
 def restore(self):
  self._require('confirmed')
  try:self._apply_verified(self.original)
  except Exception as e:self._fail(e)
  self.state='restored'
class T(unittest.TestCase):
 def test_cancel(self):
  n=MockNative();s=Session(n);s.preview(5000);s.cancel();self.assertEqual((n.active,s.state,n.persistent),(6700,'cancelled',[]))
 def test_confirm_restore(self):
  n=MockNative();s=Session(n);s.preview(2500);s.confirm();s.restore();self.assertEqual((n.active,s.state),(6700,'restored'))
 def test_reject(self):
  n=MockNative();s=Session(n)
  with self.assertRaises(ValueError):s.preview(6500)
  self.assertEqual((n.active,s.state),(6700,'open'))
 def test_refresh_auto_restore_error_block(self):
  n=MockNative();s=Session(n);n.fail='refresh'
  # restore also refresh-fails in this mock, so active may remain new; state must error/block
  with self.assertRaises(RuntimeError):s.preview(5000)
  self.assertEqual(s.state,'error')
  with self.assertRaises(RuntimeError):s.preview(2500)
 def test_refresh_once_auto_restore(self):
  n=MockNative();s=Session(n);orig=n.apply;calls=[0]
  def flaky(k):
   calls[0]+=1
   if calls[0]==1:n.active=k;raise RuntimeError('refresh')
   return orig(k)
  n.apply=flaky
  with self.assertRaises(RuntimeError):s.preview(5000)
  self.assertEqual((n.active,s.state),(6700,'error'))
 def test_confirm_requires_preview(self):
  s=Session(MockNative())
  with self.assertRaises(RuntimeError):s.confirm()
 def test_cancel_blocks_selection(self):
  s=Session(MockNative());s.cancel()
  with self.assertRaises(RuntimeError):s.preview(5000)
 def test_readback_mismatch(self):
  n=MockNative();s=Session(n);n.readback_override=6700
  with self.assertRaises(RuntimeError):s.preview(5000)
  self.assertEqual(s.state,'error')
if __name__=='__main__':unittest.main()
