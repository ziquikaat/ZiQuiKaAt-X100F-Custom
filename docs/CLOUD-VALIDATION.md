# Cloud migration verification — 2026-12-21

## Identity and scope

- Original MSI snapshot commit: `83be555f05559b1e4493cca9660e913ed9f4c356`.
- Git bundle from MSI: 823606 bytes, SHA256 `087fa7aa253c96b00738fda10d08af16d7b1bc2ba5ab76493f425ca5d5d4390d`; reconstructed exact commit on cloud.
- GitHub source import commit: `8bc24ae6d1f9c09165d4f258f847528231dd0bcf`.
- Exact Git tree SHA `da329250d60ed627603ba2b4ab3cc782af682abe` matched MSI on the GitHub import, all 309 original tracked files. The GitHub commit IDs differ from the MSI commit IDs because the repository was initialized and written via GitHub's Git object API; no original tracked file changed.
- Private GitHub repository, main branch. Main-branch handoff and portable 107 pack fetched and matched original blob hashes.
- Canonical source storage moves to GitHub; no further MSI access required for the verified host workflows.

## Host validation (cloud Linux)

Python 3.12.16, GCC 14.2.0 (Debian). Existing MSI runners expect a Zig path; a temporary external shell shim adapted their initial `cc` subcommand to the installed `/usr/bin/cc`. This is a GCC host re-check, not a Zig or ARM build equivalence claim.

- SHA256SUMS: 5/5 recipe data files OK.
- Materialized ignored local-vault/ from tracked recipe-library/vault-snapshot-107.json (two identical copies) and portable ZQF packs.
- 32/32 unittest PASS (test_vault, test_build_x100f_community_presets, test_x100f_recipe_export, test_x100f_recipe_projection_audit).
- Compact regression: 93/93 PASS.
- Extended runner: exact 107/107 names and all 13 fields; real 107/107 and synthetic 255/255 both full and direct C mock profiles PASS; V1 cross acceptance/refusal PASS; original vault unchanged.
- Scene runner: 29 groups per full/direct profile, 58/58 PASS; 107/107 real recipe data exercised through mock preview/OK adapters.
- Shell exit 0; tracked files unchanged. No binary remained in the checkout; test executables were temporary host files. No camera, SD, UART, flash, NVRAM, firmware or native ARM execution performed.

### Reproduce

From the repository root, only with a fresh, absent local-vault directory:

```sh
(cd recipe-library && sha256sum -c SHA256SUMS.txt)
mkdir local-vault
cp recipe-library/vault-snapshot-107.json local-vault/presets.a.json
cp recipe-library/vault-snapshot-107.json local-vault/presets.b.json
cp recipe-library/host-*.zqf local-vault/
PYTHONPATH=tests:. python -B -m unittest -v test_vault test_build_x100f_community_presets test_x100f_recipe_export test_x100f_recipe_projection_audit
```

For the three C host runners, use a pinned/testing-appropriate Zig installation, or pass an explicitly labeled GCC shim that validates and removes the runner's leading `cc` argument, then invokes the host compiler. Do not mistake host compilation for native firmware compilation.

## Remaining limits

This is an exact source migration plus a bounded host check, not SD-boot qualification or a reconstruction of all past raw evidence and toolchains. Hardware NOT_RUN; SD NOT_QUALIFIED; deployment BLOCKED; 0/107 camera-qualified. Known RAM/loader/recovery gaps remain. Read CLOUD-HANDOFF.md before further work; official firmware, private device backups and generated boot images remain separate and are not in this Git repository.
