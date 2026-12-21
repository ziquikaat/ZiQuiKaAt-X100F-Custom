"""Offline pure guards: no firmware or device required."""
import unittest
from tools import x100f_notification_dispatch_audit as d
from tools import x100f_film_policy_audit as b
from tools import x100f_menu_visibility_audit as v

class DispatchTests(unittest.TestCase):
    def test_plan(self):
        self.assertEqual([x[4] for x in d.PLAN],[5928,28,252])
        for _,_,dst,src,n in d.PLAN:
            self.assertTrue(dst+n<=src or src+n<=dst)
    def test_main_code(self):
        self.assertTrue(d.allowed_code(d.DISPATCH))
        self.assertFalse(d.allowed_code(d.NEXT))
        self.assertFalse(d.allowed_code(d.DISPATCH+1))
        self.assertFalse(d.allowed_code(d.ROM_COPY))
        self.assertFalse(d.allowed_code(0xbb65f4))
    def test_copy_code(self):
        for plan in d.PLAN:
            self.assertTrue(d.allowed_code(plan[0],plan))
            self.assertFalse(d.allowed_code(plan[1],plan))
    def test_copy_reads(self):
        for p in d.PLAN:
            pc,_,dst,src,n=p
            self.assertTrue(d.allowed_read(pc,src,4,p))
            self.assertFalse(d.allowed_read(pc,src+n,1,p))
            self.assertFalse(d.allowed_read(pc,src+n-1,4,p))
            self.assertFalse(d.allowed_read(pc,dst,4,p))
    def test_copy_writes(self):
        for p in d.PLAN:
            pc,_,dst,src,n=p
            self.assertTrue(d.allowed_write(pc,dst,4,p))
            self.assertFalse(d.allowed_write(pc,dst+n,1,p))
            self.assertFalse(d.allowed_write(pc,src,1,p))
            self.assertFalse(d.allowed_write(pc,dst,4))
    def test_root_read(self):
        self.assertTrue(d.allowed_read(d.ROOT_READ_PC,v.ROOT,4))
        self.assertFalse(d.allowed_read(d.ROOT_READ_PC,v.ROOT,1))
        self.assertFalse(d.allowed_read(d.DISPATCH,v.ROOT,4))
        self.assertFalse(d.allowed_write(d.ROOT_READ_PC,v.ROOT,4))
    def test_stack(self):
        self.assertTrue(d.allowed_write(d.DISPATCH,b.STACK,4))
        self.assertFalse(d.allowed_write(d.DISPATCH,b.SP,4))
        self.assertFalse(d.allowed_write(d.DISPATCH,b.STACK-1,4))
    def test_coverage(self):
        self.assertTrue(d.span_coverage([(4,4),(8,4)],4,8))
        self.assertFalse(d.span_coverage([(4,4)],4,8))
        self.assertFalse(d.span_coverage([(4,4),(8,4),(12,1)],4,8))
if __name__=="__main__":unittest.main()
