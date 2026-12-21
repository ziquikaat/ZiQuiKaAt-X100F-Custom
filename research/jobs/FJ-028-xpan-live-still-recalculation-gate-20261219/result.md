# FJ-028 — XPan-derived live/still recalculation/clear gate

## Verdict

**Coherent live publication chain found (static); still/capture consumption and
film/BASE-change trigger remain UNKNOWN. Not PARKED, not hardware qualified.**
Hardware: **NOT_RUN**. Deployment: **BLOCKED**. No self-approval; await lead review.

Exact stock image rehashed in every probe:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 B, private X100F 2.12). Method: bounded anchor tracing only from the
FJ-027 curve builders and shared stages, own ARM decoder (capstone unavailable,
nothing installed), aligned unconditional BL candidate sites verified against
coherent enclosing code and argument setup. Candidate sites are not
CFG-exhaustive; indirect/table/task paths are not excluded. Private
bytes/disassembly stayed on MSI (job-local probe*.txt).

## Verified chain

1. **Builders.** `lv_curve 0x014DEAF0` has two BL candidate sites:
   `0x014D7F44` (big build) and `0x014EA650` (stage wrapper). `st_curve
   0x014E1388` has one: `0x014D7964` (big build only; no incremental still
   wrapper exists in the wrapper cluster). Both delegate to shared helper
   `0x014E1118`, which reads ctx fields including film ID `ctx+82 (0x52)`,
   `ctx+81/+88/+102/+320`, and calls property getter `0x00CBFD5C`. Live and
   still therefore share curve computation and differ in expansion/destination.
2. **Big build `0x014D7860..0x014D81A4`.** `r0=out` (memset `0x1674` B),
   `r1=ctx` (per-stage enable bytes). Sections inside out: still `out+0xF2`
   (st_curve dst), shared chroma/luma/hue `out+0x2B6`, live `out+0x1338`
   (lv_curve dst). Each stage runs only if its ctx enable byte `==1`, then sets
   a bit in dirty mask `ctx+108` (lv curve = `0x10`). Enable bytes are copied
   into section headers, which is what the stage wrappers later test.
3. **Stage wrappers `0x014EA5D0..0x014EA8E8`.** One wrapper per live stage;
   e.g. lv wrapper `0x014EA638` returns immediately unless `section+3==1`,
   else calls lv_curve and sets mask bit `0x10`. Each wrapper has exactly one
   BL candidate site, all inside the recalc function.
4. **Recalc function `0x01658110..0x01658BDC`** (one BL candidate caller
   `0x01662F38`, in a wrapper gated by flag bytes at `0x1B81C10+2/+13`).
   Two paths over globals ctx `0x1B58524`, out `0x1B58668`, live section
   `0x1B599A0` (= out+0x1338):
   - Full path: prepare ctx (`0x014EA26C`, table `0x19BD5A8`, 60 B entries,
     mode arg 9/10/11 observed) then big build — rebuilds still+shared+live.
   - Incremental path: prepare live section (`0x014EA520`), then all stage
     wrappers — rebuilds enabled live stages in place only.
   Both end with `0x014D859C(out, mask)`.
5. **Publication.** `0x014D859C` calls `0x0152FBA8(mask, out+0x1338)` — only
   the live section pointer is passed. The sink tests mask bits and, per set
   bit, calls a per-stage apply `0x00C404xx(live_section, 0x19E803C)`. This is
   the nearest real consumer: a coherent rebuild → dirty-mask → per-stage
   apply chain for liveview parameters. It is **not** proven to be an ISP
   register write, and frame consumption is not proven.

## Live vs still; stale state

- Live: rebuildable incrementally per stage and published via mask+section.
- Still: built only inside the full build; **no publish/consumer edge for the
  still section was found** in this bounded trace. Capture/JPEG consumption of
  `out+0xF2` is **UNKNOWN**. Do not infer it from the live chain.
- **No mask clear / stale invalidation found** in bounded regions
  (`0x14D0000..0x14F0000`, `0x1650000..0x1670000`): mask bits are only ORR-set.
  A stage whose enable byte stops being 1 is skipped by its wrapper, leaving
  previous section bytes and its mask bit set, so the next publish re-applies
  the stale stage. Full build memsets out and rebuilds enabled stages, which
  is the only observed invalidation. XPan no-match fallback therefore only
  helps if the builder is actually invoked; it is not a clear.
- **Trigger UNKNOWN:** whether film/BASE change, liveview start, or capture
  invokes the recalc function (and which path) is not proven. The gated caller
  wrapper's upstream producer was not traced in this bounded gate.

## Relation to XPan BASE and the 107 recipes

The XPan hooks sit exactly on these builders, so a BASE-only entry would flow
through this same rebuild/publish chain **when stock recalculation runs** —
that conditional is the single missing state transition. The fitted
matrix/curve/chroma/luma parameters still cannot encode native recipe fields
(WB mode/shift, grain, DR, highlight/shadow, color, sharpness, NR, exact film
semantics); no `.cube` substitution, 107 native recipes unchanged. This path
is at most a separate color-approximation layer, not recipe application.
L2 ownership/reservation and backup/recovery remain independent blocked gates;
XPan author-reported hardware success does not solve them.

## Minimal FIRST EXPERIMENT (paper acceptance specification only)

Not a build, not hardware authorization. Preconditions (all currently unmet):
qualified RAM reservation/owner, backup/recovery, loader fail-stop, lead +
owner approval. One reversible BASE-only color change, single stage first
(curve only), all other stages stock.

Sequence and pass criteria:
1. Stock baseline: BASE selected, no custom entry; preview and JPEG match
   stock reference; C1–C7 settings readback unchanged.
2. Preview: enable the one BASE entry; liveview color changes in the expected
   direction only; no other stage shifts (compare against stock frame).
3. Cancel: leave BASE / disable entry and force stock recalculation; preview
   returns to stock reference within one recalculation — this specifically
   tests the stale-stage risk above; any residual tint = FAIL.
4. Confirm: re-enable entry; preview again matches step 2.
5. Capture: JPEG shows the same change as preview (still-section consumption
   test); if preview changes but JPEG does not, still path = FAIL/UNKNOWN,
   do not claim recipe success.
6. Stock state checks: return to BASE stock and to a C bank; preview/JPEG
   stock; C1–C7 readback byte-identical to step 1; power-cycle and confirm
   stock behavior with no persisted custom color.

Any C-bank change, stale color after cancel, or preview/JPEG mismatch stops
the experiment and returns to static analysis.

## Missing dependency / next concrete action

Single missing transition: proof that a film/BASE change (or an identified
notification) invokes recalc `0x01658110` and which path, plus the still
section consumer at capture. Next bounded action if lead approves: trace the
gated caller wrapper `0x01662ED0` producer and literal references to out
global `0x1B58668` (3 sites) for the still consumer. No further broad scans.

## Preservation

Protected scene/compact/STATUS hashes and 107 pack MATCH (see evidence.tsv);
pinned FujiMod `d2310b0f505337023f3e41883c2ecd9c15c56337` clean. Only
job-local probe/verify/result/evidence files written. No production edit,
payload, builder, SD/USB/camera, flash, VM/emulator, install, or external
contact. Hardware NOT_RUN, deployment BLOCKED.
