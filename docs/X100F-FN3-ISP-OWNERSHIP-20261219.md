# X100F 2.12 Fn3 / ISP ownership evidence — 2026-12-19

## Scope and identity

Approved scope only: independent Fn3/ISP evidence. Boot owner, memory
placement, native execution, hardware, deployable payload and device
operations remain BLOCKED. No camera, USB/PTP/WPD, SD, boot, firmware,
recovery, flash, C1-C7, runtime SD binding, VM/emulation or other model was
used. Private disassembly/bytes remain private; this report contains only
function/site metadata, hashes, claims and limits.

Exact analysis image SHA-256:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 bytes). Reviewed plan SHA-256:
`2097df9876b83a719b3b17881ff1ac0c4a9454c40fe39959d3669a3c7aea2427`.
Baseline native scene C/header and 107 pack hashes match the approved
baseline and are recorded in the evidence JSON.

Method: existing Fn/menu/notification/color/property/film reports plus a
bounded encoding scan over the two established exact code spans
`0xb51000..0xf63000` and `0x135c000..0x19cb000`, with narrow candidate-site
context classification. The instruction scan matches only aligned words
with `(word>>24)==0xeb` (unconditional ARM BL encoding); the literal scan
matches only aligned words equal to a target or target|1. Matches are
**candidate instruction/literal sites within bounded spans** — not all
callers/functions, not CFG-verified callers, and not exhaustive reachable
edges. Conditional ARM branches, Thumb/BLX, tail calls, data words matching
an encoding, and indirect/table/task/interrupt paths are not proven or
excluded by this scan. It does not execute stock code.

Correction revision r2 (2026-12-19): wording and audit/test/evidence
semantics were corrected per lead review-result. The original evidence
`result.json` is preserved unchanged; corrected evidence is the sibling
`result-r2-correction-20261219.json`.

## Fn3 physical ingress / consumer boundary

New static finding: the logical Fn dispatcher `0x1477d28` is not shown to
have a single physical ingress. The bounded scan found **28 aligned
unconditional ARM BL candidate sites** targeting it, all in the
scene-handler cluster `0x13ca950..0x13e44fc`. At each of those 28 candidate
sites, the preceding candidate encodings target `0x145ddf8` then generic
`0x14a8d98` before the dispatcher candidate site. The assignment/context
helper `0x145ddf8` has 29 such candidate sites: the 28 Fn-cluster sites
plus `0x13fa0bc`, which is not followed by a dispatcher candidate site. Its first bounded segment calls Fn-property mapping `0xbedbb0`,
getter wrapper `0xb510b8`, converter `0xb524d8`, then `0x145ccec`; this is
assignment/context preparation, not proof of a physical key, claim, release
or repeat owner.

The event lookup `0xb533bc` has 83 bounded aligned unconditional ARM BL
candidate sites and the previously stubbed guard `0x147515c` has 245 in the
same spans. Both look like generic shared helpers, so neither is a
defensible exclusive Fn3 claim boundary by itself. Existing evidence still
proves only the logical event / assignment / request route; it does not
prove which, if any, of the 28 candidate sites is the shooting-state
physical Fn3 consumer, nor press/release/repeat semantics, stock-action
suppression, task ownership or failure routing.

The mailbox consumer candidate `0x1425c74` has **0 bounded aligned
unconditional ARM BL candidate sites and 0 bounded aligned literal-word
candidate sites** (word == target or target|1, now scanned by the audit
itself) in the two established code spans. That absence proves only
absence in these spans under these encodings. Consumer reachability and
invocation are **UNKNOWN**: the candidate may be unreachable, reached via
a different encoding, located via another span, or invoked indirectly —
none of those is established here. A direct claim/release hook at that
entry therefore cannot be qualified from current evidence. Do not restate
the already-proven logical numeric route as progress.

Next exact dependency: identify the shooting handler among the 28
dispatcher candidate sites (if it is among them) and its upstream event
producer/owner, including press, release, repeat, cancellation and
stock-action suppression. Until then physical Fn3 claim/release remains
BLOCKED.

## Candidate ISP temporary override trace

Candidate traced: film build/publish pair `0xbff658` / `0xbff4fc`, with
parameter build/commit candidates `0xbfea88` / `0xbfea3c`, and the broader
refresh candidate `0x14b8ac0`.

New static findings:

