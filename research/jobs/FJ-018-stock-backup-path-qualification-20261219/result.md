# FJ-018 — stock-only backup route qualification (read-only/host-paper)

Decision: **BLOCKED** — no externally callable stock-only flash capture
route is proven. Internal stock flash reads are extensive and now
well-bounded, but every traced path is an internal firmware consumer
with fixed/descriptor extents and internal destinations. No
command/service/export/filesystem entry that an owner could invoke —
without uploading code, borrowing a callback, or writing nonvolatile
state — was established. Hardware NOT_RUN; deployment BLOCKED; 0
hardware-qualified recipes; no self-approval; awaiting lead review.
No service/device command, endpoint trial, SD/USB/flash/camera/boot/
payload, project/upstream edit, install, VM or external contact.

Exact image rehashed each probe run: 44,969,984 bytes, SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`.
Evidence: `evidence.tsv`, reproducible `probe.py` in this job.
Owner reported official 2.12 update; no live identity/version capture
and no hardware authorization (FJ-017 closure).

## Stock reader branch, decoded

Catalog (`x100f-212`): 64 MiB serial-NOR window `0xf0000000`, native
reader `flash_read_wait` `0xc4d930`, transport `xpp-cmd-callback`;
bulk direct-query buffer with `mapped_probe=null`. Translator
`0xc4db00` only adds `0xf0000000`; it is **not** proof of a CPU/MMU
readable aperture, and no mapped read was attempted.

- `0xc4d930(dst,src,len,flag)`: builds request struct
  `{dst,src,len,flag,1}`, calls `0xc4d560`, synchronous wait, returns
  status. Bounded BL callers: only `0xcc0420`, `0xcc04c0`.
- `0xcc03ec(src_off,dst,len)`: rejects `src_off>0x331ffff` (-30),
  translates, calls reader. Length is **not** bounded in this wrapper.
- `0xcc0430(src_block,len_block,dst)`: requires init flag
  `0xf5f9e4==1` (else -255); reads `src_block<<16`, `len_block<<16`.
  Low-region start therefore max block `0x331` (`0x3310000`).
- `0xcc046c(src_block,sub,len,dst)`: flag==1, requires
  `src_block>0x331` (else -30), cache helper `0xccd878`, reads
  `(src_block<<16)+sub`. No upper block bound in the wrapper itself.
- `0xcc04d8(block,len_block,dst)` wraps the high path;
  `0xcc0604` is a flag-gated 64 KiB-chunked low read with optional
  progress callback. Write counterparts `0xcc04f4/0xcc0558/0xcc05c0`
  mirror the same split via `0xc4d118`.
- Init flag provenance closed: `0xcc0730` reads a config byte, calls
  `0xc4ced0`, and on success sets `0xf5f9e4=1`; bounded callers are
  system init `0xcd3a08` and update flows. This is a stock
  initialized check, not an owner-invokable gate.

## Extent: partition descriptor table

Table at `0xf308fc`, 27 entries, stride 12, fields
`{size_blocks,start_block,type}` (probe `parttable`). Starts reach
`0x400` blocks = exactly 64 MiB. Type 0/1 entries sum to `0x332`
blocks from block 0 (the low region the `0x331` ceiling guards);
remaining entries start at `0x332` with types 2..6 — the high region
only reachable through `0xcc046c`-class wrappers. Type semantics
(which entries are settings/calibration/identity) are **UNKNOWN**;
the table alone does not label calibration coverage.

New concrete internal edge: `0xcc08f4` sums type<=1 sizes, requires
caller buffer length >= extent, and reads the whole low region
(blocks `0..0x332`, ~51.1 MiB) via `0xcc0430`. Its write counterpart
`0xcc0970` is called by update-like flows (`0x153625c`, `0x1544d94`)
behind checksum/type gates. But `0xcc08f4` has **0 bounded BL
callers, 0 pointer words, 0 movw/movt materializations** — indirect
reachability is UNKNOWN, and no external interface to it is proven.
It must not be treated as an owner backup endpoint.

## Caller provenance: internal only

All bounded BL call sites of `cc03ec/cc0430/cc046c/cc04d8/cc0604`
lie inside the `0xcc0xxx` module; no pointer/movpair references to
the wrappers exist in bounded scans. Sampled contexts are fixed or
descriptor extents with internal destinations: fixed reads at
`0x28f0000`, `0x28f0000+index`, `0x2c10000+0x120000*index`; cached
1-block read to fixed `0x1104ec0` under mutex 44; descriptor-table
read `0xcc3198`; chunked read to fixed `0x6002000`. External module
callers traced are system init (`0xcc0120<-0xcd3a34`, partition load
to RAM with `0xaa55` magic checks), firmware-update write flow,
internal task dispatch, and a fixed table load (`0x233fa14`). None is
a command/service/export/filesystem capture entry; destinations are
never an owner-visible file/transport, sync/end status never leaves
the firmware, and unknown-completion behavior for an external
capture is therefore undefined. Internal stock reads != externally
callable capture.

## Existing artifacts

No independently documented exact-model recovery/backup artifact
exists locally: project inventory explicitly records no 64 MiB owner
flash capture and no verified calibration restore route
(`docs/X100F-PRELOAD-GUARD-C.md`). The official update image and
32 KiB control extent prove stock identity only
(`tools/x100f_flash_backup_verify.py` keeps provenance/calibration/
restore gates false); official update is not owner backup or
complete calibration recovery.

## Qualification matrix (host/paper)

| Gate | Required artifact/evidence | Negative checks | Status |
|---|---|---|---|
| First backup route | Exact `x100f-212` record binding either (a) a proven stock service/export interface with fixed extent, ownership, sync/end receipt, no code upload/callback/nonvolatile write, or (b) XPP reservation owner/lifetime/exclusion + callback authority (FJ-009) | Reject aperture-readable assumption, zero-filled=ownership, caller-asserted profile, internal-read=external-capture | BLOCKED: neither (a) nor (b) |
| Coverage/calibration | Partition type semantics for descriptor entries types 2..6, calibration/identity location map, statement of full-window sufficiency or explicit exclusions | Reject full-dump=sufficient, official-update=owner-backup | UNKNOWN |
| Verified restore | Restore route with identity checks, per-partition write/verify, interrupted/unknown-completion recovery, rollback | Reject update-write flow as qualified restore | NOT PROVEN |
| Capture provenance | Owner body identity + live firmware version, two independent captures byte-identical, control hash, ordered digest | Reject same-file/hardlink pair, stale identity | NOT RUN |
| Loader fail-stop | Separately qualified guard/placement/recovery outside stock contract (FJ-008 continuation, poisoned flag, sync success assumed hostile) | Reject return-code-only safety, preload host-model as native proof | BLOCKED |
| Memory placement | Reservation contract address/size/owner/lifetime/loader/permissions/rollback (FJ-002); DDR capacity (FJ-003) as supporting evidence only | Reject XPan/L2 gap, mod-memory PASS label, capacity=ownership | BLOCKED |

## Ranked next dependencies / distinct next task

1. **Next task (distinct from FJ-009): partition-descriptor semantics
   + `0xcc08f4` indirect-reachability provenance, host/paper only.**
   Classify types 2..6 by their internal readers/writers and trace
   command/task dispatch tables for any indirect entry to the
   whole-low read. This feeds calibration coverage and either finds
   a real stock interface or closes the stock-only hypothesis with
   evidence instead of absence.
2. XPP qualified artifact/provenance (FJ-009 first missing input) if
   stock-only closes negative.
3. Loader fail-stop guard design + placement reservation (FJ-008 +
   FJ-002), assuming stock continuation-despite-error.
4. DDR capacity evidence (FJ-003); owner identity/live-version
   capture design. Neither alone unblocks anything.

Backup alone would not approve SD boot or FujiOS placement.

## Baselines unchanged

- Scene C `b99c69b7cd37915d907f61784ecc4e39ec1696dc063f2d81ca2f1a034aac7c88`
- Scene H `6d5aff40224bdcc762635959560e59539ed0987f4ca2e1e63bfbe132a69b3a32`
- Lease `13bc03b42fe83d15b81a4c38a02a8cafd61d3c74d1b658e06ca04151f7718a78`
- 107 pack `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`
- STATUS `413467515ca1f18478e52f47f60a8d00eaada917a0ebe0c574e0f834be8ea354`
- Upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.

Hardware NOT_RUN. Deployment BLOCKED. Await lead review.
