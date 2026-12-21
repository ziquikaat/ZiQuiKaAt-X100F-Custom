import unittest
from tools import x100f_menu_dispatch_audit as m
class MenuDispatchOracleTests(unittest.TestCase):
    def test_block_projection(self):
        prior=bytes(range(108));one=b"\x35"*80;two=b"\x61"*20
        record=bytes(range(40));r=m.expected_block(prior,one,two,record)
        self.assertEqual(r[:100],one+two)
        self.assertEqual(r[100:102],record[8:10])
        self.assertEqual(r[104:108],record[12:16])
        self.assertEqual(r[102:104],prior[102:104])
    def test_input_lengths(self):
        for args in ((bytes(107),bytes(80),bytes(20),bytes(40)),(bytes(108),bytes(79),bytes(20),bytes(40)),(bytes(108),bytes(80),bytes(19),bytes(40)),(bytes(108),bytes(80),bytes(20),bytes(39))):
            with self.assertRaises(ValueError):m.expected_block(*args)
    def test_temporary_record_padding(self):
        r=m.stack_record(bytes(range(40)))
        self.assertEqual(tuple(i for i,v in enumerate(r) if v!=i),(3,10,11))
    def test_copy_regions_disjoint(self):
        for d,s,n,_ in m.COPIES:
            self.assertTrue(d+n<=s or s+n<=d)
        self.assertEqual(sum(x[2] for x in m.COPIES),100)
    def test_getter_sequence(self):
        self.assertEqual(tuple(x[3:] for x in m.GETTERS),((8,2),(12,4),(8,2)))
        self.assertEqual(len(m.GET_READS),42)
    def test_code_bound(self):
        self.assertTrue(m.within(m.OUTER,m.CALLER_RANGES))
        self.assertFalse(m.within(m.NEXT,m.CALLER_RANGES))
        self.assertFalse(m.within(m.OUTER+1,m.CALLER_RANGES))
if __name__=="__main__":unittest.main()
