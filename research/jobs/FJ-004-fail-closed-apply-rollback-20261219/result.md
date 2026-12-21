# FJ-004 result — fail-closed generic apply/rollback

Status: implemented in approved narrow scope; awaiting lead review. No self-approval.

## Bug fixed

`zq_apply_record` previously skipped the protected-state check when the post-write read failed and still called `write(before)`. A structurally invalid snapshot with an unchanged protected digest could likewise authorize a second write.

Now, immediately after the first write and post-write read:

- read failure OR invalid actual snapshot => `ZQ_APPLY_UNCERTAIN`, no second write callback;
- valid desired readback after successful write => `ZQ_APPLIED`;
- valid unchanged state => `ZQ_ROLLBACK_VERIFIED` with one write callback;
- protected digest mismatch => `ZQ_APPLY_UNCERTAIN` with one write callback;
- rollback is attempted only from a complete valid observed state with the same protected digest, and successful rollback still requires exact independent readback.

No ABI/enum change. Adapter contract, protected scope, field validity and picker lock-on-uncertainty were not weakened. Header stale claim was qualified: host tests supply mocks; any native adapter is compile-only/unqualified, with no hardware-qualified implementation.

## Checkpoint and hashes

Original affected files were copied before edits to the job `checkpoint/` directory and byte-verified by SHA-256.

| File | Baseline SHA-256 | New SHA-256 |
|---|---|---|
| `standalone/recipe_apply.c` | `0CC52EE59332213117CED45DC792C1E4D4AC61281924D54FA8AC458B004C7B39` | `5E2D910745E11A7C052B4CA98BB3AA3C34C8B360D5BECA21F63E2D51CB5AEA44` |
| `standalone/recipe_apply.h` | `C872C21A58A0CA5C39D517265551C5D10C86056CD6D3E4E6A25E8193FCFC70F9` | `63F9E1161180361B5D4EE951AAB21863C3B320CEF1D106759DB7188B7B463B3D` |
| `standalone/test_recipe_apply.c` | `34159DA0DD174A0E379C59B81881F9CA27465BFDE09942E41EBEF4C77A9494E1` | `7C0351F317BAF1D29B6D34107261E851A623A1E13BC8D44604B2EF47DD16CC2B` |
| `docs/STATUS.md` | `7EDA6B6A0124327D61F76EF2EAA57611A867438B56DA694EF4AAA620A86FF7F6` | `BCFDD95E905AD2EF673923FC53F26EE20D0D4855FCBBA9FA8DCCB33AA8ED5353` |

STATUS verification: checkpoint is a byte-identical prefix; 118,609 -> 119,953 bytes, +1,344 appended bytes.

Preserved unchanged:

- `standalone/x100f_native_recipe_scene.c` `7928D1D25E96D32492A98BEAFA6B8E8665BC5BC3D425259FFA19BBC6ADBB8D14`
- `standalone/x100f_native_recipe_scene.h` `FA774B0EC995082E1B2999D5F52884EE7FDEE1C82906FFBA6C069B7B68FF7FDE`
- `local-vault/host-extended-107.zqf` `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`

## Concise diff

`git diff --no-index` against checkpoint was run for the three standalone files (exit 1 per file because differences exist; LF/CRLF warnings only).

- `recipe_apply.c`: added early fail-closed return on `observed!=0 || !valid(&actual)`; removed conditional protected check that allowed second write after failed/invalid observation; kept applied/unchanged/digest/rollback flow for valid snapshots.
- `recipe_apply.h`: qualified native adapter status and documented no-second-write uncertainty semantics.
- `test_recipe_apply.c`: added invalid-readback mock case; changed refused/successful failed-read expectations to uncertain with one write; exact partial-cut classification (below); updated PASS wording.
- `docs/STATUS.md`: append-only bounded correction entry distinguishing changed-source host evidence from older native build evidence.

No other production modules or host fixtures were edited.

## Regression before/after

Focused harness: `checkpoint/fj004-regression.c`, compiled with existing Zig:
`zig cc -std=c99 -Wall -Wextra -Werror -pedantic -UNDEBUG -O0 -I<standalone> recipe_core.c recipe_apply.c fj004-regression.c`

Before fix (`checkpoint/regression-before.log`, compile exit 0, regression exit 1):

```text
successful-write+failed-read status=-3 writes=2 expected status=-4 writes=1
refused-write+failed-read status=-3 writes=2 expected status=-4 writes=1
invalid-readback-unchanged-digest status=-3 writes=2 expected status=-4 writes=1
REGRESSION FAIL 3
```

After fix (`checkpoint/regression-after.log`, compile exit 0, regression exit 0):

```text
successful-write+failed-read status=-4 writes=1 expected status=-4 writes=1
refused-write+failed-read status=-4 writes=1 expected status=-4 writes=1
invalid-readback-unchanged-digest status=-4 writes=1 expected status=-4 writes=1
REGRESSION PASS
```

Partial-cut exact classification in `test_recipe_apply.c`:

- `k<=1`: unchanged valid state, rollback-verified, 1 write;
- `k=2..9`: valid partial state, rollback-verified, 2 writes;
- `k=10..16`: internally inconsistent state (fields 9/10 already 2/14 before `wb[1]` fully copied), uncertain, 1 write, protected digest unchanged;
- `k>=17`: valid partial/desired state, rollback-verified, 2 writes.

Existing protected mismatch, drop-scope, valid rollback, rollback write failure and rollback readback failure assertions remain.

## Host tests

Toolchain already present: Python 3.12 and Zig 0.15.2 at `C:\Projects\EngineXmod\toolchain\zig\zig-x86_64-windows-0.15.2\zig.exe`. No installs. Log: `checkpoint/host-tests.log`.

Commands (all exit 0):

```text
python -B standalone/run_recipe_picker_host_test.py --zig <zig.exe>
python -B standalone/run_recipe_picker_host_test.py --zig <zig.exe> --direct
python -B standalone/run_recipe_extended_host_test.py --zig <zig.exe>
python -B standalone/run_recipe_scene_host_test.py --zig <zig.exe>
```

Results:

- Picker/runtime/core/legacy apply PASS, including updated legacy apply PASS line.
- Picker direct PASS, including runtime/core/legacy apply.
- Extended PASS: v2-full, v2-direct, v1-cross; exact 107 records; original vault unchanged.
- Scene PASS full and direct, 29 groups each; adapters mock.

## Changed files

Project:

- `standalone/recipe_apply.c`
- `standalone/recipe_apply.h`
- `standalone/test_recipe_apply.c`
- `docs/STATUS.md` (append only)

Job:

- `checkpoint/` originals, regression harness/scripts/logs, host-test/final-verify logs
- `result.md`

## Remaining risk

This is a generic host-contract correction only. It does not prove a native adapter can provide complete valid snapshots, exclusive ownership, protected-scope digest, temporary ISP publication, Fn3 lifecycle, JPEG behavior or recovery on the physical X100F. Uncertainty still requires operator/lead-defined recovery; no blind retry was added.

Hardware NOT_RUN. Deployment BLOCKED. 0 hardware-qualified recipes. Awaiting lead review.
