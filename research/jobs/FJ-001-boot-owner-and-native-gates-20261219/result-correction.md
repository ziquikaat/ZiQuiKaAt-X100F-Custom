# FJ-001 result correction — review-result semantics fixes

Date: 2026-12-19
Implementer: Muse
Scope: narrowly approved audit/test/report evidence-semantics corrections only.
Hardware: NOT_RUN
Deployment: BLOCKED
Hardware-qualified recipes: 0
Self-approval: NO — FJ-001 is not closed by the implementer; await lead review.

## Actual changes

1. **Bounded candidate-site semantics (MAJOR 1).**
   `tools/x100f_fn3_isp_ownership_audit.py` now names the scan
   `aligned_unconditional_arm_bl_candidate_sites`: aligned words with
   `(word>>24)==0xeb` inside the two established spans only. Evidence field
   names are `bounded_aligned_unconditional_arm_bl_candidate_site_count` /
   `..._sites`. Report/audit wording no longer calls counts all
   callers/functions, CFG-verified callers, or exhaustive reachable edges.
   Conditional ARM, Thumb/BLX, tail calls, matching data words, and
   indirect/table/task/interrupt paths are explicitly not proven or
   excluded. Regression tests lock this: conditional ARM BL encoding is not
   counted, a matching data word is only a candidate site, and sites
   outside bounded spans are not reported.

2. **Mailbox consumer UNKNOWN + real literal scan (MAJOR 2).**
   Removed the unsupported "consumer is reached indirectly" claim. The audit
   now implements `aligned_literal_word_candidate_sites` (aligned word ==
   target or target|1, same two spans) instead of hardcoding absence.
   Result for mailbox candidate `0x1425c74`: 0 bounded aligned unconditional
   ARM BL candidate sites and 0 bounded aligned literal-word candidate
   sites. That proves only absence in these spans under these encodings;
   consumer reachability and invocation are recorded as **UNKNOWN**
   (possibly unreachable, another encoding, another span, or indirect —
   none established). Old evidence `result.json` is preserved unchanged;
   corrected evidence is the sibling
   `result-r2-correction-20261219.json`.

3. **Lexical lifecycle checks / REJECTED AS UNQUALIFIED (MAJOR 3).**
   `ordered()` checks are labeled lexical regressions only in audit,
   evidence (`lifecycle_lexical_regressions_only`), report and tests; they
   are not all-path behavior or native ISP safety proof. Actual scene
   source was re-read: `zqs_ok` clears temporary preview before applying,
   then calls `confirm_committed`; failed/attempted show remains pending,
   failure/lease cases remain qualified. Film/refresh candidates are
   **REJECTED AS UNQUALIFIED**, not proof of actual persistent writes on a
   reachable branch. No source-bug claim is made outside the reviewed
   lifecycle slice. Standalone source was not edited.

4. **Test reporting (MINOR).**
   Direct test functions: **4/4 PASS** with `python -B`. Pytest is
   unavailable on MSI (exit 1, `No module named pytest`); this is not a
   full pytest suite PASS and nothing was installed. No caches were deleted.

## Files changed / created

