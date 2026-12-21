# X100F 2.12 ? SD preload runtime evidence, MSI, 2026-12-17

## Scope

Private exact-stock RAM analysis image and public upstream 80-byte helper. No builder, patch, camera, service command, SD/card access, update or proprietary firmware distribution. All execution below was **isolated ARM emulation on MSI**, not a camera boot. Unicorn and Capstone wheels verified against PyPI hashes and extracted into project scratch, not system installed. Unicorn 2.1.4. Capstone distribution 5.0.9 but binding reports 5.0.7; cross-check with Ghidra 12.2 and Unicorn, not an independent physical CPU result.

- Helper: 65,536 exhaustive flag combinations plus 9 at a second synthetic location; 65,545/65,545 expected results. Only flags both exactly 1 accepted; otherwise error. Stack/register and access guard checks passed. Cache callback was a stub. Initial timed run was terminated by us before completion; subsequent instruction-bounded run passed in 4.118 s.
- Ghidra: 12 additional focused functions (9+3) successfully decompiled; stock cache coordination and CP15 code examined statically. Private decompilations and firmware stay outside distributable source. Assembly restores saved initial mask; decompiler output alone was insufficient.
- Cache wrapper: 11/11 isolated scenarios, three actual stock ARM function bodies and public helper with mocked low-level coordination/CP15. With valid flags the helper returns zero even when injected coordination failure prevents either or both cache callbacks. This is a status-propagation gap under synthetic errors, **not a known real-camera failure**.
- Completion tail: 24/24 isolated stock ARM scenarios (three status values, marked/unmarked, two independent callback-presence flags). Nonzero status becomes a boolean error argument to the optional completion callback, but local completion marker/context still update and the path continues. Actual callbacks stubbed; real downstream stop/recovery not proven.
- Read-only ARM direct-BL candidate scan found one candidate outer caller for each of three loader wrappers; MAIN preserves the result while executing later postprocessing, and two raw wrappers return it. First raw nonzero skips second raw, but enters common completion tail. No claim of complete indirect references or final boot behavior. Simply changing helper return value is insufficient evidence of fail-safe behavior.

115/115 current host regression tests pass. Preset packer, stock DAT and private analysis RAM hashes unchanged. Harnesses: tools/x100f_*_emulation.py; evidence and hash pins: docs/evidence/sd-preload-helper-20261217/result.json and companion files. Replay requires exact private analysis image and pinned scratch dependencies; helper also requires public recovery helper and layout assets.

## Backup and recovery

Existing private project camera-backups: 27 small files (22 x 5,660 B; 2 x 9,215 B; 2 x 688 B; 1 x 10,109 B); no candidate 64 MiB internal flash dump, no independently verified unit calibration backup. Configuration exports and official FPUPDATE.DAT are not owner-specific flash or calibration recovery.

FujiMod X100F 2.12 flash catalog declares a 67,108,864-byte serial-NOR window and xpp-cmd-callback transport. Reviewed workflows flash::backup -> XppCommand -> xpp::read calls Qualified::prepare, validates payload and size, limits RAM write/configuration width, uploads code to verified reservation and reads it back, restores callback/reservation and driver/debug state subject to ownership and known completion. Uncertain completion may retain reservation and stop. Not passive USB RAW backup: target volatile RAM is modified and code runs. No workflow or payload executed on owner camera. Full image and owner-specific calibration provenance/restore route need independent review. A successful dump alone does not guarantee rollback.

## Decision

Keep full v1 preloaded research baseline before fast loader; no flash, autostart, boot pair or card writes. Qualify root status contract, actual nested coordination, real callback effects and no persistent writes rather than treat helper zero or nonzero alone as safe. Qualify owner flash/calibration capture and restore route; obtain separate explicit approval before first physical action under AGENTS.md. Preserve 255-preset library and optional C1-C7. Gate BLOCKED; actual camera boot NOT RUN.


## MSI deeper preload affinity and recovery check (2026-12-17)

45/45 bounded ARM scenarios across nine actual stock function slices; 25 helper-zero nested errors and 16 helper-zero unrestored synthetic masks. Real scheduling/migration, CP15 and lock operations stubbed. New host-only publication transaction contract 16/16 unit groups, no native adapter or handoff permission. Exact-stock 32 KiB flash control verified; new streaming 64 MiB pair verifier 13/13 unit groups (synthetic full-size test only). FujiMod public X100F progress reports flash backup PASS, RAM mod NOT RUN, emulator 0/17; no owner capture/restore verification. Stock write/erase paths still present during SD boot. 144/144 host regression tests. Stock inputs and packer unchanged. Physical gate BLOCKED, no boot files or hardware/Card I/O. See X100F-SD-PRELOAD-AFFINITY-RECOVERY.md and docs/evidence/sd-preload-affinity-20261217/result.json.
