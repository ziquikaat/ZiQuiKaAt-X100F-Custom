# FJ-009 — exact X100F 2.12 XPP backup qualification (read-only)

Decision: **BLOCKED** — a first owner backup operation cannot yet be
proposed for separate hardware review. This is not hardware-ready and not
an authorization. Hardware NOT_RUN; deployment BLOCKED; 0
hardware-qualified recipes; no self-approval.

No device I/O, service call, capture, firmware/SD/USB/boot/flash/restore,
upstream binary or reader-payload build, executable, VM, install, external
contact, loader/Fn3 scan, or project/upstream modification was performed.
Only this `result.md` was written in the job directory.

## Exact inputs inspected

- Bridge `ACTIVE-FUJIOS.md` and this job `task.md`; project `AGENTS.md`;
  `docs/STATUS.md` tail.
- FJ-002 result (SHA-256
  `316E0C6546FE2D29CD781B7C761260F68BC61FB1816AF7B8301AD9CF406715B0`):
  generic mod-memory PASS is unsupported for placement.
- FJ-008 result (SHA-256
  `2CA4C0CA28B53FC3EF28549675A0D022F2E248F4A63734CAA275BB6B98D96ED1`):
  stock loader continuation despite error; SD baseline and full FujiOS
  NOT READY.
- Pinned upstream HEAD verified read-only:
  `d2310b0f505337023f3e41883c2ecd9c15c56337`, working tree clean.
- Exact catalog: `catalog/firmware/x100f/2.12/flash.generated.json`,
  `bulk.generated.json`, `firmware.json`, and
  `catalog/progress/x100f/2.12/progress.generated.json`.
- Source: `crates/workflows/src/flash.rs`, `flash/build.rs`,
  `flash/xpp.rs`, `callback.rs`, `bulk.rs`; project
  `tools/x100f_flash_backup_verify.py`.

## What the exact catalog does and does not establish

Proven as catalog metadata for `x100f-212`:

- Serial-NOR device with a declared 64 MiB window, XPP callback transport,
  a named stock reader with alignment, stock code ranges, one driver-state
  check, and a 32 KiB control extent with SHA-256.
- Bulk direct-query source with a stock-published transfer window,
  capacities, code checks, probes, and quick/full transfer-buffer scopes.
- Firmware update identity (size and SHA-256) in `firmware.json`.

Not present in the exact flash/bulk catalog:

- No executable-reservation range, owner, lifetime, exclusion, or
  allocation mechanism for the temporary reader image.
- No callback slot, original value, dispatcher identity, or callback
  authority record.
- No partition map, calibration location/scope, restore procedure, or
  statement that a full-window dump is sufficient for recovery.
- No owner-camera identity or provenance. The owner camera was previously
  recorded on firmware 2.11 while this catalog targets 2.12, so exact
  owner/firmware alignment is itself unresolved for a later review.

Progress metadata does not close these gaps: `camera-backup` is marked
pass and `mod-memory` pass, but `bulk-source` and `flash-reader` are
`stale`, and `mod-target` is `not-run`. Per FJ-002, generated progress
labels are not reservation or owner evidence.

## Reservation provenance: caller-chosen, zero-checked only

The builder takes the reader region base/capacity from a caller-supplied
compiled manifest and the callback description from a caller-supplied
profile (`flash/build.rs`, `prepare_xpp`). It checks firmware identity of
profile/manifest/linked-symbol map, image hash/size, entry and ABI objects
inside the image, stock-reader identity against the catalog, and that the
callback slot lies in resident BSS from the load map. It does not check
that the reader region is reserved, owned, free for the whole operation,
or excluded from stock use.

The runtime validator (`flash/xpp.rs`, `Payload::validate`) checks schema
and firmware IDs, transport name, image hash and capacity bound, ABI and
mutable-object geometry, selected non-overlaps, 32-bit memory-range
validity, code-check form/non-overlap, stock reader/transfer/control
geometry, direct-query bulk geometry, presence of a code check for every
catalog flash code range, and callback-check form. It does not bind the
reservation to a catalog range or qualified owner, and does not by itself
exclude every live stock use of that RAM.

At use time the reservation upload requires every byte of the declared
capacity to read as zero before writing the image, then readback-verifies
the image. Zero-filled at that instant is an occupancy snapshot, not
ownership: it does not prove the area is unowned BSS, permanently free,
exclusive during execution, safe to execute from, or safe to zero later.
No exact callback-profile or reader-manifest artifact for `x100f-212` was
found in the pinned upstream or project outside builder/test source, so
there is currently no concrete qualified region to review.

Therefore the backup-specific operation is **not independently permitted
by the exact catalog or a qualified owner**. It trusts a caller-chosen
zero-filled area plus caller-supplied profile/manifest assertions, with
strong identity/geometry checks around them. This temporary transport
must not be used to infer general FujiOS RAM placement.

## Callback authority: profile assertion, runtime value checks

Builder and validator pin the callback body/dispatcher code by hash and
check slot/original alignment; for a nonzero original, a check must cover
the original target, and for a zero original, dispatcher checks must be
nonempty. Runtime checks the slot still holds the declared original
before upload/publication, checks lease ownership before each reader
command, and restores only a recognized entry/original value.

