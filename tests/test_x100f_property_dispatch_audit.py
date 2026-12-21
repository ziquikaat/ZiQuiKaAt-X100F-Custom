import unittest
from tools.x100f_property_dispatch_audit import FIELDS, WB_FIELDS, location, is_recipe_property, convert_ref, UNSUPPORTED, STRIDE

class PropertyDispatchTest(unittest.TestCase):
    def test_active_and_seven_slots_disjoint(self):
        for prop in FIELDS:
            with self.subTest(prop=prop):
                self.assertEqual(len({location(prop,0,i)[0] for i in range(8)}),8)
                self.assertEqual(len({location(prop,0,i)[1] for i in range(8)}),8)
    def test_shadow_bank_is_distinct(self):
        for prop in (*FIELDS,*WB_FIELDS):
            for slot in range(8):
                a,m=location(prop,0,slot);b,n=location(prop,1,slot)
                self.assertEqual(b-a,STRIDE);self.assertIsNotNone(m);self.assertIsNone(n)
    def test_all_wb_pairs_unique_and_not_slot_scoped(self):
        points=set()
        for prop in WB_FIELDS:
            a,m=location(prop,0,7)
            self.assertEqual(location(prop,0,0),(a,m))
            points.add(a)
        self.assertEqual(len(points),24)
        self.assertTrue(points.isdisjoint({location(p,0,7)[0] for p in FIELDS}))
    def test_protected_scope(self):
        self.assertFalse(is_recipe_property(0x210))
        self.assertEqual(sum(is_recipe_property(p) for p in FIELDS),12)
        self.assertEqual(sum(is_recipe_property(p) for p in WB_FIELDS),18)
        for p,(label,_) in WB_FIELDS.items():
            self.assertEqual(is_recipe_property(p),"CUSTOM" not in label)
    def test_invalid_inputs_fail(self):
        for args in ((0,0,7),(0x2a,2,7),(0x2a,0,8),(0x2a,-1,0),(0x2a,False,7),(0x2a,0,True)):
            with self.subTest(args=args),self.assertRaises(ValueError):location(*args)
    def test_conversion_zero_not_error(self):
        rows=[(0,1,UNSUPPORTED,0),(1,2,3,2)]
        self.assertEqual(convert_ref(rows,0,1,4),(0,0))
        self.assertEqual(convert_ref(rows,0,1,3),(0,1))
        self.assertEqual(convert_ref(rows,999,1,4),(0,1))
    def test_conversion_duplicates_take_first(self):
        rows=[(5,0,90,80),(5,1,91,81)]
        self.assertEqual(convert_ref(rows,5,1,3),(90,0))
        self.assertEqual(convert_ref(rows,1,0,3),(91,0))

if __name__=="__main__":unittest.main()
