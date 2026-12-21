# X100F 2.12 ? actual notification forward dispatch and copy chain (MSI)

## Scope

Continues the native paired-byte notification checkpoint from the actual
dispatcher PC, not a forced return. Original files verified against the
360-file pre-edit checkpoint:
C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\notification-dispatch-pre-edit-20261218-142402.
304 baseline regressions passed. Stock DAT/analysis image/107-recipe
pack/packer hashes unchanged. No camera/SD/USB, flash, boot artifact,
persistent setting or C-slot mutation.

New audit tools/x100f_notification_dispatch_audit.py. 7 direct calls,
2 zero selector branches and 4 literal pointers checked in the exact
stock image, with runtime argument, code, memory, instruction and frame
guards. Two notification snapshots use native copy at 0xcce3c0; publish
uses the actual low mapped RX copy routine at 0x593e0, previously modeled
in initial mailbox preparation. Fixed adjacent synthetic RAM copy extents:
- 5,928 bytes from 0x1122e2c to 0x1124554.
- 28 bytes from 0x1125c7c to 0x1125c98.
- 252 bytes from 0x11a9574 to 0x11a9670.

The first representative attempt stopped before publish because the
selector was 1, not 0. Independent static conditional argument
reconnaissance and actual boundary observation established the direction;
updated the oracle, did not modify native return values. No success
claimed for failed run. The 22-case representative run overlaps the
final grid, not additional independent evidence.

## Final run

72 initial visibility contexts + 12 previous representative guard
variations + 4 additional synthetic nonzero source/destination canary
patterns inserted only after verified owner transfer = 88 executions.
These are not physical camera contexts.
- 64/64 notification gate and outer notification return with balanced
  stack; 192 actual completed copies, 397,312 bytes across the replays.
  Exact source/destination argument, full source read and destination
  write coverage, source preserved, destination readback, root canary
  and full synthetic BSS replay comparison.
- All 64 reach the next native dispatcher entry 0x1366f10 with R0..R3
  exactly (1,13,3,37), stack arguments (0,0); stop before execution.
  These values identify the observed menu call, not renderer completion.
- 20 unchanged all-hidden root controls; 4 active-side-effect controls
  still stop BEFORE 0xb58394. No active-side-effect return claimed.
- Maximum 3,393 continuation instructions (16,000 cap).
  4 additional pattern cases prove nonzero overwrite in the synthetic
  arena, not a claim about real settings state.

No additional callback stubs; six prior pre-open stubs and the original
modeled initial snapshot copy remain in this integration. Actual native
ROM copy at the publish step is now verified; investigation can remove
the earlier model independently with compatible scope. Forward selector
0 on first two wrappers, selector 1 on publish; reverse/other modes
unqualified. No actual LCD/EVF, input, renderer, preview, ISP, JPEG,
SD storage lease, recovery or hardware verification.

## Verification and next boundary

309/309 project + 3/3 standalone packer regression PASS (8 new tests).
All 360 previous files byte-identical before STATUS append.
Exact four input hashes unchanged. Evidence:
docs/evidence/notification-dispatch-20261218-resume/result.json
Private result notification-dispatch-20261218-grid.json.
Audit SHA256 28e3b5098bc337f0618bd7c2a2dbb27ed3d2f9d49846ed999c352fc6e90598e1
Test SHA256 9139e0ed07964b1feca7c45f832d52e1b3be258b4df8ab4aae95c6478980e99f
Evidence SHA256 3e1da1ad59dc5cf1bc0d5d5c4c246ae011b67841dcdcc40d6b5ea53ccd3c7b04

Next qualify actual mode-3 dispatcher path at 0x1366f10 (no assumption
that mode-1/6 paths apply), root/row ownership and renderer callback.
Qualify previously modeled initial snapshot copy using the verified
native copy entry separately. Unqualified side effect, live context and
hardware gates remain. Deployment BLOCKED.
