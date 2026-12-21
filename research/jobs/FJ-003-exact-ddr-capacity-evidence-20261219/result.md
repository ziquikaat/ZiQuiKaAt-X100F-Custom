# FJ-003 — exact X100F 2.12 DRAM capacity / loader evidence

Date: 2026-12-19 (Asia/Bangkok)
Implementer: Muse. Lead: ChatGPT.
Scope executed: bounded read-only local/public research only. Only this
`result.md` was written in the job folder. No project source/report/upstream
files were changed. No hardware, camera, SD, USB/PTP/WPD, flash, boot,
recovery, payload, C1-C7, native execution, emulator, or VM action was run.
No maintainer or third party was contacted. No component was bought, no
camera was disassembled, no paywall was bypassed, and no header bytes, raw
private bytes, disassembly, dumps, or secrets are included here.

## Decision

**BLOCKED for further contract analysis on capacity grounds.**

Exact X100F 2.12 physical installed DRAM capacity remains **UNKNOWN**.
Neither route A (documented DDR header / controller register geometry) nor
route B (public exact-model hardware identification) produced an admissible,
exact-body capacity value. Capacity would in any case be only a necessary
input: it is not ownership, reservation, or deployment permission.

Hardware: **NOT_RUN**. Deployment: **BLOCKED**.
Hardware-qualified recipes: **0**. No self-approval.

## A. DDR header and DRAM-controller documentation

### A1. Existing exact header handling documents identity, not geometry

- `docs/X100F-SD-BOOT-PLAN.md` records a 2,048-byte DDR header paired with an
  approximately 44.97 MB RAM image as a research target, and explicitly says
  it is not an independently qualified physical boot. It does not document a
  header field encoding DRAM size, density, rank, channel count, bus width,
  or address range.
- `tools/x100f_sd_boot_preflight.py` checks, in volatile memory only, the
  header length/digest and four expected header words at catalogued offsets.
  The code names no semantic geometry field, performs no size/density/rank/
  channel/bus-width derivation, and returns only identity/layout checks.
  Expected-word identity is therefore not a documented geometry encoding.
- `docs/X100F-2.12.md` states the primary DRAM size is a per-body input
  absent from the public X100F body record, installed DRAM and runtime
  mapping extent remain unknown, and public board photos do not establish
  the DRAM part number. Its buffer arithmetic is explicitly illustrative
  and does not measure chip capacity or CPU/DMA address ranges.
- `docs/X100F-BOOT-MMU-OWNERSHIP-20261218.md` records broad virtual mapping
  requests and states they do not prove physical DRAM capacity; the exact
  boot ROM load contract and actual physical DRAM size remain unknown.
- `docs/X100F-RAM-ALLOCATOR-OWNERSHIP-20261218.md` likewise records no
  concrete body DRAM capacity from which to authorize expansion.

No reproducible exact-body method was found to derive capacity from the
header. A magic/constant, expected image size, header digest, or broad MMU
mapping was not treated as qualifying evidence.

### A2. Pinned upstream catalog/source does not ground X100F geometry

Pinned upstream checkout verified read-only at HEAD
`d2310b0f505337023f3e41883c2ecd9c15c56337`, clean before this report.

- `catalog/soc/xpp/blocks/dram-controller.json`: basis is X-T20 2.11
  refresh-rate level bits and refresh words; it explicitly says boot code
  that programs the controller before the kernel is not modeled. No size,
  density, rank, channel, bus-width, or address-range field is documented.
- `catalog/soc/xpp/blocks/dram-controller-1.json`: basis is X-T20 2.11
  second-controller status/calibration/command observations, with additional
  GFX 50R and X-Pro2 observations. Meanings are partly unknown. This is
  other-body evidence and does not establish X100F installed geometry.
- `crates/emulator-xpp/src/dram.rs`: models only a declared refresh level,
  refresh-word readback, and a bounded startup-word window. Its own header
  says the boot code that programs refresh words before the kernel is not
  modeled. It contains no capacity/geometry derivation.
- `crates/emulator-boot/src/xpp.rs`: consumes a resolved
  `dram_address_space_limit_bytes` supplied by catalog resolution and maps
  DRAM regions; it does not derive that limit from an X100F header/register
  field. The emulator was not run.
- `catalog/soc/xpp/soc.json`: primary DRAM at base 0 has size kind
  `body_dram` (a per-body unresolved input), with an uncached alias also
  sized `body_dram`. A separate generic XPP `dram-bank1` region is declared
  as 1,073,741,824 bytes at base 2,147,483,648. That generic SoC bank/alias
  declaration is not exact X100F installed-capacity evidence and was not
  used as a capacity value.
- `catalog/bodies/x100f/body.json`: identifies the X100F body and `xpp` SoC
  but contains no `dram_bytes` or equivalent installed-capacity field.

**A result: clear negative.** In the bounded exact/pinned sources above,
there is no documented header field or register mapping with exact X100F 2.12
grounding that encodes size, density, rank, channel, bus width, or physical
address range.

