# FujiOS font init + 50-name metrics (host Unicorn)

Verdict: `FONT_INIT_AND_50_NAME_METRICS_HOST_PASS`

Completes the lead job relayed 2026-12-23 09:59 +07 (font init + metrics)
with the SP fix relayed 10:06 +07. The 10:06 report covered init only;
this package adds the 50-name metric job that followed it in the same
assignment. Host Unicorn only — metrics, not rendering; no viewport-fit,
Live View, JPEG, SD, camera, flash or merge claim.

## Fixtures (hash-asserted in the harness)

- Owner Full image SHA-256 `bfbdda4c…564358`
- FONT_LATIN.FDL bank 5: XOR FF `DAT[0x273025C:0x277025C]` → `0x790000`,
  SHA-256 `66e60905…60b`, magic `FDL Font`
- FONT_ICON.FDL at image `0x6F0000` (section2, magic asserted)
- Cache flag `0x1081A48 = 5`, one byte (already-loaded fixture, not loader proof)
- Stack disjoint at `0x3000F000`; workspace `0x31FE000` len `0x100000`
- 50 names from `catalog50.zqf` (SHA-256 `9b5617e4…a269`), record order

## Init

- First-clear probe at `0x25DBBC8`: `r4=5`, `r11=0x3000EFFC`,
  `[0x3000EFFC]=0x40000000` — saved LR/frame intact with the disjoint SP.
- Full init `0x25DBB9C(5)`: returns to sentinel, `r0=1`, SP restored,
  real handle `[0x20BACC4]=0x320AC48`. No invalid-memory events
  (hook logs addr/size/PC/SP/LR/R11; list empty).

## Measure

Entry `0x25D5228(type, code_units, dim1, dim2; alignment, extent, style,
ptr1, ptr2, ptr3, alignment_out, width_out, height_out)`, dims 36/36 and
alignment/extent 0 from the raw ASCII path `0x25D5434`; names encoded by
native `0x25D50D4`. Type/style caller values are not proven, so the
baseline is type 0 / style 0 with an AUTO sensitivity table in the JSON
(style 1: height 38 at type 0; 88×40 at type 1/2).

Controls: `AUTO` 80×36, empty 0×0, `A` 20×36 < `AA` 40×36,
`100%` 80×36, `DYNAMIC RANGE` 260×36. Invalid code unit `0xFFFF`
returns 1 with width 0 (zero advance, no error return), so a name whose
width equals 20×chars has no zero-advance/missing glyph in this config.

50/50 names: return 1, sentinel return, height 36, width = 20×chars
(advance 20/char at dims 36/36, including `i`, `W` and space controls —
fixed advance in this configuration, not a per-glyph proportional claim).
Width range 260–500; longest `Fujifilm Superia 400 Rose` at 500.
Per-name code units, return, width and height are in the JSON.

Measure-phase writes stay in scratch stack, UI globals `0x20BA000..`
and the font workspace; no writes to the image region.

## Limits

- No framebuffer/pixel output, no picker-row integration, no scroll bound.
- No viewport dimensions, so no fit claim for the 500-wide longest name.
- Type/style provenance from the real picker caller remains for the lead.

Files: `verify_font_metrics.py` (rerunnable harness),
`font-metrics-results.json` (full per-name evidence).
