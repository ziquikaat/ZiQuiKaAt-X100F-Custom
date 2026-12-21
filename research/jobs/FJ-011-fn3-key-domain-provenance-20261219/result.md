# FJ-011 result — key/event-domain provenance of the gated word (read-only)

Status: bounded static investigation complete; awaiting lead review.
No self-approval. Hardware NOT_RUN. Deployment BLOCKED.
0 hardware-qualified recipes.

Verdict: **event-code domain PROVEN at the candidate point; the
FJ-006/FJ-007 "scene-state" inference is retired.** The gated word
is the current DSC event code in the UI event context: stock code
loads it directly into the general event-name routine and logs it
as `EventRecv: <name>(=0x<code>), Sts:..., Id:...`. The 51..59
gate therefore excludes the KEY_8DIR_* key-event family from
event-4 Fn dispatch; it is not a scene/multiexposure exclusion.
The Fn3 bridge beyond that shared current-event word — producer
invocation of the handler pair, press/release/repeat phase, claim
ownership — remains UNKNOWN. No hook point is qualified.

Exact analysis image SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 bytes; re-hashed read-only in this job). Prior results
read: FJ-006, FJ-007, FJ-010. Project AGENTS.md and STATUS tail
read. No scene-name/table/writer scan was repeated.

## Lead anchors independently verified

- Gated word at `0x119d998` (offset 0 of the UI event context).
  At `0x14576fc..0x1457708`: base materialization, word load into
  r0, `BL 0xb681fc` (event-name routine). Result compared against
  NULL; on non-NULL the word is reloaded at `0x1457714..0x1457728`,
  compared against threshold `0xa000`, and on the below-threshold
  branch the same routine is called again and its result kept.
  At/above threshold, or on NULL, control goes to fallback
  `0xb8a28c`; if that also returns NULL, to a second fallback
  `0xb88d84`; if that returns NULL, a default string is used.
- The alternative candidate at `0x149bc54..0x149bc88` reads a
  **different offset** (halfword at base+0xea34) through the same
  name/fallback pattern. It is not the gated word and was not
  conflated with it (see alternative input path below).

## Decisive edge: branch-local use is EventRecv diagnostic

The selected name and the gated word flow directly into a
diagnostic format call at `0x1457848` whose format string is
`EventRecv: %s(=0x%04x), Sts:%s, Id:0x%04x(%s)`. Argument mapping
decoded at the call site: name = selected event-name result,
`0x%04x` = gated word value, Sts = name derived from the context
halfword at +8, Id = context word at +4 with its high-half name.
This is a typed diagnostic consumer: at this point the gated word
is, by construction, the received event code being named. That
distinguishes the domain from the scene namespace by data-flow,
not by equal integers.

Caller context confirms the value kind. The candidate's only two
direct callers are in the UI event loop at `0x13944f8`, which
passes the context base itself as the argument, waits for an event
beforehand, and afterwards compares the same word against event
codes 6, `0x2004`, 13/14, `0x202d` and 32833/32834 before clearing
the word/+4/+8 fields for the next event. Those compare values are
event codes in the name routine's own domain (mode/system/warn
families), not scene ids.

## Name routine and fallbacks validated

- `0xb681fc` decodes as a linear compare chain from `0xb68204`:
  523 cmp/beq pairs, ids strictly monotonic and unique from 1 to
  `0xc006`, plus a terminal equality for `0xc007` (NULL otherwise).
  It is a general event-name routine, not key-only: families
  include KEY_*, mode, battery, USB, warn, system, USER, touch
  and flash event names.
- Exact mappings verified: 1=KEY_OK, 4=KEY_LEFT, 5=KEY_RIGHT,
  35=KEY_CMDL_PUSH, 51..59 = KEY_8DIR_UP, KEY_8DIR_RIGHT_UP,
  KEY_8DIR_RIGHT, KEY_8DIR_RIGHT_DOWN, KEY_8DIR_DOWN,
  KEY_8DIR_LEFT_DOWN, KEY_8DIR_LEFT, KEY_8DIR_LEFT_UP,
  KEY_8DIR_PUSH, 60=KEY_CMD2_LEFT, 61=KEY_CMD2_RIGHT. Logical Fn
  dispatcher event 4 (assignment slot 2) remains separate from
  event-name code 4 (KEY_LEFT); they were not conflated.
