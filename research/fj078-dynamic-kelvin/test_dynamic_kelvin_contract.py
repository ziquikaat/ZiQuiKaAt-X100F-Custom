import unittest
VALID={10000,9100,8300,7700,7100,6700,6300,5900,5600,5300,5000,4800,4500,4300,4200,4000,3800,3700,3600,3400,3300,3200,3100,3000,2950,2850,2800,2700,2650,2550,2500}
class MockNative:
 def __init__(self):self.active=6700;self.persistent=[];self.fail=None
 def apply(self,k):
  if k not in VALID:raise ValueError('rejected')
  if self.fail=='apply':raise RuntimeError('apply')
  self.active=k
  if self.fail=='refresh':raise RuntimeError('refresh')
class Session:
 def __init__(self,n):self.n=n;self.original=n.active;self.state='open'
 def preview(self,k):self.n.apply(k)
 def cancel(self):
  self.n.apply(self.original);self.state='cancelled'
 def confirm(self):self.state='confirmed'
 def restore(self):self.n.apply(self.original)
class T(unittest.TestCase):
 def test_cancel(self):
  n=MockNative();s=Session(n);s.preview(5000);self.assertEqual(n.active,5000);s.cancel();self.assertEqual(n.active,6700);self.assertEqual(n.persistent,[])
 def test_confirm_then_restore(self):
  n=MockNative();s=Session(n);s.preview(2500);s.confirm();self.assertEqual(n.active,2500);s.restore();self.assertEqual(n.active,6700)
 def test_reject_no_mutation(self):
  n=MockNative();s=Session(n)
  with self.assertRaises(ValueError):s.preview(6500)
  self.assertEqual(n.active,6700)
 def test_failure_requires_restore_attempt(self):
  n=MockNative();s=Session(n);n.fail='refresh'
  with self.assertRaises(RuntimeError):s.preview(5000)
  n.fail=None;s.cancel();self.assertEqual(n.active,6700)
if __name__=='__main__':unittest.main()
