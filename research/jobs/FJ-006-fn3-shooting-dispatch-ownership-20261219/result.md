# FJ-006 result — Fn3 shooting-scene dispatch ownership (read-only)

Status: bounded static investigation complete; awaiting lead review.
No self-approval. Hardware NOT_RUN. Deployment BLOCKED.

Verdict: **PARTIAL / BLOCKED.** The event-4 handler pair and its local
predicates are now decisively distinguished from the other dispatcher
callers, but the registration consumer, producer/task, and physical
press/release/repeat ownership remain UNKNOWN. No shooting-scene
registration proof was found; do not treat either event-4 handler as a
qualified physical Fn3 claim point.

Exact analysis image SHA-256:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 bytes; re-hashed read-only in this job, matches prior
exact-image metadata). Function/descriptor/site metadata and private
decompilation are kept only in the local job records listed below;
this report contains hashes and edge classifications only.

## What is newly proven

1. The 28 prior dispatcher candidate sites resolve to 28 distinct
   handler functions: 14 hardcoded logical events, two structural
   variants per event. Each handler materializes its event as an
   immediate at the lookup/guard/dispatcher calls; none takes the
   event from a caller argument in the decoded entry path.
2. Logical event 4 has exactly two handlers among the 28:
   - Variant A (large): on the dispatcher path it first stores the
     converted selector into the current-slot byte, then runs the
     assignment/context helper, then calls the dispatcher with
     event 4.
   - Variant B (small): on the dispatcher path it first requires a
     per-selector state byte to be set, clears the nine per-slot
     state bytes, then runs the same helper and dispatcher call.
   This A/B structure repeats for the other events (compared directly
   against the event-0x20 pair). It is a structural distinction only;
   press/release/repeat semantics are **not** inferred from it.
3. Context predicates for event 4 (decoded branches):
   - Both variants reach the dispatcher only when the scene-state
     word is **outside** the range 0x33..0x3b. Inside that range,
     variant B returns 0 immediately and variant A takes an alternate
     non-dispatcher path (different guard event and property gates)
     and also returns without dispatching event 4.
   - Therefore that state range is not evidence of a shooting-scene
     dispatcher ingress; if anything it contradicts the naive
     assumption that the in-range branch is the Fn3 shooting route.
     Which scene-state values correspond to shooting remains
     unproven from this evidence.
   - Additional decoded gates on the dispatcher path include
     property checks, a state-class classifier result, a
     byte-flag check, and the generic guard: guard refusal returns 0
     after diagnostic calls; the assignment/context helper returning
     0 diverts to the generic routine and returns -1 without
     dispatching; only helper-nonzero reaches the dispatcher.
   - Dispatcher return handling is identical in both variants:
     1 -> return 1; 2 -> return -1; 3 -> delegate to a shared
     continuation and return its result; 4 -> assignment re-check
     (special assignment value sets a flag byte and returns -1,
     otherwise 0); other values -> return 0. This is the
     accepted/refused stock-action return boundary at handler level;
     it does not prove stock-action suppression on hardware.
4. Registration provenance search (new, not a repeat of the FJ-001
   encoding scan): every one of the 28 handler entries has exactly
   one aligned pointer reference, inside a single large sorted
   function-pointer table (805 entries) covering the handler cluster.
   For all 28 entries there is no direct BL/B caller, no
   movw/movt materialization pair, and no second descriptor pointer
   in the exact image under the searched encodings. No descriptor
   array of table indices for these handlers was found in halfword
   or word windows. No aligned pointer or movw/movt pair referencing
   the table base was found; only the table end is referenced from a
   pointer-dense data region. Similar sorted function-pointer tables
   exist for many other code regions, so this table alone does not
   establish scene registration semantics.

## Evidence chain

