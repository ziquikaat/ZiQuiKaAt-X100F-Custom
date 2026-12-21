# FJ-017 live initialization / completion producer provenance — result

Status: FINITE PASS COMPLETE — STOP Fn3 static state-loop. Normal-entry
owner NOT established. Hardware NOT_RUN. Deployment BLOCKED. No
self-approval; awaiting lead review.
Read-only static analysis on exact image `analysis-only-stock-ram.bin`,
size 44,969,984, SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(rehashed every probe run). No project/upstream edits, installs,
external contact, VM, SD/device/flash/boot/hardware/settings/patch.
Evidence: `evidence.tsv`, reproducible `probe.py` + `scan.py` in this job.

## 1. State-zero and pre-zero helper (PROVEN)

- UI loop `0x13944f8` calls pre-zero `0x136746c` at `0x1394504`, then
  state-zero `0x1394170` at `0x1394508`. No direct BL caller and no
  aligned pointer word for `0x13944f8` in bounded scans: task entry is
  indirect; no claim about prior system state.
- `0x1394170` materializes base `0x1b56060`, r2=0, explicit STRH 0 to
  group0 at `0x1394184` (offset 0) and C_REC group70 at `0x139429c`
  (offset 140); zeroing continues through offset 344. This is actual
  initialization, not zero-image inference.
- Pre-zero `0x136746c` (sole BL caller `0x1394504`): conditional
  `0x14d6f6c`, sets byte `0x107c478=1`, calls `0x1454934`,
  `0x14b208c`, `0x14b20f8`, `0xbeea5c(0)`. The latter three are
  property/timer-style setup in the decoded slice; none writes mode
  byte or token slot directly in that slice.

## 2. Completion token producer (PROVEN allocation; delivery UNKNOWN)

New concrete edge closing the FJ-016 token-writer question:

- `0x1454934` (called only from pre-zero) allocates a completion token:
  `mov r0,#0x1000000; bl 0x149f008` at `0x1454978..7c`, builds a
  descriptor `{0x11b69f4,0x10819a4,0x11b4cb8,0x11bc8ec,token}` on the
  stack, calls `0x1531dbc`, stores the returned handle at ctx+0xf488.
- Allocator `0x149f008` returns `class<<24 | index<<16 | sequence`
  and increments the low-16 sequence in the class/index slot; for
  class1/index0 that slot is ctx+0xa560 (`0x11a7ef8`). So ctx+0xa560
  is allocator-owned runtime state, not a static table value: the
  40 words at `0x11a7ef8` are all zero in the image (BSS).
- Bounded scan of all 404 BL callers of `0x149f008` reconstructing the
  r0 immediate: class1 sites exist for indices 3..29, but the only
  class1/index0 site is `0x145497c` in pre-zero. A_SYS_INIT's expected
  token is therefore allocated during UI-loop entry, before state-zero.
- Completion matching `0x149f4d8` class1 branch `0x149f614` compares
  high-16 of ctx+4 against ctx+0xa560, then scans 30 token entries
  from literal `0x11a7ef8` (`0x149fa74`) decrementing counters.
- UNKNOWN: the delivery edge descriptor/task `0x1531dbc` -> event
  `0x801e` COMPLETE with ctx+4 equal to that token, and its ordering
  versus mode write and group0/C_REC dispatch. Do not assert the same
  COMPLETE suffices twice or that no interception occurs (FJ-016).
- S_REC `0x1381a1c` token compares ctx+0xa56c..0xa648 dispatch
  group94 ev59..95 (cols1; ev59 cbidx57 -> `0x1429bb0`, ev60..95 ->
  nested-reader callbacks `0x14296ac`..). Which nested reader returns
  3 in the normal sequence, with which token/order, remains UNKNOWN;
  ev59/A_SYS_WRITE_RTC returning 0 (FJ-016) is not that edge.

## 3. Mode=3 producer (UNKNOWN — indirect)

- Generic setter `0xbf8790` logs `eDscMode %d->%d` and unconditionally
  writes byte ctx+0xb1a0 at `0xbf8814`; sibling setters write
  ctx+0xb1a1 (`0xbf881c`, eDscModeLast) and ctx+0xb1a2 (`0xbf88a8`).
  Bounded scans: 0 direct BL callers, 0 aligned pointer words, 0
  movw/movt materializations for `0xbf8790` (word also absent for
  siblings). Dispatch is indirect and unresolved in this finite pass;
  absence is not proof of unreachability.
- Other mode writes are not the initial mode3 producer:
  `0xc07f94` writes literal 1 (init/reset candidate, clears
  b1a1..b1a5); `0xc0561c` rotates b1a2=b1a1, b1a1=b1a0, b1a0=b1a3,
  b1a3=0 (callers `0xc08b8c`, `0x14a7b18`); `0x13966dc` writes 3 only
  in the later mode11 -> group0 state2 transition. Who first sets
  mode 3 (setter argument, b1a3 staging, or other init) is UNKNOWN.

## 4. Verdict: STOP Fn3 state-loop; next branch = safe SD baseline

Per task bound: token allocation closed, but mode producer and
COMPLETE-delivery/S_REC-result3 sequence did not close. Park Fn3
static state investigation with accepted conditional proofs
(FJ-013 slot mapping, FJ-014/015 dispatch rows, FJ-016 conditional
power-on/C_REC entry, FJ-017 token allocation + state-zero).
Exclusive claim/stock suppression, physical ingress and normal-state
owner remain UNKNOWN; no defensive eligibility check is qualified
because owner is not established. No readiness assertion.

Distinct high-value next branch (no old scans): safe SD baseline
blockers in dependency order —
1. FJ-009: exact `x100f-212` qualified backup artifact/provenance
   (reservation owner/lifetime/exclusion + callback authority;
   calibration/restore scope UNKNOWN) — first missing input.
2. FJ-008: stock loader continuation-despite-error needs a separately
   qualified guard/placement/recovery design; sync API success and
   poisoned loaded-flag must be assumed hostile.
3. FJ-002: `mod-memory` PASS has no reservation contract
   (address/size/owner/lifetime/loader/permissions/rollback).
4. FJ-003: exact DDR capacity UNKNOWN; capacity alone is not ownership.
Recommended next job: host/paper qualification design for (1)+(2)
combined — what evidence artifact would make a first backup + SD
baseline reviewable — without hardware, boot files or payload.

## Baselines unchanged

- `standalone/x100f_native_recipe_scene.c` b99c69b7cd37915d907f61784ecc4e39ec1696dc063f2d81ca2f1a034aac7c88
- `standalone/x100f_native_recipe_scene.h` 6d5aff40224bdcc762635959560e59539ed0987f4ca2e1e63bfbe132a69b3a32
- `standalone/x100f_native_lease_lifecycle.h` 13bc03b42fe83d15b81a4c38a02a8cafd61d3c74d1b658e06ca04151f7718a78
- `local-vault/host-extended-107.zqf` 3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028
- `docs/STATUS.md` 413467515ca1f18478e52f47f60a8d00eaada917a0ebe0c574e0f834be8ea354
- Upstream HEAD d2310b0f505337023f3e41883c2ecd9c15c56337, clean.

Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes.
Awaiting lead review; no self-approval.
