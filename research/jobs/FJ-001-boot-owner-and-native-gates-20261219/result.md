# FJ-001 result — approved Fn3/ISP evidence scope

Date: 2026-12-19
Implementer: Muse
Lead review: APPROVED only independent Fn3/ISP evidence work.
Hardware: NOT_RUN
Deployment: BLOCKED
Self-approval: NO — await ChatGPT lead review of this result.

## Exact new findings

1. Fn dispatcher `0x1477d28` has 28 direct BL callers in the scene-handler
   cluster `0x13ca950..0x13e44fc`; it is not a single physical ingress.
   Every site is immediately preceded by assignment/context helper
   `0x145ddf8` then generic `0x14a8d98`. Helper `0x145ddf8` has 29 direct
   callers (28 Fn sites plus `0x13fa0bc`, which does not call the Fn
   dispatcher), and its first bounded segment is assignment/context
   preparation, not physical claim/release proof.
2. Event lookup `0xb533bc` (83 direct callers) and guard `0x147515c`
   (245 direct callers) are generic shared helpers, not exclusive Fn3 claim
   boundaries.
3. Mailbox consumer candidate `0x1425c74` has 0 direct BL callers and 0
   literal-word references in established code spans
   `0xb51000..0xf63000` and `0x135c000..0x19cb000`. Its consumer is
   indirect/unresolved; physical ingress, press/release/repeat,
   stock-action suppression, task ownership and failure route remain
   unqualified.
4. Candidate film publish `0xbff4fc` is REJECTED as temporary ISP override:
   direct callers are `0xc16374` and `0xc1714c`; the second is surrounded
   by parameter-commit calls `0xbfea3c` at `0xc17098`, `0xc170f4`,
   `0xc1715c`. WB/shadow build paths also lead to parameter commit.
5. Refresh candidate `0x14b8ac0` has four direct callers
   (`0x14b8f24`, `0x14b9094`, `0x14b95d0`, `0x14b9660`) and repeatedly
   calls UI wrapper `0xb51098`, which existing exact evidence ties
   conditionally to persistent storage backend `0xcd431c`. It is not a
   qualified nonpersistent show/clear path.
6. Scene lifecycle audit confirms actual order: `zqs_ok` clears temporary
   preview before applying, then `confirm_committed`; native show sets
   pending before `port.show`, so failed show remains pending; confirm
   requires not pending; clear failure retires/locks without promising
   stock restoration. No original-source safety bug requiring a change was
   identified in this bounded check.

PASS only for these specific static/source/host checks. No physical Fn3,
actual ISP frame publication, JPEG, native execution or deployment PASS.

## Blockers / precise missing dependencies

- Identify the shooting-state handler among the 28 Fn dispatcher call sites
  and its upstream physical event producer/owner, including press, release,
  repeat, cancellation, stock-action suppression and failure routing.
- Resolve indirect mailbox consumer ownership/task dispatch for
  `0x1425c74`, or identify another exact consumer with claim/release proof.
- Find a native temporary override path with task ownership, show/clear
  symmetry, actual frame publication, nonpersistent path and C-bank
  exclusion. The traced film/refresh candidates do not qualify.
- Boot owner, memory placement, native execution, hardware and deployable
  payload remain BLOCKED under the review.

## Files changed

New:
- `docs/X100F-FN3-ISP-OWNERSHIP-20261219.md` (6,630 B)
  SHA256 `d4491ed3f0a026ea96ef428bd7fbb224dd67099442c34caa5779ab31a06ce000`
- `docs/evidence/fn3-isp-ownership-20261219/result.json` (41,399 B)
  SHA256 `3f580522cf56cd47d66de5abb02c51c17a52b9b3b78dea58db2f9eb35610ebd7`
- `tools/x100f_fn3_isp_ownership_audit.py` (5,037 B)
  SHA256 `21f3cd6de8552d6595e826d13a0b7e382f51e6f81579a7c9cc89695b1b732440`
- `tests/test_x100f_fn3_isp_ownership_audit.py` (557 B)
  SHA256 `3ee5fe58b103f1ced5bfb77787500651885321e57ac1683dfee5786baaf237fa`
- This job `result.md` (hash verified after write by implementer readback).

Appended existing file:
- `docs/STATUS.md`
  before SHA256 `6e50e083c278ee13ddc8de230dae2ed47b1f0af0eeee7361ba681d27a9374dc1`
  after SHA256 `34c8567cce3400d917f5aef4ed0639741e187bd049f3caf5b0ef46b155d2f52a`
  Byte-verified checkpoint before append:
  `C:\Projects\ZiQuiKaAt-FujiOS-scratch\fj001-fn3-isp-20261219\STATUS.before.md`
  with the before hash above.

Unchanged baseline artifacts:
- `standalone/x100f_native_recipe_scene.c`
  `7928d1d25e96d32492a98beafa6b8e8665bc5bc3d425259ffa19bbc6adbb8d14`
- `standalone/x100f_native_recipe_scene.h`
  `fa774b0ec995082e1b2999d5f52884ee7fdee1c82906ffba6c069b7b68ff7fde`
- `local-vault/host-extended-107.zqf`
  `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`

Reviewed plan verified before work:
`2097df9876b83a719b3b17881ff1ac0c4a9454c40fe39959d3669a3c7aea2427`.
Exact image identity:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`.

No standalone source, 107 pack, upstream, existing proof, private original,
firmware or backup was modified. Scratch intermediates are under
`C:\Projects\ZiQuiKaAt-FujiOS-scratch\fj001-fn3-isp-20261219`.

## Independent tests / commands

- DCR list_devices: MSI online, exit 0.
- Terminal identity: hostname `MSI`, user `<LOCAL_USER>`, exit 0.
- `python -m tools.x100f_fn3_isp_ownership_audit --image <exact private image> --project C:\Projects\ZiQuiKaAt-FujiOS --out docs\evidence\fn3-isp-ownership-20261219\result.json`
  -> PASS, hardware NOT_RUN, deployment BLOCKED, exit 0.
- `python -m pytest -q tests\test_x100f_fn3_isp_ownership_audit.py`
  -> nonzero, `No module named pytest` on MSI; nothing installed.
- Direct Python invocation of both new test functions -> `2`, exit 0.
- Hash verification of changed/unchanged files above, exit 0.

## Next recommendation

Lead review first. If approved for another bounded static step, identify the
shooting handler/upstream producer among the 28 Fn call sites and resolve
indirect mailbox task ownership; do not bind the rejected film/refresh
candidate as temporary preview. Hardware and deployment remain BLOCKED.
