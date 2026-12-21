# FJ-020 correction — lifecycle fail-closed (host model only)

Lead verdict CHANGES_REQUIRED addressed job-locally. Original files
preserved as distinct sibling copies: `fault_model-original.py`,
`test_fault_model-original.py`, `result-original.md`,
`evidence-original.tsv` (hashes in `evidence-correction.tsv`).
Accepted conclusions unchanged: FJ-008 publication order, design B as
ONE necessary shape (not a uniqueness theorem), after-return
counterexample. No proven native stop or placement; this abstract
model cannot prove firmware safety. Hardware NOT_RUN; both SD tiers
NOT_READY; deployment BLOCKED; no self-approval; await lead review.
No project/upstream edit, SD/boot binary, camera/media, VM, install,
external contact, full concurrency engine, or reservation validator.

## Fixes

1. **STOP terminal (BLOCKER).** Single-use transaction: `stage()` is
   refused in STOP/PUBLISHED with state unchanged; unknown completion
   or lease loss -> STOP, and later restage, same-token commit, or
   lease repair cannot revive it or publish.
2. **Missing evidence fails closed (MAJOR).** `reservation=None` is
   missing evidence, never converted to a green `Reservation()`;
   reservation fields and every receipt (`complete`, `digest_ok`,
   `content_ok`, `completion_known`, `event`,
   `backup_restore_verified`) default to missing/false. Owner, lease,
   and expected token are not implied: `Candidate()` cannot stage.
   The positive path requires an explicit synthetic fixture supplying
   every affirmative input; that fixture implies no qualified
   owner/lease in firmware.
3. **Single-use token/model (MAJOR).** `stage(actor, data)` only from
   IDLE with explicit matching actor and valid lease; a second stage
   fails closed to STOP. PUBLISHED is terminal: restage and repeated
   commit are refused with the first publication unchanged (no pretend
   unpublish/rollback). Token freshness is modeled within this single
   transaction only, not global replay resistance.
4. **Report semantics (MAJOR).** Boolean `concurrent_publish` is only
   an adverse-condition simulation, not actual concurrency or
   interleaving verification. The bypass counterexample invalidates
   the isolation assumption; it is not a covered safe case.
   `hardware_authorized` is an immutable `False` property: assignment
   raises `AttributeError`, constructor `hardware_authorized=True`
   raises `TypeError`. It is never hardware permission.

## Tests (MSI, job folder)

Command: `python -B -m unittest test_fault_model -v`
Actual output: `Ran 31 tests in 0.002s` / `OK` / exit 0
(3 stock/counterexample + 17 candidate faults incl. explicit-fixture
happy path + 11 lifecycle-correction regressions). New regressions
cover the three lead counterexamples before/after semantics: STOP
after unknown completion with restage+same token, STOP after lease
loss with later lease repair, missing reservation/backup/each
receipt, no implied owner/lease, restage after publish, repeated
commit retaining first publication, stage-only-from-IDLE, and
immutable `hardware_authorized=False`.

## Baselines (unchanged, verified on MSI)

- scene .c `B99C69B7CD37915D907F61784ECC4E39EC1696DC063F2D81CA2F1A034AAC7C88`
- scene .h `6D5AFF40224BDCC762635959560E59539ED0987F4CA2E1E63BFBE132A69B3A32`
- lease `13BC03B42FE83D15B81A4C38A02A8CAFD61D3C74D1B658E06CA04151F7718A78`
- pack `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`
- STATUS `413467515CA1F18478E52F47F60A8D00EAADA917A0EBE0C574E0F834BE8EA354`
- upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.

Verdict: corrected abstract lifecycle is fail-closed within the
modeled single transaction only. Native dominating boundary, owner/
lease authority, reservation, backup/restore, and hardware safety
remain unproven; deployment BLOCKED.
