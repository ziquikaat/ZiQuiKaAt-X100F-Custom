"""Fail-closed packet gate tests, independent of camera/firmware data."""
import struct
import unittest
from tools.x100f_menu_consumer_audit import validate_packet,KEYS,root_state
from unittest.mock import patch

def msg(tag=0x1f,command=1,key=13,p2=0,p3=0):
    return struct.pack("<H2x4I",tag,command,key,p2,p3)

class ConsumerGateTests(unittest.TestCase):
    def test_four_supported_keys(self):
        for k in KEYS:self.assertEqual(validate_packet(msg(key=k)),k)
    def test_bad_length(self):
        for v in (b"",msg()[:-1],msg()+b"\0"):
            with self.assertRaises(ValueError):validate_packet(v)
    def test_bad_tag(self):
        for t in (0,0x1e,0x20,0xffff):
            with self.assertRaises(ValueError):validate_packet(msg(tag=t))
    def test_bad_command(self):
        for c in (0,2,0x16,0x101):
            with self.assertRaises(ValueError):validate_packet(msg(command=c))
    def test_unknown_key(self):
        for k in (0,3,4,11,15,255,269):
            with self.assertRaises(ValueError):validate_packet(msg(key=k))
    def test_nonzero_parameters(self):
        for p2,p3 in ((1,0),(0,1),(0xffffffff,1)):
            with self.assertRaises(ValueError):validate_packet(msg(p2=p2,p3=p3))
    def test_root_must_be_root(self):
        with patch("tools.x100f_menu_consumer_audit.descriptor",return_value={"parent":1}):
            with self.assertRaises(ValueError):root_state(b"",{13:0},13)
    def test_descriptor_kind_matches(self):
        with patch("tools.x100f_menu_consumer_audit.descriptor",return_value={"parent":0,"property":470,"entries":((1,0),)}):
            b=bytearray(32);struct.pack_into("<H",b,0x18,12)
            with self.assertRaises(ValueError):root_state(b,{13:0},13)
            struct.pack_into("<H",b,0x18,13)
            self.assertEqual(root_state(b,{13:0},13),(0,470,1))

