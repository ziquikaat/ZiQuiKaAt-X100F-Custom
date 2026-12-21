import struct
import unittest
from unittest.mock import patch

from tools import x100f_film_callback_audit as audit
from tools import x100f_film_policy_audit as base
from tools.x100f_property_dispatch_audit import BASE, CBANK, MIRROR, CMIRROR


class CallbackBoundaries(unittest.TestCase):
    def test_first_callback_qualified_only_in_callback(self):
        self.assertTrue(audit.allowed_code(audit.CALLBACK,"callback"))
        self.assertTrue(audit.allowed_code(0xb51238,"callback"))
        self.assertFalse(audit.allowed_code(audit.CALLBACK,"post"))
        self.assertFalse(audit.allowed_code(audit.CALLBACK,"unknown"))

    def test_post_callback_separate(self):
        self.assertTrue(audit.allowed_code(audit.POST_CALLBACK,"post"))
        self.assertTrue(audit.allowed_code(0xc14ad8,"post"))
        self.assertFalse(audit.allowed_code(0xc14adc,"post"))
        self.assertFalse(audit.allowed_code(audit.POST_CALLBACK,"callback"))
        self.assertFalse(audit.allowed_code(audit.POST_CALLBACK+1,"post"))

    def test_unqualified_code_denied(self):
        for address in (0xb51fd8,0xc14468,base.RET,0xbb6ffc,0xcd42f0):
            self.assertFalse(audit.allowed_code(address,"callback"))
            self.assertFalse(audit.allowed_code(address,"post"))

    def test_known_root_and_fixture_reads(self):
        self.assertTrue(audit.allowed_bss_read(audit.ROOT,4))
        self.assertTrue(audit.allowed_bss_read(audit.ROOT+8,4))
        self.assertTrue(audit.allowed_bss_read(audit.ROOT+0x408,4))
        self.assertTrue(audit.allowed_bss_read(audit.PROBE,1))
        self.assertTrue(audit.allowed_bss_read(audit.SCENE_STATE,4))
        self.assertFalse(audit.allowed_bss_read(audit.PROBE,2))
        self.assertFalse(audit.allowed_bss_read(audit.ROOT+0x1c,1))
        self.assertFalse(audit.allowed_bss_read(audit.BLOCKED_SETTING,1))

    def test_all_nonstack_writes_denied(self):
        self.assertTrue(audit.allowed_write(base.STACK,4))
        self.assertTrue(audit.allowed_write(base.SP-8,8))
        self.assertFalse(audit.allowed_write(base.SP-1,2))
        self.assertFalse(audit.allowed_write(base.STACK,3))
        for ptr in (audit.ROOT,audit.PROBE,audit.SCENE_STATE,audit.BLOCKED_SETTING,
                    base.SCRATCH,base.FILM_STATE,BASE,CBANK,MIRROR,CMIRROR):
            self.assertFalse(audit.allowed_write(ptr,1))

    def test_null_fixture_entirely_zero(self):
        self.assertEqual(audit.root_fixture(None,{},[7,8],7,False),bytes(0x830))

    @patch("tools.x100f_film_callback_audit.root_state",return_value=(0xe00100,470,3))
    def test_prepared_fixture_and_snapshot(self,mock):
        root=audit.root_fixture(None,{},[7,8,9],8,True,True)
        mock.assert_called_once_with(None,{},13)
        self.assertEqual(struct.unpack_from("<I",root,0)[0],0xe00100)
        self.assertEqual(struct.unpack_from("<H",root,4)[0],13)
        self.assertEqual(struct.unpack_from("<I",root,8)[0],1)
        self.assertEqual(struct.unpack_from("<I",root,0x18)[0],3)
        self.assertEqual(struct.unpack_from("<IIII",root,0x408),(1,1,3,0))
        self.assertEqual(root[0x82c],1)
        self.assertEqual(len(root),0x830)

    @patch("tools.x100f_film_callback_audit.root_state",return_value=(0xe00100,470,3))
    def test_fixture_rejects_inconsistent_shape(self,_):
        with self.assertRaises(ValueError):
            audit.root_fixture(None,{},[7,8],7,True)
        with self.assertRaises(ValueError):
            audit.root_fixture(None,{},[7,8,9],99,True)


if __name__=="__main__":
    unittest.main()
