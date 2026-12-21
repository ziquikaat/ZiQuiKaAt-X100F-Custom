# FJ-021 — E9 comparative boot/memory (read-only)

Verdict: **PARK E9 fast loader as deployment candidate.** Comparative study yields genuine homology evidence for the stock v1 preload layout and a bounded exact-X100F font/language exclusion anchor, but **no native loader boundary, no owner reservation, and no runtime staging/failure/fallback proof** for X100F. Both SD tiers remain **NOT_READY**. Hardware **NOT_RUN**, deployment **BLOCKED**. No self-approval; awaiting lead review.

Scope respected: read-only on MSI via DCR; only job-local probes/result/evidence written. No builder run, no mod execution/decompression, no donor firmware download, no install/VM, no project/upstream edits, no SD/USB/device/flash/service/hardware/boot artifacts, no external contact. E9 TERMS respected; no proprietary/compiled/private content copied; no X-T20 binary/address/button/DDR/ABI transferred to X100F. Addresses below are exact-X100F stock descriptors already in pinned catalog/plan, reported as exclusion evidence only.

## 1. Architecture: E9 fast loader + FMPATCH vs X100F v1 / XPan

Delta beyond lead reference, from pinned FujiMod `d2310b0f505337023f3e41883c2ecd9c15c56337` (clean):

- `FMPATCH` does not occur anywhere in the pinned upstream text/source search. The E9 patch container/runtime stage is therefore **not a pinned FujiMod artifact** in this checkout; combined with the wrapper declaring a private maintainer revision, the runtime stage that would prove staging-before-publication, failure handling, and fallback is **absent/private**. Host hash/CRC checks in the wrapper cannot substitute for that stage (lead reference: expected hash comes from the same patch).
- Neither X-T20 nor X100F catalog firmware directory contains `sd-boot-v2*.generated.json` or `boot-patch.generated.json`. Generation table: X-T20 `memory-reservations/progress/controls/facts/first-start/settings` available; X100F only `bulk/ui_setting_names/versions` available, the rest unavailable (progress: "No catalog firmware and body record is published"; state: boot ROM extent not established). So there is no public/pinned stage/reservation artifact path+revision to audit for either model beyond generated JSON.
- Progress labels: X-T20 `xpp-sd-boot-v2-boots-on-camera pass` and `xpp-sd-boot-v2-autostart-observed-on-camera pass`, but `xpp-sd-boot-v2-facts/rom-handoff/rec/stock-fallback` are **stale** and automatic boot is not-run. X100F: every xpp-sd-boot-v2 stage **not-run**; only third-party `sd-boot-v1-stock-boots-on-camera pass` and `boot-rom-loads-sd-card-on-camera pass`. Labels are not a runtime artifact and not fail-stop proof, especially against FJ-008 (stock demand-load continues despite error; poisoned loaded flag; sync API unconditional success).
- The only SD-boot-v2 source in pinned crates is XP5 `marble_init.bin` (SRAM-base loader, installed header/setup from NOR, `FUJIMOD.BIN`, section-4 redirect stub). That is a different processor architecture from XPP/E9; its staging/ABI must not transfer.
- Recovery-recipe plans (the v1 full-preload architecture) are strongly homologous: same region names, same load addresses, same `ffsys.bin`/`ffboot.bin` packaging, same five edit semantics ("select preloaded data…", "skip installed-flash signature probe…", "preloaded section table"). But plan sizes differ (X-T20 45,481,984 vs X100F 44,969,984) and **only section-2 is byte-identical** (name+decoded size+SHA intersection = exactly one region); loader, section-table, sections 0/1/3–7 and BSS extents differ. Homology supports comparative locator hypotheses for v1; it does not make the E9 small-loader+FMPATCH stage transferable, and XPan fast micro-stage remains deferred per SD plan until baseline/rollback proven.
- Owner reservation: **not proven** for X100F (FJ-002 stands: `mod-memory pass` is an unsupported generated milestone; no address/size/owner/lifetime/loader/permissions/rollback). E9 adds no reservation artifact.

Exact missing runtime artifact: the E9/XPP runtime stage source or a machine-checkable artifact at a named revision showing, for exact firmware, staging buffer ownership, validation-before-publication ordering, failure terminal/fallback, and consumer gating — plus an exact `x100f-212` reservation record binding any staging/mod region to owner/lifetime/exclusion. Without it, staging-before-consumer, failure, and fallback are **UNKNOWN**, not inferred from host checks.

## 2. Font/language provenance and exact X100F anchor

