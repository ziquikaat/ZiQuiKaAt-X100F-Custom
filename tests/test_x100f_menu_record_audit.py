import unittest
from tools import x100f_menu_record_audit as m
class PublicationOracleTest(unittest.TestCase):
    def setUp(self):
        self.before=bytes(range(40))
        self.header=bytes((13,3,214,1,11,0,0,0))+bytes(12)
        self.rows=(0,3,1,14,13,2,4,6,5)
    def expected(self, root=(8,1,9,0), aux_index=2):
        return m.expected_record(self.before,self.header,self.rows,root,aux_index)
    def test_expected_fields(self):
        r=self.expected()
        self.assertEqual(r[:3],bytes((2,13,3)))
        self.assertEqual(int.from_bytes(r[8:10],"little"),470)
        self.assertEqual([int.from_bytes(r[i:i+4],"little") for i in (4,12,16,20,24,28,32,36)],[0,5,1,8,1,9,1,0])
    def test_preserved_padding(self):
        r=self.expected()
        for i in (3,10,11):self.assertEqual(r[i],self.before[i])
    def test_invalid_selection(self):
        for root,aux in (((9,1,9,0),2),((0,1,9,0),9),((-1,1,9,0),2)):
            with self.assertRaises(Exception):self.expected(root,aux)
    def test_descriptor_identity(self):
        with self.assertRaises(Exception):m.expected_record(self.before,bytes(20),self.rows,(0,0,9,0),0)
    def test_trace_shape(self):
        self.assertEqual(len(m.READS),17)
        self.assertEqual(len(m.WRITES),24)
        self.assertEqual(len({i for _,off,n in m.WRITES for i in range(off,off+n)}),37)
    def test_code_bound(self):
        self.assertTrue(m.allowed_code(m.STOP))
        for pc in (0,0xb51618,0xb51684,0x1363b02,0x1363b10):
            self.assertFalse(m.allowed_code(pc))
if __name__=="__main__":unittest.main()
