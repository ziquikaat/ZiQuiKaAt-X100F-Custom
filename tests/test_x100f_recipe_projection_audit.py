import unittest
from collections import Counter
from tools.x100f_recipe_projection_audit import (
    candidate_values, exact_mapping, record_fields, safe_record_shape,
    boundary_records, aggregate_results, WIRE_FILM, WIRE_WB, WB_SOURCES)
from tools.x100f_memory_ownership_audit import synthetic_blob
from tools.x100f_property_dispatch_audit import WB_NAMES, is_recipe_property
from tools.x100f_color_route_audit import MODES
from standalone.recipe_pack import FILMS, WB
class RecipeProjectionTest(unittest.TestCase):
    def setUp(self):
        self.spec=candidate_values()
        self.index={(p,v):(raw, WB.index(v) if p==0x1ae else 0, wire,label)
                    for p,label,v,raw,wire in self.spec}
    def test_mapping_domains(self):
        self.assertEqual(len(self.spec),307)
        self.assertEqual(len(self.index),307)
        self.assertEqual([self.index[0x1d6,v][2] for v in FILMS],list(WIRE_FILM))
        self.assertEqual([self.index[0x1ae,v][2] for v in WB],list(WIRE_WB))
    def test_nonidentical_encodings(self):
        self.assertEqual(self.index[0x1ed,0][0],0)
        self.assertEqual(self.index[0x1ee,0][0],4)
        self.assertEqual(self.index[0x1b0,-4][2],0x8000)
        self.assertEqual(self.index[0x1ef,-2][2],(-20)&0xffffffff)
    def test_wire_roundtrip(self):
        self.assertEqual(exact_mapping([(4,0,7,123)],4,123),7)
        for rows,r,w in (([(4,0,7,123)],4,124), ([(4,0,7,123),(4,0,8,124)],4,123),
                         ([(4,0,7,123),(5,0,8,123)],4,123), ([(4,0,0x7ffffffe,123)],4,123)):
            with self.assertRaises(ValueError):exact_mapping(rows,r,w)
    def test_protected_scope(self):
        self.assertTrue(all(is_recipe_property(p) for p,*_ in self.spec))
        self.assertEqual(len({p for p,l,*_ in self.spec if l.startswith("wb_shift_")}),18)
    def test_existing_255(self):
        _,records=synthetic_blob()
        self.assertEqual(len(records),255)
        for r in records:
            fields,source=record_fields(r,self.index)
            self.assertEqual(source,WB_NAMES.index(WB_SOURCES[r[2]]))
            self.assertNotIn(source,(1,2,3))
            self.assertEqual(0x1af in fields,r[2]==8)
    def test_all_film_wb_pairs(self):
        rs=boundary_records()
        self.assertEqual(len(rs),135)
        self.assertEqual(len({(r[1],r[2]) for r in rs}),135)
        for r in rs:
            fields,source=record_fields(r,self.index)
            self.assertEqual(0x1ed in fields,r[1]<6)
            self.assertEqual(0x1af in fields,r[2]==8)
    def test_invalid_shape(self):
        _,records=synthetic_blob()
        for at,bad in ((0,0),(1,15),(2,9),(3,4),(4,3),(5,5),(7,255),(10,15)):
            r=bytearray(records[0]);r[at]=bad
            with self.assertRaises(ValueError):safe_record_shape(r)
    def test_missing_mapping_refuses(self):
        _,records=synthetic_blob()
        with self.assertRaises(KeyError):record_fields(records[0],{})
    def test_aggregation_blocks_special_and_bad_field(self):
        # Deliberately substitute correct internal WB selector for test mode.
        from tools.x100f_color_route_audit import WB_SELECTORS
        for mode,source in zip(WB,WB_SOURCES):
            p=0x1ae;raw,_,wire,label=self.index[p,mode]
            self.index[p,mode]=(raw,WB_SELECTORS.index(WB_NAMES.index(source)),wire,label)
        r=boundary_records()
        res=aggregate_results(r,self.index,lambda *args:True,lambda *args:True)
        self.assertEqual(res["all_tested_fields_exact"],6*9*len(MODES)*2)
        self.assertEqual(res["refused"],9*9*len(MODES)*2)
        res=aggregate_results(r,self.index,lambda p,*args:p!=0x1d6,lambda *args:True)
        self.assertEqual(res["all_tested_fields_exact"],0)
        self.assertFalse(res["actual_camera_apply"])
