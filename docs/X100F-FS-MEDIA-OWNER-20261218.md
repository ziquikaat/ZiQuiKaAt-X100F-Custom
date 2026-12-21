# X100F 2.12 — drive selector and mutable filesystem context (MSI, 2026-12-18)

Scope: continue the actual Recipe Library SD-read integration in
C:\Projects\ZiQuiKaAt-FujiOS. Exact pinned X100F 2.12 DAT and decoded image;
no VM, flash, card/device access, alternate model, C-slot or boot output.
All stock bytes/decompilation remain private. Static and source milestones,
not qualification of Fn3/preview/JPEG on the camera.

## New native evidence

- 18 focused mount/path candidates and 10 owner/context candidates in two
  Ghidra read-only analyses; 28/28 function disassembly/decompile success
  (27 additional candidates and one queue setup rechecked). Project changes
  discarded. Inferred function names are not stock symbol names; in
  particular the SD diagnostic-label candidates are NOT yet proven
  physical insertion/removal handlers. The tiny media_registry decomp
  shows more logical calls than its 7-instruction summary; do not infer
  a fully bounded function or native API from it.
- Verified A/B/C path-prefix candidates in the decoded stock strings.
  Paths/call contexts: 0x183e91c B (one reference), 0x183eb14 A (four),
  0x2a7661c A (one), 0x2a769a0 C (one). These are four path anchors,
  not three physical mounts. SD/Remove diagnostic label at 0x2a813b0 has
  two references; its semantics/connection to the storage subsystem
  remain unresolved.
- Drive selector 0xcc878c subtracts 65 from selector argument, performs
  scaled word lookup through 0x111b0d8, checks -1, then indexes table
  at 0x111a26c and loads offset 0x1c. Observed independent callers
  0xcee498 supply 65,66,67; 0x16200cc supplies 65,66. Invalid -1
  is handled, but no complete accepted-selector range/physical SD
  mapping has been proven. A DCIM path is not proof of a drive lease.
- 328 unconditional adjacent immediate-pair references to mutable
  filesystem context root 0x9c05d0; 7 to indexed root 0x9c05d4 and 4 to
  0x9c05cc. In the prior pinned five initialized intervals, actual
  first-use direct root writes: 5, 3, 2 respectively. Three verified
  zero writes to selected context at 0x9599f4, 0x967244, 0x96760c;
  alternate publication at 0x967a3c obtains word at a previously loaded
  object displacement 4. No exhaustive alias coverage.
- **Actual context-switch linkage** at 0x9671ac: 0x9671e0 saves selected
  context into scaled-index slot rooted at 0x9c05d4; 0x967214 loads
  indexed entry; after the observed zero test it publishes nonzero at
  0x967228 or zeros at 0x967244. Conditional indexed clear at 0x967208
  is verified via predicated MOVW/MOVT rather than the prior AL-only
  scanner. Indexed clearing helper at 0x96726c and setup at 0x96756c
  (clear offsets 0/4/8; exact direct caller 0x968520 in queue setup).
  Root readback alone cannot identify exclusive ownership or prove no
  intervening context switch. Must not borrow global or set it manually.
- Nine direct-branch target sets reproduced; context switch has three
  direct BL sites, indexed clear three, context setup one. Verified
  actual next edges through 0x96b5f4→0x96fec4, 0x96b604→0x970008,
  0x96b614→0x97015c. These are the next constrained targets for owner,
  synchronization, mount/handle semantics. Do not call them yet.
- Earlier common worker passes labels 80/85/83/82 to 0xcd0810 with
  first argument 2; 236 direct call candidates to that routine, not a
  unique physical media selector. The exact storage mapping still needs
  independent proof; do not bind a physical SD drive by these labels.

## Original read bridge — actual ARM compile problem resolved

Updated only standalone/x100f_recipe_sd.c/.h and its existing focused
host test. Terminal receipt starts with impossible op/slot/result/bytes;
all receipt fields are mandatory, UINT32_MAX byte count invalid.
Incomplete callback cannot inherit an apparent successful status; a
missing result is quarantined. Output receipts of a successful request
need no redundant zero initialization. This eliminates generated
__aeabi_memclr8 dependencies in the original bridge.

Zig 0.15.2, arm-freestanding-eabi / cortex_a7, C99 freestanding,
-fno-builtin -fno-unwind-tables -fno-asynchronous-unwind-tables
-Wall -Wextra -Werror -Os -g0 -DZQ_EXTENDED_FORMAT=1 -c:
PASS. ELF32 LE ARM ET_REL only, in separate scratch directory:
- object 3,168 bytes SHA256
  5329283f2ef9e6ceddbd148773b2cb7a866e9c52eec4a560384f760de57e4fe6
- .text 1,596, .ARM.exidx 64, .rodata 24 bytes, total allocatable 1,684
- zero undefined symbols in the relocatable object; still requires a
  qualified port, linking and actual placement review. Not linked or run
  on target. No camera boot candidate generated.
- Existing Windows-only focused contract check PASS, including missing
  result, prior exact/short reads, bounds, removal/lease loss, timeout,
  late/mismatched terminal and ambiguous submit. No full regression or VM.

## Evidence and preservation

Reproduce static evidence: python -B -m tools.x100f_fs_media_owner_audit
with exact private --image --dat --analysis --deps and exclusive --out.
PASS on exact pinned DAT and image.
- docs/evidence/fs-media-owner-20261218/result.json
  bd801f9112104e771940a710ebba45c640814a386d0f24f54723365da7b7755e
- docs/evidence/fs-media-owner-20261218/arm-build.json
  2b08b34a480b09461dc1d770656784ecc7146ecbd3301c1f045b05808a83c870
- tools/x100f_fs_media_owner_audit.py
  7388e862506caf30e0d42443554e595ad40af2ec13847ead932a2fa12a4c3e8e

Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\fs-media-owner-pre-edit-20261218-175807
full checkout incl. unchanged upstream files; 5,912 files verified and
compared after edits, exactly the three noted original C/h/test files
changed before this report/status append. Original scene, 107-recipe pack,
packer, stock and upstream untouched. Scratch-only relocatables.

## Next direct native integration boundary

Resolve the three concrete context-transition targets and prove exclusive
worker/task ownership, exact physical SD mount identity and revocation, and
private handle/callback completion. Then implement the actual zqsd_port,
connect existing scene and independently qualify Fn3 and active-color ISP
preview/apply without C1-C7. Native port still UNIMPLEMENTED: no physical
camera Fn3, Live View or JPEG evidence; deployment BLOCKED. Do not turn
static findings or an ARM compile into camera-use certification.
