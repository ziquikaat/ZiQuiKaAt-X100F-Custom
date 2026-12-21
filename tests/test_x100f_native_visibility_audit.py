"""Pure boundary replay tests (no proprietary inputs required)."""
import struct
import unittest
from tools import x100f_native_visibility_audit as n
from tools import x100f_menu_visibility_audit as v
from tools import x100f_film_policy_audit as b
from tools import x100f_film_callback_audit as c


class NativeVisibilityTests(unittest.TestCase):
    def test_phase_code_bounds(self):
        self.assertTrue(n.code_allowed(v.PREPARED_STOP,"visibility"))
        self.assertFalse(n.code_allowed(b.POLICY,"visibility"))
        self.assertTrue(n.code_allowed(b.POLICY,"policy"))
        self.assertTrue(n.code_allowed(c.CALLBACK,"policy"))
        self.assertFalse(n.code_allowed(b.POLICY+1,"policy"))
        self.assertFalse(n.code_allowed(0,"policy"))
        self.assertFalse(n.code_allowed(b.POLICY,"unknown"))

    def test_phase_write_isolation(self):
        self.assertTrue(n.write_allowed(v.STATUS_BASE,1,(),"visibility"))
        self.assertFalse(n.write_allowed(v.STATUS_BASE,1,(),"policy"))
        self.assertFalse(n.write_allowed(b.SCRATCH,1,((0,1),),"visibility"))
        self.assertTrue(n.write_allowed(b.SCRATCH,1,((0,1),),"policy"))
        self.assertFalse(n.write_allowed(b.SCRATCH,1,((0,1),),"policy",True))
        self.assertFalse(n.write_allowed(b.FILM_STATE,1,(),"policy"))
        self.assertFalse(n.write_allowed(b.FLAG,1,(),"policy",True))
        self.assertTrue(n.write_allowed(b.STACK,4,(),"policy",True))
        self.assertFalse(n.write_allowed(b.SP,4,(),"policy",True))

    def test_prior_selection_no_selectable(self):
        prepared=bytearray(0x830)
        struct.pack_into("<I",prepared,8,4)
        s=(3,)*9
        got,rc,selected,displayed=n.expected_root(prepared,tuple(range(9)),s,0)
        self.assertEqual((rc,selected,displayed),(0,4,0))
        self.assertEqual(got[0x20:0x29],bytes(s))
        self.assertEqual(got[0x408:0x418],prepared[0x408:0x418])

    def test_actual_mixed_status_oracle(self):
        prepared=bytearray(0x830)
        status=(3,2,0,3,1,0,3,2,1)
        got,rc,selected,displayed=n.expected_root(prepared,tuple(range(9)),status,0)
        self.assertEqual((rc,selected,displayed),(1,2,6))
        self.assertEqual(struct.unpack_from("<IIII",got,8),(2,1,6,0))
        self.assertEqual(got[0x20:0x29],bytes(status))

    def test_invalid_status_rejected(self):
        with self.assertRaises(ValueError):
            n.expected_root(bytes(0x830),tuple(range(9)),(4,)*9,0)

    def test_explicit_bounds(self):
        self.assertEqual(n.LIMIT,v.NROWS*n.ROW_LIMIT+v.LIMIT)
        self.assertEqual(n.ROW_LIMIT,250000)

if __name__=="__main__":
    unittest.main()
