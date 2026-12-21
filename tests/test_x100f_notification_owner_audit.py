"""Pure fail-closed owner-transfer guards; no firmware required."""
import unittest
from tools import x100f_notification_owner_audit as o
from tools import x100f_film_policy_audit as b

class OwnerTests(unittest.TestCase):
    def test_owner_fixtures(self):
        for g in o.GUARDS:self.assertTrue(o.qualified_fixture(29,44,g))
        self.assertFalse(o.qualified_fixture(255,44,o.GUARDS[0]))
        self.assertFalse(o.qualified_fixture(True,44,o.GUARDS[0]))
        self.assertFalse(o.qualified_fixture(29,44,(4,255,1)))
    def test_route_oracle(self):
        self.assertEqual([o.expected_route(g) for g in o.GUARDS],[o.DISPATCH]*3+[o.SIDE_EFFECT])
    def test_reads_oracle(self):
        self.assertEqual([len(o.expected_reads(g)) for g in o.GUARDS],[3,2,4,5])
        self.assertEqual(o.expected_reads(o.GUARDS[-1])[-1],(0xc0360c,o.OWNER_B,1))
    def test_code_boundaries(self):
        self.assertTrue(o.code_allowed(o.SETTER))
        self.assertTrue(o.code_allowed(o.READ_PC))
        self.assertFalse(o.code_allowed(o.READ_PC+1))
        self.assertFalse(o.code_allowed(o.DISPATCH))
        self.assertFalse(o.code_allowed(o.SIDE_EFFECT))
    def test_read_scope(self):
        self.assertTrue(o.read_allowed(o.READ_PC,o.OWNER_A,1))
        self.assertFalse(o.read_allowed(o.READ_PC,o.OWNER_B,1))
        self.assertFalse(o.read_allowed(o.READ_PC,o.OWNER_A,4))
        self.assertFalse(o.read_allowed(o.SETTER,o.OWNER_A,1))
    def test_write_scope(self):
        self.assertTrue(o.write_allowed(0xc03648,o.OWNER_B,1,o.DISPATCH))
        self.assertFalse(o.write_allowed(0xc03648,o.OWNER_A,1,o.DISPATCH))
        self.assertFalse(o.write_allowed(0xc03648,o.OWNER_B,1,o.SIDE_EFFECT))
        self.assertFalse(o.write_allowed(0xc03648,o.OWNER_B,4,o.DISPATCH))
        self.assertFalse(o.write_allowed(o.SETTER,o.OWNER_B,1,o.DISPATCH))
    def test_stack_bounds(self):
        self.assertTrue(o.write_allowed(o.SETTER,b.STACK,4,o.DISPATCH))
        self.assertFalse(o.write_allowed(o.SETTER,b.SP,4,o.DISPATCH))
        self.assertFalse(o.write_allowed(o.SETTER,b.STACK-1,4,o.DISPATCH))
if __name__=="__main__":unittest.main()
