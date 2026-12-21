# FJ-005 result — native lease loss and invalid snapshot fail-closed

Status: implemented in approved narrow scope; awaiting lead review. No self-approval.

## Fix

- `live()` in `standalone/x100f_native_recipe_scene.c` is no longer a pure
  predicate. On an initialized session, an unavailable/rejected exclusive
  lease (missing check/epoch or `check(...) != 0`) sets `retired=1`
  irreversibly via the new private pure helper
  `standalone/x100f_native_lease_lifecycle.h`
  (`zqx100f_lease_observe`). Every later operational/shutter admission
  (`zqx100f_shooting_allowed_212`, Fn3, read/write/show/clear/confirm,
  flags/digest gates) checks `retired` before any callback, so a later
  check returning 0 cannot re-admit the same session; no retry/rebind,
  and no stock access/callback after observed loss beyond the completed
  check. Fresh/uninitialized/null storage is still rejected without a
  callback and without retiring.
- `snapshot()` now retires the session on any incomplete, invalid or
  digest-inconsistent observation, including a lease loss inside
  `zqx100f_read_raw_212`, even if a later lease check would succeed.
- `verify()` distinguishes observation failure
  (`ZQX100F_SNAPSHOT_OBSERVATION_FAILURE`, already retired) from a
  complete valid snapshot whose values differ
  (`ZQX100F_SNAPSHOT_VALID_MISMATCH`) and from match. In `transaction()`,
  post-write observation failure returns `stop(s)` directly: no further
  snapshot and no compensation write from unvalidated state. Only a
  valid mismatch enters `rollback()`, preserving compensation under the
  existing exact attempted-prefix, protected-digest, current-owner
  (`flags_clear`/lease) and pre-write two-direction-admission checks;
  rollback's own snapshot failure also stops with no compensation.
  Guarded-set/publish failures with `retired` set stop immediately
  instead of entering rollback.
- No path clears `retired` (0 `retired=0` assignments in the unit);
  pending/busy shooting gates still deny. A definitively refused
  ordinary Fn3 claim with a healthy lease still returns `ZQS_LOCKED`
  without retiring; claim lifecycle remains unqualified. Writes and
  property maps were not broadened. ABI and state layout unchanged
  (header change is comment-only).

## Checkpoint and hashes

Originals copied to job `checkpoint/` before edits and byte-verified
(SHA-256, byte-identical). Scene baseline measured on MSI matched the
pre-FJ-005 baseline (FJ-004 did not touch scene).

| File | Baseline SHA-256 | New SHA-256 |
|---|---|---|
| `standalone/x100f_native_recipe_scene.c` | `7928D1D25E96D32492A98BEAFA6B8E8665BC5BC3D425259FFA19BBC6ADBB8D14` | `B99C69B7CD37915D907F61784ECC4E39EC1696DC063F2D81CA2F1A034AAC7C88` |
| `standalone/x100f_native_recipe_scene.h` | `FA774B0EC995082E1B2999D5F52884EE7FDEE1C82906FFBA6C069B7B68FF7FDE` | `6D5AFF40224BDCC762635959560E59539ED0987F4CA2E1E63BFBE132A69B3A32` |
| `standalone/x100f_native_lease_lifecycle.h` | (did not exist) | `13BC03B42FE83D15B81A4C38A02A8CAFD61D3C74D1B658E06CA04151F7718A78` |
| `docs/STATUS.md` | `BCFDD95E905AD2EF673923FC53F26EE20D0D4855FCBBA9FA8DCCB33AA8ED5353` | `413467515CA1F18478E52F47F60A8D00EAADA917A0EBE0C574E0F834BE8EA354` |

STATUS: checkpoint is a byte-identical prefix; 119,953 -> 121,950 bytes,
+1,997 appended bytes (append-only FJ-005 entry).

Preserved unchanged:

- `local-vault/host-extended-107.zqf`
  `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`
- Historical `docs/evidence/native-recipe-transaction-20261219/result.json`
  `B6BE716842B455FCF2FAC250AAECD5032B96B22C097AC70D0785CD8D21A4EAF4`
  (byte-identical to checkpoint copy; not rewritten)
- FJ-004 apply: `recipe_apply.c`
  `5E2D910745E11A7C052B4CA98BB3AA3C34C8B360D5BECA21F63E2D51CB5AEA44`,
  `recipe_apply.h`
  `63F9E1161180361B5D4EE951AAB21863C3B320CEF1D106759DB7188B7B463B3D`