That is not independent callback authority: the slot, original value, and
body selection originate in the caller profile, not the exact catalog.
Source reviewed here does not prove the slot is exclusively the intended
service callback, that no other producer can claim or invoke it during
the lease, or that dispatcher semantics/context are qualified for the
owner camera. BSS containment plus code hash plus current-value equality
are consistency checks, not an ownership contract.

## Identity/status checks that are genuinely present

- Bulk qualification checks reported product and internal version, bulk
  stock code hashes, stock direct-query base/capacity against catalog
  capacities, and bulk-versus-slow probe agreement (`bulk.rs`).
- XPP execution checks transport/flash code hashes and the catalog
  driver-state word before upload.
- The control extent is read and hash-checked before backup chunks are
  delivered; a control mismatch stops the backup read.
- Each chunk result is checked for completion state, call counter, and
  that it describes the requested source/size/destination, and stock
  reader status must be success before bytes are read from the transfer
  buffer. Whole-backup digest is ordered over delivered chunks.
- Optional uncached-alias publication, when present in the profile, must
  read back the uploaded image before callback publication; when absent,
  that cache-publication gate is absent too.

These checks qualify consistency of a proposed artifact with exact
firmware metadata. They do not create reservation ownership, callback
authority, owner-camera provenance, calibration coverage, or restore
safety.

## Transient RAM mutation and restoration conditions

Transient mutation in the reviewed path includes: stock diagnostic-query
publication/use of the transfer buffer, reader-image upload into the
zero-checked reservation, mutable request/result objects, callback-slot
publication, and overwriting the transfer buffer with each flash chunk.
No flash program/erase or settings write is present in this reader path,
but uploaded code execution and callback borrowing are still transient
native-code/state mutation, not a passive read.

Restoration is conditional and fail-closed in source:

- Callback lease restores the original only if session completion is
  known-ready and the slot still holds the published entry or original;
  otherwise restoration is withheld and completion is invalidated.
- Reservation restoration runs only after the callback is back to its
  original, session completion is known-ready, and observed bytes still
  match the uploaded image outside declared mutable objects with a zero
  tail; then the image extent is zeroed and the full capacity is verified
  zero. Ownership change withholds restoration.
- Direct-query bulk source has no saved source-state in this path, so its
  restore is a no-op; transfer-buffer contents are not restored.
- Unknown completion retains callback/reservation state and forbids
  further cleanup traffic in this design. External recovery from that
  retained state is UNKNOWN and unqualified.

## Calibration scope and dump sufficiency: UNKNOWN

The catalog declares a full 64 MiB serial-NOR window, but provides no
partition/calibration map or restore semantics. It is therefore UNKNOWN
whether all owner calibration lies inside that window, whether other
nonvolatile state outside it matters, whether a raw full-window image can
be restored without overwriting identity/calibration incorrectly, and
what verified restore route would be used. A full dump must not be
labelled sufficient.

`tools/x100f_flash_backup_verify.py` is correctly narrower: it verifies
stock update/control identity and, for two distinct complete candidate
files, exact size, control hash, and byte agreement. Its own result keeps
independent capture, owner provenance, calibration coverage, restore
procedure, and recovery authorization false. It provides byte agreement
and input control only.

## Decision and first missing input

**BLOCKED.** The first missing input for a future safety review is one
exact `x100f-212` qualified backup artifact/provenance record that binds,
to the exact firmware hash:

1. the reader image/manifest region to an independently reserved or
   stock-owned RAM range with capacity, lifetime, exclusion, execution,
   and cleanup conditions; and
2. the callback slot/original/dispatcher semantics to exact stock source
   evidence with exclusive-use conditions.

Without that artifact, there is no concrete reservation/callback pair to
review—only builder/validator machinery that accepts caller assertions
and runtime zero/value checks.

Remaining constraints after that input would still include: owner-camera
exact firmware/version alignment and identity, separate hardware-test
approval, capture provenance and independent repeatability, calibration
scope, verified restore/recovery route, unknown-completion recovery, and
the unchanged FJ-008 guard/placement/boot fail-stop blockers for any SD
test. A backup, even if later qualified, would not by itself qualify SD
boot or FujiOS placement.

## Secondary finding recorded, not investigated

Exact pinned `ui-scene-names.generated.json` carries the exact firmware
hash; values 51–59 map to named REC/MULTIEXP entries and regular REC
entries also exist. It has not been demonstrated that the FJ-006/FJ-007
gated global uses that same namespace. Fn3 remains frozen; no Fn3 work was
done in this job.

## Preservation verification

Read-only hashes verified unchanged from prior baselines:

- Scene C: `B99C69B7CD37915D907F61784ECC4E39EC1696DC063F2D81CA2F1A034AAC7C88`
- Scene H: `6D5AFF40224BDCC762635959560E59539ED0987F4CA2E1E63BFBE132A69B3A32`
- Lease helper: `13BC03B42FE83D15B81A4C38A02A8CAFD61D3C74D1B658E06CA04151F7718A78`
- 107 pack: `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`
- STATUS: `413467515CA1F18478E52F47F60A8D00EAADA917A0EBE0C574E0F834BE8EA354`
- Upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.

Hardware NOT_RUN. Deployment BLOCKED. Await lead review.