- Fallback `0xb8a28c`: 151 cmp/beq pairs, `0xa000..0xf003`,
  UI_EVT_TO_* timeout-event names — matching the candidate's
  `0xa000` threshold split.
- Fallback `0xb88d84`: 57 cmp/beq pairs, `0x9000..0x9038`,
  ERR_* names. The three routines partition the event-code space
  by range; the gated word is consumed as a code in that space.

## Alternative input path (known, distinct variable)

The `0x149bc54` branch and its sibling setters log old/new values
of the base+0xea34 halfword through the same name/fallback
pattern under `$INFO_WLAN eCommand %s->%s`, then store the caller
argument into that halfword. This is a proven alternative input
path into the same naming domain for a different context field;
it corroborates the domain typing without touching the gated
word.

## Fn3 bridge: closest verified semantic edge

- Event-4 variant B entry `0x13d6c84` loads the gated word,
  subtracts 51, unsigned-compares against 8, and branches away
  (no dispatch) when inside 51..59 — re-decoded in this job.
  Variant A semantics are as established in FJ-006. With the
  domain now proven, the gate reads: **event-4 Fn dispatch is
  suppressed while the current event code is a KEY_8DIR_* key
  event**, and permitted for other current event codes (subject
  to the other decoded gates).
- Inside variant B, the gated halfword is also passed to a
  classifier (`0x147547c`, result compared against 21), a typed
  reader consistent with event-code classification.
- Not proven: any invocation edge from the EventRecv loop (or its
  generic handlers) into the event-4 handler pair, the producer
  assignment that writes the gated word, press/release/repeat
  phase semantics of the A/B variants, claim/release ownership,
  or stock-action suppression on hardware. The shared
  current-event word is the closest verified semantic edge; the
  investigation stops there per task bounds.

## Interpretation change to FJ-006/FJ-007/FJ-010

- "Scene-state word" is retired; use **current event-code word**.
- FJ-007's writer values are event codes, and the absence of an
  immediate writer for 51..59 is consistent with 8DIR codes
  arriving through the event producer rather than immediate
  assignment (producer itself not proven here).
- FJ-010's conditional scene reading of the gate (multiexposure
  exclusion) is superseded by the proven 8DIR key-event reading.
  The scene-name selector mapping itself remains proven; it is
  simply a different namespace from this word.

## Evidence chain

| Edge | Support | Classification |
|---|---|---|
| gated word -> event-name routine at 0x1457708 | decoded load + BL | proven (static) |
| threshold 0xa000 -> UI_EVT fallback | decoded cmp/bcs + chain | proven (static) |
| name + word -> EventRecv format | decoded args + format string | proven (static) |
| caller loop compares word to event codes, clears fields | decoded branches | proven (static) |
| 51..59 = KEY_8DIR_* | decoded chain blocks | proven (static) |
| alt offset ea34 setter logs/stores via same domain | decoded branches | proven (static), distinct variable |
| gate 51..59 -> no event-4 dispatch | decoded entry branch (B) + FJ-006 (A) | proven (static) |
| gated word in scene namespace | contradicted by EventRecv typing | retired |
| producer assignment / loop -> handler pair invocation | not in examined evidence | UNKNOWN |
| press/release/repeat, claim, suppression, owner | no physical evidence | UNKNOWN / NOT_RUN |

## Records (job directory, bounded metadata only)

- `key-domain-evidence.tsv` SHA-256
  `FEB1AB430A9ABCEB4EC87B3E11DB35E2DAD6CA2086232F890E26795EBB5C3297`
- Audit scripts are in the project scratch directory
  `fj011-20261219` (own ARM decoder; no Ghidra database change,
  no stock execution, no VM/emulation).

## Still blocked (unchanged)

FJ-009 backup qualification BLOCKED. Boot fail-stop BLOCKED per
FJ-008. Memory/placement/boot ownership, native ISP publication,
Fn3 physical ownership and actual hardware qualification remain
BLOCKED / NOT_RUN. No SD candidate is approved for the real
camera. No hook/patch/native adapter is proposed.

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

No project/upstream/source/pack change. No hardware, SD, USB,
flash, boot, payload, firmware execution, VM, install, REA,
hooking, writes, or external contact. Hardware NOT_RUN.
Deployment BLOCKED. Awaiting lead review.
