# Changelog

## 2026-12-17 - SD seven-bank host integration

- Add read-only `preset_vault.py sd-plan` and an optional in-memory restart test.
- Map seven ZQF1 records without collapsing independent WB shifts; verify the
  full bank state and fail closed for incomplete or unverified receiver data.
- No camera boot, native receiver, or SD writes.

## 2026-12-15 — X100F 2.12 emulator reset probe

- Record two native 1 GiB startup trials using the X-T20 2.11 instruction rate.
  The trials clear the missing reset record and identify GPIO reset data as
  the next dependency when a synthetic board shell is present.

## 2026-12-15 — Windows host persistence and recovery

- Keep two valid copies from the first successful save and retain the previous
  generation on subsequent saves. Serialize writers using an OS file lock.
- Add snapshot health, repair from a surviving copy, checksummed backup and
  recovery into a fresh vault.
- Add optional categories and exact-match filtering for the 255-recipe library.
  Read existing version 1 snapshots and legacy recipe-list imports.
- Refuse conflicting copies, incompatible schemas and I/O failures that leave
  snapshot state uncertain. Bound JSON input and reject duplicate keys.
- Add an offline X100F 2.12 catalog report alongside the update file verifier.
- Record Windows host QA and the evidence still needed for hardware acceptance.
- Add a local Fujimod build patch for a Rust borrow error in the emulator serial/DMA crate.

## 2026-12-15 - SD host reset probe

- Reproduced primary SD host error and passed it with an empty synthetic SD slot; next blocker is USB reset input. Preserve exact fixture and logs. No hardware acceptance claimed.

## 2026-12-15 - XPP controller graph smoke test
- Added synthetic USB, DRAM refresh and NOR inputs in scratch; corrected NOR object schema. Full graph executes 64 synthetic ARM instructions on core 0. No stock boot or physical camera qualification. Evidence archived.

## 2026-12-15 - Dual-core synthetic readback
- Verified independent DRAM addresses 512 MiB apart, R6 success flag, dual-core trace and negative alias/tamper controls. Host QA 26/26. No stock boot.

## 2026-12-15 - Stock boot evidence gate
- Reproduce stock startup refusal with pinned and synthetic profiles. Validate target-specific startup metadata without authorizing boot. QA 33/33.

## 2026-12-16 - Read-only USB diagnostic and C1-C7 baseline (host)

- Add `tools/usb_diagnostic.py`: read-only Windows PnP/disk/volume/X Acquire
  snapshots and before/after enumeration verdicts for the X100F/Kindle
  control test. No driver, controller, disk, camera or SD changes.
- Add `tools/settings_baseline.py`: manual C1-C7 baseline using exactly the
  nine official Fujifilm custom-setting fields, values as displayed, with
  clock/active-bank/stored-value comparison. No invented value domains or
  camera mapping.
- Add host tests for both tools; full host suite PASS on Junsu.
- Record a redacted Junsu smoke observation: a Fujifilm X100F WPD device was
  already enumerated there. No camera session, backup or write. MSI control
  test remains BLOCKED while MSI is offline; camera acceptance NOT RUN.

## 2026-12-16 - X100F confirmed on Junsu, backup gate (read-only)

- Owner confirmed the enumerated X100F on Junsu is the project camera.
  Read-only PnP shows a FUJIFILM X100F USB PTP Camera, status OK,
  REV_0211 (consistent with owner-reported firmware 2.11; no exact firmware
  property), no USB disk. No WPD/PTP session, GUI invocation, camera or SD
  write. Redacted evidence in `docs/evidence/xacquire-backup/`.
- X Acquire 1.29.0.1 runs hidden in the tray with empty config/destination
  folders and no official CLI, so the supported settings backup is BLOCKED
  on the owner's tray "BACKUP CAMERA SETTINGS..." action. Official Fujifilm
  pages contradict each other on custom registration/edit coverage; no
  C1-C7/WB-shift claim until a real file is inspected. Restore NOT RUN.
- Fujimod public HEAD is 25 commits ahead of pinned in a separate scratch
  clone, with zero X100F/XPP/SD-boot/PTP changes. Startup, DRAM/board/reset,
  SD-boot release and full backup mapping remain BLOCKED. Pinned unchanged.

## 2026-12-16 - X100F card content backup via WPD/PTP

- Copied read-only everything the X100F exposes over WPD/PTP (one storage,
  DCIM only) to `D:\fujibackup`: 1,323 files, 29,241,368,628 bytes,
  0 skipped, 0 errors, structure/names/camera creation time preserved,
  nothing written to camera or card.
