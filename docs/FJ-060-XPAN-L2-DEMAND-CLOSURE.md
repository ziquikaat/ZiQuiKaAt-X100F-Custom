# FJ-060 — exact X100F L2 allocator demand closure

## Verdict

**L2_DEMAND_UNKNOWN / RESERVATION_BLOCKED / HARDWARE_NO_GO.**

The 26 known direct runtime-wrapper callers were classified. Fifteen use
fixed ranges; eleven forward dynamic, structure-field, or table-entry ranges.
The dynamic/table routes, unresolved release/lifetime behavior, indirect
edges, other-writer/boot-ROM limits, and missing context invariant prevent a
conservative fresh-slot upper bound of 492. No overlap counterexample was
proven either.

Base `main` rechecked:
`f67204036c2d1b4f22f85569812bd2b2f1226cc0`.
FJ-058 remains frozen PASS on host; FJ-059 NO_GO remains unchanged.

## Evidence and preservation

Existing exact anchors reused, not rediscovered:

- L1 `0x00108000`; L2 arena `[0x00088000,0x00108000)`, 512 × 1 KiB.
- Micro `[0x00103000,0x00107c00)` = slots 492–510; guard slot 511.
- Allocator `0x000581ec`; init `0x00058868`; counter `0x0007f4f4`;
  free-list root `0x0007f4f0`.
- Mapping route `0x00058748`; runtime wrapper `0x00ccd904`.
- Dynamic forwarding entries `0x00cee3cc` and `0x00cee3ec`.
- Exact boot ROM remains missing.

Protected identities before/after:

- DAT `c0d4c319…`
- FJ-056 validation `d3fd3cf9…`
- FJ-058 `ffsys.bin` `b1e52216…`, `ffboot.bin` `0f35a3d4…`,
  manifest `8eb25676…`
- 107 pack `3a6fba4b…`

No byte dump or device machine code is included in this report.

## Allocator/mapping semantics

- Init clears L1, counter, and free-list root for its epoch.
- Allocator first reuses a free-list slot; only the empty-free-list path
  checks counter against 512, increments it, and creates a fresh slot.
  Therefore counter is fresh-slot high-water for that epoch, not live
  occupancy.
- Existing L1 coarse-table descriptor for the same section is reused; a new
  table is needed only when the endpoint section lacks one.
- Mapping route requests allocator checks for start and start+length, then
  fills descriptors. Interior whole sections do not by themselves imply one
  L2 table per section.
- Runtime wrapper forwards caller start/length/flags into that route under
  locking/state handling. It does not itself prove unmap/release, context
  identity, lifetime, or free-list return.
- A valid address-union bound would require one-table-per-context/section,
  closed producer set, known release/reuse, free-list integrity, no direct
  stores/early clears/boot-ROM writes, and a single counter epoch or proven
  reset semantics. Those invariants are not all established.

## Twenty-six direct wrapper callers

Call-site addresses below are the direct BL instructions. “Fixed” means both
start and length are constructed constants at the call site. It does not prove
reachability frequency or lifetime.

| Class | Call sites | Argument provenance | Demand consequence |
| --- | --- | --- | --- |
| Fixed broad | `0x00c68a04`, `0x00c68a14`, `0x00c68e6c`, `0x00c68e7c` | `0x80000000+0x40000000`, `0xc0000000+0x30000000`, repeated with different flags | Endpoint sections `0x800,0xc00,0xf00`; reuse likely but context/lifetime not closed |
| Fixed partial | `0x00caaebc`, `0x00cd3938`, `0x00dbc8b4` | `0x8400d000+0x8000`; `0+0x4000`; `0x9000d000+0xa00000` | Endpoint sections `0x840`; `0`; `0x900,0x90a` |
| Fixed repeated ranges | `0x028f2f6c`, `0x028f2f80`, `0x0291c96c`, `0x0291c9b8`, `0x0291caf4`, `0x029204b4`, `0x029204c8`, `0x02920fb0` | `0x2000` with `0xffe000` or conditional `0xffe000/0xffa000`; `0x23c0c000+0x20000`; `0xaa0c000+0x80000` repeated | Endpoint sections `0,0x10,0x23c,0xaa`; repeated calls may reuse, but epoch/context/release unknown |
| Dynamic register/stack | `0x00caa4b4`, `0x00caa4c4` | Caller registers plus stack length; second pair from saved registers | Start/length not bounded at call site |
| Structure fields | `0x00cd2818`, `0x00cd28ec`, `0x00cd3b38` | Start/length loaded from object fields, one length from register | Producer object lifetime/range set unresolved |
| Forwarding wrappers | `0x00cd34e0`, `0x01362d10` | Incoming start/end converted to start/length | Immediate caller set/range bound unresolved within allowed hop |
| Dynamic flag wrappers | `0x00cee3d8`, `0x00cee3f8` | Entries `0x00cee3cc/0x00cee3ec` forward incoming start/length, flags 3/11 | Priority unresolved producers; no range bound |
| Table-entry loop | `0x015f6e70`, `0x015f6ed8` | Start/length pairs loaded from table entries; second route iterates entries | Table cardinality, values, repetition, and lifetime unresolved |

