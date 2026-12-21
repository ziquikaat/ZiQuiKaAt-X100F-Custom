# Kiểm tra tiếp quản 16:49 — cổng chạy X100F 2.12 thật (MSI)

**BLOCKED — chưa có bản Recipe Library chạy, preview và chụp JPEG trên máy thật.**
Mục tiêu duy nhất: Fn3 → Màu (4 quick / Tất cả) → preview thật → OK → JPEG,
không C1–C7. Không flash, không cross-model, không mở rộng VM/chống rung.

## Checkout thực tế (read-only)
- MSI online; C:\Projects\ZiQuiKaAt-FujiOS, root không phải Git; upstream/fujimod
  đúng d2310b0f505337023f3e41883c2ecd9c15c56337.
- Checkpoint display-context-pre-edit-20261218-154039 tồn tại.
- 10,288 B local-vault/host-extended-107.zqf SHA256
  3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028.
- standalone/recipe_scene.c SHA256 7df0ceb75bd8e197530d40a4446dd91234b8c74dfe97becc824b21e07eeaf390;
  standalone/test_recipe_scene.c SHA256 2197a1db7caab543651ffcfeddf6afc89ea8bb8398124d40dca48d2d894634b7.
  All three match the supplied 16:41 handoff; packer SHA256 also unchanged
  5375b9e1d0602113f70dc3810855a93d7b0c213abb09095d8ee70d766edff4d6.
- Static inventory of 94 C/H/Python/related files in standalone/tools/patches:
  zqs_init, zqs_fn3, zqs_preview_current, zqs_ok and zqs_preview referenced only
  in recipe_scene.[ch], run_recipe_scene_size_audit.py, test_recipe_scene.c,
  test_recipe_scene_arm.c and virtual_lab_guest.c. zq_color_adapter and
  zq_read_view are referenced by scene/core/picker/runtime and mock tests/guest.
  zqp_init_x100f in picker, scene and extended host test. No concrete physical
  scene binding found in this inventory. patches contains one EXR2 reference
  patch, not X100F Recipe Library. This is a bounded source inventory, not
  hardware proof. Do not run new VM or build another mock to close it.

## Fresh release checks (18 Dec 2026)
- https://fujimod.com/releases : latest publicly listed 0.3.0, Dec 16,
  X70, X-E2, X-E2S; no X100F release.
- https://www.fujimod.com/bodies/x100f/ : exact 2.12; ROM SD-card load and
  third-party RAM code cleanup reported PASS; actual FujiMod RAM run and XPP
  SD boot v2 on camera remain Not run. No documented features for body.
- https://github.com/LUJUNRU123456/x100f-xpan-mod : read-only public API metadata
  returned v2.1.0 c2c7eccc37d99e5ae51885f0a03499eb556bff02, latest push
  2026-12-06T14:27:55Z, GPL-2.0. Same already-reviewed candidate, no newer tag
  returned. Prior source review documents persistent C-bank autosave in
  feature-enabled mod; do NOT use it as FujiOS or distribute/run its binaries.
- https://github.com/justjake/fujimod/issues/998 : public API returned open,
  1 comment, last updated 2026-12-17T20:22:02Z. No newer comment as of this
  check. No posting. Public repo search "X100F firmware recipe" returned 0,
  "X100F SD boot" returned XPan only; further search rate limited (HTTP 403).
  This does not prove that no private/undiscovered implementation exists.

## Actionable remaining hardware gate
1. Source-level documented exact-body SD/RAM candidate with no persistent
   settings/flash changes, verified identity and stock-return/recovery.
2. Native read-only SD/lease, real input+renderer and effective ISO adapter;
   supply real temporary preview/clear/confirm and active-color apply/readback
   callbacks, not mock results or a label/shadow-only proof. Preserve 107
   records exactly, no C slots or silent projection. Do not call an unproven
   native setter. Existing scene contract already implements logical flow.
3. Only AFTER 1/2 and owner separate approval: dedicated test SD with an
   approved release, physical Fn3 incl. cancel and preset 8, two fresh JPEGs
   from same scene with demonstrable color differences, normal stock restart.
   No flash or format. Existing docs/X100F-APPLY-NOW-ACCEPTANCE.md is the
   reference for actual output checks.
4. A stock firmware-version photo and stock JPEG reference are safe evidence
   the owner may provide separately (not FujiOS functionality proof).
   No experimental run is authorized or proposed without a qualified candidate.

No camera/SD/USB/NAS access, no firmware or payload, no changes to code or pack,
no test/emulator executions. Only documentation/evidence appended. No release
candidate exists among the checked sources. Do not mark "usable".
