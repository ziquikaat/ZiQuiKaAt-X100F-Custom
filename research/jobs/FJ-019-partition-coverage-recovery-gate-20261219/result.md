# FJ-019 — exact partition coverage and recovery qualification (read-only/host-paper)

Decision: **BLOCKED — park the stock-only backup hypothesis.** The low
reader, even if an interface to it existed, covers only 51.125 MiB of
the 64 MiB serial NOR and omits the entire 12.875 MiB high region.
Typed high-region consumers are internal paired-object accessors with
no grounded content labels, no external capture interface, and no
qualified restore. Hardware NOT_RUN; deployment BLOCKED; 0
hardware-qualified recipes; no self-approval; awaiting lead review.
No project/upstream edit, install, external contact, VM, hardware,
SD/USB/flash, executable/payload/boot artifact, camera setting, write
command or endpoint trial.

Exact image rehashed each probe run: 44,969,984 bytes, SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`.
Evidence: `evidence.tsv`, reproducible `probe.py` in this job.

## Partition table reproduced

27 records at `0xf308fc`, stride 12, `{size_blocks, start_block,
type}`, block = 64 KiB. The 20 nonzero rows are contiguous by start
with no gaps/overlaps; final exclusive end is block 1024 = exactly
64 MiB. Zero-length rows are classified separately and imply nothing
about absent calibration/identity or other nonvolatile storage:
row4 type5, row5 type6, row6 type5 (all start 818), row10 type2
(982), row20 type3 (1006), row24 type3 (1014), row26 type5 (1024).

| Type | Rows | Blocks | MiB | Region |
|---|---|---|---|---|
| 0 | 1 (row0) | 12 | 0.75 | low |
| 1 | 3 (rows1-3) | 806 | 50.375 | low |
| 2 | 4 (rows7-10) | 164 | 10.25 | high |
| 3 | 10 (rows15-18,20-25) | 26 | 1.625 | high |
| 4 | 5 (rows11-14,19) | 16 | 1.0 | high |
| 5 | 3 | 0 | 0 | zero static extent |
| 6 | 1 | 0 | 0 | zero static extent |

Low total (type<=1): 818 blocks = 53,608,448 bytes = 51.125 MiB.
High total: 206 blocks = 13,500,416 bytes = 12.875 MiB.

`0xcc08f4` loop verified: literal `0xf30904` (type field of row0),
end pointer +0x144 = 324 = 27*12, byte type compared `<=1`, sizes
summed, first matching start captured. Caller length must be
`>= sum<<16` (`bcc` to error -255); it forwards start/block-count/dst
to `0xcc0430`. Mirror `0xcc0970` uses the identical type filter but
requires exact length (`bhi` to error) and calls write wrapper
`0xcc04f4` — stock update-adjacent write path, not restore authority.
No aligned B/BL candidate caller for `0xcc08f4` in the bounded scan;
that does not prove unreachability, and no concrete command/task
registration/descriptor anchor was found in local exact-model
evidence, so no further scan was run (time-box).

## Typed consumers: internal paired objects, content UNKNOWN

- **Type2 row7** (80 blocks): `0xcc3128` reads fixed 4-block windows
  at `row7_start + index*4` blocks via `0xcc04d8`; `0xcc3150` writes
  via `0xcc05c0`; `0xcc31c8` erases via `0xcc06dc`. No index bound in
  the wrappers themselves. **Row8** (2 blocks): `0xcc3178` high read
  with caller length, `0xcc31a0` write, `0xcc31ec` erase 2 blocks.
  Zero direct B/BL callers for all of these — indirect/table
  provenance only, no external interface.
- **Type4 rows11/12** (2+2 blocks): `0xcc1b30` index 0/1,
  extent-checked write via `0xcc0558`; `0xcc1bec` erases the whole
  selected row via `0xcc06dc`; geometry getter returns start/size
  bytes. Actual caller `0xcc508c` is an internal handler loading args
  from a fixed table (`0x107631c`) with fixed internal RAM
  `0x10562c0`; outer returns 0 without propagating the write result.
  Rows13/14 repeat the same write/erase pair (`0xcc1cf4`/`0xcc1db0`).
- **Type3 rows15/16** (2+2 blocks): `0xcc2204` extent-checked write,
  `0xcc22c0` range-checked 1-block read, `0xcc2360` erase, geometry
  getter; caller `0xcc50c4` is the same internal table-args handler
  family. Rows17/18 and 22/23 repeat the pattern; row21 has a
  half-size geometry accessor; row25 appears in a range-check chain.
- Erase dispatch `0xcc510c` selects among five paired-object erasers
  (rows13/14, 11/12, 15/16, 17/18, row21-class) after bounds checks,
  discards results, returns 0. Internal only.
- Diagnostic strings in `0xcc0000..0xcc6000` are only
  `MAIN_S/LMAIN_S/LMAIN_E/DMAIN_S/DMAIN_E/MAIN_E` on the low load
  path. No string, schema or protocol evidence labels type2/3/4
  content. **Calibration/settings/identity semantics remain UNKNOWN**
  and are not inferred from geometry or pairing. The paired
  2-block geometry/write/read/erase shape is consistent with
  dual-slot nonvolatile objects, but that is structure, not content
  proof. Whether calibration/identity also lives outside serial NOR
  remains UNKNOWN.

## Update format / low writer safety

Catalog `firmware.json`: update size 53,544,672 bytes, SHA-256
`c0d4c319...`; `flash.generated.json`: `dat_offset=604`, `xor=255`,
32 KiB control extent. Update size is 63,776 bytes smaller than the
low region alone; format/header/padding/encoding coverage is UNKNOWN
and size proximity is not equivalence. Official update is not owner
backup and does not prove restore of high partitions/control data.

Bounded stock writer slice at `0x153625c`: init check `0xcc0730`,
source from `0xcc077c(2)`, pre-check `0xcc0d30`, then `0xcc0970`
with buffer `0x5002000` and exact low length `0x3320000`; nonzero
result sets error state 7, success continues to `0x1544c18`. No high
write and no readback/verify in this slice. Error propagation exists
at this caller, but interrupted/unknown-completion recovery, per-
partition verify and rollback are not evidenced. **Restore is NOT
QUALIFIED**; primary documentation/artifact is missing.

## Revised coverage/restore matrix

| Gate | Status | Missing evidence |
|---|---|---|
| Low capture interface | BLOCKED | No demonstrated registration/descriptor/command entry to `0xcc08f4`; internal read != external backup |
| Coverage | INCOMPLETE BY CONSTRUCTION | Low extent omits 12.875 MiB high (type2 10.25 + type3 1.625 + type4 1.0); type5/6 zero static extent; non-NOR NV unknown |
| Content semantics | UNKNOWN | No grounded label for type2/3/4; calibration/identity location unmapped |
| Verified restore | NOT QUALIFIED | No per-partition write/verify, interrupted recovery or rollback evidence; update writer is low-only, exact-length, no readback in slice |
| Capture provenance | NOT RUN | No owner capture artifact; identity/live-version not captured |
| Loader fail-stop | BLOCKED | FJ-008 continuation-despite-error; guard must be outside stock contract |
| Memory placement | BLOCKED | FJ-002 reservation contract absent; FJ-003 DDR capacity UNKNOWN |

## Next dependency (distinct, ranked)

Park this branch. Next: **loader fail-stop + reservation design
(host/paper)** — a separately qualified guard/placement/recovery
design that assumes FJ-008 stock continuation (poisoned flag, sync
success, discarded returns) and states the exact reservation
artifact FJ-002 requires, without generating boot files/payloads.
Backup remains a parallel blocker (FJ-009 XPP artifact) but no
further partition investigation is justified without genuinely new
primary evidence (registration anchor, content schema, or restore
documentation).

## Baselines unchanged

- Scene C `b99c69b7cd37915d907f61784ecc4e39ec1696dc063f2d81ca2f1a034aac7c88`
- Scene H `6d5aff40224bdcc762635959560e59539ed0987f4ca2e1e63bfbe132a69b3a32`
- Lease `13bc03b42fe83d15b81a4c38a02a8cafd61d3c74d1b658e06ca04151f7718a78`
- 107 pack `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`
- STATUS `413467515ca1f18478e52f47f60a8d00eaada917a0ebe0c574e0f834be8ea354`
- Upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.

Hardware NOT_RUN. Deployment BLOCKED. Await lead review.