- Upstream `upstream/fujimod` clean at
  `d2310b0f505337023f3e41883c2ecd9c15c56337`.

Exact diff: `checkpoint/diff.txt` (`git diff --no-index` vs checkpoint,
exit 1 per file because differences exist; LF/CRLF warnings only).
Changed project files are only the three standalone files above plus
append-only `docs/STATUS.md`. No other production module was touched.

## Before / after evidence

Before (branch inspection of checkpoint source; native unit cannot
execute on host and no fake native test was made):

- `live()` returned a predicate without setting `retired`; a check
  failure in `shooting_allowed`, initial read/write/show/confirm or Fn3
  gates returned false, and a subsequent check returning 0 for the same
  epoch could allow the old session again.
- `verify()` returned -1 for both invalid/failed snapshot and valid
  mismatch; `transaction()` then entered `rollback()`, which took a new
  snapshot and could permit another write after failed observation,
  including a lease loss inside `read_raw_212` if the next lease check
  succeeded.

After (actual production pure logic, host contract test in checkpoint):

- `checkpoint/test_fj005_lifecycle.c` includes the production helper
  header directly; compiled with Zig 0.15.2
  `zig cc -std=c11 -Wall -Wextra -Werror -pedantic -UNDEBUG -O0
  -I<standalone> test_fj005_lifecycle.c` (compile exit 0, test exit 0):
  fresh storage rejected/not retired for either lease outcome;
  initialized+ok admitted; lease loss retired; apparent later success
  denied and still retired; observation failure classified -1 even with
  a match claim; valid mismatch 1; valid match 0; compensation allowed
  only for valid mismatch. `FJ005_LIFECYCLE_PASS` (18 assertions).
- Native-only paths (stock getter/setter, flags, callbacks) were not
  executed; their behavior follows from the branch structure above plus
  compile-only evidence below. No mock native/hardware PASS is claimed.

## Compile-only refresh (ten-module ET_REL, once)

Prior evidence recorded units/roots/sizes but no saved command; the
audit was reconstructed from `run_recipe_arm_object_audit.py` FLAGS,
`run_recipe_arm_module_audit.py` ISA handling and
`run_recipe_scene_size_audit.py` defines, with the ten units and 13
roots from the historical result.json plus
`-DZQ_X100F_212_READ_ONLY_NATIVE=1 -DZQ_X100F_212_NATIVE_TRANSACTION=1`.
Script/log/report: `checkpoint/fj005_compile_audit.py`,
`checkpoint/compile-audit.log`, `checkpoint/compile-audit.json`
(audit exit 0). Zig 0.15.2 at
`C:\Projects\EngineXmod\toolchain\zig\zig-x86_64-windows-0.15.2\zig.exe`.
Source hashes for all ten units (including FJ-004 `recipe_apply.c`
above and new scene `B99C69B7...`) are recorded in compile-audit.json.

| Profile | Text | Alloc non-exec | Relocations | Unresolved | ISA mapping | Object SHA-256 |
|---|---:|---:|---:|---:|---|---|
| ARM | 18,820 B | 821 B | 429 | 0 | $a=83, $t=0 | `F6E0F0721C2F5F1D611374D32EE508EC50AC370E787A8BD9726E18C0CE0C6757` |
| Thumb | 11,580 B | 821 B | 416 | 0 | $a=0, $t=83 | `FB3746413001FA991E8EBADD0345C95AC756858C24FB72347C8874E256B1B025` |

Both are ARM ELF32 ET_REL, entry 0, no program headers, root symbol low
bits pure per ISA, no load address, entry/payload, install, execution
or firmware linking. Historical sizes were ARM 18,736 B / Thumb
11,538 B text (same 821 B alloc); the delta includes the FJ-004 apply
change as well as FJ-005. This is compile compatibility only, not
placement or runtime qualification. Objects remain in the job
checkpoint; no sibling evidence was written into docs/evidence.

## Remaining risk / prerequisites

Source-level contract correction only. Still missing and unqualified:
boot/pinned-RAM/task owner and independent reserved memory, physical
Fn3 ingress/claim/release/repeat and shutter gating, independent
protected digest, verified two-direction admission/old-value mirrors,
nonpersistent actual ISP publication and temporary preview, SD boot/
recovery, and JPEG acceptance on the physical X100F. A retired session
requires external owner recovery; restoring a flag is not recovery.

Hardware NOT_RUN. Deployment BLOCKED. 0 hardware-qualified recipes.
Awaiting lead review.
