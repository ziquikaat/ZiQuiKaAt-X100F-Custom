# X100F 2.12 — native SD request ownership and Recipe Library read bridge (2026-12-18)

Scope: exact X100F 2.12 on MSI / C:\Projects\ZiQuiKaAt-FujiOS. Continue the
existing 107-recipe library (ZQF2); no VM, no unrelated work, no device, SD,
USB, firmware, boot, non-X100F or C-bank operations. This is NOT camera
qualification or permission to deploy.

## New exact-stock evidence

- Verified pinned stock DAT and private decoded image SHA256 against the
  existing exact-model audit. 29 focused functions (13 request, 9 dependency,
  7 consumer) successfully analyzed in read-only Ghidra sessions, project
  changes discarded. Reproducible audit checks metadata and direct call
  targets against the pinned image. Only derived metadata is retained here.
- Producer 0x968534 constructs a 12-byte stack-local record via five fields
  at offsets 0/2/3/4/8 and widths 2/1/1/4/4; passes the record address and
  byte value from 0x9c18b8 to 0xccb12c. Submit candidate has 102 focused
  instructions, a direct copy-helper edge and one indirect call. Receive
  task candidate 0x968164 has 44 instructions, one indirect call and a
  back edge; direct receive call at 0x9681d4 to 0xccb37c, which has 46
  instructions and a direct copy-helper edge. This corroborates queue/task
  linkage, NOT that every submit path synchronously copies the caller's data
  or that a request is safe after timeout.
- Six observed direct address-materialization reference counts in the
  unchanged five initialized intervals: 0x9c18b8 48, 0x9c18b9 4,
  0x9c18c1 3, 0x9c0500 3, 0x1a3d8fc 12, 0x1b8a5e4 19. Not exhaustive
  aliases. Wait/release helpers resolve statically; stock wait paths can
  wait indefinitely. No wait/abort is called from our code.
- Open/read/close callback sites provably store arg values into common
  result words 0x1a3d8fc/900/904 and clear byte 0x1a3d908 (three
  callbacks). No per-request identity in these observed global writes.
  Seek/offset callback instead signals a separate root 0x1b8a5e4.
  Do not borrow the resource loader's shared globals or fabricate an
  independent completion receipt from its flag alone.
- Media-selection candidates remain unresolved. Static table/queue roots
  cannot prove physical SD identity, mounting, safe leases or core ownership.

## New original code (not wired to camera)

- standalone/x100f_recipe_sd.h and .c: implements the consumer side of the
  existing zq_read_view ABI with a bounded, read-only asynchronous request
  lifetime contract. Stable caller-owned context; dedicated 96-byte request
  buffer (matches all existing compact reader sizes, including 16-byte header
  and 96-byte record / equality chunks). No caller stack buffer escapes.
- Exact epoch, sequence, slot, operation and immutable request fields;
  strict exact byte count before publishing. Missing file is distinct from
  I/O error; max file/read bounds. Recheck lease and deadline before
  publication. Timeout/ambiguous submission or mismatch quarantines the
  owned request storage; a matching synchronized terminal receipt retires
  it, never retries or reuses that view. A retired/quarantined object cannot
  be reinitialized. No write, abort, C-bank, native address call or boot code.
- Contract requires a single worker (never shooting UI or interrupt), stable
  lease and port with independent completion synchronization, nonblocking
  submit/poll/cooperate and exact terminal proof that *all* asynchronous
  access has ceased. Those port callbacks are deliberately UNIMPLEMENTED:
  native task/physical mount/handle identity, exact callback ABI, and
  ownership are still open. Full catalog scan must eventually be scheduled on
  worker and publish results to UI only after success.
- One focused local Windows compile and contract smoke
  (test_x100f_recipe_sd.c; Zig 0.15.2, C99, warnings as errors, extended
  format), PASS exact read, absent file, bounds, short read, timeout/late
  receipt, lease loss, ambiguous submit. This is a host-only check, no VM
  and no full regression; not hardware evidence. ARM syntax-only attempt
  did not complete (Zig driver unused argument then FileNotFound); do not
  claim ARM compilation. No target executable or release artifact produced.

## Reproducible audit and preservation

tools/x100f_fs_request_lifecycle_audit.py uses only exact existing local
image/DAT, private summary.tsv for the three groups, pinned Capstone, and
exclusive --out. Run via python -B -m tools.x100f_fs_request_lifecycle_audit
with --image --dat --analysis --deps --out. PASS 29 functions, six
reference roots, 12-byte request provenance and receiver edge, three
callback writes and distinct offset callback signal.

Evidence docs/evidence/fs-request-lifetime-20261218/result.json.
SHA256:
- header b55b3f5fab01694a06ddc73e608b5d5cfc88a69a20e1f806bea10566247bd8fa
- source 3c1b907a2d138464bac1e949a182273e6a14da060e729540738488317e4b624a
- host check f32efa3270a29ee35cebca447ac5298937ec7ab6cad73de7b808aa3c0fe58ebf
- audit 48b8527f39d86ad4935f98413f4321adcf86b629f2fba1371249f806892cbb43
- result 7f15897eff76e4bcd22ab42923538dacb2f0b12fac949c98ae45e3cfcdc83464

Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\fs-request-lifetime-pre-edit-20261218-173650.
395 original checkout files verified byte-identical before this report/status
append (checkpoint SHA256.json is a manifest, not a checkout file).
Pack, packer, scene and existing audits unchanged.

## Next direct integration boundary

Resolve exact physical SD mount/drive and read-only handle lifecycle,
private task/lease and actual specific callback synchronization without the
stock shared flag or unbounded calls. Then implement zqsd_port on a qualified
native worker, connect its zq_read_view to existing scene, qualify native Fn3
and ISP direct/preview path. Do not load a boot package, invoke stock
addresses or touch a device until eligible candidate and separate approval.
No actual camera Fn3, preview, apply or JPEG proof yet. Deployment BLOCKED.
