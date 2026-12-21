# FJ-064 — Full SD Boot six-ISP placement

Base `main`: `f50e4315566c16f45b51a60e15eea13b0cca4902` (PR #19 merged).
Owner artifacts and 107 recipes preserved. No original file, binary, raw
dump, or device code is included. Generator/build, SD, camera, USB, flash,
and NVRAM were not run.

## Verdict

`NO_QUALIFIED_PLACEMENT_FOUND / DESIGN_CONDITIONAL / HARDWARE_NO_GO`

Owner Full remains the preferred foundation, and direct branches from all six
ISP sites to any address inside the 44,969,984-byte image are within ARM BL
range. Capacity and branch range are not the blockers. Ownership, lifetime,
executable permission, cache publication, and rollback are.

## Candidate classes

| Candidate | Capacity/alignment | Evidence | Decision |
|---|---:|---|---|
| L2 slot 492 `[0x103000,0x103400)` | 1,024 B; engine+table 896 B | Reset-vector preload helper; possible early lifetime only | Reject for persistent engine until re-entry/allocator exclusion proven |
| L2 slots 493–510 | 18,432 B | Stock L2 allocator arena | Reject; FJ-045/FJ-060 conflict unresolved |
| Raw-section-1 helper slot `0xcc17a8` | 80 B proven replacement | Three direct callers; loader demand-load lifecycle/fail-stop unqualified | Too small; adjacent bytes unowned |
| Gap after section-0 BSS `[0x7fec0,0x1e0000)` | 1,442,112 B; contains L1/L2/helper structures | Loader/MMIO/page-table/stack/heap use not closed | Unowned |
| Gap after section-1 `[0x613c90,0x6f0000)` | 902,000 B zero in image | No section/BSS declaration; likely runtime heap/buffer/stack or reserved span | Investigate first, do not use yet |
| Gap after section-2 `[0x780330,0x950000)` | 1,899,728 B zero | No ownership/lifetime/permission contract | Unowned |
| Gaps after section-3/4 BSS | 452,384 B and 455,456 B zero | No allocator exclusion or executable contract | Unowned |
| Declared BSS | Large | Stock-owned writable state, cleared/managed by loader/runtime | Reject without subrange reservation |
| Section-7 resources | 8,294,400 B | Stock resource data; execution permission and consumer lifetime unproven | Reject |
| Append beyond `ffboot.bin` | Unknown | Boot-ROM load length/header/section-table contract unproven | Reject until primary contract |

Zero bytes are not free RAM. Prior exact-model work found no
`memory-reservations` artifact, no independently owned carrier, and no
address/size/owner/lifetime/loader/permissions/rollback contract. Native heap
or pool allocation cannot be invoked safely from available evidence: allocator
identity, executable permission, lifetime across ISP calls, fragmentation,
failure behavior, and publication ordering are not closed.

## Conditional integration design

If a qualified persistent interval of at least 896 bytes, 4-byte aligned and
executable, is supplied outside the L2 arena:

1. place the existing 636-byte six-hook engine and 260-byte one-entry table
   there without Micro Hook1/Hook2/Hook3;
2. patch only the six known ISP prologues to branch directly to their engine
   handlers, preserving displaced stock behavior on miss/disable;
3. install and read back engine/table before publishing any branch;
4. perform required instruction/data cache and TLB maintenance with checked
   status;
5. publish branches transactionally or fail to stock without partial hooks;
6. prove selector update/clear, Live View, still/JPEG, Cancel/stock return,
   C1–C7 untouched, and no NVRAM writes before hardware qualification.

This is a design contract, not a build authorization.

## Smallest missing dependency

One exact X100F 2.12 primary artifact or bounded trace proving a persistent
executable interval outside L2: address, size, alignment, owner/allocator
exclusion, lifetime across reset/resume and ISP calls, permissions, cache
publication, and rollback. The first investigation target is the undeclared
gap after section-1, but it must be proven not to be heap, stack, framebuffer,
DMA, or another runtime reservation.

Hardware NOT_RUN, SD NOT_QUALIFIED, deployment BLOCKED, 0/107
camera-qualified.
