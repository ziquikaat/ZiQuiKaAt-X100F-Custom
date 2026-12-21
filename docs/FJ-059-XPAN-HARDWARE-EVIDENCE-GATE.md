# FJ-059 — XPan Micro hardware evidence gate

## Decision

**NO_NEW_PRIMARY_EVIDENCE / RESERVATION_BLOCKED / HARDWARE_NO_GO.**

FJ-058 remains a verified private host artifact only. Bounded intake found no
new exact X100F 2.12 reservation/lease/boot contract, no maintainer reply, no
alternative owned carrier, and no exact stock boot ROM in authorized private
inventory. Physical SD/camera testing remains unauthorized.

Base `main` rechecked:
`669a08eb4ade885adb8655b334143544357720f8`.
PR #14 is merged and issue #13 is closed. Frozen FJ-058 identities rechecked:
`ffsys.bin` 2,048 B / `b1e52216…9351`, Micro `ffboot.bin` 1,073,152 B /
`0f35a3d4…7d55`, manifest 3,409 B / `8eb25676…6539`. The 107 pack remains
`3a6fba4b…`.

## Bounded new-evidence intake

### Maintainer thread

- Existing thread: `openfugaku/openfugaku-tools` issue #998,
  <https://github.com/openfugaku/openfugaku-tools/issues/998>.
- Issue state open; updated `2026-12-21T06:25:47Z`; two comments.
- Both comments are from the owner account `tkimjunsu288`:
  `2026-12-20T10:08:42Z` and `2026-12-21T06:25:47Z`.
- No reply from XPan author, FujiMod maintainer, or another contributor was
  present at this check.
- Original author-reported X100F 2.12 SD boot/aspect/JPEG evidence remains
  valuable third-party evidence, but it does not document Micro L2
  reservation/exclusion, exact FJ-058 configuration, partial-publication
  failure handling, full recovery, or C1–C7/NVRAM behavior.
- No new post, follow-up, or outreach was made.

### XPan pinned/current source

- Current public XPan `main` remains the pinned commit
  `c2c7eccc37d99e5ae51885f0a03499eb556bff02` (2026-12-06).
- Therefore no newer XPan source revision supplies a reservation contract,
  alternative carrier, failure transaction, or recovery procedure.
- Existing pinned source/manifest risks remain controlling.

### FujiMod exact catalog

- Pinned FujiMod revision:
  `d2310b0f505337023f3e41883c2ecd9c15c56337`.
- Current checked FujiMod `main`:
  `d804c199fb1795248ebc9177e6015540d741f19f`.
- At both revisions, `catalog/firmware/x100f/2.12` contains exactly:
  `bulk.generated.json`, `firmware.json`, `flash.generated.json`,
  `ui-scene-names.generated.json`, and `ui-setting-names.generated.json`,
  with identical blob IDs.
- No `memory-reservations`, exact SD-boot/execution/card-files contract, or
  alternative carrier artifact is present in that exact catalog directory.
- No source installation, donor binary fetch, broad repository hunt, or
  repeat parked scan occurred.

### Exact stock boot ROM inventory

- Expected identity: 65,536 B, SHA-256
  `781bd91b2fd60f659016f9070bc03dec5e0325064d649d00f8016f38ead9c1e6`.
- Authorized private inventory contains no 65,536-byte file and therefore no
  exact ROM candidate to hash.
- Missing ROM remains a specific dependency. It is not authorization to
  extract it from a camera, download a donor binary, or substitute another
  model ROM.
- ROM identity alone would not establish RAM reservation or recovery.

## Route decision

### Route A — existing Micro interval

**BLOCKED.**

Known exact facts remain:

- Micro interval `[0x00103000,0x00107c00)` occupies stock L2 allocator slots
  492–510 inside `[0x00088000,0x00108000)`.
- Guard interval `[0x00107c00,0x00108000)` is stock slot 511; L1 begins at
  `0x00108000`.
- No legitimate stock allocator exclusion before load and throughout execution
  is documented.
- No ownership/lease/lifetime, fresh/free/runtime-demand bound, instruction
  visibility/cache contract, or non-interference proof exists.
- Zero fill, unused snapshot, engine slack, or reported successful boot does
  not establish ownership.
- Speculative slot-limit reduction, layout guessing, zero-RAM use, and
  borrowing stock pools remain rejected.

### Route B — alternative owned carrier

**BLOCKED / NO CANDIDATE.**

No new exact-model evidence supplies an independently owned executable carrier
disjoint from L2 with bounded capacity, startup/publication, and release
lifecycle. No source-only integration change can be specified responsibly
without that primary contract.

## Independent blocker matrix

| Gate | State | Reason |
| --- | --- | --- |
| RAM reservation/ownership | **BLOCKED** | Exact L2 conflict; no exclusion/lease/lifetime/demand bound |
| Loader failure / partial publication | **NOT_DEMONSTRATED** | No pre-publication transaction, readback/rollback, safe-stop/stock fallback dominating consumers |
| Backup/recovery | **NOT_QUALIFIED** | No full exact flash coverage plus owner calibration/settings/identity restore proof |
| Whole-firmware NO_NVRAM | **NOT_PROVEN** | FJ-058 feature exclusion does not prove stock/patch runtime persistence behavior |
| Preview/JPEG acceptance | **NOT_RUN** | No authorized physical test; host bytes do not prove Live View or saved JPEG |
| Cancel/stock return/C1–C7 unchanged | **NOT_RUN** | No qualified runtime observation |
| Exact boot ROM | **MISSING** | No authorized private candidate; identity alone would be insufficient |
| Maintainer contract/reply | **ABSENT** | Issue #998 has only owner comments at check |

Battery removal is not a recovery guarantee. A maintainer boot report or
screenshot would not satisfy all gates.

## One next concrete dependency

Obtain one revision-pinned primary artifact that documents, for exact X100F
2.12, either:

1. a legitimate stock L2 allocator exclusion/reservation covering the Micro
   interval before load and throughout execution, including ownership,
   lifetime, runtime-demand bound, cache/instruction visibility, failure
   handling, and release; or
2. an independently owned executable carrier disjoint from L2 with the same
   lifecycle and failure obligations.

Until that artifact exists, park the hardware branch rather than opening more
generic research jobs. Recovery qualification remains a separate mandatory
gate even if reservation evidence arrives.

## Gates

- Hardware/native/VM camera execution: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- FJ-058 artifact and FJ-057 partial remain frozen/private.
- Production, original source, and all 107 recipes remain intact.
- No build/emit, binary/raw material in Git/public links, MSI, SD/card,
  camera/USB/debug/service, flash/NVRAM, distribution, merge, or
  self-approval occurred.
- Only lead/owner can change hardware authorization in a separate decision.
