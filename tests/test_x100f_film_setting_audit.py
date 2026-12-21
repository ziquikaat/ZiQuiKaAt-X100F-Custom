import unittest
from unittest.mock import patch

from tools import x100f_film_setting_audit as audit
from tools import x100f_film_policy_audit as base


class FilmSettingAuditBoundaries(unittest.TestCase):
    def test_getter_instruction_boundaries(self):
        self.assertTrue(audit.getter_code(audit.GETTER))
        self.assertTrue(audit.getter_code(audit.GETTER_END-4))
        for address in (audit.GETTER+1,audit.GETTER_END,0xbb6ffc,base.RET):
            self.assertFalse(audit.getter_code(address))

    def test_match_exact_byte_and_width(self):
        self.assertTrue(audit.contains(audit.TARGET,1,audit.TARGET))
        self.assertTrue(audit.contains(audit.TARGET-1,2,audit.TARGET))
        self.assertFalse(audit.contains(audit.TARGET-1,1,audit.TARGET))
        self.assertFalse(audit.contains(audit.TARGET,0,audit.TARGET))

    def test_lock_kind_read_domain(self):
        for value in (0,1,2):
            self.assertTrue(audit.allowed_lock_read("post",audit.TARGET,1,value))
        for value in (-1,3,255,None,True):
            self.assertFalse(audit.allowed_lock_read("post",audit.TARGET,1,value))
        self.assertFalse(audit.allowed_lock_read("callback",audit.TARGET,1,0))
        self.assertFalse(audit.allowed_lock_read("post",audit.TARGET,2,0))

    def test_record_menu_read_domain(self):
        for value in (0,1):
            self.assertTrue(audit.allowed_rec_read("post",audit.LOCK2_TARGET,1,2,value))
        self.assertFalse(audit.allowed_rec_read("post",audit.LOCK2_TARGET,1,1,0))
        self.assertFalse(audit.allowed_rec_read("post",audit.LOCK2_TARGET,1,2,2))
        self.assertFalse(audit.allowed_rec_read("callback",audit.LOCK2_TARGET,1,2,1))

    def test_family_address_and_value_allowlist(self):
        self.assertEqual(audit.FAMILY_LAST-audit.FAMILY_FIRST+1,39)
        fixture={audit.FAMILY_FIRST:0,audit.FAMILY_LAST:1}
        self.assertTrue(audit.allowed_family_read("post",audit.FAMILY_FIRST,1,2,fixture))
        self.assertTrue(audit.allowed_family_read("post",audit.FAMILY_LAST,1,2,fixture))
        self.assertFalse(audit.allowed_family_read("post",audit.FAMILY_FIRST+1,1,2,fixture))
        self.assertFalse(audit.allowed_family_read("post",audit.FAMILY_FIRST,2,2,fixture))
        self.assertFalse(audit.allowed_family_read("post",audit.FAMILY_FIRST,1,1,fixture))
        self.assertFalse(audit.allowed_family_read("post",audit.FAMILY_FIRST,1,2,{audit.FAMILY_FIRST:3}))
        self.assertFalse(audit.allowed_family_read("post",audit.FAMILY_LAST+1,1,2,{audit.FAMILY_LAST+1:0}))

    def test_nested_return_and_third_callback_ranges(self):
        self.assertTrue(audit.allowed_return_code(0x14ca8ec))
        self.assertTrue(audit.allowed_outer_code(0x14ce0ec))
        self.assertTrue(audit.allowed_third_code(audit.THIRD_CALLBACK))
        self.assertFalse(audit.allowed_third_code(audit.THIRD_END))
        self.assertFalse(audit.allowed_outer_code(base.POLICY))
        self.assertFalse(audit.allowed_return_code(0x14cbdc4))
        self.assertFalse(audit.allowed_outer_code(0x14ce0ed))

    def test_no_emulated_settings_writes(self):
        self.assertTrue(audit.stack_write(base.STACK,4))
        self.assertTrue(audit.stack_write(base.SP-4,4))
        self.assertFalse(audit.stack_write(base.SP-1,4))
        for address in (audit.TARGET,audit.LOCK2_TARGET,audit.FAMILY_FIRST,base.SCRATCH,base.FILM_STATE,base.FLAG):
            self.assertFalse(audit.stack_write(address,1))

    @patch("tools.x100f_film_setting_audit.conversion_rows",
           return_value=(0,[(0,0,0,1),(1,0,0,2),(2,0,0,3)]))
    def test_exact_domain_not_inferred_from_byte_type(self,mock):
        _,domain=audit.exact_domain(None,309,(0,1,2))
        self.assertEqual(domain,(0,1,2))
        with self.assertRaises(ValueError):
            audit.exact_domain(None,309,(0,1))


if __name__=="__main__":
    unittest.main()
