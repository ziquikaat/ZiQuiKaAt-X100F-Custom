# FJ-072 — DAT package coverage

Issue #29. Host-only, existing authorized inputs; no extraction/build/modify,
SD/camera/raw upload/flash dump/debug/download/self-merge.

## Verdict

`PACKAGE_COVERAGE_UNKNOWN / PARK_DATA_ONLY_RESOURCE_ROUTE`

## Correction

FJ-071 established storage-provider address space, not DAT package coverage.
Compressed or mapped DAT records could decode to the resource destination;
file/image size alone cannot exclude resource payload. That inference is
withdrawn.

## Source-to-destination coverage established

Exact DAT: 53,544,672 bytes. Pinned recipe maps ten regions:

| Record | DAT source | Source size | Compression | Decoded/RAM destination |
|---|---:|---:|---|---:|
| loader | 0x2025c | 262,144 | raw | 0x0 |
| section-0 | 0x6025c | 113,408 | raw | 0x40000 |
| section-table | 0x12025c | 1,024 | raw | 0x950000 |
| section-3 | 0x13025c | 236,160 | raw | 0x950400 |
| section-4 | 0x1b025c | 236,160 | raw | 0xa50400 |
| section-5 | 0x23025c | 2,031,616 | method4 | 0xb51000, decoded 4,267,284 |
| section-6 | 0x42025c | 3,866,624 | method4 | 0x135c000, decoded 6,746,112 |
| section-7 | 0x7d025c | 8,294,400 | raw | 0x22fa000 |
| section-1 | 0x127025c | 4,406,416 | raw | 0x1e0000 |
| section-2 | 0x183025c | 590,640 | raw | 0x6f0000 |

Header block source `0x46c`, size 2,048. Known mapped source ends at
`0x18c058c`; DAT tail from there to `0x33106e0` is 27,590,996 bytes, plus
smaller inter-region gaps. Existing pinned parser/recipe does not expose a
complete package directory or source-to-storage-destination mapping for
those bytes. Therefore neither resource coverage nor absence is established.
Numeric offset matches would not be identity proof.

## Decision

Park data-only resource route until genuinely new input: complete exact
DAT package directory/mapping evidence, privately held exact-model resource
file with provenance, or narrowly scoped qualified read-only observation.
No repetitive research job.

Hardware colour NOT_RUN; 0/107; deployment BLOCKED.
