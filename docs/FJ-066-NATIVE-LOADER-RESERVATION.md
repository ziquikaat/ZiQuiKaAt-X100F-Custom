# FJ-066 — native loader reservation mechanism

Base `main`: `60d297a7b58cca061d538bab04b2b4d46bae963b` (PR #21 merged).
Owner files and 107 recipes preserved. No binary/raw dump/device code
included. Generator/build, SD, camera, USB, flash, and NVRAM were not run.

## Verdict

`NO_QUALIFIED_LOADER_RESERVATION_MECHANISM / STOP_BRANCH / HARDWARE_NO_GO`

The section table is structurally extensible-looking, but available evidence
does not prove that stock loader will allocate, map executable, preserve, or
fail safely for an added FujiOS section or expanded allocation.

## Section-table structure

- Table at `0x00950000` points to records at `0x00950040`, a secondary record
  at `0x009501a8`, and a tail structure at `0x009501c8`; preloaded flag is 1.
- Nine 36-byte records have IDs 0–8, followed by terminator ID `0xff`.
  Fields are consistent with ID, load address, loaded size, BSS address/size,
  source/storage extent, and flags.
- Section-1 record: load `0x001e0000`, loaded size `0x433c90`, no BSS,
  separate source/storage extent. Section-2 begins at `0x006f0000`.
- No record declares a FujiOS reservation, free executable interval, owner,
  lease, alignment rule, permission bits, or rollback contract.

## Why adding/expanding is not qualified

1. Consumer closure is absent: no proven loader iteration bound, ID validity,
   duplicate/unknown-ID handling, source format/compression, or checksum.
2. Allocation semantics are absent: load/source/mapping extents do not prove
   allocator exclusion from heap/stack/DMA/framebuffer or lifetime across
   reset/resume and ISP calls.
3. Permissions are absent: no evidence an added/expanded interval is mapped
   executable with required cache/TLB behavior in every context.
4. Failure semantics are adverse/unknown: prior exact-model work found stock
   demand-load can mark loaded/signal before error handling and consumers can
   treat failure as success; no terminal fail-to-stock boundary is qualified.
5. Expanding section-1 into the following gap would rely on the same
   unowned interval rejected in FJ-065 and could shift loader/source
   interpretation without moving stock sections.
6. Adding ID 9 before terminator is only a structural hypothesis. It does not
   establish source data location, preload behavior, demand-load trigger,
   publication ordering, or recovery.

## Required primary evidence

A revision-pinned exact X100F 2.12 loader contract or qualified trace showing
record iteration/validation, source format, allocation exclusion, executable
mapping/cache behavior, lifetime, failure terminal/rollback, and recovery for
an added or expanded section. Without it, stop this branch rather than scan
more gaps or trial-edit the table.

Hardware NOT_RUN, SD NOT_QUALIFIED, deployment BLOCKED, 0/107
camera-qualified.