## B. Public exact-model hardware evidence

Public pages accessed 2026-12-19:

- Fujifilm official specifications:
  https://fujifilm-dsc.com/en/manual/x100f/appendix/spec/index.html
  It identifies Model `FUJIFILM X100F` and Product Number `FF160004`, sensor,
  storage media, and other user specifications. It does not state installed
  DRAM capacity, DRAM part designation, board revision, or address map.
- iFixit exact-model guide:
  https://www.ifixit.com/Guide/Fujifilm+Camera+X100F+Main+Board+Replacement/144055
  The guide is community-contributed, not iFixit-staff authored. Its text
  describes main-board removal steps and contains board photos, but the
  fetched guide text identifies no DRAM manufacturer, part marking, chip
  count, board revision/serial association, schematic reference, or BOM
  designation. The local project review in `docs/X100F-2.12.md` already
  records that the public board photos do not establish the DRAM part
  number. No legible, positively identified memory-IC marking was available
  from the accessible guide material in this bounded check, so no
  manufacturer datasheet lookup could be grounded.
- Bounded public web searches for an exact X100F DRAM part designation and
  for schematic/BOM/part-list material returned no accessible authoritative
  exact-model part identification. A search result advertising a technical
  manual behind sign-in/access control was not used; no paywall/access
  bypass or unverified proprietary file was attempted.

**B result: UNKNOWN.** The photographed board, even if a marking were later
read from a higher-resolution lawful source, would still need positive
model/board-revision association and an authoritative manufacturer datasheet
before inferring photographed-board chip capacity; it would not by itself
prove the owner camera's board revision or address map.

## C. Reconciliation

Three different things remain separate and unresolved:

1. **Physical installed capacity:** UNKNOWN. No exact header/register
   geometry and no identified DRAM part/datasheet were established.
2. **Mapped aliases/ranges:** generic XPP catalog declarations and exact
   stock broad MMU mappings describe virtual/alias structure, not installed
   physical capacity or free ownership.
3. **Loader/reservation contract:** still absent. No new exact reservation
   or load-contract artifact emerged in this job. Even a future capacity
   value would still require independent proof of stock exclusions,
   code/pack/workspace/stack ownership, lifetime, permissions, cache/DMA
   behavior, rollback/recovery, and boot owner before any placement claim.

No free address is nominated. No loader is proposed or implemented.

## Newly proven vs UNKNOWN

Newly bounded/falsifiable observations from this job:

- The existing exact preflight's four header-word checks are identity checks
  only; the code contains no geometry semantics or capacity derivation.
- Pinned `catalog/bodies/x100f/body.json` has no installed DRAM capacity
  field, while pinned `catalog/soc/xpp/soc.json` leaves primary DRAM as
  unresolved `body_dram`; the generic 1 GiB bank declaration is not
  exact-body capacity evidence.
- Pinned DRAM-controller catalog/source basis is other-body refresh/status/
  calibration modeling with cold-boot programming explicitly unmodeled, not
  X100F geometry.
- Official FF160004 specifications and the accessible iFixit guide text do
  not identify DRAM capacity or a DRAM part designation.

Still UNKNOWN:

- Exact X100F 2.12 installed physical DRAM capacity and geometry.
- DRAM part designation, chip count, rank/channel/bus width, and board
  revision association for photographed and owner cameras.
- Boot ROM loader contract, reservation mechanism, and any FujiOS-owned
  RAM span.

## Exact next dependency

One admissible exact-model primary source is required before further
contract analysis can proceed: either (a) documentation/source with exact
X100F 2.12 grounding that defines a DDR header or controller field encoding
installed geometry, or (b) a lawful, legible exact X100F board/BOM/schematic
identification of the DRAM part(s) with board-revision association that can
be checked against the manufacturer datasheet. Without one of those, stop;
do not substitute generic XPP/other-model capacity, buffer arithmetic,
image size, aliases, or labels.

## Preservation / changed files

Changed file list: only this job `result.md`. No repository changes.

Baseline artifacts verified unchanged by SHA-256 before writing this report:

- `standalone/x100f_native_recipe_scene.c`:
  `7928D1D25E96D32492A98BEAFA6B8E8665BC5BC3D425259FFA19BBC6ADBB8D14`
- `standalone/x100f_native_recipe_scene.h`:
  `FA774B0EC995082E1B2999D5F52884EE7FDEE1C82906FFBA6C069B7B68FF7FDE`
- `local-vault/host-extended-107.zqf`:
  `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`

Pinned upstream HEAD verified:
`d2310b0f505337023f3e41883c2ecd9c15c56337`; upstream working tree clean in
the read-only check before this report.

Final gate: capacity **UNKNOWN**; decision **BLOCKED**; hardware
**NOT_RUN**; deployment **BLOCKED**; 0 hardware-qualified recipes.
Await lead review. No self-approval.
