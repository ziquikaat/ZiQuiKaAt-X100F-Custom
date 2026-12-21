"""Fail-closed abstract L2 demand inference rules for FJ-060/FJ-061.

No firmware bytes or device code. Every material invariant must be supplied
explicitly; absence of evidence yields UNKNOWN.
"""

from dataclasses import dataclass

SECTION = 1 << 20
U32 = 1 << 32
SAFE_FRESH_LIMIT = 492


@dataclass(frozen=True)
class Mapping:
    start: int | None
    length: int | None
    context: str | None = None
    lifecycle_known: bool = False


@dataclass(frozen=True)
class Evidence:
    producer_set_complete: bool = False
    indirect_edges_closed: bool = False
    context_identity_known: bool = False
    lifecycle_reuse_known: bool = False
    free_list_integrity_known: bool = False
    reset_init_known: bool = False
    other_writers_closed: bool = False
    one_table_per_context_section: bool = False
    feasible_fresh_sequence_proven: bool = False


def partial_sections(mapping: Mapping) -> set[tuple[str, int]] | None:
    if mapping.start is None or mapping.length is None:
        return None
    if mapping.context is None or not mapping.lifecycle_known:
        return None
    if mapping.start < 0 or mapping.length <= 0:
        return None
    if mapping.start >= U32 or mapping.length > U32:
        return None
    end = mapping.start + mapping.length
    # Exact 2^32 end semantics are not established here; fail closed rather
    # than inventing section 4096 or wrapping to section 0.
    if end >= U32:
        return None
    return {
        (mapping.context, mapping.start // SECTION),
        (mapping.context, end // SECTION),
    }


def verdict(mappings: list[Mapping], evidence: Evidence) -> str:
    required = (
        evidence.producer_set_complete,
        evidence.indirect_edges_closed,
        evidence.context_identity_known,
        evidence.lifecycle_reuse_known,
        evidence.free_list_integrity_known,
        evidence.reset_init_known,
        evidence.other_writers_closed,
        evidence.one_table_per_context_section,
    )
    if not mappings or not all(required):
        return "UNKNOWN"
    sections: set[tuple[str, int]] = set()
    for mapping in mappings:
        found = partial_sections(mapping)
        if found is None:
            return "UNKNOWN"
        sections.update(found)
    if len(sections) <= SAFE_FRESH_LIMIT:
        if evidence.feasible_fresh_sequence_proven:
            return "CONTRADICTION"
        return "ARITHMETIC_FIT"
    if evidence.feasible_fresh_sequence_proven:
        return "OVERLAP_REACHABLE"
    return "BOUND_INSUFFICIENT"


def high_water(
    live_distinct_counts: list[int | None],
    *,
    reuse_invariant_proven: bool = False,
    trace_complete: bool = False,
) -> int | None:
    if not reuse_invariant_proven or not trace_complete:
        return None
    if not live_distinct_counts:
        return None
    if any(count is None or count < 0 for count in live_distinct_counts):
        return None
    return max(live_distinct_counts)
