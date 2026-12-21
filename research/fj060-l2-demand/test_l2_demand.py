import unittest

from l2_demand import Evidence, Mapping, high_water, partial_sections, verdict

CLOSED = Evidence(
    producer_set_complete=True,
    indirect_edges_closed=True,
    context_identity_known=True,
    lifecycle_reuse_known=True,
    free_list_integrity_known=True,
    reset_init_known=True,
    other_writers_closed=True,
    one_table_per_context_section=True,
)


def known(start, length, context="default"):
    return Mapping(start, length, context, lifecycle_known=True)


class L2DemandTests(unittest.TestCase):
    def test_aligned_full_section_endpoints(self):
        self.assertEqual(
            partial_sections(known(0x80000000, 0x40000000)),
            {("default", 0x800), ("default", 0xC00)},
        )

    def test_partial_and_boundary_spanning(self):
        self.assertEqual(
            partial_sections(known(0x8400D000, 0x8000)),
            {("default", 0x840)},
        )
        self.assertEqual(
            partial_sections(known(0xFFFF0, 0x20)),
            {("default", 0), ("default", 1)},
        )

    def test_defaults_fail_closed(self):
        self.assertEqual(verdict([Mapping(0, 1)], Evidence()), "UNKNOWN")
        self.assertEqual(verdict([], CLOSED), "UNKNOWN")
        self.assertIsNone(partial_sections(Mapping(0, 1)))

    def test_release_reuse_high_water_requires_evidence(self):
        self.assertIsNone(high_water([10, 492]))
        self.assertIsNone(
            high_water([], reuse_invariant_proven=True, trace_complete=True)
        )
        self.assertEqual(
            high_water(
                [10, 492, 3, 491],
                reuse_invariant_proven=True,
                trace_complete=True,
            ),
            492,
        )
        self.assertIsNone(
            high_water(
                [10, None],
                reuse_invariant_proven=True,
                trace_complete=True,
            )
        )

    def test_multi_context_duplicates_count_separately(self):
        mappings = [known(i << 20, 1, "a") for i in range(246)]
        mappings += [known(i << 20, 1, "b") for i in range(246)]
        self.assertEqual(verdict(mappings, CLOSED), "ARITHMETIC_FIT")
        mappings.append(known(246 << 20, 1, "b"))
        self.assertEqual(verdict(mappings, CLOSED), "BOUND_INSUFFICIENT")

    def test_missing_producer_or_indirect_edge_unknown(self):
        self.assertEqual(verdict([known(0, 0x1000)], Evidence()), "UNKNOWN")
        self.assertEqual(
            verdict(
                [Mapping(None, 0x1000, "default", True)],
                CLOSED,
            ),
            "UNKNOWN",
        )

    def test_unknown_lifecycle_unknown(self):
        self.assertEqual(
            verdict([Mapping(0, 0x1000, "default", False)], CLOSED),
            "UNKNOWN",
        )

    def test_491_492_493_boundary(self):
        for count, expected in [
            (491, "ARITHMETIC_FIT"),
            (492, "ARITHMETIC_FIT"),
            (493, "BOUND_INSUFFICIENT"),
        ]:
            mappings = [known(i << 20, 1) for i in range(count)]
            self.assertEqual(verdict(mappings, CLOSED), expected)

    def test_mutually_exclusive_493_not_overlap_without_sequence(self):
        mappings = [known(i << 20, 1) for i in range(493)]
        self.assertEqual(verdict(mappings, CLOSED), "BOUND_INSUFFICIENT")
        proven = Evidence(
            **{**CLOSED.__dict__, "feasible_fresh_sequence_proven": True}
        )
        self.assertEqual(verdict(mappings, proven), "OVERLAP_REACHABLE")

    def test_contradictory_overlap_evidence(self):
        proven = Evidence(
            **{**CLOSED.__dict__, "feasible_fresh_sequence_proven": True}
        )
        self.assertEqual(verdict([known(0, 1)], proven), "CONTRADICTION")

    def test_one_table_invariant_required(self):
        evidence = Evidence(
            **{**CLOSED.__dict__, "one_table_per_context_section": False}
        )
        self.assertEqual(verdict([known(0, 1)], evidence), "UNKNOWN")

    def test_overflow_and_u32_end_unknown(self):
        self.assertEqual(
            verdict([known(0xFFFFF000, 0x2000)], CLOSED),
            "UNKNOWN",
        )
        self.assertIsNone(partial_sections(known(0xFFFFF000, 0x1000)))
        self.assertIsNone(partial_sections(known(0, 0)))


if __name__ == "__main__":
    unittest.main()
