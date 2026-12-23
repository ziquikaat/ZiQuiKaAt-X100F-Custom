# FujiOS cloud handoff — 2026-12-21

Canonical project after the GitHub push: this repository, branch main. Target only Fujifilm X100F 2.12. Read AGENTS.md, docs/STATUS.md, docs/EXPORT-NOTES.md, research/README.md, then the most recent job reports and experiments/fj050-base-mono/README.md. The goal is Fn3 recipe selection, live view and correct JPEG, without C1–C7 autosave.

## Working without MSI

- Clone the private repository to a cloud development workspace. Python 3.14 was the host-tested version; install equivalent isolated toolchains as needed. Do all host-only edits and tests there; push commits/PRs with logs and update status.
- Active owner recipe library: recipe-library/ACTIVE.json (50 Pink & Pastel Portrait recipes). Verify recipe-library/active-50/SHA256SUMS.txt; materialize via python -B tools/materialize_active_recipe_library.py --out local-vault-50. Do not mix old IDs or shortcuts into the new catalog. The old 107 source and host packs remain unchanged for historical regression only. The original mutable vault is not tracked.
- Check out separately the exact FujiMod/FujiHack revisions listed in docs/EXPORT-NOTES.md to upstream/fujimod and upstream/fujihack. Use appropriate upstream licenses; do not vendor the whole upstream checkout.
- Start with hardware-independent test modules. The full historical suite may require unavailable MSI-local evidence and toolchains; treat missing input as NOT_RUN, never PASS.
- FJ-050 is exact XPan-based source-only. Absolute local input assumptions, the official DAT, quarantined FJ-035 baseline and raw evidence are not bundled. To reconstruct those inputs obtain authorized official firmware from its source, verify the pinned identity, and use separately reviewed host-only steps. Rebuild reproducibility on Linux/cloud remains to be demonstrated.
- No proprietary firmware dumps, private camera flash backup, device-specific snapshots, or generated SD boot binaries are tracked. Keep such inputs in approved separate storage if required. This prevents a GitHub source snapshot from masquerading as a complete camera restoration kit.
- Physical testing, camera USB, and SD card access still require the camera owner and physical hardware. Never report hardware PASS from a cloud test. Existing RAM overlap, loader partial-publication and recovery issues remain unresolved. No approved production release.

## Next milestone
First establish a cloud checkout and reproduce host recipe library checks using the active 50 dataset (107 only for explicit historical regression). Record pinned dependencies and tests. Continue the XPan path only from the latest checkpoint; do not repeat previously parked tracing. No VM camera emulation and no flash.