# FJ-015 C_REC state/claim path — result

Status: PARTIAL / BOUNDARY. Hardware NOT_RUN. Deployment BLOCKED.
No self-approval; awaiting lead review. Read-only static analysis on exact
image `analysis-only-stock-ram.bin`, size 44,969,984, SHA-256
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(rehashed every probe run). No project/upstream edits, installs, external
contact, VM, SD/device/flash/boot/hardware. FJ-014 original preserved;
arithmetic correction in `corrected-analysis.md`, rows in `evidence.tsv`,
reproducible `probe.py` in this job.

## 1. Correction (PROVEN)

`0x13673bc` raw `0xe0231293` = `mla r3, r3, r2, r1`;
`index=(cols*ev+state)&0xffff`. FJ-014 decoder mask omitted bit21.
State-offset-writer blocker retired; no-state probe rows invalid.
Formula tests: group0 ev48/state3 idx627 cbidx118 -> 0x139650c;
C_REC ev38/39/40 state4 -> A 0x13d5224 / repeat 0x13d6850 / B 0x13d6c84,
state0/3 null, state5 different targets, all second=1, cb2[1]=0
(no second callback, no dispatcher state write on these rows).

## 2. DSC4 group0 route (PROVEN conditional)

Group0 reader `0x136752c` is a cmp chain on current DSC word `0x119d998`
with phase halfword ctx+8. No cmp matches DSC4 (special codes/ranges and
0x80xx/0xa0xx constants only), so live DSC4 falls through to the tail:
- Special branch 0x1368114: if `0x14a8ae8()==1` and byte ctx+0xb1a0 in
  4..6, ev47 is dispatched instead (labelled special, not normal route).
- Otherwise fallback 0x1368160: ev48, group0 dispatcher. Result stored
  and returned by reader; `0x1368190` returns it; UI loop at 0x13948e0
  calls and loops without using r0 (bounded slice) — return value alone
  is not an exclusive-claim channel.
- Earlier filter/clear modes (FJ-014) can still consume/clear the event
  before group0; normal live DSC4 keeps phase intact.

Ev48/state3 callback 0x139650c (actual fallback, not ev4/mode6 example):
- Guard `0x14a4c98` at 0x1396518: predicate over property 191 via
  0xb510b8, property-12 check 0xbedae8, mode byte ctx+0xb1a0 (cmp 3)
  and further state bytes; returns boolean in r4. Guard==0 => callback
  returns 0, C_REC reader not entered.
- Guard!=0: pre-call helper `0x1456edc` (returns early if mode byte==12;
  conditional checks on current DSC/special codes; no event/phase write
  in decoded slice), then C_REC reader `0x13775b4` at 0x139652c with the
  same live DSC4+phase context.
- Result r4: `0x14a24e8` post-call; r4!=0x36 returned directly.
  r4==0x36: mode byte ctx+0xb1a0==3 => helper calls, return 0x36;
  ==4 => writes group0 state=4 (`0x1b56060`), calls, return 0x36;
  other values take further branches (0x139659c...).
- Contrast non-shooting/other group0 state: ev48/state0 cbidx115
  0x1396098 calls a different reader 0x137755c, and on result 0x36 with
  mode byte==3 writes group0 state 2 or 3. Group0 state therefore
  selects which scene reader owns the fallback event; state3 is the
  C_REC-owning row only under guard!=0. Which group0 state is normal
  shooting, and who sets it, is not proven here.

## 3. C_REC state4 predicate/reachability (PARTIAL)

- State array `0x1b56060+g*2`; C_REC state at +140. Image snapshot bytes
  are zero (not runtime init evidence).
- Descriptor transitions: scanning ev0..120 x state0..37, the only
  negative-second entries are state32->4: ev0/ev4 cbidx22 0x13c9208,
  ev28/ev30 cbidx188 0x13d0958, second=-4. Dispatcher writes state4
  after the callback (also on null-callback path). No descriptor
  transition into state32 or any other state in that bounded range.