| Edge | Support | Classification |
|---|---|---|
| event 4 -> selector 2 -> raw assignment 9 -> request 13 | prior exact logical-boundary evidence | established previously, not repeated |
| 28 sites -> 28 handler entries, 14 events x 2 variants | decoded site/entry context in existing Ghidra project, read-only | proven (static) |
| event 4 -> exactly two handlers (A/B) | decoded immediate event at lookup/guard/dispatcher calls | proven (static) |
| A sets current-slot byte; B gates on and clears per-slot bytes | decoded branch/store sequence | proven (static), physical phase unknown |
| scene-state in 0x33..0x3b -> no event-4 dispatch in either variant | decoded entry branch in both handlers | proven (static) |
| helper 0 -> generic + return -1; helper nonzero -> dispatcher | decoded branch | proven (static) |
| dispatcher return 1/2/3/4/other -> handler return mapping | decoded switch | proven (static) |
| handler entry -> sorted function-pointer table slot | verified aligned table reference, exactly one per handler | proven (static) |
| table slot -> scene/event/phase descriptor | no descriptor/index array found under searched encodings | UNKNOWN |
| table consumer / registration writer | no base pointer, movw/movt pair, BL/B caller, or materialization found | UNKNOWN |
| producer task / execution context owning whole route | no producer evidence in this bounded investigation | UNKNOWN |
| physical press/release/repeat, claim, suppression | no physical evidence; A/B structure is not phase proof | UNKNOWN / NOT_RUN |

Alternate-handler comparison: the event-0x20 pair shows the same A/B
template and return switch without the scene-state range gate, so the
template itself is generic key-event handling, not shooting-specific.
The event-4 pair is distinguished by its hardcoded event and its
state-range exclusion, not by a proven shooting-scene registration.

## Nearest proved edge and missing dependency

Nearest proved edge: the two event-4 handler entries, each present
exactly once in the sorted function-pointer table, each reaching the
logical dispatcher only outside the 0x33..0x3b scene-state range and
only after the decoded property/guard/helper gates.

Single missing dependency: the consumer of that function-pointer
table (or an equivalent scene descriptor) mapping a table slot to
scene, event, and phase, together with its producer/task context.
A distinct remaining evidence source would be that consumer's
dispatch loop or descriptor table; without it, producer/task and
physical ownership cannot be resolved and no hook point is qualified.

## Records (local job directory, metadata/private only)

- `handler-features.tsv` SHA-256
  `EB927AC58F660C551E2432FB46C4CCFFAD9417BECE80DB75C0E558107405C39A`
- `scene-static.tsv` SHA-256
  `C5E08994E4C49A3A5FDD7DF5A5D8B75A5589D6EFCF83D05FCDA5F3A6B38ACE27`
- `table-static.tsv` SHA-256
  `EA39D3DAEBF77E69C27855DFD8E679477623DA1179FB7E78332642C50D4A4EEA`
- `callers-static.tsv` SHA-256
  `90CAE18E7B783F0A2BCCB5B9DD2EFFEBF0AE56686066BFE4E96682B8DE420671`
- `consumer-static.tsv` SHA-256
  `C9FF38B5752B9D619240C1035C34FC77BA463E261A37FD598C042EAAAA4FE94D`
- `decompile-private.txt` SHA-256
  `BAB43A3BE2D8F5E00B7C26D55E592E6489766224DD8F18111F58CF91492EC4E1`
  (private-local only; not reproduced here)
- Audit scripts and Ghidra logs are in the same job directory.
  Ghidra was run headless `-readOnly -noanalysis` on the existing
  project; changes were discarded, analysis database not modified.
  No stock code was executed; no VM/emulation.

## Unchanged baselines (verified read-only)

- `standalone/x100f_native_recipe_scene.c`
  `B99C69B7CD37915D907F61784ECC4E39EC1696DC063F2D81CA2F1A034AAC7C88`
- `standalone/x100f_native_recipe_scene.h`
  `6D5AFF40224BDCC762635959560E59539ED0987F4CA2E1E63BFBE132A69B3A32`
- `standalone/x100f_native_lease_lifecycle.h`
  `13BC03B42FE83D15B81A4C38A02A8CAFD61D3C74D1B658E06CA04151F7718A78`
- `local-vault/host-extended-107.zqf`
  `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`
- `docs/STATUS.md`
  `413467515CA1F18478E52F47F60A8D00EAADA917A0EBE0C574E0F834BE8EA354`
- Upstream `upstream/fujimod` clean at
  `d2310b0f505337023f3e41883c2ecd9c15c56337`

No project/upstream/source/pack change. No hardware, SD, USB, camera,
flash, C1-C7, payload, or external contact. Hardware NOT_RUN.
Deployment BLOCKED. 0 hardware-qualified recipes. Awaiting lead review.
