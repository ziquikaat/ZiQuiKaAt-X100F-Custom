import unittest

from tools import x100f_film_eligibility_audit as audit
from tools import x100f_film_policy_audit as base


class FilmEligibilityBoundaries(unittest.TestCase):
    def test_inner_entry_and_helper_qualified(self):
        self.assertTrue(audit.permitted_code(base.INNER_GATE))
        self.assertTrue(audit.permitted_code(0x14c95d0))
        self.assertTrue(audit.permitted_code(base.PRODUCER))
        self.assertTrue(audit.permitted_code(base.MATRIX))

    def test_gate_end_excluded(self):
        self.assertTrue(audit.permitted_code(audit.GATE_END-4))
        self.assertFalse(audit.permitted_code(audit.GATE_END))

    def test_unwind_boundaries(self):
        self.assertTrue(audit.permitted_unwind_code(0x14cdfcc))
        self.assertTrue(audit.permitted_unwind_code(0xc0f038))
        self.assertTrue(audit.permitted_unwind_code(0x14d345c))
        self.assertFalse(audit.permitted_unwind_code(0xc0f03c))
        self.assertFalse(audit.permitted_unwind_code(base.RECURSIVE_GATE))

    def test_stateful_callback_denied_in_both_phases(self):
        for pointer in (0xb52064,0xb51848,0xc1446c):
            self.assertFalse(audit.permitted_code(pointer))
            self.assertFalse(audit.permitted_unwind_code(pointer))

    def test_inner_writes_strict(self):
        footprint=frozenset({(0,1),(4,4)})
        self.assertTrue(audit.permitted_write(base.SCRATCH,1,footprint))
        self.assertTrue(audit.permitted_write(base.SCRATCH+4,4,footprint))
        self.assertFalse(audit.permitted_write(base.SCRATCH+1,1,footprint))
        self.assertFalse(audit.permitted_write(base.SCRATCH,4,footprint))
        self.assertFalse(audit.permitted_write(base.FILM_STATE,1,footprint))
        self.assertFalse(audit.permitted_write(base.SHADOW,1,footprint))

    def test_unwind_writes_stack_only(self):
        self.assertTrue(audit.permitted_unwind_write(base.STACK,4))
        self.assertTrue(audit.permitted_unwind_write(base.SP-8,8))
        for pointer in (base.SCRATCH,base.FILM_STATE,base.FLAG,base.SHADOW,base.STACK-1,base.SP):
            self.assertFalse(audit.permitted_unwind_write(pointer,1))
        self.assertFalse(audit.permitted_unwind_write(base.SP-1,2))
        self.assertFalse(audit.permitted_unwind_write(base.STACK,3))
        self.assertFalse(audit.permitted_unwind_write(base.STACK,True))

if __name__=="__main__":
    unittest.main()
