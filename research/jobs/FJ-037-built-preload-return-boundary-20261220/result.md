# FJ-037 — built preload return/consumer boundary audit (read-only)

Verdict: **FAIL_STOP_NOT_DEMONSTRATED / PARK** for this exact built baseline.
Label: **THIRD-PARTY XPAN BASELINE REPRODUCTION** — NOT FujiOS, NOT_FOR_SD, not safe, not qualified.
Hardware NOT_RUN; SD NOT_READY; deployment BLOCKED. Awaiting ChatGPT lead review; not self-approved.
FJ-036 BUILD_DELTA_MATCH and FJ-035 original guard-acceptance FAIL retained. No rebuild/patch.

## Method / bounds

- Quarantined `ffboot.bin` (SHA256 `d3fd3cf9…20b5`) and exact stock image
  (SHA256 `0c7cd905…ae5`) read in place, hashes verified before/after.
- Narrow static decode of: helper `0xcc17a8`, stock progress `0xcc0604`,
  site1 fn `0xcc09e8`, site2 fn `0xcc18c0`, nearest caller fn `0xcd2bd0`,
  cache wrapper `0xccd8d4` + inner `0xccd6a0`. Independent encoding checks
  (BL target arithmetic, MOV/MVN/CMP/SUBS/MOVNE exact words) in `probe.py`.
- Targeted aligned-ARM-BL scan, whole image, exact targets only:
  site1 fn single caller `0xcd2ce8`; site2 fn single caller `0xcd2d50`;
  built helper direct BL sites exactly `0xcc0b0c`, `0xcc1904`, `0xcd2d44`.
  Indirect/table/Thumb callers are NOT excluded by this scan.
- Probe: 87 PASS / 0 FAIL (`probe.log`); rows in `evidence.tsv`.
  No proprietary payload bytes in reports; addresses/status/control-flow only.

## Helper status production

- Gate equal (enabled byte `0xf5f9e4` == 1 AND preloaded byte `0x950008` == 1):
  BLX cache-maintenance `0xccd8d4`, then unconditional `mov r0,#0`, return 0.
- Gate mismatch: `mvn r0,#0xfe` = `0xffffff01`, return nonzero. No load/copy,
  no descriptor handling; helper ignores all call arguments.
- Static initial bytes: enabled = 0 in both stock and built images;
  preloaded word built = 1 (plan-edit-5), stock = 0. Gate success therefore
  depends on a runtime enabled-byte producer not audited here; static image
  alone does not prove the gate ever passes or fails on hardware.
- Stock progress contrast: returns 0, `0xffffff01` (enabled != 1),
  `0xffffffe2` (size arg > 0x331), or the inner loader call's nonzero status
  propagated as-is. Helper collapses this to gate-only 0 / `0xffffff01`.
  Helper gate failure is therefore distinguishable from, and narrower than,
  stock demand-loader failure; it reports nothing about load success.

## Site1 — BL `0xcc0b0c` in fn `0xcc09e8`

- Stock BL -> progress; built BL -> helper. Sibling path BL `0xcc0abc`
  still -> progress (not redirected); which path runs depends on an earlier
  call result, not on helper status.
- Return `r0` -> `mov r6,r0` at `0xcc0b10`; `cmp r5,#0` at `0xcc0b14` tests an
  unrelated flag. Common tail (wait-byte loop or cache-wrapper call, prints)
  runs regardless of status; no instruction in the fn checks `r6`.
- `mov r0,r6` at `0xcc0b54`: status 0 or `0xffffff01` is returned unchanged
  to the caller. Propagated, not checked, not terminal inside this fn.

## Site2 — BL `0xcc1904` in fn `0xcc18c0`

- Stock BL -> progress; built BL -> helper. Immediately frame teardown
  `0xcc1908/0xcc190c`, `r0` untouched: helper/progress status returned
  directly, unchecked inside this fn.

## Nearest proven caller — demand dispatch fn `0xcd2bd0`

- Case site1: BL `0xcc09e8` at `0xcd2ce8`, `mov r9,r0`. No immediate check.
- Case slot+site2: BL `0xcc17a8` at `0xcd2d44` — stock raw-section-1 loader,
  but in the built image this pre-existing call site now enters the helper
  directly. `subs r9,r0,#0`; `bne 0xcd2d58` skips the site2 fn on nonzero.
  On zero, BL site2 fn at `0xcd2d50`, `mov r9,r0` (second helper gate call
  via `0xcc1904`, assuming gate bytes unchanged between the two calls).
  This is the one concrete status-gated continuation found: gate failure
  skips section-2 handling, but does not stop the dispatch loop.
- Common tail `0xcd2ea4` for every case, both status values:
  1. Per-id state byte `[r7+id]` := 1 if previously 0 (`strb` at `0xcd2ec4`),
     status-independent, before any error signalling. Consistent with the
     FJ-008 loaded/publication-before-error-callback pattern; the byte's
     exact semantic label remains bounded static evidence.
  2. Busy byte := 0.
  3. `subs r1,r9,#0`; `movne r1,#1`: status checked and collapsed to an
     error boolean. Completion callback `[struct+0x10]` invoked via BLX
     with `r1` = error bool if the callback pointer is nonzero; if zero,
     the error is dropped at this boundary. Callback identity/behaviour
     beyond this call is UNKNOWN (indirect).
  4. Loop returns to demand wait `0xcd2c58`. No retry of the failed id,
     no unmark/rollback, no return-to-stock, no terminal/abort sink in the
     bounded CFG. Continuation-despite-error is the demonstrated behaviour.

## Cache-maintenance `0xccd8d4` return semantics

- Wrapper passes callback `0xccd830` + zeroed arg pair to inner `0xccd6a0`
  and propagates its `r0` unchanged.
- Inner checks status producers `0x56618` / `0x566d8` with `cmp r0,#0` /
  `bne` exit: nonzero is treated as failure by the inner itself and
  propagated out. Callback is invoked twice; its return is discarded both
  times inside the inner.
- Helper discards the wrapper's propagated status entirely
  (`mov r0,#0` unconditional). A meaningful, inner-checked error can
  therefore be silently converted to helper success 0. Real CPU/cache
  effect of the callback sequence remains UNKNOWN; no hardware inference.

## Fail-stop boundary verdict

- Demonstrated: status propagation to nearest caller, one status-gated
  skip (site2), error-boolean conversion, optional completion callback.
- NOT demonstrated: any native fail-stop. On helper gate failure the
  dispatch loop marks the per-id byte, signals error only via optional
  callback, clears busy and continues to the next demand. On cache-status
  failure the helper reports success. This does not remediate FJ-008;
  FJ-019 recovery and FJ-020 transaction/reservation remain independently
  blocked. No recoverability or physical-safety claim is warranted.
- **PARK** this exact branch. Smallest missing edge: a proven terminal/
  abort sink, or unmark/rollback of the per-id byte, dominating the common
  tail on nonzero status — plus qualified recovery before any physical step.

## Preservation / gates

- Artifact, stock, DAT, 107 pack, compact source, STATUS and FujiMod/FujiHack
  pins/clean verified before/after (`probe.log`).
- Negative/consistency fixtures: status 0 and `0xffffff01` common-tail model
  (byte set both times, error bool differs, never terminal); wrong-word
  detection at site1 return.
- No build/retry/patch/output image, SD/camera/USB/flash/NVRAM, VM/emulator,
  install, distribution or production modification.
