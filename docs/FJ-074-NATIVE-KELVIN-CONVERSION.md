# FJ-074 — native Kelvin conversion

Issue #32. Documentation-only; no implementation/build/SD/camera/raw upload,
instruction edit, engine/RAM/setter/C1–C7/NVRAM, or self-merge.

## Verdict

`NATIVE_KELVIN_CONVERSION_IDENTIFIED / ONE_WORD_CANDIDATE_CONTRACT_READY_FOR_LEAD_REVIEW`

## Native table

Existing verifier reads conversion pointer table at `0x00f4c0c8+4*0x1af`;
`WB_KELVIN` table is at `0x00e511a0`, 31 rows of four u32 plus sentinel.
Representations established by verifier anchors:

- column 1: storage code 0..30
- column 3: internal code 30..0
- column 4: Kelvin 10000..2500
- 5000 K row: storage 10, internal 20
- 2500 K row: storage 30, internal 0

FJ-073 u16 sequence is therefore not needed as candidate target and its
extra 10900/11900/13150 values are not menu domain proof.

## Candidate contract (not implemented)

Change only internal-code word for 5000 K row from 20 to 0, leaving storage
code and Kelvin label unchanged. Intended semantics: ordinary stock selection
of 5000 K converts to internal code normally associated with 2500 K, while
menu/readback/storage remain 5000 K. This distinguishes actual conversion
from display-label remap; changing Kelvin column alone would be display/
validation only and is rejected.

Risks requiring lead review before any build: duplicate internal code 0
(reverse conversion may resolve to 2500 K row), shared aliases, persistence
of storage code, refresh timing, Live View vs JPEG consumer closure, and
whether internal code reaches ISP rather than another subsystem. Independent
verification must include exact one-word delta/readback, conversion forward/
reverse matrix, stock baseline 5000/2500 comparison, Live View, fresh JPEG,
EXIF/display, C1–C7 before/after, shutdown/card-removal stock return.

Hardware colour NOT_RUN; 0/107; deployment BLOCKED.