- Verified per-file size and destination SHA-256, then re-read every file
  from the camera and matched SHA-256 1,323/1,323. Manifest stays with the
  backup; no serial, instance ID or personal file list in this project.
- PTP shows DCIM only: not a disk image or whole-filesystem copy. Full card
  filesystem still needs a card reader or USB CARD READER mode. Settings
  backup and standalone persistence unchanged (BLOCKED/NOT RUN).

## 2026-12-16 - Real X100F settings backup, read-only inspection

- Owner-created X Acquire backup (5,660 bytes, private outside the project)
  passes the documented X100F header/layout checks; second private copy
  hash-matched. Pinned Fujimod legacy inspector and new
  `tools/x100f_backup_inspect.py` agree exactly on C1-C7 mapped fields:
  distinct film simulations, all other mapped values neutral, consistent
  with reported retention loss. Kelvin index 0 inactive/unestablished.
- Add synthetic-fixture tests (46/46 host PASS) and a redacted byte differ
  for the designed WB-shift/checksum differential experiment. WB shift,
  slot name and checksum remain unmapped; restore and standalone NOT RUN.

## 2026-12-16 - Control settings backup: byte-identical

- Owner's no-change control X Acquire backup is byte-identical to the
  baseline (5,660 bytes, same SHA-256; project differ and fc.exe /b both
  0 differences, decoded C1-C7 identical). No volatile clock/counter
  bytes; a deterministic checksum is neither proven nor excluded.
- Correct the WB-shift probe design: X100F shift is per WB type, shared
  across banks (Kelvin is one type), so the probe now uses distinct WB
  types with distinct shift magnitudes. Probe, restore, standalone
  NOT RUN.


## 2026-12-16 - ChatGPT takeover baseline

- Independently reran 46/46 host tests and catalog verification on JUNSU; both pinned upstreams clean and original four private DAT copies hash-matched. No probe file yet.
- Created and verified an exclusive pre-documentation checkpoint. No code, camera, card, firmware, NAS, driver or permission changes. Target startup and standalone remain unqualified; probe next.


## 2026-12-16 - Real WB shift differential probe (18:51)

- Owner-created X Acquire backup and independently verified private copy; C2/C3/C4 WB modes and C3 5000 K confirmed. Eleven changed bytes, 0 identity-range changes. Four candidate WB-shift offsets fit raw=9-shift; further distinct-axis experiment pending. Checksum and standalone NOT RUN; no device write/restore/flash by agent.


## 2026-12-16 - Real WB shift confirmation (18:56)

- All six independently predicted AUTO/KELVIN/DAYLIGHT R/B offsets matched; only six bytes changed. Shared-per-mode read-only decoder integrated with observed-range gating; distinguish shared/slot/unmapped changes. 49/49 host PASS; real private-copy readback PASS. Other modes, full checksum, restore and standalone unqualified. Verified pre-edit checkpoint preserved.


## 2026-12-16 - Read-only X100F recipe export engine

- Convert DAT snapshots to seven independent portable recipe objects, retain provenance/unresolved fields and refuse overwrite or strict incomplete export; no camera apply. 55/55 host PASS, real backup -> temporary redundant vault seven recipes, six complete (SHADE shift still unmapped). 255 independent host recipes roundtrip PASS. No camera write/restore/flash.


## 2026-12-16 - MSI migration and 9 standard WB mapping

- Active copy on MSI at C:/Projects/ZiQuiKaAt-FujiOS, inherited 55/55 host QA and pinned upstream/catalog verified. Third owner backup at 23:38: 12/12 differential offsets matched; 9 standard WB modes decoded. 58/58 host QA, strict actual DAT export 7/7 complete, redundant temporary vault exact readback, independent private export and checkpoint verified. No restore/flash/standalone. Custom measured WB1/2/3 and wider shift range still unqualified.


## 2026-12-16 - Real retention failure reproduced

- 120-second owner battery removal reproduced language setup and zeroed all 18 standard WB shift axes; three bank WB modes and C3 Kelvin index reset. Seven film simulations retained. Verified private pre/post backups and evidence; unknown bytes remain unresolved. No restore or flash.


## 2026-12-16 - Official X Acquire same-camera restore PASS

- Actual owner restore from unchanged 23:38 DAT followed by 23:56 readback: 5660/5660 identical bytes, 0 mismatches; 7 banks, all 18 standard WB axes and 27 changed bytes recovered. Three verified private backup pairs. No modified DAT or firmware qualification.


## Standalone storage core - host prototype

