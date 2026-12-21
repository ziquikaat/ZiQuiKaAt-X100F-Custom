import struct
import unittest
from tools.x100f_native_reference_audit import mov_pair, arm_bl, scan, find_labels, wrapper_edges

def mov(base,r,v):
    return base | r<<12 | ((v&0xf000)<<4) | (v&0xfff)

def pair(r,value):
    return mov(0xe3000000,r,value&0xffff),mov(0xe3400000,r,value>>16)

class NativeReferenceAuditTest(unittest.TestCase):
    def test_exact(self):
        for v in (0,1,0x1234abcd,0xffffffff):
            self.assertEqual(mov_pair(*pair(3,v)),(3,v))
    def test_register_and_condition(self):
        a,b=pair(3,0x1234abcd)
        for x,y in ((a,b^0x1000),(a^0x10000000,b),(a,b^0x10000000),(a,a),(b,a),pair(15,0)):
            self.assertIsNone(mov_pair(x,y))
    def test_no_cross_region_or_nonadjacent_pair(self):
        a,b=pair(0,0x12345678)
        raw=struct.pack("<III",a,b,0)
        targets={0x12345678:"x"}
        self.assertEqual(scan(raw,[(0,12)],targets),[(0,4,0,0x12345678)])
        self.assertEqual(scan(raw,[(0,4),(4,12)],targets),[])
        self.assertEqual(scan(struct.pack("<III",a,0,b),[(0,12)],targets),[])
        self.assertEqual(scan(raw,[(0,7)],targets),[])
    def test_no_near_matches(self):
        raw=struct.pack("<II",*pair(4,0x12345678))
        self.assertEqual(scan(raw,[(0,8)],{0x12345679:"near"}),[])
    def test_label_scope_and_ambiguity(self):
        raw=b"foo\x00foo\x00bar\x00"
        self.assertEqual(find_labels(raw,[(4,12)],(b"foo",b"bar")),{4:"foo",8:"bar"})
        for spans in ([(0,12)],[(1,4)],[(4,7)]):
            with self.assertRaises(ValueError):find_labels(raw,spans,(b"foo",b"bar"))
    def test_branch(self):
        self.assertEqual(arm_bl(0x100,0xeb000002),0x110)
        self.assertEqual(arm_bl(0x100,0xebfffffc),0xf8)
        for word in (0xea000002,0xfa000002,0x1b000002,0):
            self.assertIsNone(arm_bl(0x100,word))
    def test_wrapper_bounds(self):
        raw=struct.pack("<III",0xeb000000,0,0xebfffffc)
        self.assertEqual(wrapper_edges(raw,(0,12),{"next":8,"back":0}),{"next":[0],"back":[8]})
        for bounds in ((0,13),(1,8),(-4,8),(8,4)):
            with self.assertRaises(ValueError):wrapper_edges(raw,bounds,{"x":8})

if __name__=="__main__": unittest.main()
