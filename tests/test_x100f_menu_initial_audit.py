"""Pure projection tests (synthetic table, no camera data)."""
import unittest
from tools.x100f_menu_initial_audit import expected_value

def table(index,raw):
    rows=[(0,0,256+i,0) for i in range(index+1)]
    rows[index]=(0,0,raw,0)
    return rows

class InitialValueTests(unittest.TestCase):
    def test_base_value(self):
        self.assertEqual(expected_value({470:table(3,2)},2,1,13),(3,0))
    def test_monochrome_parent(self):
        self.assertEqual(expected_value({472:table(8,7)},7,1,13),(7,0))
    def test_acros_parent(self):
        self.assertEqual(expected_value({471:table(16,14)},14,1,13),(15,0))
    def test_quick_child_preserved(self):
        self.assertEqual(expected_value({471:table(18,16)},16,1,3),(18,0))
    def test_other_command_preserves_child(self):
        self.assertEqual(expected_value({472:table(10,9)},9,2,13),(10,0))
    def test_unsupported(self):
        self.assertEqual(expected_value({470:table(3,2)},255,1,13),(0,1))
    def test_out_of_domain(self):
        with self.assertRaises(ValueError):expected_value({},256,1,13)
        with self.assertRaises(ValueError):expected_value({},1,0,13)
        with self.assertRaises(ValueError):expected_value({},1,1,14)

