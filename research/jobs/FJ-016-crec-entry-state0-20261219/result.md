# FJ-016 C_REC state0->4 initialization and mode provenance — result

Status: PARTIAL / CONDITIONAL CHAIN PROVEN, NORMAL ENTRY NOT PROVEN.
Hardware NOT_RUN. Deployment BLOCKED. No self-approval; awaiting lead review.
Read-only static analysis on exact image `analysis-only-stock-ram.bin`,
size 44,969,984, SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(rehashed every probe run). No project/upstream edits, installs, external
contact, VM, SD/device/flash/boot/hardware/settings/hook/patch.
Evidence: `evidence.tsv`, reproducible `probe.py` in this job
(decoder copied from FJ-015 probe, modes appended).

## 1. Concrete power-on chain to group0 state3 (PROVEN conditional)

Fully specified input: current DSC code `0x801e` (event-name string
`COMPLETE`, name routine cmp at 0xb691ec -> string 0xde407c) with
ctx+4 equal to the stored word at ctx+0xa560, group0 state0, mode byte
ctx+0xb1a0 == 3, and not (0xc08710()!=0 and 0xbedae8(12)==0):

1. Group0 reader fallback ev48/state0 (idx624, cbidx115) -> 0x1396098.
2. 0x137755c is the C_POWON (group69) stub: predicate 0x149ecf4 true
   for 0x801e -> ev0 dispatch. (Predicate re-verified: code in
   [0x7000,0xa000) or (code&0xf000)==0xd000, reads word 0x119d998;
   109 BL callers bounded count, generic scene catch-all.)
3. C_POWON ev0 cbidx2 -> 0x13c8914 -> S_POWON (group93) reader
   0x1381948: predicate true -> ev2; S_POWON state0 ev2 cbidx4 ->
   0x14291cc.
4. 0x14291cc calls A_SYS_INIT (group37) reader 0x136ecd0: only code
   0x801e with ctx+4 == word ctx+0xa560 dispatches group37 ev0;
   cbidx2 -> 0x13a4e74 returns -1 unconditionally. Any other code/
   sub-id returns 0 there, and 0x14291cc returns it directly (no 0x36).
5. On -1: helpers 0x14584b8/0x1455b90/0x14a5fb8, return 0x36.
   Result 0x36 meaning: S_POWON/A_SYS_INIT completion sentinel on this
   bounded path, not a mode value.
6. Back in 0x1396098: result==0x36, helper 0x14a7afc, mode byte
   ctx+0xb1a0==3 and not(c08710()!=0 and bedae8(12)==0) -> direct
   write group0 state=3 at 0x139612c, helpers 0x1455bfc,
   0x1455cfc(28), 0x145c4a4(0), then S_REC reader 0x1381a1c with the
   same live event (result discarded), return 0x36.

Contrast: mode==3 with c08710()!=0 and bedae8(12)==0 writes group0
state=2 at 0x13960f0 and returns 1 (no S_REC call). Other mode bytes
select other group0 states/readers in the same callback (4->state4/
0x137c91c, 5/6->state5/0x1383314, 8->state7, 9->state9, 12->state11,
13->state8, 2->state1, 14/15->...), so ctx+0xb1a0 is a top-level mode
selector; value 3 is the branch that owns C_REC via group0 state3
(FJ-015) and calls S_REC. Who writes mode byte=3, and whether the
COMPLETE event above is the normal power-on producer sequence, is
NOT proven here. Boot snapshot state is not live evidence.

## 2. C_REC state0->4 via ev193 (PROVEN conditional, default branch)

Next predicate-true live event while group0 state3 (guard 0x14a4c98
nonzero, FJ-015) enters C_REC reader 0x13775b4. Code 0x801e is not
intercepted by earlier reader70 cases (bounded movw cmp list:
intercepted predicate-range codes include 0x800f->ev192, 0x803b,
0x8081-0x8089, 0x80a3, 0x9007/0x9008/0x901d/0x9030/0x9031/0x9039;
0x801e absent), so tail 0x1379f6c predicate true stores ev193 and
dispatches group70. State0 row reproduced: idx7334, entry 0x187ddcc,
raw word 0x00010302, cbidx770 -> 0x13eca74, second=1 (cb2[1]=0, no
second callback / dispatcher state write). No state32 required.

Callback 0x13eca74 fully decoded:
- r4 = 0x1381a1c() (S_REC reader, group94 cols1; predicate branch
  compares ctx+4 against stored words ctx+0xa56c.. -> ev59..95,
  nested scene readers).
- If byte 0x112f560+0x50b==1 and byte +0x86==0 and r4==3:
  C_REC state=37, helpers, ctx+0xb4f8=0, return 3.