Totals: **15 fixed, 11 dynamic/structure/table**. Fixed endpoint-section union
is `{0x000,0x010,0x0aa,0x23c,0x800,0x840,0x900,0x90a,0xc00,0xf00}`.
That arithmetic does not bound total demand because dynamic routes and
initial/other routes remain open.

## Why no 492 bound

To prove the allocator never touches slots 492–511, every fresh allocation
index must remain 0–491 and no other owner may write there. Current evidence
fails that proof because:

1. Eleven direct routes have unbounded start/length provenance.
2. Table-loop cardinality and distinct endpoint sections are unknown.
3. Forwarding-wrapper caller sets are not closed; indirect/Thumb/tail edges
   remain excluded from the direct BL evidence.
4. Release/unmap/free-list return and repeated mapping lifetime are not
   established for each route.
5. Context/L1 identity and duplicate-section behavior across contexts are not
   established.
6. Counter reset epoch, free-list integrity, direct stores, early clears, and
   boot-ROM writes are not closed; exact boot ROM is missing.
7. Initial five broad requests and fixed 4 KiB route do not cap runtime
   dynamic demand.
8. Call-site count, current counter, zero fill, and reported boot success are
   not high-water evidence.

No concrete reachable sequence allocating 493 fresh slots was established, so
`OVERLAP_REACHABLE` is also not proven.

## Host checker

Added original abstract checker/tests under `research/fj060-l2-demand/`:

- aligned full-section vs partial endpoints;
- boundary-spanning partial mapping;
- release/reuse high-water;
- multi-context duplicate sections;
- missing producer/indirect edge → UNKNOWN;
- unknown lifecycle → UNKNOWN;
- 491/492 arithmetic fit vs 493 overlap;
- overflow → UNKNOWN.

Result: **8/8 tests PASS**. These tests validate inference rules only, not
camera facts. With the actual unresolved edges supplied, the checker verdict
is UNKNOWN.

## Exclusion mechanism

No legitimate existing exclusion/lease mechanism was found in pinned evidence.
Reducing allocator cap to 492, relocating blindly, or patching arbitrary
instructions remains unqualified and was not attempted. A future source change
would first require closed demand/lifetime, failure behavior when demand
exceeds the cap, cache/TLB publication, release, and recovery contracts.

## One next action

Resolve the table-entry loop producer at `0x015f6e70/0x015f6ed8`: identify its
exact table cardinality, start/length value set, call frequency, context, and
release/lifetime. That is the smallest concrete unresolved producer with an
explicit iteration mechanism. Dynamic flag wrappers remain the next producer
class after it. Recovery work remains separate and does not cure reservation.

## Gates

- Demand bound: **UNKNOWN**.
- Reservation: **BLOCKED**.
- Hardware/native/VM execution: **NOT_RUN**.
- SD: **NOT_QUALIFIED**.
- Deployment: **BLOCKED**.
- Camera-qualified recipes: **0/107**.
- Recovery, fail-stop/publication, whole-firmware NO_NVRAM, preview/JPEG and
  C1–C7 remain separate unproven gates.
- FJ-058, FJ-057 partial, production, original source, and 107 recipes remain
  immutable.
- No build/emit, MSI, SD/card, camera/USB/debug/service, flash/NVRAM,
  distribution, outreach, merge, or self-approval occurred.

## FJ-061 correction and table-loop follow-up

Lead review correctly rejected three checker inferences in the original
version. The checker is now fail-closed by default: producer completeness,
indirect edges, context identity, lifecycle/reuse, free-list integrity,
reset/init, and other writers must all be explicit evidence. Empty producer
sets, unknown context/lifecycle, zero length, and exact `2^32` end return
UNKNOWN. A union above 492 is only `BOUND_INSUFFICIENT`; `OVERLAP_REACHABLE`
requires an independently proven feasible fresh-allocation sequence reaching
index 492. High-water inference requires a proven reuse invariant and a
nonempty complete trace. Updated tests: **10/10 PASS**, including the lead's
five counterexample classes, mutually exclusive 493 candidates, and
multi-context duplicates crossing 492/493.

