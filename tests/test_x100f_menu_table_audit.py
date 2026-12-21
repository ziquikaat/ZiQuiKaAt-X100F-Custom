import unittest,struct
from tools.x100f_menu_table_audit import descriptor,scan,table,SENTINEL

def fixture():
    b=bytearray(512)
    struct.pack_into("<7I",b,0,(470<<16)|0x203,15,0,0,64,128,91)
    struct.pack_into("<6I",b,64,2,0,3,0,SENTINEL,0)
    b[224:272]=b"\xff"*48
    return b

class MenuTableTest(unittest.TestCase):
    def test_valid(self):
        b=fixture();span=(0,len(b))
        self.assertEqual(table(b,span,64,128),((2,0),(3,0)))
        self.assertEqual(descriptor(b,span,0)["property"],470)
        self.assertEqual(len(scan(b,span,470)),1)
        self.assertEqual(scan(b,span,471),[])
    def test_truncated(self):
        b=fixture()
        self.assertIsNone(table(b,(0,271),64,128))
        self.assertIsNone(descriptor(b,(0,27),0))
    def test_duplicate(self):
        b=fixture();struct.pack_into("<I",b,72,2)
        self.assertIsNone(descriptor(b,(0,len(b)),0))
    def test_malformed_sentinel(self):
        for pos in (84,224,271):
            b=fixture();b[pos]^=1
            self.assertIsNone(descriptor(b,(0,len(b)),0))
    def test_overlapping_or_unaligned(self):
        b=fixture()
        for vals,rows in ((64,64),(65,128),(64,66),(64,72),(64,76)):
            with self.subTest(vals=vals,rows=rows):
                self.assertIsNone(table(b,(0,len(b)),vals,rows))
    def test_child_word_is_not_discarded(self):
        b=fixture();struct.pack_into("<I",b,68,28)
        self.assertEqual(table(b,(0,len(b)),64,128),((2,28),(3,0)))
    def test_premature_row_sentinel(self):
        b=fixture();b[176:224]=b"\xff"*48
        self.assertIsNone(descriptor(b,(0,len(b)),0))

if __name__=="__main__":unittest.main()
