import unittest,struct
from tools.x100f_menu_resolver_audit import registry
class RegistryTest(unittest.TestCase):
    def test_valid(self):
        b=bytearray(160);struct.pack_into("<6I",b,0,0,64,4,96,0xff,0)
        self.assertEqual(registry(b,(0,len(b)),0),{0:64,4:96})
    def test_invalid(self):
        for k,v in ((256,64),(0xff,64),(4,65),(4,152)):
            b=bytearray(160);struct.pack_into("<4I",b,0,k,v,0xff,0)
            with self.assertRaises(ValueError):registry(b,(0,len(b)),0)
    def test_duplicate_sentinel_truncation(self):
        b=bytearray(160);struct.pack_into("<6I",b,0,4,64,4,96,0xff,0)
        with self.assertRaises(ValueError):registry(b,(0,len(b)),0)
        struct.pack_into("<I",b,8,5)
        with self.assertRaises(ValueError):registry(b,(0,20),0)
        struct.pack_into("<I",b,16,0xfe)
        with self.assertRaises(ValueError):registry(b,(0,len(b)),0)
if __name__=="__main__":unittest.main()
