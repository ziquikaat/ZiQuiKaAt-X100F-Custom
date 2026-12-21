"""Pure boundary and snapshot scope controls; no device."""
import unittest
from tools import x100f_menu_mode3_audit as m
from tools import x100f_film_policy_audit as b
from tools import x100f_menu_visibility_audit as v
class Mode3Tests(unittest.TestCase):
    def test_snap_extent(self):
        self.assertEqual(m.SNAP[4],2096)
        self.assertEqual(m.SNAP[3],v.ROOT)
    def test_snapshot_reads(self):
        _,_,d,s,n=m.SNAP
        self.assertTrue(m.snapshot_read(s,4))
        self.assertFalse(m.snapshot_read(d,4))
        self.assertFalse(m.snapshot_read(s+n-1,4))
    def test_snapshot_writes(self):
        _,_,d,s,n=m.SNAP
        self.assertTrue(m.snapshot_write(d+n-4,4))
        self.assertFalse(m.snapshot_write(s,4))
        self.assertFalse(m.snapshot_write(d+n,1))
    def test_mode_code(self):
        self.assertTrue(m.allowed_mode_code(m.MODE3))
        self.assertFalse(m.allowed_mode_code(m.GETTER))
        self.assertFalse(m.allowed_mode_code(m.MODE3+1))
        self.assertFalse(m.allowed_mode_code(0x1366f8c))
        self.assertFalse(m.allowed_mode_code(0xb51618))
    def test_root_read(self):
        self.assertFalse(m.allowed_root_read(0xb518a0,v.ROOT,4))
        self.assertFalse(m.allowed_root_read(0xb518a0,v.ROOT+8,4))
        self.assertFalse(m.allowed_root_read(0xb518a0,v.ROOT,1))
    def test_stack_only(self):
        self.assertTrue(m.stack_access(b.STACK,4))
        self.assertFalse(m.stack_access(b.SP,4))
        self.assertFalse(m.stack_access(v.ROOT,4))
    def test_unqualified_entries(self):
        for x in m.STOP_BEFORE:self.assertFalse(m.allowed_mode_code(x))
if __name__=="__main__":unittest.main()
