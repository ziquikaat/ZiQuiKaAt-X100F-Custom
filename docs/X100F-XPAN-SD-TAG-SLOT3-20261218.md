# X100F 2.12 — SD event tag / slot-3 state-machine audit
Date: 2026-12-18 (MSI, read-only static scope). Supersedes no hardware gate.

## Scope and evidence
- 41 successful function observations in eight Ghidra read-only jobs (observations, not unique functions); 21 body/CFG rechecks in three additional jobs. All jobs discarded program edits. 15 private normalized feature artifacts and their producing scripts were byte-hashed.
- Selected eight-file project checkpoint verified before document-only edits. Recipe scene, SD bridge, packer, 107-recipe pack, analysis image, and original firmware remain byte-identical.
- The earlier queue-copy audit remains the baseline; no existing functional regression was rerun.

## Qualified static findings
1. Receiver 0xce7c24 initializes the local queue-0x4a receive record at 0x119540c. The local flag branches into slot-0 dispatch; this is task state, not independent card-mount proof. Slot-0 uses stride 2, current state 0x1130394 and event halfword 0x11b6d28. Six static event/state cells were mapped.
2. The exact tag 0x16eb is materialized in all three logical callback paths. The callbacks submit a four-byte local value 0/1/2 via the same queue submit function, followed by the same notification call. The corrected abstract dataflow includes stack writeback; the earlier contiguous-insn decode did not cover the later receive comparison, so this was independently checked by bounded ARM-word scan and exact function CFG. These values are logical callback classes, not proof of physical card state.
3. The receive tag comparison at 0xce79bc leads to the slot-3 event-1 state-machine route. Slot-3 has stride 4, current state at 0x113039a, event halfword at 0x11b6d2e, and eight static cells for the qualified events 0 and 1. Initialization reaches the previously identified registration parent. Event 1 has distinct action paths for state 1 and state 2; state 0 has no action in the pinned table. Branches can store state 2 or 3 and update the local task flag.
4. IMPORTANT downgrade: the state-1 action directly calls a helper that itself calls the original logical-A callback. Consequently tag 0x16eb/value 0 may be re-posted in the task flow instead of arising from a new physical SD insertion. Neither callback delivery, registration, state 3, nor local flag alone is proof of a mounted, safely readable A: volume.
5. Another dependency of the slot-3 action reaches two filesystem-adjacent wrapper entries, with primary table slots +0x2c and +0x30 resolved statically to 0x956a60 and 0x956a74. Both five-instruction wrappers reach the same 93-instruction backend at 0x9564d0. Exact mount meaning and lifetime are still unknown. A candidate string was not qualified as a volume path; no path was inferred from it.
6. The installed hook has dependencies that include lock/unlock and a flush-related call chain; no no-retention or asynchronous lifetime guarantee is established.

## Safety gates (all remain closed)
Static-only PASS, NOT camera acceptance. No executable payload, boot key, SD write, USB transaction, firmware flash, camera instruction or C1-C7 write. No harness, emulator or substitute UI created. No live-preview or JPEG acceptance claimed. Preserve the original no-flash/stock-boot requirement, direct Fn3 workflow, 107 recipes (max 255), and no C1-C7 overwrite.

## Next focused gate
Discriminate actual volume-ready/mount lifetime from synthetic task notifications, using the statically resolved common backend and its callers. Identify a verified mounted-volume path and a read-only file-open/close contract, including errors and removal. Do not bind the recipe scene to a callback tag or consider production ready before exact-model runtime evidence, a safe reversible SD/RAM entry and separately approved hardware acceptance. Prior private data remains on MSI.