Checkpoint before editing (byte-verified, hashes equal to pre-edit sources):
`C:\Projects\ZiQuiKaAt-FujiOS-scratch\fj001-correction-20261219\checkpoint\`
(report.md, evidence-result.json, audit.py, test_audit.py, STATUS.md).

| File | Pre SHA256 | Post SHA256 | Post size |
|---|---|---|---:|
| `docs/X100F-FN3-ISP-OWNERSHIP-20261219.md` | `d4491ed3f0a026ea96ef428bd7fbb224dd67099442c34caa5779ab31a06ce000` | `22c111fc264b050a476307c991ef6b206d759195b8041033b3eabcd408a780ec` | 8754 |
| `tools/x100f_fn3_isp_ownership_audit.py` | `21f3cd6de8552d6595e826d13a0b7e382f51e6f81579a7c9cc89695b1b732440` | `228850d57bc8a44febae5a45ba5d5905d15a97bb4c2239e624f570d00842d180` | 10163 |
| `tests/test_x100f_fn3_isp_ownership_audit.py` | `3ee5fe58b103f1ced5bfb77787500651885321e57ac1683dfee5786baaf237fa` | `b90bedb0106931ad11b14f9a16b8890075165124498070bb85df38e2133f4198` | 3038 |
| `docs/STATUS.md` (append only; checkpoint is byte prefix, +1432 bytes) | `34c8567cce3400d917f5aef4ed0639741e187bd049f3caf5b0ef46b155d2f52a` | `7eda6b6a0124327d61f76ef2eaa57611a867438b56da694ef4aaa620a86ff7f6` | 118609 |
| `docs/evidence/fn3-isp-ownership-20261219/result-r2-correction-20261219.json` (new sibling) | — | `79d6fbe4e0837c974c8b8614a82071d88fffa19ed42f25dea6d5aba0f9505a43` | 45807 |
| `docs/evidence/fn3-isp-ownership-20261219/result.json` (old, preserved) | `3f580522cf56cd47d66de5abb02c51c17a52b9b3b78dea58db2f9eb35610ebd7` | `3f580522cf56cd47d66de5abb02c51c17a52b9b3b78dea58db2f9eb35610ebd7` | 41399 |
| This job `result-correction.md` | — | hash verified after write by readback | — |

Unchanged baseline artifacts (pre and post identical):

- `standalone/x100f_native_recipe_scene.c`
  `7928d1d25e96d32492a98beafa6b8e8665bc5bc3d425259ffa19bbc6adbb8d14`
- `standalone/x100f_native_recipe_scene.h`
  `fa774b0ec995082e1b2999d5f52884ee7fdee1c82906ffba6c069b7b68ff7fde`
- `local-vault/host-extended-107.zqf`
  `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`

No standalone, pack, upstream, private original, firmware or backup file
was modified. Scratch/checkpoint/runners are under
`C:\Projects\ZiQuiKaAt-FujiOS-scratch\fj001-correction-20261219`.

## Commands / exit codes (MSI, python -B)

- Checkpoint script `python -B ...\fj001-correction-20261219\checkpoint.py`
  -> hostname MSI, user <LOCAL_USER>, byte-verified checkpoint, exit 0.
- `python -B -m tools.x100f_fn3_isp_ownership_audit --image <exact private image> --project C:\Projects\ZiQuiKaAt-FujiOS --out docs\evidence\fn3-isp-ownership-20261219\result-r2-correction-20261219.json`
  -> PASS (bounded static/source/host checks only), hardware NOT_RUN,
  deployment BLOCKED. Re-run to scratch `audit-rerun.json` -> exit 0,
  SHA256 identical to sibling evidence
  (`79d6fbe4e0837c974c8b8614a82071d88fffa19ed42f25dea6d5aba0f9505a43`).
- Fresh `audit()` in-process vs saved r2 JSON -> equal, exit 0.
  Claims include mailbox reachability/invocation UNKNOWN,
  film/refresh REJECTED_AS_UNQUALIFIED, native ISP safety not proven,
  hardware-qualified recipes 0.
- Direct test functions via `python -B -c ...` -> 4/4 PASS, exit 0:
  aligned literal-word candidate sites; bounded unconditional ARM BL
  encodings only; ordered() lexical-only; scan-semantics labels bounded
  and UNKNOWN.
- `python -B -m pytest -q tests\test_x100f_fn3_isp_ownership_audit.py`
  -> exit 1, `No module named pytest` on MSI; nothing installed.
  Not a full pytest PASS.

## Remaining UNKNOWN / blockers

- Physical Fn3 ingress/consumer, claim/release/repeat, stock-action
  suppression, task ownership and failure route: UNKNOWN / BLOCKED.
- Mailbox consumer candidate reachability/invocation: UNKNOWN.
- Temporary ISP show/clear, actual frame publication, nonpersistent path,
  C-bank exclusion and JPEG: not qualified. Film/refresh candidates remain
  REJECTED AS UNQUALIFIED.
- Boot owner, memory placement, native execution, hardware and deployable
  payload: BLOCKED. Hardware NOT_RUN, deployment BLOCKED,
  0 hardware-qualified recipes.

## Future request note

Do not open a new cycle in this job. A future request should prioritize
actual new reservation/load-contract evidence from already available
exact-model public materials, or a specific nonduplicative original-source
safety defect grounded in existing source. If no admissible new evidence
exists, the exact missing input is: an exact-model reservation/load
contract proving an independently reserved boot-loaded region (or a
specific grounded source defect to fix) — report that and stop. Further
work requires separate lead approval. No self-approval.