- Added freestanding C99 dual-slot journal and strict recipe packer for private ZQF1 files, 255 records and independent WB. C host QA including 208 torn writes, 50 reopens, Python packer 3/3 and existing tests 58/58 PASS. Actual seven private recipes packed/readback in MSI Python; target HAL, application and firmware NOT RUN.


## 2026-12-17 - SD/RAM target route audit

- Compare exact catalog metadata in pinned and newer public scratch trees. Third-party stock SD v1 and RAM-code claims found for 2.12 only; 2.11 mismatch and remaining file API/startup gates block device use. Six tests added; 67 total Python tests PASS. No payload generation.


## 2026-12-17 - Actual FAT32 card host storage QA

- Owner-authorized isolated test directory, 255 synthetic recipes, 50 write/readback cycles, partial-slot fallback and repair PASS. DCIM metadata manifest unchanged. No boot/firmware writes and no actual power-cut test.


- Physical FAT32 card reinserted: both synthetic snapshots bit-identical and CRC/255 records verified. DCIM metadata manifest unchanged; no boot or SD writes this turn.


- Stock 2.12 official update owner-reported, repeat retention loss and official exact restore verified; exported seven private recipes identical to 2.11 ZQF1. Reviewed X-T30 SD Lab documentation and first 200 generator lines; added independent host-only SD pair guard and eight tests. 75 Python tests pass total. X100F recovery/execution remains unqualified.


## 2026-12-17 - JUNSU continuation

- Migrated active project copy to D:/Projects; baseline 75 Python tests PASS. Reviewed XE2-Mod and same-SoC X-T20 catalog. Added standalone logical color/WB apply and rollback mock, 255 selections and 32 partial-write cases PASS on matching host core; no device HAL or firmware build.


- Added integrated host-only journal selection and startup restore runtime. 255 intents / 50 simulated cold boots, torn commit refusal and rollback uncertainty PASS; 75 Python tests rerun. Public X100F reference still lacks qualified custom boot, file API and startup metadata.

## 2026-12-17 - optional recipe pinning (host only)

- Merge verified C1-C7 chooser, overwrite confirmation, cancel, readback and lockout; protect occupied unlinked stock slots. Direct apply remains separate. 13 C picker groups plus existing regressions pass. Native camera side is not implemented or approved.

## 2026-12-17 - compact picker and ARM object audit

- Add bounded read-only ZQF1 catalog and use it in picker demo, preserving full reader and optional C1-C7. All 30 picker groups and prior suites pass. ARM object audit reports 1,300 B catalog versus 49,004 B workspace. Native adapter and hardware not qualified; no boot image.

## 2026-12-17 - native color evidence and protected scope

- Audit exact public X100F 2.12 metadata against XPan property table; protect twelve stock WB pairs, retained Kelvin and verified C-bank/custom-calibration scope during direct apply. Existing 255 recipe format unchanged. Native adapters remain unqualified, no SD boot image.


## MSI takeover and shooting exit (2026-12-17)

Active project moved to C:/Projects/ZiQuiKaAt-FujiOS on MSI.
Copied JUNSU's untested shooting-exit patch is present; seven prior
code hashes match and the changed picker test matches the copied
shooting-exit checkpoint baseline/delta. No preset rebuild.
The copied portable Zig 0.15.2 archive matches the known official
SHA256 and all 18,105 extracted files match the verified archive.
Added --zig to the existing host runner, so no VS installation/PATH
change is required. No D:/Projects absolute path in executable project
source under standalone, tools, tests or patches.
MSI verified 92 Python, 3 packer, 36 picker groups (six new across both
catalog modes), three legacy C suites, exact public reference audit,
scripted console demo, and four Cortex-A7 relocatable objects.
All exit 0. ARM executable section total 9,180 B (not linked).
zqp_shooting_event_handle closes the menu only on verified direct
apply/already-applied; preserves active identity; repeated OK is ignored,
save confirmation stays in menu, failures do not report shooting success.
Adapter must consume the physical triggering button/release/repeat,
release read lease on close, and implement actual scene handoff. No
qualified native adapter yet. Optional save is in-memory only.
Evidence: docs/evidence/msi-shooting-exit-20261217-212709.
MSI backup: C:/Projects/ZiQuiKaAt-FujiOS-checkpoints/msi-shooting-exit-20261217-212633.
No camera/SD write, hardware test, link or boot image. Native gate remains.


## Native boundary: original ARM relocatable module and XPan source gate (MSI, 2026-12-17)

