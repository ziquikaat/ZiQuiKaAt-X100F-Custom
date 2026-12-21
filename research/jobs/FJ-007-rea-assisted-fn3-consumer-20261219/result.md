# FJ-007 result — REA-assisted Fn3 consumer / scene-state provenance (read-only)

Status: bounded static investigation complete; awaiting lead review.
No self-approval. Hardware NOT_RUN. Deployment BLOCKED.

Verdict: **PARTIAL / BLOCKED.** REA native execution is
**NOT_SUPPORTED / NOT_RUN** on the authorized MSI environment for this
target, so nothing was installed. Using REA's documented evidence-led
workflow with the existing Ghidra installation and decoded static
reference analysis instead, the 805-entry sorted code-pointer list is
now classified as one member of a large family of identical sorted
function-address runs — metadata/index-like, not established dispatch
or scene registration. A distinct new edge was followed into the
writers of the exact event-4 scene-state word: no immediate writer in
the bounded decoded set assigns the excluded 0x33..0x3b range, so the
producer of that range, and shooting-scene selection, remain UNKNOWN.

Exact analysis image SHA-256:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 bytes; re-hashed read-only in this job). Private
addresses, bytes and decompilation stay in the job-local records
listed below; this report contains hashes and edge classifications.

## REA tool gate (checked first)

Official docs read 2026-12-19: installation, CLI, raw-binary and
Windows Ghidra P0 guides at `github.com/morluto/rea` (repository
main). Main is not the published release; the published package was
checked separately by public registry metadata only.

- Published `rea-agents` latest: **7.2.0**, integrity
  `sha512-cI5q3PhNHIhvpKtY3tqkIDcdfo79S2gcM3xtzzkkz1YYqEyfk7uvu20niLCqvMqyS4Eel03cEfxzg3xj8Ku4pg==`,
  engines `^22.23.4 || ^24.22.1 || >=26.12.1`.
- MSI host: Windows NT 10.0.26300 x64, Node **v24.19.0**, npm
  11.17.0, Microsoft OpenJDK **25.0.3** (64-bit), existing Ghidra
  **12.2** PUBLIC.
- Gate failures, either of which blocks legitimate native use here:
  1. Node 24.19.0 is below the published package's `^24.22.1`
     engine floor (main docs state the same Node floor).
  2. Windows Ghidra P0 admission is limited to native PE, DOS MZ
     and explicitly selected raw NMOS 6502 images. Other raw CPU
     families, including raw ARM, remain outside the Windows
     boundary; Hopper/IDA refuse raw targets. Ghidra 12.2 + JDK 25
     satisfy the backend version requirement, but that does not
     admit a raw ARM target on Windows.
- No wrapping of the raw ARM image as mislabeled PE/ELF, no
  migration/rebase, no cloud, no credentials, no unreviewed install
  scripts, no WSL/new environment. **REA was not installed and did
  not execute.** `REA_NATIVE: NOT_SUPPORTED / NOT_RUN`.
- Fallback per task: REA documented evidence-led workflow
  (explicit subject identity, bounded observations, provenance,
  limitations, unknowns kept distinct) applied with existing
  Ghidra 12.2 headless `-readOnly -noanalysis` on the existing
  project (changes discarded, database not modified) plus decoded
  static reference/value-flow scripts kept in this job directory.

## New research 1 — classify the 805-entry sorted list

Not a repeat of FJ-006 counts; this classifies the surrounding
structure and the pointer-dense region referring to the list end.

- In the surrounding data region there are **134 sorted
  strictly-increasing code-pointer runs of >=20 entries, 8,089
  entries total, all distinct**. The 805-entry list is the largest
  in that region but structurally identical to its peers: zero-word
  separators before/after (most peer separators are 2, 4 or 8 zero
  words), entries overwhelmingly at function-prologue shape
  (797/805 push-lr; peer runs show the same profile, e.g. 145/149
  and 64/66). Peer runs cover unrelated code ranges across the
  whole image, including a 1,464-entry analogue elsewhere. A
  scene-registration table would not explain identical sorted runs
  for every code region; a function-address index/metadata family
  does. This remains a classification, not a proven symbol/debug
  format identification.
- The pointer-dense region referring to the list end consists of
  **23 arrays of >=8 consecutive region-pointer slots (1,032 slots)**,
  typically interrupted by a single code-pointer word. Classifying
  every slot target against sorted-run boundaries: **0 targets are
  a sorted-run base**; 120 point exactly at a >=20-run end, 201 at
  the end of a shorter sorted sequence, 441 at a zero word, 270
  other data. The slot referencing the 805 list end is index 15 of
  a 101-slot array and is therefore one instance of a repeated
  end/zero-target pattern, not a unique descriptor for this list.
  No base+end descriptor pair, count field, or index array for the
  805 list was found in that structure.
- Ghidra cross-check: the existing analysis database holds **no
  references** to the list base, list end, the referencing slot, or
  the pointer-array bases — but it also holds no references to a
  known-role Fn descriptor or to the logical dispatcher, and no
  functions at those addresses. The database is sparse
  (`-noanalysis`); absence there is not evidence of absence in the
  image and was not used as such. Contrast with a known-role
  dispatch structure: the handler return switch is consumed by a
  decoded indexed branch instruction at the site itself. The 805
  list has no decoded consumer instruction, base materialization,
  or descriptor under the encodings searched in FJ-006/FJ-007.
