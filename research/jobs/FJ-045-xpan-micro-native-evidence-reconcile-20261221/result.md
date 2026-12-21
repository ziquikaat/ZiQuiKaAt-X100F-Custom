# FJ-045 — XPan Micro native evidence reconciliation

## Verdict

**PARK_PRIMARY_EVIDENCE_REQUIRED**

- Reservation: **BLOCKED_CONFLICT_PROVEN**.
- Publication: **BLOCKED_NO_NATIVE_BOUNDARY**.
- Recovery: **BLOCKED_INDEPENDENT**.
- Integration: **PARK**; FJ-044 source mapping remains accepted, but it is not an integrated or deployable build.
- Overall `NO_NVRAM: NOT_PROVEN`; hardware `NOT_RUN`; SD `NOT_READY`; deployment `BLOCKED`; `0/107` qualified.
- Await ChatGPT lead review. No automatic follow-on.

## Exact interval reconciliation

The conflict is exact, not merely a possible overlap:

- Stock L2 allocator arena: `[0x00088000, 0x00108000)`, 512 slots of `0x400` bytes. Slot base is `0x88000 + index * 0x400`; the allocator limit is 512 and runtime mapping can allocate additional L2 tables. Maximum live demand is unestablished.
- XPan Micro claimed interval: `[0x00103000, 0x00107c00)`, 19,456 bytes.
- `(0x103000 - 0x88000) / 0x400 = 492`; `(0x107c00 - 0x88000) / 0x400 = 511`. Therefore Micro occupies L2 slots **492 through 510 inclusive**. The next 1 KiB, `[0x107c00,0x108000)`, is slot 511 and also stock-reserved; L1 follows at `0x108000`.
- The BOOT-MMU evidence expressly excludes the Micro interval even if its slots are not currently allocated. Current non-allocation, zero-filled bytes, arithmetic slack, the 900-byte engine-slot slack, or a reported successful boot do not create a lease, exclusion, lifetime, or ownership.
- Reducing the stock 512-slot limit or carving out the tail is not qualified without proven maximum live demand across the real runtime mapping chain, including indirect/non-ARM callers. No replacement address is invented here.

## Native boundary determination

No existing pinned Micro evidence contains a real pre-publication owner/boundary dominating all relevant publication and failure paths:

- Descriptor pointers are stored before the loader caller compares Hook1 return.
- Hook1 sentinel mismatch is only a patch-skip; traced stock normal return is zero and descriptor-null hangs in stock.
- Hook2 checks only its sentinel, not section-6 loader status, all original hook words, staged-data integrity, RAM lease, cache state, or consumer quiescence.
- `apply_patch_table` sequentially stores branch/table writes and performs DCCMVAC/DSB/ICIALLU/DSB/ISB with no status, readback, atomicity, rollback, or partial-write recovery.
- A dormant table-count gate could at most delay selector activation after hook installation; it does not make carrier installation safe, dominate descriptor publication, repair partial writes, prove cache visibility, reserve RAM, or provide recovery.
- Selector stock-miss is a functional fallback only after correct installation; it does not unpublish branch words or restore descriptor/cache/ISP state.

## Primary-evidence check

Only already-present local evidence was checked. The exact FujiMod `catalog/firmware/x100f/2.12` directory contains five files (`bulk.generated.json`, `firmware.json`, `flash.generated.json`, `ui-scene-names.generated.json`, `ui-setting-names.generated.json`) and no `memory-reservations` artifact. FJ-026 found generated PASS labels without revision-pinned primary receipts. XPan README/author-reported boot and JPEG are not exact-config safety, L2-demand, failure, or recovery proof. Issue 998 had no maintainer reply at the FJ-044 lead check; no message was sent or duplicated in FJ-045.

## Missing primary artifacts

1. Exact X100F 2.12 L2 maximum-live-demand and non-allocation proof for slots 492–510 across boot/runtime, or a supported reservation/exclusion mechanism with owner, lifetime, permissions/coherency, and rollback authority.
2. Exact Boot ROM/SD load extent, entry/cache state, and retention contract for the carrier interval.
3. Real dominating pre-publication boundary/owner with descriptor, Hook2 consumer, loader-status, integrity, quiescence, cache/readback, unknown-completion, rollback, and stock-fallback semantics.
4. Qualified exact-model backup/restore/recovery artifact covering calibration/high partitions and interrupted/unknown-completion behavior (FJ-019 independent).
5. Revision-pinned exact Micro hardware receipt tying commit/config/image hashes to tester/date/log and observed L2/failure/recovery behavior.

Until those artifacts exist, stop this track. Do not implement an adapter, allocate RAM, build an image, create SD Boot, or test a device.

## Preservation and bounds

The volatile `ACTIVE-FUJIOS.md` pointer changed from the FJ-044 snapshot to FJ-045 and is therefore excluded from preservation pins; the other 30 FJ-044 file pins were verified. Existing local pinned evidence/source only; no broad firmware scan, generic model, host simulation, engine rerun/generation, candidate import, firmware/DAT copy, payload/binary/SD build, native execution, VM/emulator, camera/USB/flash/NVRAM, fetch/install/posting, or production/upstream edit. FJ-041 derivative, FJ-043/FJ-044 evidence, 107 pack, production, upstream, and FJ-035 quarantine were hash-checked before and after report generation.
