# FJ-022 result — compact recipe read publication fail-closed

Verdict: reproduced on original production C and fixed narrowly. Hardware NOT_RUN; deployment BLOCKED; awaiting lead review (not self-approved).

## Baseline/checkpoint

- `standalone/recipe_compact.c` baseline SHA-256 `77569689A8FB4D3E628E1898E8393B388B46206440E98B27C50277EFDB679345` (3,678 B).
- `standalone/recipe_compact.h` baseline SHA-256 `E0973E211F08AB2E0A812EE590D738B8B3987B817F135A4BA4BBD4FC55657F88` (1,045 B).
- Verified original copies: `checkpoint/original/`; fixed copies and exact diff: `checkpoint/fixed/`, `checkpoint/diff.txt` (SHA-256 `910230378670B9FC053BD6E6177B748F313EAC9C5283BF033C5F9C713D6224F4`).

## Reproduction before fix

Job-local `test_compact_publication.c` (SHA-256 `CB632DF24C599A62742AB6E5CA970CFC88257F0B44C44411C0CDB233B190A19E`) compiled with checkpoint-original `recipe_compact.c`, production `recipe_core.c`, Zig 0.15.2, `-std=c99 -Wall -Wextra -Werror -pedantic -UNDEBUG -O0 -DZQ_EXTENDED_FORMAT=1`. Caller output was filled with sentinel `0xA5`.

Original result: positive exact record PASS; all five adverse cases returned the expected non-OK status but mutated the sentinel, so fixture exit 1 (`failures=5 cases=6`):

- partial 17-byte prefix then callback error: `ZQ_IO`, sentinel changed.
- successful read, lease lost at post-check: `ZQ_IO`, sentinel changed.
- corrupt invalid record: `ZQ_INVALID`, sentinel changed.
- wrong-ID record: `ZQ_INVALID`, sentinel changed.
- valid record with different fingerprint: `ZQ_INVALID`, sentinel changed.

This proves rejected/unverified bytes were published into caller output despite non-OK. It does not prove a stock write/camera bug; existing picker/scene callers check status.

## Fix

Only `standalone/recipe_compact.c/.h` changed, plus appended `docs/STATUS.md`; targeted fixture/runner/evidence are job-local.

- `zq_compact_record` now reads into bounded local `staged[ZQ_RECORD]`, validates ID/full record/fingerprint there, performs a final lease `check`, and only then copies to caller `out`.
- Every non-OK path after entry validation leaves a valid caller buffer unchanged.
- ABI, status codes, and trusted serialized provider contract retained.
- Header documents non-aliasing/writable output contract and limits: CRC/fingerprint is consistency, not authenticity; lease check cannot prove live native isolation or concurrency safety; malformed pointers are outside contract.

Fixed hashes: `.c` `E94BED97A5B82CBA781FEAC7140329E724B442BB1C88FC8250B56F323451B838` (3,908 B); `.h` `48136FF2DABDA825D6FB42C42C0CD838E0769996B052806FAD4C0F90CB01F410` (1,586 B).

Host compile-only `-O2` object: original 19,983 B, fixed 19,895 B, delta -88 B (object container/metadata included; not firmware size). Added bounded stack scratch is 96 B (`ZQ_RECORD`), excluding compiler frame/alignment.

## Tests after fix

- Targeted fixture against production fixed C: 6/6 PASS, exit 0; positive exact record and all five adverse cases preserve sentinel with expected status.
- `python -B standalone/run_recipe_extended_host_test.py --zig C:\Projects\EngineXmod\toolchain\zig\zig-x86_64-windows-0.15.2\zig.exe`: exit 0.
  - Python exact 107/107 names/13 fields.
  - V2 full: real 107/107 and synthetic 255/255 picker/mock readback, rollback/corruption, ISO/lease, beginner compact+full, ZQF2 refuses ZQF1.
  - V2 direct: real 107/107 and synthetic 255/255, rollback/corruption, ISO/lease, beginner compact, ZQF2 refuses ZQF1.
  - V1 cross: ZQF1 accepts original and refuses ZQF2.
- `python -B standalone/run_recipe_scene_host_test.py --zig C:\Projects\EngineXmod\toolchain\zig\zig-x86_64-windows-0.15.2\zig.exe`: exit 0; full and direct each `SCENE_PASS 29 groups`, including 107/107 scene/RAM-backed records and failure/revocation cases. Mock adapters only.
- Full command/output evidence: `test-log.txt` SHA-256 `D7911C32253FB15FF9CE3F0C4DAFDF7E55E65B914B76175CDDE928637D110608`; `evidence.tsv` SHA-256 `23853680363CD403B070F99E38B08CC0B7560CAE3AB55A0C85CF65E372D5500C`; runner `run_fj022.py` SHA-256 `707DE5A91791A3E431DE106CD15F6CE69DC6CFC75F18CD3CD7BAFB8C665E14AC`.

## Preservation/scope

- 107 pack unchanged `3A6FBA4B8DB66F0EC68712BB2C0067CBB1E7A89DC22766F76545A806075B8028`.
- Native scene C/H, lease lifecycle, projection C/H unchanged (hashes in `evidence.tsv`).
- `docs/STATUS.md` appended only for FJ-022; final SHA-256 `A90E5BCA3C3B0810A146015569C9CB004AFE7771C0E5DDEA2C5D971698C56766`.
- Upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.
- No pack regeneration, feature/pointer/ABI/runtime binding, VM, hardware, USB, SD, flash, service, boot artifact, device IO, install, or external contact. Host executables were temporary scratch only.

Deployment blockers unchanged. Hardware NOT_RUN; deployment BLOCKED.
