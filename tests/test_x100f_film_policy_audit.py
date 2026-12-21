"""Firmware-independent unit tests for the native Film policy audit oracle/scope."""
import unittest
from tools.x100f_film_policy_audit import (
    matrix_ref, write_allowed, WILD, SCRATCH, EXTENT, FLAG, FILM_STATE,
    STACK, SP, MATRIX_RANGES, POLICY_RANGES, TAIL_RANGES, NESTED_RANGES,
    POLICY_STOP, RECURSIVE_GATE, INNER_GATE,
)

HEADER=(0,52,46)+tuple(range(1,15))
ROW_A=(4,6,WILD)+(0,)*14
ROW_B=(WILD,WILD,0)+(WILD,)*13+(7,)
ROWS=(ROW_A,ROW_B)
SIZED=frozenset(((0,1),(0x16,1),(0x34,4),(EXTENT-1,1)))


class MatrixOracleTests(unittest.TestCase):
    def test_matching_row_substitutes(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(4,6,255),5),0)

    def test_first_matching_row_has_priority(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(4,6,0),14),0)

    def test_second_matching_row(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(9,9,0),14),7)

    def test_wildcard_cell_not_substitution(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(9,9,0),13),13)

    def test_unmatched_context_preserves_requested(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(1,1,1),14),14)

    def test_unlisted_candidate_preserved(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(4,6,0),255),255)

    def test_header_input_metadata_not_candidate(self):
        self.assertEqual(matrix_ref(HEADER,ROWS,(4,6,0),52),52)

    def test_bad_dimensions_rejected(self):
        for header,rows,context in ((HEADER[:-1],ROWS,(4,6,0)),
                                    (HEADER,ROWS[:1],(4,6,0)),
                                    (HEADER,(ROW_A[:-1],ROW_B),(4,6,0)),
                                    (HEADER,ROWS,(4,6))):
            with self.assertRaises(ValueError):
                matrix_ref(header,rows,context,1)

    def test_non_byte_rejected(self):
        for v in (-1,256,True,1.0,WILD):
            with self.assertRaises(ValueError):
                matrix_ref(HEADER,ROWS,(4,6,0),v)
            with self.assertRaises(ValueError):
                matrix_ref(HEADER,ROWS,(4,v,0),1)


class WriteScopeTests(unittest.TestCase):
    def test_exact_producer_locations_and_width(self):
        for offset,size in SIZED:
            self.assertTrue(write_allowed(SCRATCH+offset,size,SIZED,"policy"))
        self.assertFalse(write_allowed(SCRATCH+0x34,1,SIZED,"policy"))
        self.assertFalse(write_allowed(SCRATCH+0x35,1,SIZED,"policy"))

    def test_packed_extent_and_gaps(self):
        for address in (SCRATCH-1,SCRATCH+1,SCRATCH+EXTENT):
            self.assertFalse(write_allowed(address,1,SIZED,"policy"))

    def test_active_settings_never_writeable(self):
        for phase in ("matrix","policy","tail","nested","producer"):
            self.assertFalse(write_allowed(FILM_STATE,1,SIZED,phase))

    def test_matrix_and_tail_stack_only(self):
        for phase in ("matrix","tail"):
            self.assertTrue(write_allowed(SP-4,4,SIZED,phase))
            self.assertFalse(write_allowed(SCRATCH,1,SIZED,phase))
            self.assertFalse(write_allowed(FLAG,1,SIZED,phase))

    def test_nested_flag_only_beyond_stack(self):
        self.assertTrue(write_allowed(FLAG,1,SIZED,"nested"))
        self.assertFalse(write_allowed(SCRATCH,1,SIZED,"nested"))
        self.assertFalse(write_allowed(FLAG,4,SIZED,"nested"))

    def test_unknown_phase_invalid_size_and_stack_overflow(self):
        self.assertFalse(write_allowed(SCRATCH,1,SIZED,"unknown"))
        self.assertFalse(write_allowed(STACK,4,SIZED,"unknown"))
        self.assertFalse(write_allowed(STACK,0,SIZED,"policy"))
        self.assertFalse(write_allowed(SP-1,4,SIZED,"policy"))

    def test_next_gate_excluded_in_each_phase(self):
        for address,ranges in ((POLICY_STOP,POLICY_RANGES),(RECURSIVE_GATE,TAIL_RANGES),
                               (INNER_GATE,NESTED_RANGES)):
            self.assertFalse(any(lo<=address<hi for lo,hi in ranges))


if __name__=="__main__":
    unittest.main()
