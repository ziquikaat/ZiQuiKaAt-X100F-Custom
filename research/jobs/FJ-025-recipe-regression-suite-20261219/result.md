# FJ-025 result — compact recipe regression suite in project

Status: host tests added and passing; awaiting lead review. No self-approval.
Hardware NOT_RUN. Deployment BLOCKED. No SD boot approval.

## Changes

Added only two new project files; no existing project file was edited, so no
existing-file checkpoint was required:

- `standalone/test_recipe_compact_regression.c` — 19,639 bytes,
  SHA-256 `4c6ce05eae8170589080dc8274276008fbb084afc6f87dccf8cf91528b2d5580`
- `standalone/run_recipe_compact_regression_host_test.py` — 1,605 bytes,
  SHA-256 `7aec57dd26590bcf1996f65a4a0f87f72e82081225ddf16634c2512c4842510f`

Diff summary: two added files, zero modified existing files. The test uses
original synthetic fixtures and encodes expected results directly. It has no
dependency on bridge paths, FJ-022/FJ-024 checkpoints, old production code,
vault data, firmware data, or a boot model. The runner compiles
`recipe_core.c`, `recipe_compact.c`, and the new test with the existing Zig
supplied through `--zig`, using a temporary host executable that is removed
after the run.

Documented standalone command from the project root:

```text
python -B standalone/run_recipe_compact_regression_host_test.py --zig <path-to-zig>
```

## Coverage

The standalone executable reports **89 checks**:

- **18 selection/precedence checks:** both absent; one valid slot in either
  position; sparse IDs 31/32/255 with record readback; generation selection
  in both orders including `UINT32_MAX` versus `UINT32_MAX-1`; equal
  generation identical/divergent bytes/different count/different desired ID;
  incompatible dominating valid in both orders; IO dominating valid and
  incompatible in both orders.
- **49 malformed checks:** 12 variants, each alone in slot 0, alone in
  slot 1, paired with an older valid pack in slot 1, and paired with an
  older valid pack in slot 0, plus invalid+invalid. Variants are duplicate
  ID, duplicate ID 255, zero ID, invalid record field, missing desired ID,
  CRC-only failure, bad magic, reserved header byte, zero generation,
  count/length mismatch, truncated record, and oversize presentation.
  Semantic variants are resealed with a valid CRC where applicable so the
  named defect is isolated. Missing desired ID and invalid record are
  separate cases.
- **5 chosen-slot rescan checks:** identity/CRC change before rescan header,
  record-only change after matching header, generation change, chosen slot
  loss before rescan, and lease revocation during rescan. Every failed open
  is asserted fully cleared, including source, generation, count, slot,
  indexes, and fingerprints.
- **7 record-publication sentinel checks:** partial copy then provider
  error, final post-validation lease failure, invalid record, wrong ID,
  valid record with different fingerprint, absent ID, and zero ID. The
  caller sentinel remains byte-for-byte unchanged on every non-OK result.
- **10 read-bound configurations:** five configurations at each of 107 and
  255 records, asserting total bytes, read calls, per-slot bytes, chosen
  slot, and count.

Exact read bounds asserted:

| Records | Single slot 0 | Single slot 1 | Slot 0 newer | Slot 1 newer | Equal identical |
|---:|---:|---:|---:|---:|---:|
| 107 | 10,288 B / 108 reads | 20,576 B / 216 | 20,576 B / 216 | 30,864 B / 324 | 41,152 B / 432 |
| 255 | 24,496 B / 256 reads | 48,992 B / 512 | 48,992 B / 512 | 73,488 B / 768 | 97,984 B / 1,024 |

Per-slot byte assertions distinguish the extra selected-slot rescan
(single slot 1: slot bytes `0 / 2P`; slot 1 newer: `P / 2P`) from the
equal-files comparison (equal identical: `2P / 2P`, where each slot is
scanned once and compared once).

## Commands and outputs

Existing Zig used on MSI: version 0.15.2 at
`C:\Projects\ZiQuiKaAt-FujiOS-scratch\toolchains\zig-0.15.2\zig-x86_64-windows-0.15.2\zig.exe`.

1. Standalone regression — exit 0:

```text
python -B C:\Projects\ZiQuiKaAt-FujiOS\standalone\run_recipe_compact_regression_host_test.py --zig <zig-0.15.2>
PASS compact regression: 89 checks (selection/precedence, malformed, rescan, record sentinel, 107/255 read bounds)
PASS compact regression runner (temporary host executable removed)
```

2. Existing extended suite, full/direct/V1 cross — exit 0. It verified the
real 107 pack names/13 fields, picker readback 107/107 and synthetic
255/255 in both v2-full and v2-direct, rollback/corruption/ISO/beginner
cases, ZQF2 refusing ZQF1, v1-cross accepting the original catalog and
refusing ZQF2, and the original vault unchanged.

3. Existing scene suite, full/direct — exit 0. Both profiles reported
107/107 actual records and `SCENE_PASS 29 groups`, with mock adapters only.

Full command/output/hash evidence is in job `evidence.json`
(SHA-256 `85a5497ed82ec440424068c0a332e5ce8351288d54e671dfb8448ff15a7805ff`),
produced by job `verify.py`.

Transparency note: the first standalone run crashed because the new test
fixture let the catalog retain a pointer to a stack-local `zq_read_view`.
The fixture was corrected so the provider owns the view for the catalog's
lifetime; no production code was changed. The corrected suite passes above.

## Preservation verification

Hashes were identical before and after all three suites:

- `standalone/recipe_compact.c` — `be3e7444484fbe2e7a74e528d1dc089f86cf0c2a751eb1ce6771d85bbda4bd6a`
- `standalone/recipe_compact.h` — `83d96428a062f545fda9020998bf49aa5db57b04de878134fef7b91a8e54b7a4`
- `docs/STATUS.md` — `25498fc67e755cb21599289f82a5b44a7304e20113380b92c92b9109f4fc54b8`
- `local-vault/host-extended-107.zqf` — `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`
- Existing extended/scene runners unchanged.
- Pinned upstream FujiMod HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`,
  working tree clean.

No production C/H, vault, pack, firmware, native binding, upstream, VM,
install, service, SD/USB, camera, or boot artifact was touched. No real
production behavior issue was found. Hardware NOT_RUN; deployment BLOCKED.
