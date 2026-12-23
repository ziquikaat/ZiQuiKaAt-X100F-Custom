# FujiOS native raster 0x25DB90C (host Unicorn)

Verdict: `NATIVE_RASTER_HOST_PASS_50`

Completes the lead job relayed 2026-12-23 10:30 +07. The 10:30 report
(return 1, canary intact, 0 changed pixels for A/W and all 50 names) was
not a raster verdict: with the measure optional colour pointers null,
foreground and background both stay 0, so the raster writes `0x00000000`
over the whole output — invisible on a zero-filled buffer. Reproduced
exactly in the controls (`A_null_colors_zero_prefill_repro`: return 1,
720/720 words written, all zero). Passing the output buffer as r0 (the
lead text's literal `25DB90C(OUT,desc,0)`, against its own r0 = UTF16
pointer definition) also writes nothing.

## Contract used

- Same passing context as font-metrics: Owner Full SHA-256 `bfbdda4c…564358`,
  FONT_LATIN bank 5 at `0x790000`, cache flag byte 5, disjoint SP
  `0x3000F000`, init `0x25DBB9C(5)` → handle `0x320AC48`.
- Measure `0x25D5228` immediately before each raster, dims 36/36,
  type 0 / style 0, with optional ptr1/ptr2/ptr3 pointing at
  `0xFFFFFFFF / 0xFF000000 / 0xFF00FF00`. Instruction basis: `25D5228`
  copies `*ptr1/2/3` into config `0x20BA7A0+0x10/+0x14/+0x18`
  (`25D52E8..25D5338`); stock caller `25D5710` forwards its own stack
  args there via `25D5434`. Null pointers leave the colours zero.
- Raster `0x25DB90C(text_units, desc{4*w*h, 0x31001000, 0, 0}, 0)`,
  sentinel return, SP balanced. Output prefilled `0xEE` (zero prefill
  gives the identical final bitmap; control included), 64-byte canaries
  both sides.

## Result

- A: 211 non-background words of 720, W: 306, bitmaps differ, repeated A
  reproduces exactly. 16 distinct word values: background `0x000000FF`
  plus 15 grey blend levels up to `0xFFFFFFFF` (4 bytes/pixel, stride =
  width words at pad 0; byte 1 is the grey level; ASCII dump of A is a
  correctly oriented glyph).
- All 50 owner names: return 1, 1,861–3,586 glyph words each, 50
  distinct bitmap SHA-256, canaries intact, zero guard writes; per-name SHA-256 and counts in the JSON.
  `raster-contact-sheet.png` stacks the 50 actual rasters (500×1800).
- Controls: empty and invalid `0xFFFF` measure width 0, raster return 1
  with no output writes; undersized capacity returns 0 with no
  output/guard writes (error-log path writes outside the buffer).
- Other writes stay in scratch stack, font workspace and UI font
  globals (precise regions in JSON, no broad bucket).

## Limits

Host Unicorn only. Colour values are a host fixture through the native
optional-pointer interface; the real picker caller's colour/type/style
provenance, picker mode/viewport, framebuffer integration and any
SD/camera claim remain unproven. Next step is UI integration per lead,
only after lead adjudication of this package.
