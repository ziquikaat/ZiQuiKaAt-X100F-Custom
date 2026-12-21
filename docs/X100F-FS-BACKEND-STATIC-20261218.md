# X100F 2.12 — native SD filesystem backend linkage (MSI, 2026-12-18)

Objective: connect the existing 107-record Recipe Library to actual X100F SD
read operations, not extend Virtual Lab. No new emulation, no device execution,
no release or boot artifact, no flash/C-slot/SD/USB access. This is a source
and static firmware analysis milestone, not on-camera functionality.

## New exact-stock findings
- Verified the same pinned DAT and decoded image. All stock bytes remain
  private and unchanged; no raw disassembly or pseudocode exported.
- A32 address-materialization scan over five pinned initialized intervals:
  79 references to runtime table root 0x111a26c, 50 to drive-map root
  0x111b0d8, one to initial table 0x950400, five to 0x105ce9c. In this
  limited direct first-use scan the only observed stores to the two roots
  are at 0xcc84f8 and 0xcc8520 respectively; no claim of exhaustive
  indirect writers. Independent operand-level verification: initial
  0x950400 pointer is written to first root, zero to first drive word.
  Initializer 0xcc84e0 has one observed unconditional direct BL caller
  0xcd3c40 in the scan. No initializer execution or runtime reach proof.
- First 48 entries of 0x950400 are distinct aligned pointers inside the
  corresponding initialized interval. Peer table 0xa50400 has 48/48
  corresponding pointers with offset exactly +0x100000, all in its own
  initialized interval. Do not infer which physical core/drive owns it.
- The six prior wrapper candidates use exactly the six verified slot
  loads; each has one indirect branch. Four backend entries have verified
  direct worker edges. Actual static address evidence, not an ABI call
  authorization.

| Operation | Slot offset | Initial table target | Direct worker |
| --- | --- | --- | --- |
| open | 0x74 | 0x9640e4 | 0x9637f4 |
| read | 0x78 | 0x964198 | 0x963a70 |
| close | 0x80 | 0x964258 | 0x963d6c |
| seek | 0x88 | 0x964384 | 0x963f08 |
| abort (excluded until late-completion proof) | 0x8c | 0x9643e4 | multiple dependencies |
| stat | 0xbc | 0x964abc | multiple dependencies |

- 14/14 focused Ghidra read-only decompilations; project changes discarded.
  Backend functions 10/9/9/11 instructions for open/read/close/seek, and
  actual worker functions 159/98/103/112 instructions respectively. A
  preliminary linear decode to the next table entry included intervening
  routines; use the focused function bounds, not that larger count.
- Four workers share seven direct call targets (0x9589c4, 0x963740,
  0x963788, 0x9637b4, 0x965aa8, 0x968534, 0xcca5a8). Qualify their request
  ownership, queue/task context, completion and cancellation before a call.
- Prior private source-review argument-category extraction: five
  independent seek call sites, all fifth-argument constants (0 four,
  1 one). The origin interpretation remains unqualified; open mode-zero
  corroborated by five prior call sites, not a proof of the complete
  storage write scope. No inferred origin value is passed to camera.

## New reproducible code and evidence
- tools/x100f_fs_backend_static_audit.py SHA256
  79d4d6770290a63253365046e6d7222e1e8de44795ac1404566c4ceb26ef813c
- docs/evidence/fs-backend-static-20261218/result.json SHA256
  2f1ecb018db9bb65ed90f6eca07f67217bce4f86411e65e9ebfa94c4698b1147
- Private Ghidra static summary ghidra-results-fs-backend-20261218/summary.tsv
  SHA256 71b8723b583519427c0977ccce411655851b0e8aed9aa4e5ef4bd71c6db783d3;
  script scripts/FujiOSNativeFsBackendAudit.java. No private decompilation
  output copied into the checkout.
- Reproduce by passing exact private --image, --dat, --recipe, --locator,
  pinned Capstone --deps, private --summary and a new exclusive --out to
  python -m tools.x100f_fs_backend_static_audit. Actual run PASS. No
  additional VM, synthetic test matrix, or regression restatement.
- Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\fs-backend-static-pre-edit-20261218-171028
  392 pre-edit files byte-verified; original 107 pack, packer and recipe_scene.c
  match handoff hashes.

## Next direct integration boundary
Do not call the stock synchronous polling wrapper; it has unbounded wait.
Resolve real physical drive/mount/lease ownership and common worker request
allocation, bounded completion, and late callback/abort semantics, then
implement actual read-only zq_read_view adapter once those are proved. Do
not infer a live SD lease from the static table, zero drive word or peer
pointer arithmetic. The scene/recipe application is unchanged, and no
Fn3/Live View/JPEG hardware evidence has been produced. Deployment BLOCKED.

