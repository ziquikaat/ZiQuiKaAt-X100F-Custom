import unittest
from tools import x100f_menu_display_context_audit as a

class DisplayContextContractTests(unittest.TestCase):
    def test_inactive_reads(self):
        self.assertEqual(a.expected_reads((0,0,0)),(
            (0x14b91a4,a.base.SHADOW,1),(0xc03528,a.GUARDS[0],1),
            (0xc0353c,a.GUARDS[1],1),(0xbe9038,a.PROPERTY,1),
            (0xc06a34,a.GUARDS[0],1),(0xc06a48,a.GUARDS[1],1)))
    def test_bit_guard_reads(self):
        self.assertEqual(len(a.expected_reads((4,1,1))),4)
    def test_third_guard_reads(self):
        events=a.expected_reads((0,1,0))
        self.assertEqual(len(events),8)
        self.assertIn((0xc03554,a.GUARDS[2],1),events)
        self.assertIn((0xc06a60,a.GUARDS[2],1),events)
    def test_active_callback_rejected(self):
        with self.assertRaises(Exception):a.expected_reads((0,1,1))
    def test_exact_writes(self):
        self.assertEqual(a.expected_writes(29,3),((0xc035a8,a.OWNER_A,1,29),(0xc06ab4,a.DISPLAY_SHADOW,1,3)))
    def test_out_of_width_values_rejected(self):
        for x,y in ((-1,1),(256,1),(29,-1),(29,256)):
            with self.subTest(x=x,y=y),self.assertRaises(Exception):a.expected_writes(x,y)
    def test_stop_before_next_load(self):
        self.assertTrue(a.dispatch.within(a.STOP,a.RANGES))
        self.assertFalse(a.dispatch.within(a.STOP+4,a.RANGES))
        self.assertFalse(a.dispatch.within(0xc06a78,a.RANGES))