Bounded table-loop producer result:

- Entry `0x015f6e2c` has direct callers `0x015f793c`, `0x015f7950`, and
  `0x015f7d50`, passing a state byte and enable flag 0/1. In the exact static
  image its gate byte at `0x018b97f4` is 5, not required 11, so this route is
  a no-op unless runtime state/table mutation occurs. If mutated, the shown
  loop does not advance its entry pointer; termination/repetition therefore
  depends on runtime bytes and is not qualified.
- Entry `0x015f6e88` has direct callers `0x015f79fc` and `0x015f7a14`, also
  passing state byte and enable flag. It iterates zero-start-terminated
  8-byte start/length entries. State 1 selects table `0x018b9800`: 47 static
  entries, 10 endpoint sections. Other states select `0x018b9bf0`: 19 static
  entries, 18 endpoint sections.
- Those counts are static-image table bounds only. The tables reside in RAM;
  writer/mutation closure, call frequency, context identity, release/unmap,
  and lifetime remain unproven. Repeated calls therefore cannot yet be
  converted into a fresh-slot high-water bound.

FJ-061 verdict remains **L2_DEMAND_UNKNOWN / RESERVATION_BLOCKED /
HARDWARE_NO_GO**. The table loop is bounded under an explicit static-table
assumption, but that assumption is not yet a runtime invariant. Smallest next
producer class is the dynamic flag wrappers `0x00cee3cc/0x00cee3ec`, together
with table-writer closure if the static-table bound is to be used.

## FJ-062 checker correction

Lead accepted FJ-061 tests 10/10 and requested two final checker conditions.
`one_table_per_context_section` is now an explicit required evidence flag,
default false. If a feasible fresh-allocation sequence reaching index 492 is
asserted while the closed arithmetic union fits within 492, the checker now
returns `CONTRADICTION` instead of `ARITHMETIC_FIT`. Updated tests: **12/12
PASS**.

Owner Full SD Boot comparison remains pending receipt of the owner's four
files in Muse's workspace; ChatGPT's attachment inspection is not a substitute
for Muse verifying the exact artifacts. No owner file was uploaded to GitHub,
generator run, SD copied, or hardware tested.

### Owner Full SD Boot artifact comparison

Muse received the owner's four files privately on 2026-12-21 and verified:
`USAGE.md` 3,416 B / `b8104e2d…`, `MANIFEST.txt` 314 B / `9aaa8e50…`,
`X100F-SD.zip` 8,273,534 B / `d01521d0…`, and `x100f-firmware.zip`
27,557 B / `9718cf5d…`. Both ZIP CRC checks pass; Python sources parse.
The SD ZIP contains exact `ffsys.bin` 2,048 B / `b1e52216…`, owner Full
`ffboot.bin` 44,969,984 B / `bfbdda4c…`, and the same manifest; it does not
contain `FPUPDATE.DAT`, although the usage text requires that third file on
the card. Generator was not run.

Against FJ-056 XPan Full baseline (`d3fd3cf9…`), owner Full differs by 182
bytes in 41 runs. All differences are the image-header base word, one loader
configuration byte, and preload helper/parameter/cache code in
`[0x00103000,0x001031d8)`. The five plan edits, raw-section-1 80-byte helper,
and two BL redirects are byte-identical to FJ-056. Owner Full has nonzero
bytes only in L2 slot 492; FJ-056 has no nonzero L2-arena slot. FJ-058 Micro
instead persistently places carrier/engine/table across slots 492–510 for
runtime ISP hooks.

Static reference closure for owner slot-492 helper: the only aligned literal
`0x00103000` is the image-header base at `0x20`; no aligned direct BL targets
`0x00103000` or cache helper `0x00103198`, and no aligned literal references
the latter. The separate raw-section-1 helper at `0x00cc17a8` has three
direct BL callers and is not in the L2 arena. This supports, but does not
prove, an early/disposable preload-helper lifecycle: external boot-ROM entry,
reset/resume/re-entry, indirect references, allocator-init ordering, and
whether slot 492 may be overwritten before last helper use remain unproven
without exact boot ROM or runtime evidence.

Therefore owner Full is the better integration foundation to investigate
because it has no persistent runtime engine in slots 493–510 and its only
L2-arena content is one early-helper slot. It is not yet qualified: provenance
as byte-identical to an independently identified FujiMod reference, recovery
by battery/card removal, no-flash/no-NVRAM behavior, helper last-use versus
L2 allocator initialization, and real boot remain unproven. Hardware NOT_RUN,
SD NOT_QUALIFIED, deployment BLOCKED, 0/107 camera-qualified.