- Provenance: X-T20 `memory-reservations.generated.json` (available in generation table) lists `font_library` 590,640 B and `language_fonts` 1,441,792 B as stock reservations; `main_heap`/`graphics_heap` locators failed ("No X-Processor Pro locator yet"). Schema source states stock firmware owns these buffers, each address/size comes from stock init/reserve code, and **mod memory must avoid every reservation**; unknown DRAM size does not imply free memory. However, pinned crates contain only the schema, catalog consumer, and validation tests — **no locator generator** — so the generated values' provenance is not reproducible from pinned source. X100F has no reservations file/table at all.
- Exact X100F reproduction: whole analysis image rehashed to `0c7cd905…` (44,969,984 B); the 590,640-byte span at the plan section-2 address rehashes to `1767b5a2896fb32b294c1252b99ac302cb886d71a4c8ae4951114ec45d0af294`, matching both models' plan region. In the X100F recovery plan this span is literally **section-2**, a stock preload region — exclusion, not free RAM.
- Bounded anchors (aligned literal words; MOVW/MOVT pairs within 4 instructions: none for start/end):
  - Section-table-like descriptor at `0x95008c`: start word followed by size `0x90330` (=590,640), in a stride pattern with neighbouring section descriptors — load/initializer descriptor anchor.
  - Resource descriptor at `0x260c0c4`: start word with size `0x9032e`, alongside descriptors pointing into the language span.
  - Mapping-table entry at `0xea5468` in an incrementing address table (MMU/page-map-like), not a consumer.
  - 3,035 aligned literals from outside the span point into it (many in descriptor tables near its end); this is candidate-reference density, not a decoded consumer/init call chain. No consumer/init code edge is claimed.
- Language span at X-T20 geometry on exact X100F: **all zero** in the analysis image (0 nonzero bytes), with 17 aligned literals to its start and 18 to its end, descriptor tables at `0xf30a00`/`0x260c000` referencing it with sizes, and zero region extending well beyond. That reads as a stock runtime/BSS-like buffer populated after preload, i.e. another **stock exclusion candidate**, not free RAM. Its exact X100F extent, owner, lifetime, and initialization point remain UNKNOWN; X-T20 geometry must not be adopted as X100F fact.
- Separate allocation authority/lifetime/native loader boundary: **not demonstrated**. Nothing here licenses carving L2, stock sections, font, or language buffers. ROM identity remains catalog-only (FJ-003/FJ-010 context); DDR capacity remains UNKNOWN; no inference drawn.

## 3. Packaging / color derivation vs 107 pack (conceptual, host-safe)

- E9 derives recipe/tone/matrix/color tables host-side from user-supplied donor stock firmware and checks final size/hash against expectations supplied by the same patch: integrity is self-referential, input bounds depend on donor identity checks in the wrapper, and output/card writes are sequential/nontransactional (lead reference). Card-file backup is not flash backup/restore.
- FujiOS 107 pack is the opposite shape: a fixed original-format pack (`ZQF2`, 10,288 B, 107 records, capacity 255) whose SHA256 `3a6fba4b…` is pinned independently in project docs/status and re-verified unchanged across jobs; no donor tables, no feature-parity copying. Its risk is not derivation but the still-missing native loader boundary: host pack identity does not prove boot-loaded placement, lifetime, or publication ordering (FJ-020 transaction remains NOT QUALIFIED natively).
- Transferable lesson is process-only: independent pinned hash + bounded fixed-format input + atomic publication requirement. E9's donor-derivation and same-patch hash must not be adopted.

## 4. Matrix

| Item | Class | Missing primary artifact | One next action |
|---|---|---|---|
| V1 preload plan homology (names/addresses/packaging/edit semantics) | PROVEN exact (pinned plans) | Native boot/placement qualification | Keep v1 as research baseline only; no build |
| Section-2/font span identity + descriptors on X100F | PROVEN exact bounded | Consumer/init code edge; reservation record | Record as stock exclusion; do not carve |
| Language buffer existence (zero span + descriptors) | PROVEN exact bounded / extent UNKNOWN | Exact X100F reservation/locator artifact | Treat as exclusion; no geometry transfer |
| X-T20 font/language stock-owned labels; heap locator failure | CROSS_MODEL_ONLY | Locator generator provenance | Use as hypothesis only |
| X-T20 xpp v2 on-camera pass (facts stale) | CROSS_MODEL_ONLY | Runtime stage artifact at named revision | Do not infer X100F readiness |
| E9 staging-before-publication, failure terminal, fallback | UNKNOWN | E9/XPP runtime stage source/artifact | Park fast loader |
| X100F owner reservation / mod-memory placement | UNKNOWN (FJ-002 BLOCKED) | Exact `x100f-212` reservation record | Practical non-deployment work only |
| DDR capacity, ROM extent, backup/restore | UNKNOWN/BLOCKED (FJ-003/009/018/019) | Primary capacity + qualified backup artifacts | No hardware proposal |
| 107 pack identity/format | PROVEN exact host | Native loader boundary | Keep immutable; host tests only |

Decision: **park E9 fast loader**; practical next work is non-deployment (host/paper, exclusion map, reservation-artifact specification) until a native boundary + reservation artifact exists. Tier 1 stock-equivalent SD baseline NOT_READY; Tier 2 full FujiOS NOT_READY.

## Preservation / verification

- Upstream HEAD `d2310b0f…`, clean. Baselines unchanged: scene.c `b99c69b7…` 11,059 B; scene.h `6d5aff40…` 2,738 B; lease helper `13bc03b4…` 1,814 B; STATUS.md `41346751…` 121,950 B; 107 pack `3a6fba4b…` 10,288 B.
- Evidence: `evidence.tsv`; probes `probe.py`–`probe4.py` job-local. Result read back and hashed after write (hash reported to parent/lead).
- Hardware NOT_RUN. Deployment BLOCKED. No self-approval.
