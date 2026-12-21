"""Synthetic tests for the exact-model offline visibility audit, no firmware needed."""
import unittest
from tools.x100f_menu_visibility_audit import (
    oracle, bounded_write, NROWS, STATUS_BASE, STATUS_CAP, UI_WORDS,
    ROOT, STACK, SP, FLAG, FILM_STATE, RETURN, VISIBILITY_POLICY, VIS_RANGES,
)

VALUES = (0, 3, 1, 14, 13, 12, 15, 7, 5)

class VisibilityGateTests(unittest.TestCase):
    def test_available_active_row_kept(self):
        self.assertEqual(oracle(VALUES, (0,)*NROWS, 14, 0), (1, 3, 9, 3))

    def test_status_one_selectable(self):
        self.assertEqual(oracle(VALUES, (1,)*NROWS, 5, 0), (1, 8, 9, 8))

    def test_hidden_active_selects_first_eligible(self):
        self.assertEqual(oracle(VALUES, (3, 2, 1, 3, 0, 3, 2, 3, 3), 14, 0),
                         (1, 2, 4, 1))

    def test_last_row_only(self):
        self.assertEqual(oracle(VALUES, (3,)*8+(1,), 0, 0), (1, 8, 1, 0))

    def test_disabled_rows_displayed_not_selectable(self):
        self.assertEqual(oracle(VALUES, (2,)*NROWS, 0, 4), (0, 4, 9, None))

    def test_all_hidden_no_selection(self):
        self.assertEqual(oracle(VALUES, (3,)*NROWS, 0, 6), (0, 6, 0, None))

    def test_missing_active_is_stock_row_fallback_only(self):
        self.assertEqual(oracle(VALUES, (0,)*NROWS, 2, 6), (1, 0, 9, 0))

    def test_invalid_status_rejected(self):
        for status in ((0,)*8, (0,)*10, (4,)*9, (-1,)*9, (True,)*9):
            with self.subTest(status=status), self.assertRaises(ValueError):
                oracle(VALUES, status, 0, 0)

    def test_duplicate_or_truncated_descriptor_rejected(self):
        for values in ((0,)*NROWS, VALUES[:-1]):
            with self.assertRaises(ValueError):
                oracle(values, (0,)*NROWS, 0, 0)

    def test_remembered_bounds(self):
        for pos in (-1, NROWS):
            with self.assertRaises(ValueError):
                oracle(VALUES, (0,)*NROWS, 0, pos)

    def test_exact_ui_word_writes(self):
        self.assertTrue(all(bounded_write(a, 4) for a in UI_WORDS))
        self.assertFalse(bounded_write(ROOT, 4))
        self.assertFalse(bounded_write(ROOT+8, 2))
        self.assertFalse(bounded_write(ROOT+0x418, 4))

    def test_exact_byte_status_bounds(self):
        self.assertTrue(bounded_write(STATUS_BASE, 1))
        self.assertTrue(bounded_write(STATUS_BASE+STATUS_CAP-1, 1))
        self.assertFalse(bounded_write(STATUS_BASE-1, 1))
        self.assertFalse(bounded_write(STATUS_BASE+STATUS_CAP, 1))
        self.assertFalse(bounded_write(STATUS_BASE, 2))

    def test_active_mutation_refused(self):
        self.assertTrue(bounded_write(FLAG, 1))
        self.assertFalse(bounded_write(FLAG, 4))
        self.assertFalse(bounded_write(FILM_STATE, 1))

    def test_stack_scope(self):
        self.assertTrue(bounded_write(STACK, 4))
        self.assertTrue(bounded_write(SP-4, 4))
        self.assertFalse(bounded_write(STACK-4, 4))
        self.assertFalse(bounded_write(SP-2, 4))

    def test_policy_and_next_instruction_not_whitelisted(self):
        for address in (VISIBILITY_POLICY, RETURN):
            self.assertFalse(any(lo<=address<hi for lo,hi in VIS_RANGES))

if __name__ == "__main__":
    unittest.main()
