import unittest
from tools.x100f_memory_ownership_audit import (interval, overlap, disjoint, budget, CAP,
    classify_fixed_boot_span, STOCK_BOOT_EXCLUSIONS, XPAN_GAP)

class MemoryOwnershipTest(unittest.TestCase):
    def test_half_open_abutting(self):
        self.assertFalse(overlap((0,4),(4,8)))
        disjoint([(4,8),(0,4)])
    def test_collisions(self):
        for spans in ([(0,4),(3,8)],[(2,8),(2,3)],[(0,8),(2,4)]):
            with self.subTest(spans=spans), self.assertRaises(ValueError):disjoint(spans)
    def test_interval_boundaries(self):
        self.assertEqual(interval(0,8,8),(0,8))
        self.assertEqual(interval(2**32-1,1,2**32),(2**32-1,2**32))
        for args in ((-1,1,8),(0,0,8),(7,2,8),(8,1,8),(0,1,2**32+1),(True,1,8),(0,1.0,8)):
            with self.subTest(args=args), self.assertRaises(ValueError):interval(*args)
    def test_profile_budget(self):
        direct=budget(7197,2660);full=budget(9769,48992)
        self.assertEqual(direct["aligned_total"],16272)
        self.assertEqual(direct["margin"],3184)
        self.assertTrue(direct["static_fit"])
        self.assertFalse(full["static_fit"])
        self.assertFalse(direct["placement_authorized"])
        self.assertFalse(full["placement_authorized"])
    def test_capacity_limit(self):
        for cap in (1,4096,16271,16272,CAP):
            d=budget(7197,2660,capacity=cap)
            self.assertEqual(d["static_fit"],cap>=16272)
            self.assertFalse(d["placement_authorized"])
    def test_overflow(self):
        for args in ((0,1),(1,-1),(2**32,1),(True,1),(1,2**32+1)):
            with self.subTest(args=args), self.assertRaises(ValueError):budget(*args)
    def test_xpan_gap_is_stock_l2_arena(self):
        a,b=XPAN_GAP
        result=classify_fixed_boot_span(a,b-a)
        self.assertEqual(result["decision"],"STOCK_RESERVED")
        self.assertEqual(result["stock_conflicts"],["mmu_l2_table_arena"])
        self.assertFalse(result["placement_authorized"])
        self.assertEqual(STOCK_BOOT_EXCLUSIONS["mmu_l2_table_arena"],(0x88000,0x108000))
        self.assertEqual(((a-0x88000)//0x400,(b-0x88000)//0x400),(492,511))
    def test_mmu_boundary_and_margin_no_placement(self):
        for a,n,hits in (
            (0x87fff,1,[]),(0x87fff,2,["mmu_l2_table_arena"]),
            (0x107c00,0x400,["mmu_l2_table_arena"]),
            (0x107fff,2,["mmu_l1_table","mmu_l2_table_arena"]),
            (0x108000,0x4000,["mmu_l1_table"]),
            (0x10bfff,2,["debug_buffer_0","mmu_l1_table"])):
            with self.subTest(a=a,n=n):
                r=classify_fixed_boot_span(a,n)
                self.assertEqual(r["stock_conflicts"],hits)
                self.assertFalse(r["placement_authorized"])
    def test_debug_initialized_ranges_and_unowned_rejected(self):
        disjoint(list(STOCK_BOOT_EXCLUSIONS.values()))
        for i,start in enumerate((0x10c000,0x12c004,0x14c008)):
            self.assertEqual(classify_fixed_boot_span(start,0x1fff4)["stock_conflicts"],["debug_buffer_"+str(i)])
        r=classify_fixed_boot_span(0x180000,4096)
        self.assertEqual(r["decision"],"UNOWNED_NOT_AUTHORIZED")
        self.assertFalse(r["placement_authorized"])
    def test_invalid_boot_span_fails_closed(self):
        for a,n in ((-1,4),(0,0),(True,1),(0xffffffff,2)):
            with self.subTest(a=a,n=n),self.assertRaises(ValueError):classify_fixed_boot_span(a,n)
    def test_no_authority_from_empty_or_large_space(self):
        self.assertFalse(budget(1,1,capacity=2**32)["placement_authorized"])

if __name__=="__main__":unittest.main()
