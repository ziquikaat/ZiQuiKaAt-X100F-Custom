# Recipe library — active 50

**Current owner-selected catalog:** [ACTIVE.json](ACTIVE.json), 50 Pink & Pastel Portrait recipes from the owner, in order 1–50. Use [active-50](active-50/) for new Recipe Library integration. Do not combine with the historical 107. New selection IDs are catalog-local: do not reuse old numeric favorites, active IDs, or the old beginner shortcuts without an explicit migration. No C1–C7 saves.

For a fresh host-only working vault:

    python -B tools/materialize_active_recipe_library.py --out local-vault-50

This validates source snapshot and pack identities, count, checksum and reconstruction; it refuses an existing destination. This is recipe data, NOT a camera firmware or SD boot image. Camera qualification remains 0/50.

## Historical 107 (regression only)
The original vault-snapshot-107.json, host-compatible.zqf, host-extended-107.zqf, community-100.json, collection-report.json and SHA256SUMS.txt are preserved unchanged. Use them only for historical regression tests that explicitly require the 107 catalog. Preserve recipe attribution. Private repository access is not permission for public redistribution.
