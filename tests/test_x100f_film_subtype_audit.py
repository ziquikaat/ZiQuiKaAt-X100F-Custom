import unittest
from tools.x100f_film_subtype_audit import expected_branch
class FilmSubtypeTests(unittest.TestCase):
    def test_remembered_wins(self):
        for sel in (7,15):
            self.assertEqual(expected_branch(sel,7,7,17,17,0),(17,[(0x1d6,17,0)],0))
    def test_explicit_mono(self):
        for sel in range(8,12):
            self.assertEqual(expected_branch(sel,8,8,17,17,0),(8,[(0x1d8,8,0),(0x1d6,8,0)],0))
    def test_explicit_acros(self):
        for sel in range(16,20):
            self.assertEqual(expected_branch(sel,15,15,17,17,0),(15,[(0x1d7,15,0),(0x1d6,15,0)],0))
    def test_invalid_remembered_flag(self):
        self.assertEqual(expected_branch(7,7,7,255,0,1),(0,[(0x1d6,255,0)],1))
    def test_other_selector_no_subtype(self):
        for sel in (6,12,13,14,20):
            self.assertEqual(expected_branch(sel,0,0,17,17,0),(0,[(0x1d6,0,0)],0))
