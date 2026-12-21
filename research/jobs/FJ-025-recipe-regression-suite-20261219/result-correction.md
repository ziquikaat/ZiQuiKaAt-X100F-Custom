# FJ-025 correction result — test fixture only

Status: narrow fixture corrections applied and rerun; awaiting lead review.
No self-approval. Hardware NOT_RUN. Deployment BLOCKED. No SD boot approval.
Original `result.md` and `evidence.json` preserved unchanged; the pre-correction
test is preserved at `checkpoint/test_recipe_compact_regression.c.original`.

## Corrections (only `standalone/test_recipe_compact_regression.c`)

1. **Oversize backing is genuinely sized and initialized.** The oversize
   variant now presents reported length `ZQ_CAP + 1` backed by a dedicated
   `pack_oversize[ZQ_CAP + 1]` buffer whose bytes past the sealed pack are
   initialized to `0xa5`. The provider now tracks actual backing
   `capacity[2]` separately from the reported `len[2]`
   (`set_slot_reported`), and `provider_read` bounds every copy by both the
   reported size and the actual capacity, so a deliberately adversarial
   reported size can never make the fixture read out of bounds even if
   production regresses and attempts the extra-byte read. The mutation hook
   likewise resets capacity with the mutated length.
   Zero read calls against the oversized slot are asserted in all four
   positions: alone in slot 0, alone in slot 1, paired with an older valid
   pack in slot 1 (chosen), and paired with an older valid pack in slot 0
   (chosen) — i.e. rejection is from reported size alone.
2. **Precedence coverage now matches the comment.** Added four cases with a
   valid-CRC malformed peer (duplicate ID): incompatible + invalid in both
   slot orders (`ZQ_INCOMPATIBLE`) and IO + invalid in both slot orders
   (`ZQ_IO`). Selection/precedence coverage is now 22 checks; total is
   **93 checks** (22 selection/precedence, 49 malformed including the
   oversize zero-read assertions, 5 rescan, 7 record sentinel, 10 read
   bounds).

No production C/H, runner, STATUS, vault, pack, firmware, native binding, or
upstream file was edited.

## Commands and outputs (existing Zig 0.15.2 on MSI, all exit 0)

1. Standalone regression:

```text
python -B C:\Projects\ZiQuiKaAt-FujiOS\standalone\run_recipe_compact_regression_host_test.py --zig C:\Projects\ZiQuiKaAt-FujiOS-scratch\toolchains\zig-0.15.2\zig-x86_64-windows-0.15.2\zig.exe
PASS compact regression: 93 checks (selection/precedence, malformed, rescan, record sentinel, 107/255 read bounds)
PASS compact regression runner (temporary host executable removed)
```

2. Extended suite (`run_recipe_extended_host_test.py`, same `--zig`): exit 0;
   exact 107/107 names/13 fields, v2-full and v2-direct picker readback
   107/107 and synthetic 255/255, rollback/corruption/ISO/beginner cases,
   ZQF2 refusing ZQF1, v1-cross accepting the original catalog and refusing
   ZQF2, original vault unchanged.
3. Scene suite (`run_recipe_scene_host_test.py`, same `--zig`): exit 0;
   full and direct each 107/107 actual records and `SCENE_PASS 29 groups`
   (58/58 groups total), mock adapters only.

Full command/output/hash evidence: job `evidence-correction.json`
(SHA-256 `0726b5067415c4ce9f7f24ba225b47599401897d0810b00c7561ab19d45253a9`),
produced by job `verify_correction.py`; unified diff against the checkpoint
in job `diff-correction.patch` (6,315 bytes, SHA-256
`8ce6c8c683ebd3589cb1ecae98e54db02f7021499b09aef3e3e427f6c335f36e`).

## Hashes (identical before and after all three suites)

- `standalone/test_recipe_compact_regression.c` (corrected) — 22,642 bytes,
  `483b33df6fd4a62b608bfbaad8001de39a27078d9c3e2b7d6731e4aa9f1e1958`
- `checkpoint/test_recipe_compact_regression.c.original` — 19,639 bytes,
  `4c6ce05eae8170589080dc8274276008fbb084afc6f87dccf8cf91528b2d5580`
- `standalone/run_recipe_compact_regression_host_test.py` — 1,605 bytes,
  `7aec57dd26590bcf1996f65a4a0f87f72e82081225ddf16634c2512c4842510f`
- `standalone/recipe_compact.c` — 5,512 bytes,
  `be3e7444484fbe2e7a74e528d1dc089f86cf0c2a751eb1ce6771d85bbda4bd6a`
- `standalone/recipe_compact.h` — 1,957 bytes,
  `83d96428a062f545fda9020998bf49aa5db57b04de878134fef7b91a8e54b7a4`
- `docs/STATUS.md` — 123,302 bytes,
  `25498fc67e755cb21599289f82a5b44a7304e20113380b92c92b9109f4fc54b8`
- `local-vault/host-extended-107.zqf` — 10,288 bytes,
  `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`
- Original `result.md` — 5,999 bytes,
  `045902a60e2687153da235a99be1094c0270f4223604b12c8a9b51408076eade`
- Original `evidence.json` — 6,839 bytes,
  `85a5497ed82ec440424068c0a332e5ce8351288d54e671dfb8448ff15a7805ff`
- Pinned upstream FujiMod HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`,
  working tree clean.

## Freeze / dependency statement

After this correction is reviewed, host work is frozen. No SD candidate is
generated, no ownership is inferred from empty RAM, no other-body payload is
reused, and no further host optimization is proposed absent a demonstrated
defect. The remaining dependency is qualified native X100F 2.12 evidence
only: exact owner/reservation lifetime and non-overlap, independently
qualified backup/recovery, and loader pre-publication fail-stop. Fn3/ISP/JPEG
remain unverified. Hardware NOT_RUN; deployment BLOCKED.
