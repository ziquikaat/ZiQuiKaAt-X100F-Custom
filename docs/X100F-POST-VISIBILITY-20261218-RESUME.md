# X100F 2.12 - post-visibility caller and notification copy (MSI, 2026-12-18)

## Resume identity and result
Continued the exact native visibility checkpoint, not the modeled row policy.
All input hashes in the handoff matched the MSI checkout before editing;
286 project + 3 standalone regressions passed. Pre-edit checkpoint saved
and verified 352 source files:
C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\post-visibility-pre-edit-20261218-135745.
No changes to the original 107 recipes, packer, upstream, DAT, decoded image,
camera or SD. No boot, flash, USB, deployable binary or real JPEG.

New independent audit tools/x100f_post_visibility_audit.py subclasses the
existing NativeArena. After a full actual visibility run, continues in the
same arena from the actual return PC with existing registers/stack/state,
not a synthetic post result. Exact RX and bounded code/write/read guards.
No new callbacks stubbed. Six prior pre-open stubs and modeled snapshot
copy in mailbox preparation remain documented.

## Complete 72-context replay
Same previously qualified 72 contexts, not a new independent set of
visibility contexts; the six representative runs overlap this grid.
- 20/20 all-hidden: actual root caller clears the temporary root-open flag
  (one byte), returns zero to stock wrapper. Root frame unwinds 32 bytes;
  no notification or next dispatch invoked. No other non-stack mutation.
- 52/52 selectable: actual stock notification dispatch, gate and native
  context-copy wrapper execute; exact copy from 0x112f560 to 0x112fa84,
  0x524 = 1,316 bytes (adjacent non-overlapping ranges). Actual native copy
  returns with balanced stack, exact full destination write coverage,
  readback equals source, full synthetic BSS replay of observed writes.
  No root mutation, no guessed response. 329 word writes in each copy.
- All 52 continue to stop **before** byte read at PC 0xc03688, effective
  address 0x11ac3e1 (base 0x119d998 + offset 0xea49).
  No unqualified byte read or following side effect executed.
  Candidate static scan of immediate-offset references found 4 adjacent
  byte reads and 1 adjacent byte write in the initialized code regions;
  nearby MOVW/MOVT pairs match the same base. Read sites 0xc0356c,
  0xc03688, 0x14ba0ac, 0x14ba38c; candidate writer 0xc035a8.
  This is candidate xref evidence, not a full CFG/ownership proof.
  Exact meaning, domain, runtime owner and serialization remain unknown.
- Maximum 1,379 post-prefix instructions; 4,096 cap. Replay compared every
  synthetic BSS byte and root canary. Actual notification return and next
  dispatcher/renderer entry remain NOT RUN; do not call it renderer PASS.

## Verification and next step
Final project regression 294/294 + 3/3 packer; eight new pure guards.
Evidence docs/evidence/post-visibility-20261218-resume/result.json.
Private result post-visibility-20261218-grid.json. Previous representative
results -01/-02/-03/-04 cover progressive stop boundaries and overlap
the final grid; no extra totals claimed. Verify via the new audit CLI
using identical pinned private inputs/deps and an exclusive new output,
with --grid. All 352 original checkpoint files unchanged before STATUS
append. Original pack and exact stock hashes unchanged.

Next qualify actual owner byte 0x11ac3e1: statically distinguish
read/write contexts and domain before invoking downstream notification
side-effect calls. Continue bounded actual code without forced returns.
Determine next dispatcher/renderer and stack/lifecycle, then independent
native input/render/SD/ISP/rollback. Actual Fn3 physical event, display,
preview, direct apply and JPEG remain unqualified. Deployment BLOCKED.

