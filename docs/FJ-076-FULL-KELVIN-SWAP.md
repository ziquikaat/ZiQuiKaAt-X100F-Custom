# FJ-076 — Full Kelvin swap host derivative

Issue #36. Private host-only derivative; no SD/camera/raw upload/distribution
or self-merge.

## Verdict

`FULL_KELVIN_SWAP_HOST_VERIFIED / HARDWARE_NOT_RUN`

- Source owner Full: 44,969,984 B, SHA-256
  `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358`.
- Actual native table pointer resolves to `0x00e511a0`; stock rows verified:
  5000 K storage10/internal20, 2500 K storage30/internal0.
- Exactly two internal-code words swapped at offsets `0x00e51248` (20→0)
  and `0x00e51388` (0→20).
- Readback derivative: same size, SHA-256
  `18b5a96ec9123e1baa217ed545138ed95e2efd39f796f45c9602e93ef1e9cd9c`.
- Whole-file diff: exactly two differing bytes, at the two word low bytes;
  no other changes.
- Actual-table conversion enumeration: 625/625 defined; storage/internal/
  Kelvin columns each retain 31 unique values.
- Original and derivative kept separate/private, derivative mode 600,
  quarantined LAB_NOT_FOR_SD.

This does not prove colour effect, ISP consumer, persistence, recovery,
Live View/JPEG, C1–C7, or hardware safety. SD/camera require separate lead
and owner approval with fixed-scene comparison/stop conditions.

0/107 qualified; deployment BLOCKED.

## Evidence supplement after lead review (no rebuild)

- Geometry: 31 rows ×16 B plus 16 B sentinel `(65535,65535,65535,65535)`;
  extent `[0x00e511a0,0x00e513a0)`.
- Pointer-directory scan: only property `0x1af` points to this table; using
  each table's sentinel-derived extent, no other property table overlaps it.
- Five representations: row index, storage, unsupported, internal, Kelvin.
  Row/storage/internal/Kelvin each 31 unique; unsupported column constant.
- Full union-key conversion domain with historical error semantics, 650
  cases/variant: stock 500 success/150 expected errors; duplicate 496/154;
  swap 500/150. Earlier “625/625 defined” counted defined keys only and is
  superseded by this success/error split.
- Independent readback diff remains exactly offsets `0x00e51248`,
  `0x00e51388`; reverse-swapping derivative restores source SHA
  `bfbdda4c…4358`.
- 107 pack identity unchanged: 10,288 B SHA
  `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`.
- No checksum/metadata edit was made; whether container/checksum constraints
  exist elsewhere remains UNKNOWN and must be lead-assessed before trial.

## Design-only owner trial protocol (not authorized)

1. Record stock C1–C7, WB/Kelvin, film/DR/ISO/exposure/focus; fixed scene.
2. Stock reference JPEG + Live View observation at 5000, 2500, and unchanged
   third point (e.g. 6500 if available), same exposure/light.
3. Only after separate lead+owner approval, derivative expected crossover:
   5000→2500-like, 2500→5000-like, third unchanged; record Live View, JPEG,
   EXIF/display separately.
4. Stop immediately on unexpected boot/reset/UI/error, colour disagreement,
   persistence symptom, or C1–C7 change. Do not assume battery removal
   restores firmware.
5. If successful, normal shutdown, remove card, stock boot and verify UI/
   settings/C1–C7. Any anomaly stops further trials pending lead review.