Original code only: standalone/recipe_arm_memory.c supplies freestanding
memory helpers; run_recipe_arm_module_audit.py compiles 5 units with
unwind generation disabled, then performs link -r plus section GC with
seven compact-picker API roots. No fixed placement, proprietary bytes,
program headers, entry point, boot image, device calls or execution of
ARM instructions. Result ELF32 ET_REL contains 8,244 executable bytes,
285 allocatable non-executable bytes, 157 relocations; zero undefined
symbols. Reproducible identical hash across trial and runner.
Existing compact/picker/screen require 2,660 B writable space, plus
nested stack (compact_open frame 1,328 B) and native adapter. None is
qualified in a camera memory map. Memory helpers tested 4,680 operations
on MSI x64, not ARM hardware. All 92 Python, 3 packer, 36 picker, 3 legacy
C suites still pass. Original ZQF1 packer and preset vault unchanged.

Pinned XPan c2c7eccc37d99e5ae51885f0a03499eb556bff02 public source
review (build.py, build_v2_sd_boot.py, verify_patch.py): default crop
changes and GetString hook are not optional in the ordinary v2 build;
--no-qol guards installation of QoL hooks but unconditionally assembled
and packed engine still includes the NVRAM call. Verifier checks QoL
hooks if enabled, not their absence when disabled. This does not prove
that the dormant code is executed or that the upstream mod is broken.
Do not reuse the default XPan build or assume the no-qol flag constitutes
a no-internal-write proof. XPan's 4KiB-aligned file minimum/limit permits
at most 4,096 B extra file growth; even our module sections alone
8,529 B exceed this append-only bound. It is not a measured free-RAM
region or proof that no other native arrangement can work.
tools/x100f_xpan_source_gate.py pins eight public text files, parses
source without importing/running XPan, compares module hashes and
records refusal. Positive audit and tampered-source refusal pass.
Latest FujiMod f24e2d8173af75b44bd98d7f4a8f83083115728e exact model
metadata unchanged; runtime card-files, menu, ROM handoff and camera
mods unverified. X-E3 repository supplies build artifacts, no source
for library UI. X-T2 related upstream issue #1498 was open without reply;
not X100F evidence. No posted issue or private dump requested.
Native integration still requires independently qualified runtime
filesystem, input/menu scene and renderer, active-color transaction,
and a separately owned memory/stack region. No guessed addresses.
See docs/X100F-NATIVE-ABI-REQUEST.md (local draft only).
Evidence docs/evidence/xpan-native-boundary-20261217-213652.
Backup C:/Projects/ZiQuiKaAt-FujiOS-checkpoints/xpan-native-boundary-20261217-213634.


## ARM size optimization (MSI, 2026-12-17)

Shared zq_fields_valid validates the same 13 logical fields directly
instead of synthesizing a record/journal and computing CRC merely
to validate already represented color state. Storage CRC, duplicate ID
checking, UTF-8 validation, protected-scope and complete WB readback,
rollback/uncertain lock remain. Default full source still includes
the separate optional bank save. Explicit ZQP_COMPACT_DIRECT profile
uses compact read-only records and refuses bank bind/save and full
workspace opening; no SD format change or preset vault rebuild.
Default and direct host suites both passed on MSI: 92 Python, 3 packer,
36 full picker groups, 13 compact-direct groups, all 3 legacy C suites.
All four original-code ET_REL builds PASS, zero undefined:
  full ARM 7,920+269=8,189 B; full Thumb 4,810+269=5,079 B;
  direct ARM 5,428+189=5,617 B; direct Thumb 3,366+189=3,555 B.
Before optimization full ARM sections 8,529 B; direct Thumb 58.3%
smaller. Zig -mthumb alone did not change ARM output: explicit
thumb-freestanding-eabi target and ELF mapping-symbol/entry-low-bit
checks now verify Thumb-2 code. Compiler result only; no physical ARM
execution, fixed placement or interworking evidence. 3,555 B sections
are below the 4,096 B XPan append-file growth upper bound by 541 B,
but this excludes adapters, relocation/alignment, writable workspace
2,660 B and stack. It is not proof of fit, executable firmware, or
native safety. Maintain previous native gate. No build of XPan or
proprietary input; no camera/SD writes.
Reproduce host runner --zig <path> [--direct];
ARM module audit --zig <path> --out <fresh scratch> --isa arm|thumb [--direct].
Evidence: docs/evidence/size-opt-main-20261217-214600.
Backup: C:/Projects/ZiQuiKaAt-FujiOS-checkpoints/size-opt-20261217-214532.
