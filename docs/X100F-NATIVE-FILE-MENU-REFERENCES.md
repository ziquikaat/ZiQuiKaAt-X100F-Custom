# X100F 2.12 native file and menu reference audit - MSI 2026-12-18

Scope: offline analysis of exact owner-authorized stock copy; no executable
camera payload, SD access, flash, USB/service command, or PC UI change.
Original 107-record library and V1 packer unchanged by hash. Existing
Recipe Library scene remains the candidate application, not replaced.

## Verified static results

- Previous literal-pointer approach missed real A32 immediate pairs.
  New original tool tools/x100f_native_reference_audit.py independently
  validates original DAT, decoded image and all ten initialized regions
  using existing exact memory-map audit. It verifies eight adjacent,
  unconditional, same-register MOVW/MOVT pairs with Capstone, including
  the three file error labels, Fn3 title, film menu/name/error labels
  and menu display diagnostic. No exact pair for OK or DISP/BACK labels.
  Does not infer executable ownership from a match; data can resemble code.
  Nonadjacent/Thumb/indirect references are not covered by this tool.
- Five focused read-only Ghidra runs completed 39/39 candidate
  decompilations (9+7+10+8+5). Candidate names, types and bounds inferred.
  Private Ghidra project changes discarded; stock pseudocode and detailed
  reference tables retained only in the private analysis directory.
- Resource-load call chain for two TGKAI text files leads to the stock
  asynchronous filesystem dispatch layer. An independent generic caller
  branches mode 0 to read and modes 1/2 to a different operation; another
  caller uses mode 0, stat, bounded read, byte-count validation and close.
  The primary wrapper calls the open/stat/read/close/alternate-completion,
  drive-selection and wait candidates at nine independently decoded direct
  branch sites. The code uses asynchronous callbacks returning status and
  handle/count; the wait wrapper polls a shared flag without an observed
  timeout. Some invalid handle or drive paths contain infinite loops.
  Never invoke whole stock resource or generic wrapper from the shooting UI.
  The mode-1/2 branch is excluded (potential write).
- The compact catalog needs offset reads. A separate dispatch candidate has
  11 direct unconditional BL candidate sites, uses a pair of offset-sized
  words and a fifth byte argument. Independent focused Ghidra analysis
  shows a mode-0 open, repeated position changes before reads, returned
  byte-count checks and close. This is strong static evidence for a seek
  candidate; origin enum, callback status and actual storage backend are
  not dynamically qualified. The alternative adjacent five-argument
  function is not a verified seek operation.
- Open dispatch uses a drive/path-to-table mapping; other operations call
  through a runtime function table. Drive selection tests A/B/C, which
  does not prove the physical card mount or exclusive read-only media lease.
  No native address binding or call execution added. Do not call blindly,
  wait indefinitely, release pending callback memory, or assume an abort
  acknowledges completion.
- Fn3 title and Film Simulation menu-kind/select references resolve to
  lookup/diagnostic code, not key ownership. The menu display setter writes
  stock mode state; several callers also invoke previously identified broad
  setting/ISP routes. They are not safe Recipe Library entry/exit hooks.
  No physical Fn3 event dispatcher, renderer or stock-return ABI confirmed.

## Required next integration

1. Determine the exact initialized filesystem backend/table registration,
   SD media mapping, native read-only mode and request-completion ownership.
   Resolve seek origin, status, transfer size and callback signature against
   assembly and independent stock callers. Prove bounded nonblocking state
   transitions and cleanup/late callback lifecycle before wiring to the
   existing compact reader (96-byte records, no new preset format).
2. Trace actual Fn3 shooting-context dispatch, stock scene lifecycle and
   key ownership independently of label lookup. Preserve AF/MF/shutter and
   nested menu state. Do not repurpose broad setting/ISP wrappers.
3. Qualify the nonpersistent active-color override/publication and actual
   preview/JPEG pipeline, RAM/stack placement, SD loader and stock return.
   No installable image until the exact-model safe route is verified and
   separately approved. Dedicated test SD only.

## QA

7 new scanner unit groups PASS; full Python suite 195/195, packer 3/3.
Initial packer invocation from repository root failed due to its local
import path; rerun from standalone directory passed. No change to
production packer or preset data. Exact stock DAT, decoded private RAM
and extended 107-record pack SHA-256 unchanged. Native ABI, real camera
execution, live-view, JPEG, recovery and deployment remain BLOCKED.
See docs/evidence/native-reference-20261218/result.json.
