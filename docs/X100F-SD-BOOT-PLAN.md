# X100F 2.12 SD Boot research plan ? MSI, 2026-12-17

## Decision

Prioritize **v1 full preloaded RAM baseline** (~44.97 MB image + 2,048-byte DDR header). It is a research target, not an independently qualified physical boot. XPan's micro-stage fast (~1.02 MB) uses installed flash reads and runtime section-patch hooks; delay optimization until baseline and rollback are proven. Do not reuse the feature-enabled XPan builder or XT30 files. User's 255-preset library is unchanged. No hardware, physical SD, bootable file, or flash operation was performed.

## Static source review

- Pinned FujiMod checkout d2310b0f505337023f3e41883c2ecd9c15c56337, and public XPan c2c7eccc37d99e5ae51885f0a03499eb556bff02; source fingerprints retained in evidence. Pinned FujiMod catalog records third-party stock v1 SD boot PASS, custom v1 and XPP v2 boot NOT RUN. FujiMod current public body status may differ by revision; not user-device evidence.
- Exact firmware identity is X100F 2.12, 53,544,672 bytes, SHA-256 c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89. The recovery version-producer metadata also contains an updater public-version field [2,18]; that is not a second confirmed X100F firmware version. Do not use updater workflow.
- FujiMod recovery startup builder includes the original DAT in its output; its generic build_boot_files allowlist targets XP5, not this XPP body. Do not create/use a generic recovery-card package. XPan's full script has an optional feature patch and optional LED; top-level XPan builder defaults to crop features. Use only a separately reviewed minimal full baseline, without those extras.
- Boot pair names in the XPP plan: ffsys.bin (DDR header), ffboot.bin (RAM image). The new preflight checks an abstract first-test manifest with just these exact names. It does NOT generate, copy, or validate any actual SD card. Explicitly reject updater files, unrelated model pairs, duplicates, case variants, extra entries. This is a dedicated test-card policy, not a policy for later shooting SD contents.
- The raw analysis image is NOT the startable RAM image. The v1 loader requires five checked edit preconditions, an additional preload helper, cache handling and aligned source padding. Upstream reuses stock loader code storage; apparent zero gaps are not owner-qualified RAM. Do not place FujiOS module there based on emptiness.

## Actual offline evidence

tools/x100f_sd_boot_preflight.py verifies exact inputs without mutation: 10/10 decoded region SHA-256 checks, 5/5 BSS ranges are zero in analysis image, 5/5 stock boot-word preconditions, 2,048-byte DDR header digest, 4/4 header words. These are input checks, not applied edits. No firmware or header emitted. The original inputs were re-read and hash-verified afterwards.

Read-only XPan locator prefix was isolated by AST from its pinned GPL-2.0-only source before the first helper asset read/patch operation. Only immutable source/RAM bytes and public locator functions were provided; no upstream builder main or install code was run. Unique reader, MAIN/progress and two raw-section loaders found, three call sites and two allocation padding ranges. First harness invocation failed Python annotation name resolution before search; corrected run PASS (about 24 s). Result coordinates remain private. This establishes pattern matches, not helper correctness or dynamic boot.

All 103 host unit tests PASS (92 prior + 11 new preflight cases); preset packer SHA unchanged. Evidence docs/evidence/sd-boot-baseline-20261217/{preflight.json,result.json,host-tests.log}. The supplier's source/license and pin are retained in scratch xpan-sd-study-20261217. No binary boot files.

## Gates before any actual camera test

1. Review full preload-helper machine code and call/return/cache state; establish safe memory ownership, boot path and no updater or unrelated storage writes. Offline harness must exercise boot handoff where possible; missing X100F emulator support is not a pass.
2. Confirm exact owner body/version, validated independent internal flash and unit-specific calibration backups and explicit recovery route on this exact body. X Acquire configuration backups alone do not establish a complete flash/calibration backup.
3. Obtain explicit owner approval for the narrowly scoped hardware test. Use a separate sacrificial FAT32 test SD, charged battery, no existing image card, no updater file, no auto-start or permanent flash.
4. First gate is stock-equivalent v1 baseline boot only; verify plain reboot returns to installed stock firmware, settings/custom banks and original data remain unchanged, photo/RAW/JPEG/video/AF baseline. Stop on abnormal behavior; no improvised recovery or repeated boot loops.
5. Only then integrate qualified FujiOS native adapter: read-only preset library, bounded and verified memory/stack/relocations, apply-only without shared persistent writer, C1-C7 save optional. Keep initial boot and later feature acceptance separate. Optimize the fast path only after the full baseline is validated.

Current state: BLOCKED for boot asset generation/deployment and hardware test. Research and host tests complete for this stage; dynamic preload, exact owner recovery and no-write assurance are still open. SD Boot reduces overwrite risk but does not sandbox arbitrary camera firmware.


## MSI isolated ARM preload / completion checks (2026-12-17)

65,545 helper cases, 11 wrapper scenarios and 24 completion-tail scenarios passed on MSI isolated ARM emulation; 115/115 current host regression tests. Twelve additional Ghidra functions analyzed. With valid preload flags, a synthetic cache-coordination failure can still yield helper zero; a nonzero loader result is reported to the optional completion callback but common local state updates and continuation still occur. Real coordination, CP15, callbacks and boot not exercised. Private backup inventory has no full 64 MiB owner flash dump or independently verified calibration backup. Reviewed XPP flash reader changes volatile RAM and must not be run without separate approved safe procedure. Gate remains BLOCKED. No boot image, camera/SD access or modification. Stock hashes and vault packer unchanged. See X100F-SD-PRELOAD-EMULATION.md and docs/evidence/sd-preload-helper-20261217/result.json.


## MSI deeper preload affinity and recovery check (2026-12-17)

45/45 bounded ARM scenarios across nine actual stock function slices; 25 helper-zero nested errors and 16 helper-zero unrestored synthetic masks. Real scheduling/migration, CP15 and lock operations stubbed. New host-only publication transaction contract 16/16 unit groups, no native adapter or handoff permission. Exact-stock 32 KiB flash control verified; new streaming 64 MiB pair verifier 13/13 unit groups (synthetic full-size test only). FujiMod public X100F progress reports flash backup PASS, RAM mod NOT RUN, emulator 0/17; no owner capture/restore verification. Stock write/erase paths still present during SD boot. 144/144 host regression tests. Stock inputs and packer unchanged. Physical gate BLOCKED, no boot files or hardware/Card I/O. See X100F-SD-PRELOAD-AFFINITY-RECOVERY.md and docs/evidence/sd-preload-affinity-20261217/result.json.


## MSI original C preload guard (2026-12-17)

New independent C research guard with ownership lease, paired state readback, two core receipts and bounded recovery. 730/730 Windows/ARM emulator/Python equivalence cases, 8 host invalid-descriptor checks; 135/135 isolated guard+stock-software cases, all 25 prior helper-zero nested errors blocked and no ready without synthetic cache/migration proof. Correlated false adapter receipts remain an explicit counterexample; no native proof. ARM 1,580 B text, max observed guard stack 232 B; exceeds original 80 B helper slot, independent placement/stack/adapters unqualified. Thumb 940 B (restricted IT 960 B) compile only, emulated run FAILED; retain ARM research profile. Four offline flash reader range hashes derived from verified private analysis image, no owner full flash/calibration/restore verification. 144/144 host regressions; unchanged stock and preset packer, no camera/SD/boot files. Gate BLOCKED. See X100F-PRELOAD-GUARD-C.md and docs/evidence/preload-guard-c-20261217/result.json.
