# FJ-013 Fn assignment slot provenance — result

Read-only static analysis on MSI via DCR. Exact image
`analysis-only-stock-ram.bin`, size 44,969,984, SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(rehashed every probe run). Evidence: `assignment-slot-evidence.tsv`,
reproducible probe `probe.py` in this job directory.
Hardware NOT_RUN. Deployment BLOCKED. No self-approval; awaiting lead review.

## Verdict

Menu/user-facing **Fn3 is assignment slot index 2**, tied to classifier
input DSC `KEY_LEFT=4` and to the selector-4 A/B handler pair — not to
DSC `KEY_FUNCTION3=50`. DSC50 has no proven role in this path. The
physical producer that invokes the selector-4 handlers (phase, claim,
owner, shooting context) remains UNKNOWN; this job does not prove
physical Fn3 ingress.

## Chain (each edge reproduced this job)

1. Forwarding table `0xea3940`, stride 8, code halfword at +2, zero
   sentinel index 235 at `0xea4098`: 235 entries, code 32 at index 50
   (id `0x13c`), code 4 at index 8 (id 265), **code 50 absent from all
   235 entries**. This excludes an exact static forwarding match for
   DSC50 only; it does not exclude every producer or a runtime-modified
   table.
2. Classifier `0xb533bc`: DSC32 → class 0 special case; records at
   `0xe45878`, stride 4, class byte / key halfword at +2; classes 1..7
   keys `0x2035, 4, 5, 3, 0x2025, 35, 0`; sentinel class 8 at
   `0xe45894`. DSC50 is unmatched → class 8. Class 2 is indexed by
   DSC4 `KEY_LEFT`, distinct from DSC50.
3. B handler `0x13d6c84` loads current DSC halfword at `0x13d6d24`,
   calls gate `0x147547c`, compares 21. Gate: class 8 → return 58;
   else `0xbedc2c(0xb524d8(24, class, 0, 1))`. B passes literal 4 to
   helpers `0x145c1cc` (`0x13d6cd0`) and `0x145c224` (`0x13d6d10`), and
   selector 4 to dispatcher `0x1477d28`.
4. Property read `0xb524d8 → 0xbebe64`: descriptor array pointer from
   table `0xf4c0c8 + prop*4`; prop 24 descriptor records at `0xe56798`,
   field0 = 0..7, `0xffff` sentinel. Match is `field[r2=0] == class`;
   return selector `r3=1` returns **field0**, i.e. identity class index
   (not an assignment value). Catalog names prop 24
   `UI_SETP_FUNCBUTTON`; props 462..469 (`0x1ce..0x1d5`) are
   `FUNC1_SET..FUNC8_SET`.
5. Stored byte: `0x145c224` classifies 4 → 2, reads
   `b524d8(24,2,0,1) = 2`, stores byte 2 at context+`0xb4ec`
   (`0x145c25c`). `0xbedc2c(2)`: `0xbedbb0` maps index → `0x1ce+idx`
   (idx 0..7, else `0x1ce`), so index 2 → prop `0x1d0` = `FUNC3_SET`;
   the `0xbe2500` switch cases `0x1ce..0x1d5` read consecutive settings
   bytes (offsets 108..115) and return the assignment action byte.
6. Menu label: descriptor `0xe653f0` (prop 24) entries keys 0..6, child
   `0xe7cbe0`; entry 2 row label id `0x880`; message switch
   `cmp 0x880` at `0xb96864` → `0xb9eb44` → string `0xe206a4`
   `MSG_OHTER_FNBN_FN3`. Contrast: entry 3 label `0x881` → FN4, and
   classifier class 3 is DSC5 `KEY_RIGHT` → `FUNC4_SET`. So slot index,
   DSC key, and Fn label move together: index2/DSC4/Fn3,
   index3/DSC5/Fn4.
7. Dispatcher `0x1477d28`: selector saved in r5, stored byte loaded
   from context+`0xb4ec`, `0xbedc2c` converts slot index → assignment
   action, `cmp 63` jump table (64 entries). Some action cases pass
   selector r5 to guard `0x147515c`. 28 bounded BL callers (A/B pairs).
   Execution/claim semantics beyond this are not explicit in the
   traced slice and are not claimed.

## Corrected assumptions

- Selector 4, DSC4, class 2, slot index 2, and Fn3 are five distinct
  domains that happen to align in this path; none is interchangeable
  by name. In particular logical selector 4 is not DSC50, and the
  stored byte is the slot index, not the assignment action.
- `b524d8(24,class,0,1)` returns identity index (field0); the
  assignment action comes only after `bedc2c` reads `FUNC{idx+1}_SET`.
- Gate comparison 21 and helper comparisons 11/49..51 are on the
  transformed action byte, not raw assignment values.

## DSC50 status

`KEY_FUNCTION3=50`: absent from the full forwarding table, unmatched
by the classifier (class 8, gate returns 58), no producer/invocation
edge into A/B proven. Virtual vs physical: not established — UNKNOWN.
It is not the menu Fn3 slot.

## Strongest new edge / single next dependency

Strongest edge: descriptor entry 2 label `MSG_OHTER_FNBN_FN3` +
identity-index property read + `bedc2c(2) → FUNC3_SET` closes the
menu-label ↔ class2 ↔ DSC4 ↔ selector-4 loop statically.

Next dependency (single): producer/invocation edge into the selector-4
A/B handlers with phase (ON/BREAK/REPEAT) and claim/owner context in
shooting state. Without it, physical Fn3 press/release/repeat and
exclusive claim remain unproven; no hook/patch/suppress-stock is
qualified.

## Baselines

Scene `.c` `b99c69b7…`, `.h` `6d5aff40…`, lease helper `13bc03b4…`,
107 pack `3a6fba4b…`, `docs/STATUS.md` `41346751…` (full hashes in
evidence TSV); upstream FujiMod HEAD
`d2310b0f505337023f3e41883c2ecd9c15c56337`, clean. No project/upstream
edits. Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified
recipes.
