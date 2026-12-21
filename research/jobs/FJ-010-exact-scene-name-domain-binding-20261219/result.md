# FJ-010 result — exact scene-name domain binding (read-only)

Status: bounded static investigation complete; awaiting lead review.
No self-approval. Hardware NOT_RUN. Deployment BLOCKED.
0 hardware-qualified recipes.

Verdict: **selector mapping PROVEN; global binding BOUNDARY UNKNOWN.**
The stock scene-name routine's integer selector is now fully decoded
and matches the pinned catalog exactly, including the five lead
anchors and contrasting non-shooting scenes. No verified data-flow
edge from the FJ-006/FJ-007 gated global into that routine (or an
equivalent proven scene selector) was found, and the global was not
proven to be a different domain either. Equal integers and
catalog-consistent compare constants are recorded as consistency,
not proof. No hook point is qualified.

## Exact inputs (independently verified)

- Analysis image SHA-256
  `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
  (44,969,984 bytes; re-hashed read-only in this job).
- Pinned catalog `ui-scene-names.generated.json` SHA-256
  `4B13E8B80BCF04ED58FDF794EF632BCC0738EDF86E7E74A7171951AE37428F79`;
  its `firmware_sha256` is
  `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89`,
  firmware_id `x100f-212`, 440 entries, ids 1..440.
- Owner version wording, corrected per FJ-009 review: the owner
  reported a successful update to 2.12; there is no independent
  version screenshot. Exact owner/firmware alignment remains a
  separate later-review item, not established here.
- Prior results read: FJ-006 (`5808FADF...`), FJ-007
  (`802F42C1...`), FJ-009 (`A72B9625...`). Project `AGENTS.md` and
  `docs/STATUS.md` tail read. No 805-entry table or 52-writer list
  was re-probed.

## Lead anchors independently verified

Each of the five exact NUL-terminated catalog names
(`UILIB_SUB_SCR_` prefix in the catalog; lead shorthand in
parentheses) occurs exactly once in the image, at the lead offsets,
with zero aligned literal pointers, and each lead return block
decodes as adjacent MOVW/MOVT materializing that string into r0
followed by a branch to the shared return tail `0xb72cd0`
(frame teardown + `bx lr`):

| id | catalog name | string offset | return block |
|---|---|---|---|
| 5 | UILIB_SUB_SCR_RECSTART | 0xdead90 | 0xb71870 |
| 35 | UILIB_SUB_SCR_RECMODE | 0xdeb1e0 | 0xb719d8 |
| 52 | UILIB_SUB_SCR_RECMODE_MULTIEXP_LCD_H | 0xdeb414 | 0xb71aa4 |
| 59 | UILIB_SUB_SCR_RECMODE_MULTIEXP_OSDOFF_OVF_H | 0xdeb538 | 0xb71af8 |
| 60 | UILIB_SUB_SCR_RECMODE_INFO | 0xdeb564 | 0xb71b04 |

## Selector / branch mapping: proven

Independent decoding (own ARM decoder, no stock execution):

- Routine entry `0xb70840` (standard frame prologue, immediately
  after the previous function's `bx lr`). Input is the integer in
  r0; there is no jump table — the selector is a linear compare
  chain.
- The chain decodes as 439 sequential `cmp r0,#id / beq block`
  pairs for id = 1..439 in order, each targeting the 12-byte
  return block at `0xb71840 + (id-1)*12`. Verified
  programmatically over the whole chain, not sampled.
- All 438 branch-terminated blocks (ids 1..438) materialize a
  string exactly equal to the catalog name for that id:
  0 mismatches. Block 439 (DEBUG_GUIDESIGN3) materializes its
  catalog string and falls through into the shared tail.
- Id 440 (UILIB_SUB_SCR_MAX) is handled after the chain:
  `cmp r0,#440`, equal returns the MAX string, otherwise NULL.
  Id 0 and ids above 440 therefore return NULL.
- Contrasting non-shooting scenes check out through the same
  chain: id 61 UILIB_SUB_SCR_COMMON_BLACKSCREEN and id 203
  UILIB_SUB_SCR_PLAYMODE each map to their catalog string block.
- So the catalog is an exact integer->name map for this routine:
  stock string identities are proven. This proves the routine's
  input domain is the catalog scene-id namespace; it does not by
  itself prove any particular runtime value (including the gated
  global) lives in that namespace.

## Global binding: BOUNDARY UNKNOWN

Gate re-verified by decoding: the event-4 handlers (and siblings;
56 sites image-wide with this exact pattern) load the gated global
word, subtract 51, unsigned-compare against 8, and dispatch only
when outside 51..59 (FJ-006/FJ-007 semantics confirmed).

Edges sought and not found:

- Routine consumer: zero BL callers, zero aligned literal
  pointers, and zero adjacent MOVW/MOVT materializations of the
  entry `0xb70840` in the exact image under the searched
  encodings. The same holds for the neighboring name routines.
  Without a consumer, no caller-side argument provenance exists to
  bind. This is absence under searched encodings, not proof the
  routine is dead; a computed/table consumer outside those
  encodings remains possible.
- Global-value-to-call edges: strict materialize+load tracking
  (base register not redefined before the offset-0 load) found
  853 offset-0 loads and 153 sites passing the value in r0 to a
  call. The dominant target is a classifier helper (130 sites)
  whose decoded body forwards the value to a small key/class
  table lookup; other targets decode as a KEY-name routine,
  property-code (0x8xxx/0x9xxx/0xa0xx) compare chains, and
  similar non-scene selectors. None is the scene-name routine or
  an equivalent proven scene selector. No accessor-like
  load-and-return function for the global was found.
- Compare constants against the loaded global are consistent with
  catalog families (e.g. direct compares at 35, 36, 51, 52, 53,
  56, 57, 59, 60, 61 and sub/compare ranges 46..54, 44..63,
  36..61, 60..61, plus the 51..59 gate at 56 sites), and FJ-007's
  bounded immediate writers assign values inside the catalog
  range. Per task rules, equal integers and range consistency are
  not domain proof; no compare against the catalog bound 439/440
  on the global value was found.
- Different-domain proof also not established: the word-load
  consumers comparing 0x8xxx-style codes read the full word,
  while gate/writer evidence concerns the low halfword; that
  split is noted but does not prove the low halfword is outside
  the scene-id namespace.

Nearest actual edges: (1) the proven routine selector with an
unknown consumer; (2) the gated global with catalog-consistent
compare/range constants and classifier/key/property consumers,
but no edge into a proven scene selector. Single missing
dependency: the scene-name routine's consumer (or an equivalent
descriptor/accessor) showing which runtime value feeds its r0,
or a writer/transition provenance tying the gated global's
assignments to catalog scene ids.

## What the gate would mean IF the namespace were the same

Conditional only — not established: ids 51..59 are
RECMODE_SP_OSDOFF_EVF_V (51) and the eight RECMODE_MULTIEXP_*
variants (52..59). If the gated global were in this namespace,
the FJ-006 gate would exclude exactly those multi-exposure /
SP-OSDOFF-EVF_V recording scenes from event-4 dispatch, while
permitting dispatch in RECSTART (5), RECMODE (35), RECMODE_INFO
(60) and every other scene. Even then, that would not prove
which values are shooting in the owner's configuration, nor
physical Fn3 press/release/repeat, claim/release ownership,
stock-action suppression, task ownership, or a qualified hook
point. Those remain UNKNOWN / NOT_RUN.

## Evidence chain

| Edge | Support | Classification |
|---|---|---|
| catalog hash + firmware hash + 440 ids | re-hash + parse | proven (static) |
| five lead strings unique, no aligned literal | full-image occurrence scan | proven (static) |
| five return blocks -> shared tail | decoded MOVW/MOVT + branch | proven (static) |
| entry 0xb70840, cmp chain id 1..439 -> blocks | full-chain decode | proven (static) |
| 438 blocks == catalog names, 0 mismatches | block string vs catalog | proven (static) |
| id 440 MAX string; else NULL | decoded tail of chain | proven (static) |
| contrast ids 61, 203 map correctly | decoded chain + block | proven (static) |
| gate: global-51 unsigned >8 to dispatch | decoded load/sub/cmp/bhi | proven (static) |
| routine consumer / caller arg provenance | 0 BL/literal/materialize found | UNKNOWN |
| global -> scene-name routine or equivalent | 153 call edges, none scene selector | UNKNOWN |
| global in catalog namespace | cmp/range consistency only | not proven |
| global in different domain | word vs halfword split noted | not proven |
| shooting values, physical Fn3, owner | no physical evidence | UNKNOWN / NOT_RUN |

## Records (job directory, bounded metadata only)

- `selector-evidence.tsv` — anchor/chain/consumer/global-edge
  summary metadata for this job (hash recorded below in the
  delivery note to the lead; no proprietary bytes or decompilation
  reproduced).
- Audit scripts are in the project scratch directory
  `fj010-20261219` (own ARM decoder; no Ghidra database change,
  no stock execution, no VM/emulation).

## Still blocked (unchanged)

FJ-009 backup qualification BLOCKED (no qualified reservation /
callback artifact; calibration/restore scope UNKNOWN). Boot
fail-stop BLOCKED per FJ-008 (stock loader continuation despite
error). Placement/boot ownership, native ISP publication, Fn3
physical ownership and actual hardware qualification remain
BLOCKED / NOT_RUN. No SD candidate is approved for the real
camera.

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
flash, boot, payload, firmware execution, VM, install, hooking,
writes, or external contact. Hardware NOT_RUN.
Deployment BLOCKED. Awaiting lead review.
