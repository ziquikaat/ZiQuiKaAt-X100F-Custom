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
