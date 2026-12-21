# FJ-034 — materialize exact XPan build reference and verify on disk

Verdict: **REFERENCE_ON_DISK_VERIFIED** — identity/host level only.
Not a build, not bootable, not safe, not qualified.
Hardware NOT_RUN, SD NOT_READY, deployment BLOCKED.
Awaiting ChatGPT lead review; not self-approved.

## What was done

- Read ACTIVE, FJ-033 review-closure and FJ-034 task. FJ-033 remains
  PASS for source/input readiness only; this job is the separately
  authorized materialization checkpoint, not offline emission/build.
- Before any network/write: FJ-034 job folder contained only `task.md`
  (plus this job's own scripts), `reference/` was absent, and the
  FJ-033 `source-pin-manifest.json` hash matched
  `37dea5ac9ff027271e4b27c154a6ced02b5d059a06f61daee8be3cc105d81503`.
  One first materialize attempt stopped fail-closed before network/write
  because importing the verifier created `__pycache__` outside the
  script's job-entry allowlist; the allowlist was corrected for that
  self-generated cache and the rerun used `python -B`. No reference
  file was written by the stopped attempt.
- Downloaded exactly the 12 manifest files from immutable XPan commit
  `c2c7eccc37d99e5ae51885f0a03499eb556bff02` (read-only public source,
  tree + raw). Each file was verified pre-write by tree blob/size and
  raw size + SHA-256 + canonical git blob SHA-1, written binary-exclusive
  with exact raw bytes (no CRLF conversion), then re-verified on disk.
  Full pre/post hash lines are in `materialize.log` and `verify-disk.log`.
  Canonical-blob vs checkout bytes remain distinct: e.g. the helper
  layout JSON is the raw 119-byte blob on disk, not a 127-byte CRLF
  working-tree form.
- Downloads were treated as data only: Python sources got AST syntax
  checks only (`scripts/build_sd_boot.py`, `scripts/inspect_dat.py`);
  no downloaded code was imported or executed, no native helper ran,
  builder main was not invoked, and no `ffsys.bin`/`ffboot.bin`/
  `build_manifest.json` or other payload was generated.

## Reference contents (12 files)

Seven baseline/provenance:

- `scripts/build_sd_boot.py` (baseline-builder)
- `scripts/inspect_dat.py` (baseline-import)
- `third_party/fujimod-recovery/x100f-212.recipe.json` (baseline-recipe)
- `third_party/fujimod-recovery/xpp-preloaded.generated.bin`
  (baseline-precompiled-helper, 80 B)
- `third_party/fujimod-recovery/xpp-preloaded.generated.json`
  (baseline-helper-layout)
- `LICENSE` (GPL-2.0)
- `third_party/fujimod-recovery/ATTRIBUTION.md` (provenance)

Five optional/diagnostic (materialized for completeness, excluded from
minimal baseline):

- `third_party/fujimod-recovery/x100f-212.green-led.json`
  (optional-led-default-on)
- `third_party/fujimod-recovery/early-led-arm.generated.bin`
- `third_party/fujimod-recovery/early-led-arm.generated.json`
- `third_party/fujimod-recovery/green-led-arm.generated.bin`
  (diagnostic-only)
- `third_party/fujimod-recovery/green-led-arm.generated.json`
  (diagnostic-only)

## Verification evidence

- Standalone verifier `verify_disk.py` (CLI, exit 0, `verify-disk.log`):
  manifest SHA-256, commit pin, exact 12-file set with no missing/extra,
  directory-set equality, symlink/reparse and path-alias/traversal
  rejection, per-file size + SHA-256 + canonical git blob SHA-1,
  AST_OK for both Python sources, `VALIDATE_OK files=12`,
  `VERIFY_DISK_OK True`.
- Synthetic fixture tests `test_verifier.py` (`test-verifier.log`):
  1 positive fixture validates; 7 negatives rejected through the real
  `validate_tree` path with the expected `VerifyError` caught and its
  message asserted — missing, extra, tampered, wrong pin, path alias
  (`sub/./b.txt`), case-alias duplicate, traversal (`../escape.txt`).
  No manual-throw simulation. Fixtures are tiny and job-local under
  `test-fixtures/`; the test script cleans up only its known synthetic
  fixtures on rerun and refuses unexpected entries.
- Exact local official input identity, hash only, bytes not copied:
  `FPUPDATE.DAT` 53,544,672 B, SHA-256
  `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89`.
- Helper identity: reference helper 80 B SHA-256
  `f72208783d91c4f2020511a782fdca92f3573eb6ea2736831b643bcbd6d899a9`,
  identical to the pinned FujiMod checkout helper bytes and git blob
  `0cab55fb1123bec00cacd3ae8a903ce3e7f5e0ec`. Helper regeneration from
  Rust source is still **not** proven.
- Preservation before/after (in `materialize.log`, rechecked by
  `verify.py`): 107-recipe pack, compact source and STATUS hashes
  unchanged; FujiMod and FujiHack pins unchanged and clean; original
  XPan scratch snapshot files unchanged. No production modification,
  install, payload, SD/USB/camera/flash/NVRAM, external posting or
  redistribution.

## Qualifications / gates unchanged

- This proves on-disk identity of the pinned reference only. It does
  not demonstrate a runnable build, bootability, safety or qualification.
- Minimal baseline still requires `--no-green-led`, no `--patch`, not
  `--green-led-only`; even then it edits the stock loader, installs the
  precompiled helper and redirects control flow. It is not unchanged
  stock and not proven safe.
- Unresolved: loader fail-stop (FJ-008/020), qualified backup/recovery
  (FJ-019), RAM reservation/owner proof, hardware boot/preview/JPEG
  evidence, helper regeneration-from-source proof.

## Proposed next checkpoint (lead/owner decision, NOT done here)

One separately approved isolated offline build, job-local only:
invoke the materialized `reference/scripts/build_sd_boot.py` with the
exact local `FPUPDATE.DAT` as input and a new empty job-local output
directory, flags `--no-green-led` only (no `--patch`, not
`--green-led-only`); record exact command, Python version, return code,
output file sizes/SHA-256 and build manifest; compare outputs against
recipe packaging/plan expectations; verify no writes outside the output
directory and protected hashes unchanged. Outputs stay job-local and
undistributed; still no SD copy, camera, USB, flash or NVRAM. Any
hardware step remains gated by fail-stop + recovery + explicit owner
approval for a qualified build.
