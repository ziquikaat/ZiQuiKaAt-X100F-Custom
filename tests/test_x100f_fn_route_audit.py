"""Offline tests for the exact-label verifier; no proprietary fixture needed."""
import struct
import unittest
from unittest.mock import patch
from tools.x100f_fn_route_audit import msg_label

class LabelTests(unittest.TestCase):
    def fixture(self):
        b=bytearray(256)
        struct.pack_into("<II",b,0,0xe350000d,0x0a000005)
        struct.pack_into("<II",b,32,0xe3000080,0xe3400000)
        b[128:133]=b"test\0"
        return b
    def check(self,b,key=13,target=32):
        with patch("tools.x100f_fn_route_audit.SECTION5",(0,256)):
            return msg_label(b,0,target,key)
    def test_exact_immediate(self):
        self.assertEqual(self.check(self.fixture()),"test")
    def test_wrong_id(self):
        with self.assertRaises(ValueError): self.check(self.fixture(),12)
    def test_wrong_target(self):
        with self.assertRaises(ValueError): self.check(self.fixture(),13,36)
    def test_wrong_condition(self):
        b=self.fixture();struct.pack_into("<I",b,4,0xea000005)
        with self.assertRaises(ValueError): self.check(b)
    def test_unterminated_label(self):
        b=self.fixture();b[128:208]=b"A"*80
        with self.assertRaises(ValueError): self.check(b)
    def test_rotated_immediate(self):
        b=self.fixture();struct.pack_into("<I",b,0,0xe3500d22)
        self.assertEqual(self.check(b,0x880),"test")
    def test_invalid_pointer(self):
        b=self.fixture();struct.pack_into("<I",b,32,0xe3000100)
        with self.assertRaises(ValueError): self.check(b)