- `0xbff658` has one bounded aligned unconditional ARM BL candidate site,
  `0xc16378`; `0xbff4fc` has two, `0xc16374` and `0xc1714c`.
- In the `0xc163xx` parameter cluster, film publish/build are adjacent to
  WB build/publish `0xc002e0`/`0xc0043c`, DR publish/build
  `0xbff6f8`/`0xbff854`, shadow build/publish `0xc008d4`/`0xc00a30`, and
  film route `0xc0c484`. This is a whole-parameter refresh cluster, not an
  isolated temporary film override.
- The second film-publish candidate site `0xc1714c` is surrounded by
  parameter-commit candidate sites `0xbfea3c` at `0xc17098`, `0xc170f4`
  and `0xc1715c`. WB build `0xc002e0` is likewise followed by a
  parameter-commit candidate site at `0xc16ab8`; shadow build `0xc008d4`
  is followed by one at `0xc17790`. The candidate publish path is therefore
  adjacent to commit paths and cannot be qualified as nonpersistent
  temporary show/clear. This adjacency is **not proof of actual persistent
  writes** on any specific reachable branch.
- Refresh candidate `0x14b8ac0` has four bounded aligned unconditional ARM
  BL candidate sites: `0x14b8f24`, `0x14b9094`, `0x14b95d0`, `0x14b9660`.
  Its bounded prefix contains 10 candidate sites targeting UI wrapper
  `0xb51098` in `0x14b8e48..0x14b8f20`. Existing exact evidence ties that
  wrapper family conditionally to storage backend `0xcd431c`; therefore
  this refresh route is **REJECTED AS UNQUALIFIED** as a temporary override
  until every conditional persistent branch is excluded, which current
  evidence does not do. That rejection is not proof of actual persistent
  writes.
- No evidence here establishes task ownership, show/clear symmetry, actual
  frame publication, nonpersistent path or C-bank exclusion. Callback
  return, raw slot readback and synthetic digest remain non-proof.

Verdict for these candidates: **REJECTED AS UNQUALIFIED** as temporary ISP
override. This is a bounded negative result, not proof of actual persistent
writes and not proof that no other native temporary path exists.

## Scene lifecycle correction check

Reading the actual scene source confirms the lifecycle order in
`zqs_ok`: it clears the temporary preview (`clear_stage`) before applying
via the picker, then calls `confirm_committed`. Native `show` sets
`pending=1` before `port.show`, so a failed/attempted show remains pending
for safe clear/retirement; the lease/failure cases remain qualified, not
proven safe on all paths. Native `confirm` requires `pending==0`. Native
`clear` sets `pending=0` before `port.clear`; on failure it retires the
session, so shooting remains locked and no stock restoration is promised.
The audit's `ordered()` checks over this source are **lexical regressions
only** — not all-path behavior proof and not native ISP safety proof. No
original-source safety bug requiring a change was identified **in this
reviewed lifecycle slice**; no claim is made about bugs outside that slice.
Standalone source was not edited.

## Reproducibility

Audit tool: `tools/x100f_fn3_isp_ownership_audit.py`.
Test: `tests/test_x100f_fn3_isp_ownership_audit.py`.
Original evidence (preserved unchanged):
`docs/evidence/fn3-isp-ownership-20261219/result.json`.
Corrected sibling evidence revision:
`docs/evidence/fn3-isp-ownership-20261219/result-r2-correction-20261219.json`.

Commands on MSI for the correction revision (exit 0 unless noted):

- `python -B -m tools.x100f_fn3_isp_ownership_audit --image <exact private image> --project C:\Projects\ZiQuiKaAt-FujiOS --out docs\evidence\fn3-isp-ownership-20261219\result-r2-correction-20261219.json`
  -> PASS for bounded static/source/host checks only, hardware NOT_RUN,
  deployment BLOCKED.
- Direct invocation of the test functions with `python -B` -> 4/4 PASS.
  This is direct function assertions only, **not** a full pytest suite PASS.
- `python -B -m pytest -q tests\test_x100f_fn3_isp_ownership_audit.py`
  -> pytest unavailable on MSI (`No module named pytest`); no package
  installed. Not a pytest PASS.

## Gate

PASS only for the specific static/source/host checks above. Physical Fn3,
claim/release/repeat, stock suppression, task ownership, temporary ISP
show/clear, actual frame publication, JPEG and deployment remain BLOCKED.
Hardware NOT_RUN. No self-approval; await lead review.