- Conclusion: table consumer / registration semantics are **not**
  established; the weight of structure is against treating the
  list as scene dispatch. Alternate hypotheses kept open: runtime
  function-address index for diagnostics/backtrace, linker-retained
  per-module function lists, or another metadata consumer outside
  the searched encodings/spans. None is proven.

## New research 2 — writers of the exact event-4 scene-state word

Pivot per task, following one distinct concrete edge.

- The event-4 pair (and several sibling handlers) gate on a single
  exact global word: load word, subtract 0x33, unsigned-compare
  against 8. The word is zero-initialized in the image.
- Bounded decoded writer search (materialization of the exact word
  address followed within 64 bytes by an offset-0 store; code spans
  as established): **52 deduplicated writer sites** — 37 halfword
  stores, 11 byte stores, 4 word stores. Immediate values preceding
  the halfword stores form a scene/mode-like enumeration assigned
  mostly inside one large switch-like function and a cluster of
  small functions (values observed include 0,1,2,3,6,7,10,12,14,
  19-29,34,35,36,47,251). **No immediate writer assigns any value
  in 0x33..0x3b.** Word-store immediate provenance was not
  established (preceding immediates are address-like low halves,
  not proven stored values), and one halfword writer's value comes
  from a non-immediate source.
- Reader follow-patterns confirm the word is compared against many
  distinct constants and range bases across the image, consistent
  with a global scene/mode state, but no reader/writer pair found
  here names which values are shooting.
- Therefore: transitions **into** the excluded 0x33..0x3b range are
  not produced by the bounded immediate-writer set. They must come
  from a non-immediate assignment (register/table/function return),
  a writer outside the searched materialization pattern, or the
  range is entered by a mechanism not yet identified. Which
  scene-state values correspond to shooting remains **UNKNOWN**;
  the FJ-006 warning stands — the in-range branch is not evidence
  of a shooting Fn3 route, and no hook point is qualified.

## Evidence chain

| Edge | Support | Classification |
|---|---|---|
| REA published 7.2.0 engines vs MSI Node 24.19.0 | registry metadata + host version read | proven incompatible |
| Windows P0 raw admission = PE / DOS MZ / raw 6502 only | official main docs, raw-binary + P0 guides | proven boundary; raw ARM outside |
| Ghidra 12.2 + JDK 25 on MSI | host read + existing install | backend version OK, target still inadmissible |
| 805 list = 1 of 134 sorted runs, 8,089 distinct entries | decoded structure classification | proven (static) |
| Pointer arrays: 0 run-base targets, repeated end/zero targets | decoded target classification, 1,032 slots | proven (static) |
| List -> scene/event/phase descriptor or consumer | no descriptor/consumer found | UNKNOWN |
| List role = metadata/index-like | peer structure + no consumer | supported classification, format unproven |
| Scene-state word writers (52, bounded pattern) | decoded materialize+store | proven within pattern |
| Immediate writer into 0x33..0x3b | none in bounded set | proven negative within pattern |
| Producer of 0x33..0x3b / shooting values | non-immediate or unsearched writer | UNKNOWN |
| Physical Fn3 press/release/repeat, claim, suppression | no physical evidence | UNKNOWN / NOT_RUN |

## Nearest proved edge and missing dependency

Nearest proved edges: (1) the 805 list is a member of a uniform
sorted function-address run family whose referencing pointer arrays
never target a run base; (2) the exact scene-state word's bounded
immediate writers never assign the excluded range.

Single falsifiable missing dependency: the non-immediate assignment
provenance that writes scene-state values 0x33..0x3b (or an
equivalent scene descriptor naming shooting values), together with
its producer/task context. A distinct remaining source would be
value-flow from the switch-like writer function's callers/argument,
or a descriptor table mapping scene-state values to scene names.
Without it, shooting-scene selection and physical Fn3 ownership
cannot be resolved and no hook is qualified.

## Records (local job directory, metadata/private only)

- `table-classify-private.tsv` SHA-256
  `F918A02303CC2F3D62C99BC7B27F24E845A6504A9FCEA269C705148658E32FE7`
- `ptr-region-private.tsv` SHA-256
  `4AFDE57113786842646B7D691E3204977845CBE0674166E1B53F3A79BD066FB0`
- `state-writers-private.tsv` SHA-256
  `DD993276F5AFD3005C1743B4E4AA7C5E3755623F57B87CD69C483167D2B018C8`
- `state-writers2-private.tsv` SHA-256
  `11E7DDE1DF4ACC6D4AF7CB6E26AE5B5724EE0A57CDCE7D1B4FBF52A053B3DF99`
- `ghidra-refs-private.tsv` SHA-256
  `982B5673AE892821F8484C97240C926E2F88AE038BE6950D69B93EC96F02E1D2`
- Audit scripts and Ghidra log are in the same job directory.
  Ghidra ran headless `-readOnly -noanalysis`; changes discarded.
  No stock code executed; no VM/emulation; REA not installed.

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

No project/upstream/source/pack change. No global install, no
Muse/DCR/Ghidra-database config change, no secrets, uploads,
external contact, hardware, SD, USB, camera, flash, C1-C7 or
payload. Hardware NOT_RUN. Deployment BLOCKED.
0 hardware-qualified recipes. Awaiting lead review.