- Else if r4==3, in order: ctx+0xb495==4 -> state=1, return
  0x1381a1c() again; ctx+0xb4d6==1 -> state=2, return 3;
  ctx+0xb495==5 -> no state write (return 3, or helper+return 1 if
  ctx+0xbaa1==1); 0xc08710()!=0 and byte 0x112f560+0x4e0==1 ->
  state=3, return 3.
- Default fallthrough (none of the above): direct write C_REC
  state=4 at 0x13ecc80 (ctx+0xf48f==1) or 0x13eccdc (otherwise;
extra helper 0x147d9b0 first), same helper set
  (0xc01910/0x146ca54/0x1472090/0x1465b78/0xbed620/0x1466dd8/
  0x14a8d98/0xbfbfb0/0xbf9280), ctx+0xb4f8=0, return 3.
  State4 is therefore the default init state on this path, not a
  special-flag branch.
- r4==57: property 0xb52064() in a bounded value list -> state=27,
  return 57; otherwise return 57 no write. r4==175: helpers, return
  175. Other r4: return r4, no state write.

Boundary: r4==3 producer sub-id is not fully pinned. For code
0x801e, S_REC ev59 (ctx+4 == word ctx+0xa56c) nested reader
0x136ef3c -> A_SYS_WRITE_RTC group40 ev2 cbidx0 null -> return 0,
not 3. Other S_REC ev60..95 nested readers (e.g. 0x136bf88,
0x136c774, 0x136d678) are scene readers whose predicate-tail
callbacks can return 3 like C_REC ev193, but the exact ctx+4 value /
event sequence at normal entry was not proven in bounded scope.
Helpers after the state write were not shown to clobber C_REC state
in the decoded slice; full side effects UNKNOWN.

## 3. FUNC3_SET no-action guard (NOT PROVEN)

- Fn dispatcher 0x1477d28: action=0xbedc2c(slot byte), jump table
  0..63 at 0x1477d5c; many actions take default 0x1478ad8, which
  still calls guard 0x147515c(selector), helpers 0x1465b78/
  0x14a2bd4 or 0x14ad934/0x14ad610, returns 0 or 3. Not a pure no-op.
- Special actions 11 and 49..51 (0x145c1cc(24,4)==1): B BREAK
  handler stores slot via 0x145c224 and returns 1 without dispatch;
  A ON handler also calls 0x145c1cc/0x145c224. Guard/helpers still run.
- A/B clear ctx flags 0xb4e3..0xb4eb and run property/flag gates
  regardless of assignment; DSC4 forwarding transport and other
  tasks are separate and not excluded (FJ-014/FJ-015).
- String `ORD_FUNC_OPTION_NONE` exists at 0xdd432c, but no exact-
  model value mapping to a FUNC3_SET action was found in bounded
  search (catalog hit was another model). A documented no-action
  option avoiding stock side effects for ON/BREAK is therefore a
  hypothesis only, not a compatibility guard, and not authorization
  to change settings or hook.

## Verdict / single next dependency

PROVEN: concrete COMPLETE(0x801e)+sub-id chain group0 state0->3 via
C_POWON/S_POWON/A_SYS_INIT returning 0x36 under mode byte 3;
state2 contrast; C_REC ev193/state0 descriptor and callback;
state4 as default r4==3 fallthrough with alternate states;
no state32 requirement on this path.
UNKNOWN: normal producer sequence (mode byte writer, COMPLETE
ctx+4 values/order, S_REC result==3 sub-id, guard/flag defaults at
real power-on/shooting entry), physical ingress, exclusive claim/
stock suppression, FUNC3_SET no-op value.
Single next dependency: producer evidence for the normal sequence —
who writes ctx+0xb1a0=3 and sends COMPLETE with which ctx+4 values
such that S_REC returns 3 into C_REC ev193, or equivalent runtime/
init-owner evidence. Without it, invocation is conditional-static,
not normal-state proven.

## Baselines unchanged

- `standalone/x100f_native_recipe_scene.c` b99c69b7cd37915d907f61784ecc4e39ec1696dc063f2d81ca2f1a034aac7c88
- `standalone/x100f_native_recipe_scene.h` 6d5aff40224bdcc762635959560e59539ed0987f4ca2e1e63bfbe132a69b3a32
- `standalone/x100f_native_lease_lifecycle.h` 13bc03b42fe83d15b81a4c38a02a8cafd61d3c74d1b658e06ca04151f7718a78
- `local-vault/host-extended-107.zqf` 3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028
- `docs/STATUS.md` 413467515ca1f18478e52f47f60a8d00eaada917a0ebe0c574e0f834be8ea354
- Upstream HEAD d2310b0f505337023f3e41883c2ecd9c15c56337, clean.

Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes.
Awaiting lead review; no self-approval.
