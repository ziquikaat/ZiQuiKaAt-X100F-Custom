# FJ-065 — section-1 gap memory ownership

Base `main`: `12ef604e5acfc01c8f8d4ab58fed616576acb5b0` (PR #20 merged).
Scope was only `[0x00613c90,0x006f0000)` in owner Full. Owner files and 107
recipes preserved; no binary/raw dump/device code included. Generator/build,
SD, camera, USB, flash, and NVRAM were not run.

## Verdict

`OWNERSHIP_UNKNOWN / DO_NOT_USE / HARDWARE_NO_GO`

The 902,000-byte interval is zero in the static image and large enough for
the 896-byte engine/table, but no positive allocation, exclusion, executable
permission, lifetime, cache-publication, or rollback evidence was found.

## Evidence

- Recipe/section table declares section-1 at `0x001e0000` with decoded size
  `0x433c90`, ending exactly at `0x00613c90`; section-2 begins at
  `0x006f0000`. No declared section or BSS interval covers the gap.
- Section-table records also carry separate allocation/mapping extents and
  flags. They do not declare this gap as a free, executable, independently
  owned subrange or provide an allocator lease for FujiOS.
- A bounded aligned-word scan found many values numerically inside the gap,
  dominated by instruction encodings and ASCII/resource data rather than
  proven pointers. This scan neither proves runtime use nor proves absence
  of use: computed addresses, DMA descriptors, stack/heap metadata, and
  indirect references are not closed.
- Prior exact-model evidence has no `memory-reservations` artifact or
  address/size/owner/lifetime/loader/permissions/rollback contract. Native
  heap/pool identity, executable permission, lifetime across ISP calls,
  fragmentation, failure behavior, and publication ordering remain unknown.
- Therefore heap, stack, framebuffer, DMA, alignment/reserve, and future
  section-expansion explanations cannot be excluded. Zero static bytes are
  not ownership.

## Decision

Do not place the engine/table in this gap and do not continue speculative
scanning of other gaps. A usable placement requires a primary exact-model
artifact or qualified trace naming a persistent executable interval and its
owner/allocator exclusion, lifetime across reset/resume and ISP calls,
permissions, cache publication, and rollback.

Hardware NOT_RUN, SD NOT_QUALIFIED, deployment BLOCKED, 0/107
camera-qualified.
