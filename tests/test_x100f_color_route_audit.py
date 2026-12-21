import unittest
from tools.x100f_color_route_audit import (MODES,UNAVAILABLE,ROUTES,WB_SELECTORS,projection_eligible,wb_projection_eligible,policy_ref,override_ref)
class ProjectionTests(unittest.TestCase):
    def test_exact(self):
        for p in ROUTES:
            self.assertTrue(projection_eligible(MODES[0],p,4,4,False,1,0))
    def test_changed(self):
        for v in (0,5,UNAVAILABLE):
            self.assertFalse(projection_eligible(MODES[0],0x1ed,4,v,False,1,0))
    def test_invalid(self):
        for e in (True,1,None):
            self.assertFalse(projection_eligible(MODES[0],0x1ed,4,4,e,1,0))
    def test_no_policy_override(self):
        for a,f in ((0,0),(1,1),(0,1)):
            self.assertFalse(projection_eligible(MODES[0],0x1ed,4,4,False,a,f))
    def test_non_color_unknown_context_or_unqualified(self):
        for m,p in ((0xff,0x1ed),(0x2d,0x1ed),(MODES[0],0x210),(MODES[0],0x1d7)):
            self.assertFalse(projection_eligible(m,p,4,4,False,1,0))
    def test_wb_exact_custom_protected(self):
        t={0x1f1:[(0,(2,)*8)]}
        for wb,source in enumerate(WB_SELECTORS):
            self.assertEqual(wb_projection_eligible(MODES[0],wb,9,9,0,0,t),source not in (1,2,3))
    def test_wb_changed_or_invalid(self):
        t={0x1f1:[(0,(2,)*8)]}
        for m,wb,r,b,er,eb in ((0xff,0,9,9,0,0),(MODES[0],12,9,9,0,0),(MODES[0],0,19,9,0,0),(MODES[0],0,9,9,0,UNAVAILABLE),(MODES[0],0,9,9,0,1)):
            self.assertFalse(wb_projection_eligible(m,wb,r,b,er,eb,t))
    def test_wb_forced_or_missing_policy(self):
        for t in ({},{0x1f1:[(0,(4,)*8)]},{0x1f1:[(1,(2,)*8)]}):
            self.assertFalse(wb_projection_eligible(MODES[0],0,9,9,0,0,t))
    def test_policy_reference(self):
        rows=[(4,(2,)*8),(5,(1,)*8),(6,(0,)*8)]
        self.assertEqual(policy_ref(rows,MODES[0],4),(1,4,0,0))
        self.assertEqual(policy_ref(rows,MODES[0],6),(0,4,0,0))
        self.assertEqual(policy_ref(rows,0xff,4),(0,UNAVAILABLE,0,0))
        self.assertEqual(override_ref(0x20,0x1d6,4),0)
        self.assertEqual(override_ref(0x24,0x1d6,4),4)
