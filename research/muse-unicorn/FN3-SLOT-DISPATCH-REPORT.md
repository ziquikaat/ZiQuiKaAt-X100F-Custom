# FN3_SLOT_SCOPED_DISPATCH — host routing-boundary proof

Verdict: `FN3_SLOT_SCOPED_DISPATCH_HOST_PASS` (routing boundary only).
Supersedes Muse's premature `..._BLOCKED_no_proven_slot_gate` reply of
2026-12-23 12:15 +07, which was sent before any audit ran.

Run: `python3 -B verify_fn3_slot_dispatch.py` (Unicorn from
`~/workspace/fujios-fj086/deps`). Image pinned by SHA-256
`bfbdda4c…564358`. Evidence: `fn3-slot-dispatch-results.json`.

## Slot-specific discriminator (static, whole-image direct-BL scan)

- 28 direct ARM `BL 0x1477D28` (resolver) sites; slot immediate at BL-4
  extracted for each. Exactly two carry slot 4: `0x13D5630`, `0x13D6E7C`
  (`mov r0,#4` at `0x13D562C`/`0x13D6E78`). Every other action/slot pair
  uses distinct PCs, so patching only these two BLs cannot capture them.
- Containing handlers `0x13D5224`/`0x13D6C84` are scenario-table entries
  `0x188E15C`/`0x188E1BC`. Which candidate is the eligible Live View
  context is NOT proven; both are gated identically below.
- Candidate 1 predecessor (real stock code in Unicorn): `B533BC(4)=2`,
  converter `B524D8(0x18,2,0,1)` stores byte `2` at `0x11A8E84`, gate
  `145DDF8` (fixture return), then `BL resolver` with `r0=4`.
  Gate=0 stops at `0x13D5620`, resolver never reached (ineligible negative).
- Candidate 2: gate then `BL resolver(4)`; slot byte preset to 2 as a
  labelled fixture — its producer is NOT proven.
- Byte 2 → `BEDBB0(2)=0x1D0` (FUNC3_SET); `BEDC2C(2)` = assignment getter.
- Stock route replay: `resolver(4)`, assignment 09 (getter fixture),
  `147515C/14AD934` fixture 0 → mapper `14AD610` → `14AD754 mov r0,#0x0D`
  → boundary `14A93C4` with `r0=0x0D`. Mapper callers (whole-image BL
  scan): only `14782D8/1478738/1478B18`, all inside resolver — no I.Q.
  Film path reaches the mux sites or mapper directly.

## Emulator-only mux (machine code, lab region 0x2400000, not resident)

Stub SHA-256 in results JSON. Logic: `r0==4` AND slot byte `==2` AND
`BEDC2C(2)==9` → private non-rendering endpoint (marker=1, return `r0=3`,
the resolver's handled value, to original continuation
`0x13D5634`/`0x13D6E80`). Otherwise original `r0` restored and branch to
stock resolver `0x1477D28`; no global table mutation. Mapper is not
called by the mux (it posts the stock menu request).

Results: both candidates positive (marker 1, r0=3, continuation reached);
assignment 08 → stock resolver r0=4, marker 0; slots 2/3/5 → stock
resolver with r0 preserved, marker 0; gate 0 → resolver unreached.
Non-stack writes positive cand1: converter error byte `0xFAE7CC=0`,
slot byte `0x11A8E84=2`, lab marker. No other writes.

## Not proven

Physical Fn3 key; Live View identity of either candidate; candidate-2
byte producer; renderer/viewport/framebuffer; recipe selection/session
events; resident placement; camera/JPEG. No firmware/SD/flash/self-merge.
Next: lead binds session events/UI on this dispatch boundary.
