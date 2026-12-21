"""Abstract L2 demand inference rules for FJ-060.

This module contains no firmware bytes or device code. It only evaluates
whether supplied abstract evidence is sufficient to bound fresh L2 slots.
"""

from dataclasses import dataclass

SECTION = 1 << 20
U32 = 1 << 32
SAFE_FRESH_LIMIT = 492


@dataclass(frozen=True)
class Mapping:
    start: int | None
    length: int | None
    context: str = "default"
    lifecycle_known: bool = True


def partial_sections(mapping: Mapping) -> set[tuple[str, int]] | None:
    """Return endpoint sections that may need L2 tables, or None if unknown."""
    if mapping.start is None or mapping.length is None:
        return None
    if not mapping.lifecycle_known:
        return None
    if mapping.start < 0 or mapping.length < 0:
        return None
    if mapping.start >= U32 or mapping.length > U32:
        return None
    if mapping.length == 0:
        return set()
    end = mapping.start + mapping.length
    if end > U32:
        return None
    # The exact mapping route requests allocator checks for start and
    # start+length. Interior whole sections do not by themselves imply L2.
    return {
        (mapping.context, mapping.start // SECTION),
        (mapping.context, end // SECTION),
    }


def verdict(
    mappings: list[Mapping],
    *,
    indirect_edges_closed: bool,
    other_writers_closed: bool,
    free_list_integrity_known: bool = True,
) -> str:
    if not indirect_edges_closed or not other_writers_closed:
        return "UNKNOWN"
    if not free_list_integrity_known:
        return "UNKNOWN"
    sections: set[tuple[str, int]] = set()
    for mapping in mappings:
        found = partial_sections(mapping)
        if found is None:
            return "UNKNOWN"
        sections.update(found)
    if len(sections) <= SAFE_FRESH_LIMIT:
        return "ARITHMETIC_FIT"
    return "OVERLAP_REACHABLE"


def high_water(live_distinct_counts: list[int | None]) -> int | None:
    """Fresh-slot high-water under a proven free-list reuse invariant."""
    if any(count is None or count < 0 for count in live_distinct_counts):
        return None
    return max(live_distinct_counts, default=0)
