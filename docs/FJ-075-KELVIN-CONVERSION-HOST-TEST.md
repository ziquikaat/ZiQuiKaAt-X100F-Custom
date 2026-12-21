# FJ-075 — Kelvin conversion host test

Issue #34. Host-only abstract conversion test; no firmware derivative, SD,
camera, raw upload, or self-merge.

## Verdict

`SWAP_PREFERRED / HOST_CONVERSION_PASS / HARDWARE_NOT_RUN`

| Variant | 5000 storage→internal | 2500 storage→internal | internal 0→storage | internal 20→storage | Unique internal |
|---|---:|---:|---:|---:|---:|
| Stock | 20 | 0 | 30 | 10 | 31 |
| One-word 20→0 | 0 | 0 | 10 (first match) | none | 30 |
| Swap internal 20↔0 | 0 | 20 | 10 | 30 | 31 |

Swap preserves bijectivity in storage/internal/Kelvin columns and exchanges
only 5000/2500 internal semantics. One-word creates duplicate internal 0 and
loses internal 20 reverse conversion, so rejected for trial.

Abstract tests 3/3 PASS. This does not prove internal code reaches ISP,
refresh/persistence/alias behavior, Live View/JPEG effect, or hardware safety.
Next gate is lead decision on private host-only two-word Full derivative
verification; no SD/camera authorization yet.

0/107 qualified; deployment BLOCKED.

## Correction after lead review

Original result remains abstract. Corrected checker implements historical
`convert_ref` error/UNSUPPORTED and invalid-direction behavior. Full union-key
domain (650 cases/variant): stock 500 success/150 expected errors, one-word
496/154, swap 500/150. Negatives cover unsupported destination, missing key,
invalid source/destination. Tests 4/4 PASS.
