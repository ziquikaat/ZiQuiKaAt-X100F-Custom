# X100F 2.12 Film policy packed scratch and nested gate (MSI, 2026-12-18)

Continues X100F-MENU-VISIBILITY-20261218-RESUME at its first unexecuted
Film policy gate. No camera transport, SD, DCIM, USB, firmware modification,
boot artifact or display adapter. All experiments below are pinned stock
instructions executed offline on MSI in Unicorn with synthetic BSS and stack.
No upstream or recipe-library rebuild.

## Preservation
MSI checkout and previous evidence/hash verified. New pre-edit checkpoint
C:/Projects/ZiQuiKaAt-FujiOS-checkpoints/film-policy-pre-edit-20261218-120416:
332 byte-verified project files before modifications, including previous
audit and evidence. Exact DAT, decoded image, 107 ZQF2 and original packer
hashes matched. Previous originals checked before appending STATUS.
New source tools/x100f_film_policy_audit.py, unit tests
tests/test_x100f_film_policy_audit.py. No production C scene changes.

## Packed scratch classification
The Film branch passes a fixed shared BSS buffer, not caller stack.
Stock producer: 817 ARM instructions, 131 direct call sites / 15 targets,
114 distinct offset/width store locations, 122-byte write extent, 117
distinct written bytes (holes are not extra values). Caller overwrites the
Film candidate byte after collecting stock state. The next stock matrix
wrapper reads only four bytes (independently observed exact read trace)
and calls a bounded table evaluator. This is a compatibility/coercion
matrix, NOT an LCD/EVF renderer or a color/ISP publication API.
Ownership, synchronization and lifetime of the shared buffer in a real
UI task are NOT established; do not bind or allocate at that address.

## Exact table / producer execution
- 6,912/6,912 independent stock wrapper/evaluator cases: 27 combinations
  of three condition-byte classes x all 256 candidate bytes. Compare
  against independent read-only table oracle, no callback stubs, no
  non-stack writes, exact four input reads, 82 candidate substitutions,
  max 233 instructions. These are case counts, not 82 unique recipes.
- 324/324 integrated stock policy prefixes: four synthetic packed-mode
  bytes x three other context bytes x three stock Film shadow bytes x
  nine exact shortcut row values. Actual producer, stock getters,
  converters, matrix wrapper, evaluator, and intermediate status compare
  executed; zero callbacks stubbed. Stop before subsequent mode policy.
  120 status-2 intermediate cases, not final visibility. Max 10,669
  instructions, max 115 packed writes including candidate override.
  Exact static footprint + converter flag/stack only;
  full packed-page canary; both original converted Film byte and
  subsequent candidate override independently verified. The synthetic
  active Film byte unchanged. Property getter dispatcher is a bounded
  read-only stock region; unexpected execution or write fails the audit.
- A separate coverage grid of 324 tail cases uses 8 previously identified
  numeric mode IDs plus 0 as negative control, two packed modes x two
  context bytes x nine rows. Real mode-policy lookup and saturating count
  (up to two) run. 90 actual status-3 returns, 60 actual status-2 returns,
  174 reach recursive menu-item query. All expected, zero callback stubs.
  Do not sum prefix and tail grids as independent counts (some overlap).
  No successful/visible status-0 return claimed. Mode IDs are synthetic,
  not proof of real shooting-state legality.
- Extended the SAME 174 nested-gate cases: actual recursive property/item
  request 6/24 leads to Film query 470/20 and reaches common next inner
  gate; bounded two observed nested entries, only stack + converter flag
  writes, scratch unchanged in extension. Stop BEFORE inner gate.
  Max 697 instructions in nested extension; 11,145 combined prefix/tail
  instructions. Do NOT double count 174 as new independent cases.
- Intermediate independent oracle initially assumed the two stock
  packed-mode helpers shared one mapping. Actual counterexample showed
  distinct jump-table behavior; corrected against exact stock tables,
  then ran final tests successfully. Stock image unchanged.

## Next blocker
The nested Film aggregate eligibility routine is the first unexecuted
gate (INNER_GATE in audit). Static local analysis identifies multiple
stock packed-producer calls and additional matrix/policy evaluators there.
Qualify those calls, shared scratch lifetime and any subsequent special
menu state path before trusting a successful row visibility result.
Do not route a stock substitution to apply another recipe. The previous
648 orchestration cases remain based on modeled row policy, not a
complete integrated actual policy. Real Fn3 press, renderer/input
ownership, close/restore, native SD lease, memory placement and live ISP
still need independent evidence.

## Verification
16 new firmware-independent test groups. Final combined regression
258/258 Python + 3/3 packer, then exact audit exit 0 on MSI.
Private aggregate film-policy-full-20261218-04.json; derived result
docs/evidence/film-policy-20261218-resume/result.json. Use same exact-model
CLI inputs as prior menu audit, module tools.x100f_film_policy_audit,
new unique private --out. No raw private stock code/backup in this report.
Deployment BLOCKED; no actual JPEG. Separate owner consent and verified
safe boot/stock return remain mandatory before hardware acceptance.
