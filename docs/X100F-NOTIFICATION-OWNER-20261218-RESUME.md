# X100F 2.12 - notification paired byte transfer (MSI, 2026-12-18)

## Result and scope

Resumed the later on-disk post-visibility memento, not the older handoff.
Baseline 294 project + 3 packer tests passed. Pre-edit checkpoint of 356
files, including prior audits and evidence, verified byte-for-byte:
C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\notification-owner-pre-edit-20261218-141115. All original files unchanged before STATUS append.

New independent audit: tools/x100f_notification_owner_audit.py.
Reuses the actual native visibility and post-visibility caller/copy, then
resumes from the actual blocked owner read in the same CPU arena.
13 exact constant byte references, seven branch sites, three guard
predicate sites, and two register comparison sites verified in the exact
stock image. The paired adjacent bytes at 0x11ac3e1 and 0x11ac3e2 have
opposite-direction writer/caller references; two independent read sites
compare the first with the previously identified shooting-context shadow
byte 0x112f560. This supports a candidate paired shooting-context field,
not a proof of its live owner, complete domain or serialization.

The initial static assertion failed because two guard sites use bit tests,
not equality comparisons. Corrected the independent oracle using the
verified bit-test/compare identities before any dynamic result was accepted.
No output artifact was created from the failed static run. Representative
18-case run passed; it overlaps the final 84-case run and is not added.
Explicit synthetic paired-byte/guard seeds were inserted after the
verified visibility return, before the caller/copy. Seeds use only
prior tested shooting IDs; guard values are synthetic controls, not
established live camera conditions. Reverse-direction path remains static
candidate only.

## Final run

72 original visibility contexts plus 12 representative guard variations
= 84 executions; not 84 independent physical states.
- 60/60 native paired-byte setter returns and local gate returns with
  exact one-byte destination mutation, source unchanged, balanced stack,
  expected read order, exact readback, and full BSS canary replay.
  Stop before notification dispatcher 0xb51088; actual notification
  completion and next dispatch NOT RUN.
- 20/20 hidden-menu control returns to wrapper, paired byte unchanged.
- 4/4 active-side-effect guards stop before 0xb58394, prior destination
  value delivered as actual call argument, no paired-byte mutation or
  setter/gate return claimed.
- Max 31 continuation instructions (256 cap); no new callback stubs;
  no unqualified code/write/read, no renderer, LCD/EVF, direct apply,
  ISP, JPEG or real camera operations. Six original pre-open stubs and
  modeled initial snapshot copy remain.

Static next-entry reconnaissance: 0xb51088 has one direct call target
0xbb65c0 and a return in its small prefix. This is not execution proof.
The active side-effect entry 0xb58394 has many conditional dispatch
branches; do not run its unqualified targets. Next qualify dispatcher
0xb51088 / 0xbb65c0 and additional notification copy/publish boundaries;
then verify the active-side-effect route separately with no forced return.
Live ownership, input, rendering, SD lease, ISP, recovery still blocked.

## Verification

Project regression 301/301 + standalone packer 3/3. Seven new pure tests,
including exact read-order oracle. Original DAT/image/107 recipe pack/
packer hashes match the handoff. No camera, USB/SD, service, flash, boot
artifact, C-slot, persistent native setting or proprietary export.

Audit SHA256 6d0515b370a09780bea4f62d3d226f10fb9fe92ec14fd5c1cb70f586212112b1
Tests SHA256 ba436675c075ac1ef96f3b501b7d01544e3654178deb8331b0d6ed24c883ca85
Aggregate evidence SHA256 c4ee5253d8be64835ec67347e06a2af064950998bcabbcf56948e01bc4d7fd6b
Evidence: docs/evidence/notification-owner-20261218-resume/result.json
Private source result: notification-owner-20261218-grid.json.
Reproduce with the audit CLI, existing exact private DAT/image/recipe/
locator/catalog, pinned deps and exclusive new output, --grid.
Deployment BLOCKED.
