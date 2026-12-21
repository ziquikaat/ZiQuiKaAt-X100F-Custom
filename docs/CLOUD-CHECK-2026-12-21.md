# Muse cloud check FJ-051 — 2026-12-21

## Outcome

**HOST PASS for the documented recipe-library checks; full-repository checkout
NOT completed.** The earlier HTTP 429 attempt remains BLOCKED/NOT_RUN. In this
fresh FJ-051 attempt, the GitHub connector rate limit had cleared for bounded
sequential reads, the exact base commit was rechecked, the host-relevant source
subset was blob-verified, and all documented host checks below passed.

This is not a hardware, SD-boot, deployment, or camera-qualification result.

## Repository state

- Repository: `tkimjunsu288/ZiQuiKaAt-FujiOS` (private).
- Base branch: `main`.
- Base commit rechecked before and after host tests:
  `f4479ae3b3c9e56c146f463664b06556a04ce63d`
  (“Record successful cloud-only migration and host recipe regression”).
- Existing pull requests before this change: none.
- Branch `muse/cloud-check`: absent before this change.
- Intended change: add only this report. No production, test, status, recipe,
  firmware, SD, or boot file is modified.

## Clone/archive investigation

A full authenticated clone/archive was not available in this cloud environment:

- Git 2.43.0 is installed, but anonymous HTTPS access to the private repository
  cannot proceed without credentials (`GIT_TERMINAL_PROMPT=0 git ls-remote`
  failed because no username was available).
- GitHub CLI 2.102.0 is installed but is not logged in. No separate
  `gh auth login`, device authorization, PAT, OAuth token, or credential-bearing
  Git command was started.
- The connected GitHub MCP catalog exposes file/directory reads and branch/PR
  writes, but no repository clone or archive-download operation.

Therefore Muse did **not** claim a full 310-file checkout. Following the lead's
instruction not to download all 310 files as 310 individual requests, only the
host-relevant subset was materialized:

- 32 files verified during the earlier attempt were reused after rechecking
  size, Git blob SHA-1, and SHA-256.
- 43 additional files were fetched sequentially through the GitHub connector,
  with pacing between requests; each matched its listed size and Git blob
  SHA-1 before writing.
- Four directory listings (`recipe-library`, `tests`, `standalone`, `tools`)
  supplied the additional file identities.
- Final verified subset: **75/75 files**, 873,806 bytes, 0 mismatches.
- The remaining repository files were not downloaded or independently
  re-verified in FJ-051.

## Environment

- Linux x86_64.
- Python 3.12.3.
- GCC 13.3.0 (Ubuntu 13.3.0-6ubuntu2~24.04.1).
- Zig was not installed. The three C runners were invoked with an explicitly
  labeled external GCC shim that validates and removes their leading `cc`
  argument, then invokes `/usr/bin/cc`. This is a GCC host re-check, not Zig or
  ARM build equivalence.
- No MSI access was used.
- No package or toolchain installation was performed.

## Integrity and 107-recipe checks

```sh
(cd recipe-library && sha256sum -c SHA256SUMS.txt)
mkdir local-vault
cp recipe-library/vault-snapshot-107.json local-vault/presets.a.json
cp recipe-library/vault-snapshot-107.json local-vault/presets.b.json
cp recipe-library/host-*.zqf local-vault/
```

Results:

- `SHA256SUMS.txt`: **5/5 OK** (`collection-report.json`,
  `community-100.json`, `host-compatible.zqf`, `host-extended-107.zqf`,
  `vault-snapshot-107.json`).
- Decoded vault: **107 recipes**, 107 unique IDs, 107 unique names, ID range
  1–107.
- `presets.a.json` and `presets.b.json`: identical, SHA-256
  `d8663e480077db32c12cfd240281c87466e0231a805b162721da2436fabf00bd`.
- `host-compatible.zqf`: 8,080 bytes, SHA-256
  `bc34ffb1fda336de3319fa75b426e1acb8116e39e7961ddc0cfd1a43c52eb6bf`.
- `host-extended-107.zqf`: 10,288 bytes, SHA-256
  `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`.
- The same four hashes were unchanged after all host runners.

## Host tests

### Python unittests

```sh
PYTHONPATH=tests:. python3 -B -m unittest -v \
  test_vault \
  test_build_x100f_community_presets \
  test_x100f_recipe_export \
  test_x100f_recipe_projection_audit
```

Result: **32/32 PASS** (`Ran 32 tests`, `OK`).

### Compact C runner

```sh
python3 -B standalone/run_recipe_compact_regression_host_test.py \
  --zig <external-gcc-shim>
```

Result: **PASS**, 93 checks.

### Extended C runner

```sh
python3 -B standalone/run_recipe_extended_host_test.py \
  --zig <external-gcc-shim>
```

Result: **PASS**.

- Exact 107/107 names and all 13 fields.
- Real 107/107 and synthetic 255/255 in full and direct mock profiles.
- V1 cross acceptance/refusal.
- Original vault unchanged; no camera/storage writes.

### Scene C runner

```sh
python3 -B standalone/run_recipe_scene_host_test.py \
  --zig <external-gcc-shim>
```

Result: **PASS**, 29 groups in full profile and 29 groups in direct profile
(58/58 groups). All adapters are mocks; this is not camera/JPEG/SD proof.

## Limits

- Full-repository checkout/integrity: **NOT_RUN** because authenticated
  clone/archive is unavailable in this cloud environment and the lead directed
  Muse not to fetch all 310 files individually.
- Documented host recipe-library checks: **PASS** as listed above.
- Hardware: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- No production modification, firmware boot image, SD/USB/camera/flash/NVRAM
  action, native execution, merge, or self-approval occurred.

## Lead review requested

Please review whether this bounded host-subset result is sufficient for the
cloud-check milestone, or whether an authenticated clone/archive route should
be provisioned for a later full-checkout verification.
