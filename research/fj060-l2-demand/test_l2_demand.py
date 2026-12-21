import unittest

from l2_demand import Mapping, high_water, partial_sections, verdict

CLOSED = {
    "indirect_edges_closed": True,
    "other_writers_closed": True,
}


class L2DemandTests(unittest.TestCase):
    def test_aligned_full_section_endpoints(self):
        self.assertEqual(
            partial_sections(Mapping(0x80000000, 0x40000000)),
            {("default", 0x800), ("default", 0xC00)},
        )

    def test_partial_and_boundary_spanning(self):
        self.assertEqual(
            partial_sections(Mapping(0x8400D000, 0x8000)),
            {("default", 0x840)},
        )
        self.assertEqual(
            partial_sections(Mapping(0xFFFF0, 0x20)),
            {("default", 0), ("default", 1)},
        )

    def test_release_reuse_high_water(self):
        self.assertEqual(high_water([10, 492, 3, 491]), 492)
        self.assertIsNone(high_water([10, None]))

    def test_multi_context_duplicates_count_separately(self):
        mappings = [
            Mapping(0, 1, "a"),
            Mapping(0, 1, "b"),
        ]
        self.assertEqual(verdict(mappings, **CLOSED), "ARITHMETIC_FIT")

    def test_missing_producer_or_indirect_edge_unknown(self):
        self.assertEqual(
            verdict([Mapping(None, 0x1000)], **CLOSED),
            "UNKNOWN",
        )
        self.assertEqual(
            verdict(
                [Mapping(0, 0x1000)],
                indirect_edges_closed=False,
                other_writers_closed=True,
            ),
            "UNKNOWN",
        )

    def test_unknown_lifecycle_unknown(self):
        self.assertEqual(
            verdict([Mapping(0, 0x1000, lifecycle_known=False)], **CLOSED),
            "UNKNOWN",
        )

    def test_491_492_493_boundary(self):
        for count, expected in [
            (491, "ARITHMETIC_FIT"),
            (492, "ARITHMETIC_FIT"),
            (493, "OVERLAP_REACHABLE"),
        ]:
            mappings = [Mapping(i << 20, 1) for i in range(count)]
            self.assertEqual(verdict(mappings, **CLOSED), expected)

    def test_overflow_unknown(self):
        self.assertEqual(
            verdict([Mapping(0xFFFFF000, 0x2000)], **CLOSED),
            "UNKNOWN",
        )


if __name__ == "__main__":
    unittest.main()