- Reader70 producers: ev0=DSC7 ON, ev4=DSC8 ON, ev28=DSC1/59 ON,
  ev30=DSC9 ON (phase0; BREAK gives ev+1). So a concrete conditional
  chain exists: C_REC state32 + one of those ON events through reader70
  => callback runs => state:=4; then DSC4 ON/REPEAT/BREAK in state4 =>
  A/repeat/B. Entry into state32 itself is the remaining edge: direct
  state-array writes exist (e.g. A handler result4/action47 writes
  C_REC state=32 at 0x13d5694; 4064 movpair sites materialize the state
  array base, not enumerated), but initial/normal-shooting entry to
  state32 or state4 is UNKNOWN. Do not assume state4 is normal state.
- Adjacent states: state5 has its own A/repeat/B-like targets
  (0x13d57cc/0x13d6940/0x13d6f54); state0/3 rows are null (dispatcher
  returns 0, second=1 => no state write). Exit from state4 via Fn3 rows:
  none by dispatcher; A can write state32 on dispatcher-result4 +
  action47 (see below), other exits not enumerated.

## 4. A / repeat / B return and claim boundary (characterized, not proven claim)

- Repeat 0x13d6850 (state4, DSC4 REPEAT): prop 0x1bd==1 or flag
  0x1076bac+0xe26==1 => return 0. DSC51..59 branch is a different
  stock path. DSC4 branch 0x13d6908: calls classifier 0xb533bc(4),
  discards result, returns 0. Repeat does NOT invoke Fn dispatch or a
  stock Fn action in this handler; distinct from ON/BREAK.
- A 0x13d5224 (ON) and B 0x13d6c84 (BREAK): both gate on DSC51..59,
  properties/flags, assignment slot2/classifier (FJ-013), then call Fn
  dispatcher 0x1477d28 selector4 (A at 0x13d5630, B at 0x13d6e7c).
  Dispatcher result mapping in both: 1=>return 0; 2=>return -1;
  3=>call 0x1381a1c, return its result; 4=>action-dependent branch
  (A: action47 writes C_REC state32, return -1). Early gate failures
  return 0 or 1 (e.g. B assignment-present path returns 1 at 0x13d6d14
  without dispatch). Stock action therefore runs inside A/B via the
  dispatcher when gates pass; phase pass-through is by separate
  ON/REPEAT/BREAK handlers, not a phase argument to the dispatcher.
- Caller chain: dispatcher returns callback result -> reader70 returns
  it -> group0 callback returns it unless 0x36 special handling ->
  group0 dispatcher/reader/`0x1368190` return it -> UI loop discards
  it on the bounded path. No conditional exclusive claim or legitimate
  interception boundary avoiding stock duplicates is proven: return
  codes are not consumed as claim, and processing outside these
  callbacks (other group0 callbacks, forwarding transport, other
  tasks) is not excluded. Characterize only; no patch asserted.

## Verdict per edge / single next dependency

PROVEN: MLA correction + formula rows; DSC4 group0 fallback ev48
conditional route + guard/pre-call/C_REC entry; C_REC state4
ON/REPEAT/BREAK dispatch; repeat no-dispatch return 0; state32->4
descriptor transitions; no second callback on state4 rows.
UNKNOWN: normal-shooting group0 state and C_REC state (entry/init to
state32/state4), physical producer, exclusive claim/stock suppression.
Single next dependency: prove who writes C_REC state (0x1b56060+140)
to 32/4 on normal shooting entry (bounded writer search with offset
140), or equivalent init/mode-owner evidence. Without it, invocation
is conditional-static, not normal-state proven.

## Baselines unchanged

- `standalone/x100f_native_recipe_scene.c` b99c69b7...aac7c88
- `standalone/x100f_native_recipe_scene.h` 6d5aff40...3a32
- `standalone/x100f_native_lease_lifecycle.h` 13bc03b4...a78
- `local-vault/host-extended-107.zqf` 3a6fba4b...8028
- `docs/STATUS.md` 41346751...354 (full hashes in evidence.tsv)
- Upstream HEAD d2310b0f505337023f3e41883c2ecd9c15c56337, clean.

Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes.
Awaiting lead review; no self-approval.
