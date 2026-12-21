# FJ-077 — Kelvin trial package manifest

Issue #38. Private package prepared, not copied to SD/camera; awaiting lead
final approval. No rebuild/flash/raw upload/distribution/self-merge.

Owner agreed 2026-12-21 to limited real-X100F trial after risk disclosure.

Package reconciled to owner Full SD set: root files `ffsys.bin`,
`ffboot.bin`, `FPUPDATE.DAT`, plus manifest. Only ffboot replaced by verified
Kelvin derivative; companion files unchanged.

| File | Size | SHA-256 |
|---|---:|---|
| ffsys.bin | 2,048 | b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351 |
| ffboot.bin | 44,969,984 | 18b5a96ec9123e1baa217ed545138ed95e2efd39f796f45c9602e93ef1e9cd9c |
| FPUPDATE.DAT | 53,544,672 | c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89 |

Whole-file ffboot diff vs owner Full exactly offsets `0x00e51248`,
`0x00e51388`. Trial expectation: 5000→2500-like, 2500→5000-like,
6700 unchanged; Live View/JPEG/EXIF recorded separately, fixed scene,
C1–C7 before/after, immediate stop on anomaly.

SD copy/camera still await lead final approval.
