# Local project status — 2026-12-15

The source of record on JUNSU is `D:/Projects/ZiQuiKaAt-FujiOS`. The OneDrive
folder supplied as the session working directory was empty. The Fujimod and
FujiHack repositories are separate Git checkouts.

## Verified locally

- Baseline before code changes. Python 3.14.7 on Windows, 9/9 tests passed.
- Host vault after changes. Python 3.14.7, 21/21 tests passed. Coverage includes
  legacy migration, 255 recipes, 50 host reopens, Unicode categories, writer
  contention, initial mirror failure, a failed atomic replace, damaged-slot
  fallback, repair and independent backup recovery.
- Fujimod catalog and PTP SDK. Rust 1.100.0 with the MSVC toolchain, selected
  crates built and their test suites passed at the pinned Fujimod revision.
  Tests use host fixtures and scripted peers. Cargo recorded two unused
  workspace dependency warnings.

~~~powershell
python -B -m unittest discover -s tests -v
python -B tools/verify_firmware.py --catalog-only
cargo test --manifest-path upstream/fujimod/Cargo.toml --locked -p fujimod-catalog -p fujimod-fuji-ptp --no-default-features
~~~

The Windows vault uses a file lock, flushed file contents and replacement of
the alternate snapshot. The Windows host run exercised fault injection. It has
no physical FAT/exFAT or device power-loss evidence. A valid older snapshot can
recover only its own generation if the newest was damaged. Inspect `status`
and save independent backups for recovery from whole-volume failure.

## Windows emulator build

Use a scratch copy of the pinned upstream checkout with LF line endings in
both Fujimod and its Unicorn submodule. The first Windows attempt inherited
`core.autocrlf=true` and Git rejected a Unicorn patch at line 18. An LF checkout
cleared the staging error and exposed Rust E0502 in the EXR II serial/DMA crate.
The [local build patch](../patches/fujimod-exr2-serial-borrow.patch) computes the
fallback window check before borrowing the UART mutably and preserves routing
order. It is a modification of GPL v2 Fujimod code and is applied to the scratch
copy during validation.

From that copy, after initializing the pinned Unicorn submodule and making the
Visual Studio CMake and Ninja binaries available in the build process:

~~~powershell
git apply PATH_TO_ZIQUIKAAT_PATCH
cargo test --locked --offline -p fujimod-emulator-exr2-serial -p fujimod-emulator-cpu-unicorn --lib
cargo build --locked --offline -p fujimod-emulator-cli --no-default-features
~~~

The native CLI uses Unicorn in this build configuration. Offline Cargo requires
the pinned dependencies to be cached first.

JUNSU build results. Rust 1.100.0, MSVC, CMake 3.31.6-msvc6 and Ninja 1.12.1.
The pinned CLI compiled and printed its help after the patch. EXR II serial
and DMA passed 47/47 tests. Unicorn passed 404/406 tests. The failures
reproduced individually for the parallel doubleword exclusive store and
the four-core Cortex-A53 exclusive store rendezvous. All nine Cortex-A7
ACTLR tests passed on a separate run. The staged MSVC Unicorn configuration
leaves `CONFIG_ATOMIC64` disabled. Its role in both failures needs confirmation.

The default MSVC debug executable overflowed its main thread stack when
resolving an X100F request. Relinking the CLI with a 16 MiB stack reserve
resolved that crash on JUNSU:

~~~powershell
cargo rustc --locked --offline -p fujimod-emulator-cli --no-default-features --bin fujimod-emulator -- -C link-arg=/STACK:16777216
~~~

An offline smoke test supplied X100F 2.12 with an intentionally missing local
update file. The rebuilt CLI exited with code 1 before guest execution. It
reported that the body has unknown installed DRAM capacity and the firmware
declares no DRAM address space. This identifies the current catalog blocker
ahead of update-file verification.

## X100F 2.12 follow-up on JUNSU

- Verified the official Fujifilm update locally after the owner accepted the
  download terms. Length 53,544,672 bytes. SHA-256 matches the pinned catalog.
- Extended the verifier to check a local raw Boot ROM independently or alongside
  the update. Python host suite passed 22/22. A matching Boot ROM file is pending.
- A scratch build with a synthetic 44,969,984-byte DRAM extent passed DRAM
  resolution and exposed a second prerequisite. X100F 2.12 lacks an application
  startup plan. The scratch CLI also rejected a synthetic update of the correct
  length at the SHA-256 check. The production catalog still needs exact-model
  memory evidence. The original CLI and scratch catalog were restored and checked.
- The pinned XPP application startup path skips Boot ROM input. ROM verification
  remains separate evidence for any later cold-boot work. Neither CLI probe
  reached guest execution.

See [the evidence and test matrix](X100F-2.12.md#emulator-preflight-on-junsu).

## X100F application startup and 1 GiB test

The public X100F 2.12 catalog still lacks a stock application startup record.
A native CLI built with a scratch 1 GiB primary DRAM extent accepted the
synthetic plan and stopped at missing XPP hardware reset inputs. Both the
stock update and the synthetic guest image passed their file identity checks
before that stop. The isolated CPU graph ran the synthetic guest on two
Cortex-A7 cores and verified distinct readbacks 512 MiB apart in the 1 GiB
mapping. Physical DRAM sizing, full board emulation and stock firmware
execution remain unverified. The scratch catalog and the original Windows
CLI were restored and checked. See [application startup and 1 GiB evidence](X100F-2.12.md#x100f-application-plan-with-a-1-gib-dram-hypothesis).

The supplied [community reports](X100F-2.12.md#community-reports-for-physical-x100f-212)
add evidence of an SD handoff and per-recipe WB on another X100F 2.12.
They give the project specific QA cases to reproduce. Exact emulator startup
inputs are still pending.

### PR 2748 lookup

The six screenshot SHA prefixes did not resolve in the public Fujimod GitHub
API or either local shallow checkout. The x70view candidate and public
Fujimod returned 404 for the PR file list. No accessible source from this
lookup supplied X100F 2.12 reset inputs or the application handoff. The
1 GiB synthetic-plan rerun reproduced the board-reset refusal before guest
execution. See [commit lookup and emulator inputs](X100F-2.12.md#commit-lookup-for-pr-2748).

### Reset probe using the X-T20 2.11 reference

At the assumed 1 GiB primary DRAM extent, the XPP assembler accepted a
synthetic reset record containing the X-T20's estimated four instructions
per tick. The missing-input error advanced to a missing X100F board. A
minimal board shell advanced the run to the missing GPIO reset input.
Neither run executed guest instructions. The stock X100F 2.12 handoff and
physical DRAM remain unverified. See [reset probe results and reproduction](X100F-2.12.md#x-t20-211-seed-for-the-x100f-212-reset-probe).

A follow-up kept the XPP GPIO map and supplied sixteen zero-valued GPIO
words in the synthetic reset record. That run passed the GPIO presence
check and stopped at the ADC input check before executing a guest. The
X-T20 GPIO measurement is recorded separately with its model provenance.
See [GPIO reset experiment](X100F-2.12.md#gpio-reset-input-in-the-1-gib-probe).

The ADC trial added twelve zero-valued samples to the same GPIO fixture. The
emulator passed the ADC presence check and stopped at the missing reset
entry for the primary SD host before guest execution. The X100F ADC values
remain unverified.
See [ADC reset experiment](X100F-2.12.md#adc-reset-input-in-the-1-gib-probe).

## Pending in-camera work

Camera identity and a local matching Boot ROM are pending. See
[X100F 2.12 evidence](X100F-2.12.md) for the catalog summary, firmware license,
RTOS and ISP gaps, and the hardware acceptance record.
Stock backup with X Acquire is the first settings recovery route to qualify.
Standalone persistence still needs a verified in-camera storage path and safe
recovery. Film Engine Pro, Camera Pro, the Live View interface and the Windows
and Android Studio applications are still open.

## Initial handoff

Pinned Fujimod commit `d2310b0f505337023f3e41883c2ecd9c15c56337`. Pinned
FujiHack commit `3f14615cf0c92e8a9d35aca00f67bb8f4733b2b3`. Fujimod publishes
host tools under GPL v2 and states that the firmware mod itself is still closed.
FujiHack uses GPL v3. Review per-file terms before redistribution. Both original
upstream checkouts were clean after the catalog and SDK tests.

### SD host probe

22/22 host tests passed at takeover. The synthetic X100F 1 GiB plan clears the missing primary SD host with an explicitly empty slot and stops at USB input presence. No stock firmware execution. Original CLI and scratch catalog restored. See evidence/sd-host-probe and X100F-2.12.md.

## Controller assembly probe (2026-12-15)

SD-only control reproduced USB input presence error. Synthetic usb_cable, dram_refresh, and flash_aperture were added together using X-T20 2.11 as a schema/parameter reference, not X100F measurements. First build failed JSON parsing (flash_aperture.nor must be an object, not an array). Corrected build passed and executed 64 synthetic ARM instructions on core 0 (core 1 executed 0 within this run), exit 0; no first frame or shooting screen. This is full XPP graph smoke execution, NOT stock firmware boot, NOT a measured hardware profile, and NOT yet a verified DRAM register readback. Boot ROM and target-specific application handoff remain missing. Original CLI and scratch catalog restored by SHA-256. See docs/evidence/controller-probe/result.json and the raw logs; synthetic plan can be regenerated with tools/x100f_startup_probe.py. No physical camera writes or connection.

## XPP synthetic ARM dual-core and DRAM readback (2026-12-15)

The application-profile CLI rejects --dump by design. Instead run the pinned
controller-probe executable with instruction-limit 128, quantum 8, PC trace
and portable snapshot. The ARM program is self-authored, not Fujifilm code.
Trace contains 128 entries, no omissions: core 0 = 64, core 1 = 64.
Snapshot schema 1 has 39 SHA-256-verified blobs. Sparse physical memory
backing of 1073741824 bytes contains 0x125a4ca1 at 0x1ffff000 and
0x325ab7e2 at 0x3ffff000, 512 MiB apart. CPU0 R4 and R5 equal the two
words and R6 = 1. Both final PCs = 0x1001c. No first frame.

Negative control: point R1 at R0, retaining the other register values and
program. The full graph still runs, but first address is overwritten with
0x325ab7e2, second is zero, R4=R5=0x325ab7e2 and R6=0. The verifier rejects
the result, as it also rejects an intentionally tampered archive blob.
Positive, negative, tampering and both-core trace QA increase host tests
from 22 to 26, all pass. See evidence/arm-readback, tools/verify_xpp_snapshot.py,
tests/test_xpp_snapshot.py. Run scripts use local scratch paths on JUNSU;
the synthetic snapshots and verifier are portable. No original firmware
instructions ran. The update file was used only as identity input; the
application plan explicitly loads self-authored ARM and erased NOR.

Boot readiness: pinned X100F 2.12 catalog lacks application-startup.generated.json
and declares loader start; X-T20 2.11 has a different target startup record.
The required target-specific load addresses, register handoff, boot-info
block and real hardware reset measurements are not established by this
test. Do not substitute X-T20 addresses. Matching local 64 KiB Boot ROM
remains missing for ROM-path research. No physical camera connection,
writes or upstream changes. A documented authorized route to obtain
matching target evidence is still needed before attempting stock boot.

## Stock application boot controls (2026-12-15)

Executed two bounded no-plan boot controls on the identity-verified 2.12 update.
Pinned emulator refused unknown DRAM capacity/address space. The synthetic
controller-profile executable refused missing application startup record.
Both exit 1 before stock guest execution. Upstream origin HEAD still equals
d2310b0f505337023f3e41883c2ecd9c15c56337 at this check.
Important distinction: emulator-boot/src/lib.rs startup_path selects
Application for XPP; boot_rom_use returns Unused for this path. A matching
64 KiB ROM remains useful for separate ROM research, but alone cannot enable
the present application route. The missing target handoff is the direct blocker.

Added tools/x100f_boot_gate.py (python -m tools.x100f_boot_gate --update PATH)
to report actual file identity, missing DRAM/body/reset inputs and validate
candidate startup metadata including firmware identity, PC, raw update bounds
and reconstructed handoff SHA-256. It never authorizes stock boot; image
contents, actual hardware parameters and provenance need independent review.
Seven regression tests pass, including rejection of the actual X-T20 2.11
startup, wrong ROM and incorrect handoff digest. Total host QA 33/33.
Raw logs and readiness report in docs/evidence/stock-boot-gate.
No camera access, firmware execution, flash changes or upstream modifications.

## USB diagnostic and settings baseline (2026-12-16)

Environment: Junsu, Windows, Python 3.14.7. MSI offline in this session.
A pre-change checkpoint of the project (excluding upstream checkouts and
caches) was created under `D:\Projects\ZiQuiKaAt-FujiOS-checkpoints\` before
editing; its details were recorded in the working session.

Added, host only:

- `tools/usb_diagnostic.py` - read-only Windows snapshot (PnP present
  devices, disks, volumes, X Acquire processes) and before/after comparison.
  It classifies Fujifilm VID_04CB, Amazon/Kindle VID_1949, Unknown USB and
  other USB, and returns cautious verdicts (FUJI_ENUMERATED,
  KINDLE_ENUMERATED, UNKNOWN_USB_NEW, OTHER_USB_NEW, ALREADY_PRESENT,
  NO_NEW_USB_DEVICE). It never removes drivers, resets controllers, formats
  media, or writes to a camera/SD card, and refuses to overwrite evidence.
  Instance IDs can contain a serial, so raw snapshots stay private.
- `tools/settings_baseline.py` - manual C1-C7 baseline template/validate/
  compare for evidence-intake Stage A. Fields are exactly the nine
  EDIT/SAVE CUSTOM SETTING items in the official Fujifilm X100F manual
  (https://app.fujifilm-dsc.com/en-int/manual/x100f/menu_shooting/edit-save_custom_setting/,
  checked 2026-12-16). That page publishes no value domain for every field,
  so values are recorded as displayed; no ranges, PTP codes, offsets or
  camera mapping were invented. Comparison separates clock change,
  active-bank change, stored-value changes and unrecorded fields, and
  refuses to compare different firmware versions.
- `tests/test_usb_diagnostic.py` - classification, enumeration verdicts,
  no-device-is-not-a-fault wording, read-only collection script, overwrite
  refusal, official-field baseline, clock/bank/value separation, incomplete
  and firmware-mismatch cases.

Commands run on Junsu:

~~~powershell
python -B -m unittest discover -s tests -v
python -B tools\usb_diagnostic.py snapshot --label junsu-smoke-before --out <temp>\before.json
python -B tools\usb_diagnostic.py snapshot --label junsu-smoke-after --out <temp>\after.json
python -B tools\usb_diagnostic.py compare <temp>\before.json <temp>\after.json --expected camera
python -B tools\settings_baseline.py template --out <temp>\baseline.json
python -B tools\settings_baseline.py validate <temp>\baseline.json
~~~

Results: full host test suite PASS (details recorded in the working
session); smoke snapshot/compare/template/validate PASS. Host QA only.

Unexpected observation, read-only: the Junsu smoke snapshot already
contained a Fujifilm WPD device named X100F (VID_04CB, PID_02D1, status OK)
and a running XAcquire process, so the comparison verdict was
ALREADY_PRESENT. No WPD/PTP session was opened, no backup was taken, and
nothing was written to a camera or SD card. The instance ID is redacted in
`docs/evidence/usb-diagnostic/2026-12-16-junsu-smoke.json`. This does not
diagnose the MSI cable/port, does not verify firmware version, and does not
prove backup/restore. Owner confirmation that this is the project camera is
needed before any supported backup workflow. Camera acceptance: NOT RUN.
MSI Kindle control test: BLOCKED (MSI offline).

Public upstream check, 2026-12-16, official sources only
(https://github.com/justjake/fujimod, https://github.com/fujihack/fujihack,
https://fujimod.com/bodies/x100f/, https://fujimod.com/releases): Fujimod
public HEAD differs from the pinned checkout; the X100F diff was not
verified from the public pages checked, and the pinned checkout was not
modified. FujiHack public HEAD still matches the pinned checkout. No public
evidence was found for an X100F application startup record, real DRAM/board/
reset evidence, an official X100F SD-boot release (listed releases are X70),
a complete X100F backup/PTP mapping, or a FujiHack X100F profile. Synthetic,
X70 and X-T20 results were not treated as X100F evidence. No proprietary
firmware was downloaded and nobody was contacted.

Next when MSI is online: clean before snapshot, Kindle Oasis on the same
cable and port, after snapshot, compare with `--expected kindle`; then the
same pair for the X100F in USB CARD READER mode. Only if the Fujifilm vendor
appears should class/driver/PTP mode be diagnosed.

## X100F on Junsu and X Acquire backup gate (2026-12-16)

Owner confirmed the X100F enumerated on Junsu is the project camera.
Read-only PnP/process/UI Automation inspection only: no WPD/PTP session was
opened (X Acquire was already running; a competing session was not justified),
no GUI control was invoked, and nothing was written to the camera or SD card.
Serial and PnP instance ID are omitted from project evidence:
`docs/evidence/xacquire-backup/2026-12-16-junsu-x100f.json`.

- Device: X100F, FUJIFILM, WPD, status OK, bus description "USB PTP Camera",
  `VID_04CB&PID_02D1&REV_0211`, MTP USB Device driver, no USB disk.
  `DEVPKEY_Device_FirmwareVersion` is empty. REV_0211 is consistent with the
  owner-reported firmware 2.11 but is a USB revision, not an exact firmware
  read. PTP enumeration alone does not prove the menu is set to
  USB RAW CONV./BACKUP RESTORE.
- X Acquire 1.29.0.1 is running as a tray app: no main window, zero UI
  Automation top-level elements for the process, and no FUJIFILM tray icon
  visible in the tray tree (only Show Hidden Icons). Its CONDITIONS config
  folder and XAcquire destination are both empty. Fujifilm publishes no
  official backup CLI; the documented path is the taskbar icon, then
  "BACKUP CAMERA SETTINGS...". Because no unambiguous backup control was
  visible, GUI automation stopped there. Backup: BLOCKED on one owner GUI
  action. Private target prepared outside the project tree at
  `D:\Projects\ZiQuiKaAt-FujiOS-private\camera-backups`.
- Official Fujifilm sources contradict each other on custom settings:
  X100F firmware 2.00 notes say CUSTOM REGISTRATION/EDIT settings are also
  stored/read with X Acquire 1.7+, while the current X100F compatibility page
  excludes custom registration/edit. Per-field C1-C7, WB shift and slot-name
  coverage are not published, so a backup file must be inspected before any
  coverage claim. Restore was not attempted and must not be used as a test.
- Pinned Fujimod `backup::legacy` limits re-read: exact 5,660-byte X100F
  sample layout only, sample firmware unrecorded; C1-C7 film, WB mode,
  Kelvin index (only index 10 = 5000 K established), NR, DR, color,
  sharpness, whole-step highlight/shadow and grain strength. WB shift is
  unmapped, there is no slot-name field and no whole-file checksum rule.
  This is not firmware 2.11 qualification.
- Fujimod public comparison in a separate scratch clone
  (`D:\Projects\ZiQuiKaAt-FujiOS-scratch\fujimod-public-2026-12-16`):
  public HEAD `dc31cfcfccee82ee8cab9cc578d157411b60726c` is 25 commits ahead
  of pinned `d2310b0f505337023f3e41883c2ecd9c15c56337`, with zero changed
  files in X100F catalog/progress, XPP SoC/emulator, SD-boot-v2 catalog,
  fuji-ptp/ptp or release-manifest. Still no X100F 2.12 application startup,
  real DRAM/board/reset evidence, X100F SD-boot release or fuller
  PTP/backup mapping. Pinned checkout unchanged.

Acceptance: Junsu enumeration PASS; exact firmware device read NOT RUN;
backup-mode confirmation NOT RUN; settings backup BLOCKED (owner tray GUI);
real-file mapping, restore and standalone persistence NOT RUN; MSI Kindle
control still BLOCKED (MSI offline). No firmware or standalone claim.

## X100F card content backup via WPD/PTP (2026-12-16)

At the owner's request, everything the camera exposes over WPD/PTP was
copied read-only from the X100F on Junsu to `D:\fujibackup`. Nothing was
deleted, renamed, formatted or written on the camera or SD card; no
restore/reset/update/flash and no USB-mode change. Serial, PnP instance ID
and the personal file list are not recorded in this project.

- Exposed storage: one storage, "External Memory", containing only DCIM
  (two DCIM subfolders). 1,323 files, 29,241,368,628 bytes (27.23 GiB):
  975 JPG, 346 RAF, 2 MOV. Destination was empty beforehand and had
  ample free space.
- Result: 1,323 copied, 0 skipped, 0 errors, preserving the exposed
  folder structure, file names and camera-reported creation time.
  No destination file was overwritten.
- Verification (strong): per-file size match, SHA-256 of every destination
  file, then every file was re-read from the camera a second time and its
  SHA-256 compared with the destination: 1,323/1,323 match, 0 verify
  errors. Destination excluding the manifest is 1,323 files and
  29,241,368,628 bytes. Manifest with per-file size/hash (no serial or
  instance ID) is `D:\fujibackup\_backup-manifest-2026-12-16.json`,
  kept with the backup, not in this project.
- Limit: PTP exposes only DCIM objects, so this is NOT a disk image and
  NOT proof of the whole card filesystem. Anything outside DCIM (for
  example settings, firmware update files, hidden/system folders or
  deleted data) was not visible and not copied. A full-filesystem copy
  needs one physical step by the owner: put the card in a card reader
  (or switch the camera to USB CARD READER) and copy again.
- This backs up card photos/video only. The X Acquire settings backup,
  C1-C7/WB mapping, restore and standalone persistence remain as recorded
  above (BLOCKED/NOT RUN).

## Real X100F settings backup inspected (2026-12-16)

The owner created the supported X Acquire settings backup on Junsu. It stays
private outside the project tree; no serial/body identity or backup bytes
are recorded here. Read-only inspection only: no restore, reset, flash or
camera write. Evidence:
`docs/evidence/xacquire-backup/2026-12-16-real-file-inspection.json`.

- File: 5,660 bytes, SHA-256
  `20f355ae963fa96fbbe96dc4d878fa034f1f215cd6ec45c70d4256ba3429146c`.
  A second private copy was made without overwriting and its hash matches.
- Header/layout PASS: FUJIFILMX-BACKUP magic, `0100`, payload bounds,
  model X100F, exact documented 5,660-byte sample layout. The pinned
  Fujimod `settings_file legacy-slot` inspector (prebuilt on Junsu
  2026-12-15; an offline rebuild failed on an incomplete cargo cache) and
  the new `tools/x100f_backup_inspect.py`, re-encoded from pinned Fujimod
  `d2310b0f505337023f3e41883c2ecd9c15c56337` `legacy.rs`, agree exactly on
  offsets, raw codes and meanings for C1-C7. Synthetic-fixture tests added;
  46/46 host tests PASS, pinned upstream unchanged.
- Result summary: seven distinct mapped film simulations, and every other
  mapped field neutral (WB AUTO, DR100, NR/color/sharpness/highlight/shadow
  0, grain OFF). Kelvin raw index 0 is inactive under AUTO and is not an
  established temperature (only index 10 = 5000 K is). This is consistent
  with the owner-reported retention loss, not by itself proof of factory
  defaults. Detailed decoded values stay private beside the backup.
- Still unmapped: WB shift, slot name, whole-file checksum
  (`legacy-checksum`: no checksum rule for this layout). The layout source
  records no firmware, so this is layout agreement for this
  2.11-as-displayed camera, not restore qualification or authenticity.

Next, differential mapping experiment (designed, NOT RUN; owner physical
steps only, no restore): (1) one no-change control backup to expose
volatile bytes; (2) one combined backup using independent slots, C5-C7
untouched as controls — C1 WB shift R one step only, C2 WB shift B one step
only, C3 Kelvin at one recorded temperature with no shift, C4 same Kelvin
temperature plus R one step — recording every displayed value and the
active bank, without shooting; (3) only if needed, one further backup with
a different shift delta to confirm encoding linearity and any checksum
delta. `tools/x100f_backup_inspect.py diff` separates mapped, unmapped and
redacted identity-range changes. WB shift may be stored per WB mode, so
AUTO and Kelvin probes are kept separate. Restore/standalone: NOT RUN.

## Control backup byte diff (2026-12-16) - PASS, zero volatile bytes

The owner made a second, no-change X Acquire settings backup about 2h09m
after the baseline. Private outside the project; second private copy
hash-matched; analysis read-only on copies. Evidence:
`docs/evidence/xacquire-backup/2026-12-16-control-diff.json`.

- Baseline and control are byte-identical: 5,660 bytes, same SHA-256
  `20f355ae963fa96fbbe96dc4d878fa034f1f215cd6ec45c70d4256ba3429146c`.
  Project differ: 0 changed bytes (0 mapped, 0 unmapped, 0 identity
  range); independent `fc.exe /b`: no differences. Decoded C1-C7 identical.
- Conclusion, carefully: no clock/counter or other volatile bytes in this
  file. That does NOT prove there is no checksum - a deterministic
  checksum of identical content is also identical. It does mean every byte
  that changes in the probe backup is attributable to the probe changes or
  a checksum over them.
- Design correction before the probe: the X100F does not store WB shift per
  custom bank. Fujifilm's manual lists WHITE BALANCE (not shift) among the
  nine bank fields, and X-Trans III behavior documented by community
  sources is one shift per WB type, shared by every bank using that type;
  Kelvin counts as one type at any temperature. The earlier design
  (C1/C2 both AUTO, C3/C4 both Kelvin) would have overwritten itself.
  Revised probe, NOT RUN: distinct WB types with distinct shift magnitudes
  (C1 AUTO R+1, C2 DAYLIGHT B+2, C3 Kelvin 5000 K R+3/B-1, C4 SHADE no
  shift as a WB-byte-only control; C5-C7 untouched), no shooting, record
  displayed values and active bank, then one backup. WB shift/checksum
  mapping, restore and standalone: NOT RUN.


## ChatGPT takeover and independent baseline (2026-12-16)

Source of record remains JUNSU, `D:/Projects/ZiQuiKaAt-FujiOS`. Read AGENTS, README, CHANGELOG, STATUS, target/evidence-intake documents and existing redacted evidence. Reviewed host test and tool boundaries before running the baseline. MSI is offline.

- PASS: Python 3.14.7, `python -B -m unittest discover -s tests -v`: 46/46, 1.372 s, exit 0.
- PASS: `python -B tools/verify_firmware.py --catalog-only`: exit 0; X100F research target 2.12, installed camera firmware is owner-displayed 2.11. DRAM unknown; application startup absent. No boot permission or hardware qualification.
- PASS: Fujimod `d2310b0f505337023f3e41883c2ecd9c15c56337`, FujiHack `3f14615cf0c92e8a9d35aca00f67bb8f4733b2b3`; both `git status --short` empty.
- PASS: read-only SHA-256 recheck of baseline/control and their two copies, all four match prior recorded digest. No new probe file at takeover. No backup bytes or private identity copied into source.
- BLOCKED: WB-shift/checksum mapping awaits owner-assisted distinct-WB differential probe; exact-model application startup/DRAM/reset and safe recovery remain unverified. No camera, SD, firmware, NAS, permission or driver changes.
- Checkpoint before these documentation edits: `D:/Projects/ZiQuiKaAt-FujiOS-checkpoints/ZiQuiKaAt-FujiOS_2026-12-16_chatgpt-takeover-docs.zip`, exclusive creation, ZIP integrity and both original files verified against disk.

Next: owner-assisted probe (one combined backup after known WB changes), inspect only on private copied files, record raw candidate differences conservatively. Keep firmware 2.11 and 2.12 distinct; no flash/restore/reset without separate owner approval and qualified recovery. Standalone NOT RUN.


## Real X100F WB differential probe, 18:51 (2026-12-16)

Owner changed bank WB modes C1 AUTO, C2 DAYLIGHT, C3 KELVIN 5000 K, C4 SHADE; adjusted shared WB shifts separately through shooting-menu WHITE BALANCE (custom bank menu does not show shift grid). Owner then created a new X Acquire backup. PnP X100F WPD OK. Read-only analysis on verified private copies; new 5,660-byte backup and exclusive second copy SHA-256 matched; unchanged baseline/control hash rechecked. Evidence `docs/evidence/xacquire-backup/2026-12-16-wb-shift-probe-1851.json`.

PASS: C2/C3/C4 mapped WB changes and C3 raw Kelvin index 10 = 5000 K; C1 and C5-C7 mapped values unchanged. Exactly 11 changed bytes (4 known bank fields, 7 unmapped, 0 identity range). WB-shift candidates (zero-based file offsets): AUTO R 408 (9->8), Kelvin R 416 (9->6), Kelvin B 417 (9->10), DAYLIGHT B 419 (9->7). All four fit raw=9-shift. Adjacent AUTO B 409 and DAYLIGHT R 418 remain 9 and are hypotheses only. Other changed offsets 406, 442, 745 unresolved; active WB changed in the experiment, so this does not establish a checksum rule. No bank names established.

Next controlled confirmation: leave C1-C7 unchanged; only use main shooting-menu WHITE BALANCE to set AUTO R-2/B+1, DAYLIGHT R+2/B-3, KELVIN 5000 K R-4/B+4, finish on SHADE R0/B0 (same final mode). Create a new backup without overwriting old files. Compare expected raw six offsets (408=11, 409=8, 416=13, 417=5, 418=7, 419=12), check unexplained offsets and other bytes; results pending. All other modes, checksum, restore and standalone remain unqualified.

Pre-documentation checkpoint ZIP and redacted evidence created exclusively and verified. No direct camera writes, SD access, restore, flash or permission changes by agent.


## Real X100F WB second differential confirmation, 18:56 (2026-12-16)

PASS: owner made new 5,660-byte X Acquire backup with AUTO R-2/B+1, DAYLIGHT R+2/B-3, KELVIN 5000 K R-4/B+4, finished SHADE R0/B0. Original and exclusive private copy hash-match. Compared with owner backup at 18:51: exactly 6 changed bytes, all six predicted values match, zero slot, identity or unexplained changes. Evidence `docs/evidence/xacquire-backup/2026-12-16-wb-shift-confirm-1856.json`. Confirmed zero-based file layout (shared per mode): AUTO R/B 408/409, KELVIN 416/417, DAYLIGHT 418/419; decoded value=9-raw, observed raw span 5..13. Other WB modes and raw outside observed span remain unqualified. No checksum byte changed for this exact WB-only transition, not a universal checksum proof. Unknown offsets 406/442/745 unchanged in this transition.

Updated read-only `tools/x100f_backup_inspect.py` to expose shared WB shift separately from slots; `diff` now separates shared WB changes from slot and unexplained bytes. Three synthetic tests added, preserving unknown-mode/raw fail-closed behavior and redaction. Pre-edit checkpoint `D:/Projects/ZiQuiKaAt-FujiOS-checkpoints/ZiQuiKaAt-FujiOS_2026-12-16_pre-wb-mapping-1856.zip`, exclusive creation, all four original files verified.

QA PASS: `python -B -m unittest discover -s tests -v`, 49/49 (1.397 s), exit 0. Readback using newly updated inspector on private second probe copy: AUTO -2/+1, KELVIN -4/+4, DAYLIGHT +2/-3; 6 shared changes, 0 slot/unmapped/identity, exit 0. Both pinned upstream working trees clean. No camera write, restore, flash, SD or permissions touched by agent. Standalone NOT RUN; further modes/checksum/recovery qualification pending.


## Real backup to portable recipe library (2026-12-16)

New host-only `tools/x100f_recipe_export.py` transforms an existing exact-layout X Acquire DAT into seven JSON recipes compatible with `preset_vault.py`. Preserves decoded fields, raw-field provenance, inactive/unmapped distinction, an independent per-recipe snapshot of shared WB R/B, source hash and generated bank names. Unknown values are null and listed as unresolved, strict `--require-complete` refuses any unresolved active field, output is new JSON only and camera_apply_authorized always false. Six synthetic QA tests added including strict rejection, no overwrite, malformed/unknown values, inactive monochrome color, independent WB snapshots, and redundant 255-recipe vault roundtrip. No DAT modification or PTP access.

PASS: `python -B -m unittest discover -s tests -v`, 55/55, 1.458 s, exit 0. Actual private 18:56 backup read-only export and import into a temporary redundant vault: seven recipes, six portable-complete; C4 SHADE shift unresolved. Readback equals original exported structure; SHA-256 of private DAT unchanged. Temporary QA vault removed by its scoped context; no existing vault or user file changed. Recipe naming generated (C1-C7), not inferred from backup. Portable-complete does not establish restore or hardware compatibility. New source/test files exclusive creation and pre-edit documentation checkpoint verified.

Next: remaining stock WB-mode differential mapping (owner action pending); no restore or firmware changes without separate approval and proven target recovery.


## MSI active development copy and 9 standard WB modes (2026-12-16 23:38)

Owner copied project, checkpoint, scratch and private backup folders from JUNSU to `C:/Projects/` on MSI and connected the X100F successfully (WPD X100F OK). Use `C:/Projects/ZiQuiKaAt-FujiOS` as the current active working copy; JUNSU is offline, keep its earlier state as historical copy, do not write to both divergent trees. MSI Python 3.12.10. Baseline copied workspace 55/55 host PASS, catalog exit 0, Fujimod `d2310b0f505337023f3e41883c2ecd9c15c56337` and FujiHack `3f14615cf0c92e8a9d35aca00f67bb8f4733b2b3`, clean. The earlier 2.12 research catalog still lacks DRAM extent and application startup; owner camera 2.11, no firmware upgrade.

Owner third probe backup 23:38, length 5660, hash matched exclusive private copy; SHA-256 of copied 18:56 backup matches prior JUNSU evidence. Compared 18:56 to 23:38: exactly 12 changed bytes, neutral raw 9 to uniquely predicted values, zero other/slot/identity changes. New confirmed standard WB R/B offsets SHADE 420/421, FLUORESCENT_1 422/423, FLUORESCENT_2 424/425, FLUORESCENT_3 426/427, INCANDESCENT 428/429, UNDERWATER 430/431. All nine standard WB modes measured; mapping 9-raw within combined observed span raw 3..15 (+6..-6). Three custom measurement modes and outside-span raw values remain unqualified; no checksum byte changed for this controlled transition, not universal proof of no checksum. `docs/evidence/xacquire-backup/2026-12-16-wb-shift-confirm-2338-msi.json`.

Updated inspector and three synthetic tests after verified checkpoint `C:/Projects/ZiQuiKaAt-FujiOS-checkpoints/ZiQuiKaAt-FujiOS_2026-12-16_MSI_pre-wb-standard-complete.zip`. QA 58/58 PASS (1.317s), real DAT inspection PASS all 18 R/B values; diff 12 shared, 0 unmatched. Strict recipe export 7/7 portable-complete, temporary vault redundant and exact readback. Persistent new JSON in private camera-backups `FUJIFILM_X100F_20261216_2338.recipes.json`, verified against temporary export, DAT SHA-256 unchanged. No camera apply, restore, SD write, flash, permission or NAS access. Next qualify retention failure separately with owner-controlled normal shutdown and battery removal only after clear consent (the test may lose settings), then assess supported restore only under separate approval; standalone blocked by exact target execution/recovery evidence.


## Real X100F retention failure reproduced (2026-12-16 23:50 MSI)

Owner supplied before/after camera photos and reported normal shutdown, main battery removal for 120 seconds, and new X Acquire backup after start wizard. Before camera display 17.12.2026 11:45 AM; after START MENU language selection, exact clock and active bank unobserved. Both private DAT pairs independently hash-verified (5660 bytes each). Before/after comparison: 27 changed bytes, 18 shared WB axes reset to 0 across all nine standard modes; C2 DAYLIGHT -> AUTO, C3 KELVIN 5000 K -> AUTO (Kelvin index reset), C4 SHADE -> AUTO, seven film simulations unchanged, five unmapped offsets 295/297/406/442/745, zero identity-range changes. Other mapped bank values unchanged, but originally neutral values do not prove non-neutral retention. Real retention failure reproduced; component cause and full reset extent not proven. Evidence docs/evidence/xacquire-backup/2026-12-16-retention-confirm-2350-msi.json; pre-edit ZIP checkpoint verified. No device write, restore, flash, NAS access or permission changes by agent. Preserve pre-loss backup and recipe JSON; post-loss backup is diagnostic only. Next assess official unchanged same-camera X Acquire restore with separate explicit owner approval and readback/recovery qualification; firmware and standalone NOT RUN.


## Real same-camera official X Acquire restore PASS (2026-12-16 23:56 MSI)

Owner explicitly authorized unchanged 23:38 DAT via official software, reported restore and fresh backup complete. New 23:56 DAT and exclusive private copy are bit-for-bit identical to original 23:38 DAT, 5660/5660 bytes matching, SHA-256 20e77503cdff17c9063694cc81dfe13a1ea308c015558053440448ab664d12ba, zero unmatched bytes. Diagnostic 23:50 -> 23:56 restores all 27 changed bytes, including C2/C3/C4 WB and C3 5000 K, all 18 standard WB axes and five previously unmapped offsets. All 70 currently decoded bank fields across 7 banks match. Three backup pairs verified. Evidence docs/evidence/xacquire-backup/2026-12-16-restore-confirm-2356-msi.json and pre-restore preflight evidence; exclusive pre-doc checkpoint verified. PASS only for same-camera stock X Acquire settings roundtrip in this experiment; UI operation was owner-performed, not agent-observed. Date/time and measured custom WB outside vendor restore scope; no postrestore unplugged shooting/reboot, repeated swap, modified DAT, custom firmware, direct PTP writer, or standalone recovery qualified. No root cause established. Keep 23:38 and 23:56 as verified recovery files; diagnostic 23:50 not a recovery source. No firmware, SD, permission or NAS changes by agent.


## Standalone recipe storage core - host prototype

New standalone/ original freestanding C99 core with maximum 255 records, independent per-recipe WB values, two-slot versioned CRC32 journal, exact readback and fail-closed conflict/incompatibility/IO handling. Separate Linux x86_64 GCC host C QA PASS for 255 records, 50 reopens, all 208 torn-write positions on two-recipe snapshot, full-write uncertainty, corruption fallback and Python-C synthetic binary compatibility. ASan/UBSan PASS with LeakSanitizer disabled due host ptrace limitation. MSI existing tests 58/58 and new packer 3/3; catalog verification PASS, pinned upstream working trees clean. Actual private 23:38 seven JSON recipes matched original DAT; encoded 688-byte private ZQF1 and checked all per-record fields against known observation; source DAT and JSON unchanged. Actual private blob checked on MSI in Python; C validated synthetic blob only. No device driver or settings setter, no target storage/power durability proof, no actual application of recipe, firmware or SD changes. Desired active ID unset, not inferred. Evidence docs/evidence/xacquire-backup/2026-12-16-standalone-core-host.json. Pre-doc checkpoint verified; source files independently hash-verified on MSI.


## 2026-12-17 - X100F SD/RAM route audit, MSI

Compared pinned Fujimod d2310b0f505337023f3e41883c2ecd9c15c56337 and preexisting public scratch dc31cfcfccee82ee8cab9cc578d157411b60726c: identical SHA-256 for firmware, progress and recovery catalog files; only X100F 2.12 recovery record. Catalog asserts third-party camera RAM code and stock SD v1 boot PASS; custom SD boot and XPP v2/autostart NOT RUN, card file stage NOT RUN, settings layout stale, file_api and cold_start metadata absent. Identity and 10 region bounds PASS as metadata only; no measured DRAM or owner startup proven. Owner previously displayed 2.11, mismatch blocks use of reference. Even hypothetical matching 2.12 does not establish owner hardware safety. Official 2.12 addresses a Camera Remote freeze, not documented retention fix. New read-only tools/x100f_sd_route_audit.py and six regression tests; regular 64/64 + standalone packer 3/3 PASS; upstream checkouts not edited. Evidence docs/evidence/stock-boot-gate/2026-12-17-sd-route-audit-msi.json. Pre-doc checkpoint verified. Need exact-version source and authorized target-specific execution/recovery basis, isolated test SD, and separate explicit hardware approval. No binary, firmware/card changes, or NAS interaction.


## 2026-12-17 - Physical FAT32 media storage QA on MSI

Owner confirmed existing photo backup and explicitly authorized only new isolated QA directory. Device verified E: removable FAT32, MBR, 31,902,400,512-byte volume; 1,323 DCIM files/29,241,368,628 bytes match prior JUNSU backup summary. Created E:/ZQQA_20261217_001 only; 255 synthetic recipe ZQF1 records per snapshot, two copies (48,992 bytes combined), 50 fsync/replace/readback cycles, deliberate partial replacement of older QA slot only and valid fallback, replaced with verified repair; highest generation 53. DCIM relative path, size, mtime manifest unchanged; no fresh full photo-content SHA read. Root entries unchanged except QA directory. Evidence docs/evidence/xacquire-backup/2026-12-17-fat32-storage-qa-msi.json and archived exact one-time run script. Physical SD through host Python adapter, not C core target hardware; no safe eject/reinsert remount yet, no actual cut power, target file HAL, settings apply or boot. No format, photo writes/deletion or boot/firmware files. Pre-doc checkpoint verified.


## 2026-12-17 - SD remount retention PASS (host)

Owner reported reinserting the test SD after safe-eject request. MSI reidentified the card and both 24,496-byte synthetic ZQF1 copies match SHA-256 exactly; CRC, generation 52/53, all 255 IDs and independent WB axes verified for each. DCIM metadata manifest unchanged (1323 files, 29,241,368,628 bytes). Evidence docs/evidence/xacquire-backup/2026-12-17-fat32-remount-confirm-msi.json. No SD write in this turn. Physical removal timing not agent-observed, no interrupted power failure or camera-side storage/firmware boot.


## 2026-12-17 - Stock 2.12 and X-T30 SD Lab reference review

Owner reported official 2.12 update successful; independent version screen not available. Official DAT matches pinned X100F source length and SHA-256. Retention failure repeated on 2.12 (28 changed bytes; all 18 tested WB axes zero, C2-C4 WB and C3 Kelvin reset; owner confirms 2017 clock and START MENU). Official X Acquire unchanged 01:33 DAT restore and 02:04 backup are bit-identical, 5660/5660, verified private pairs. Clock restore not established. Fresh strict 7-recipe JSON and 688-byte private ZQF1 packed from 02:04 baseline, bit-identical to 2.11 recipe blob, CRC verified; no camera application.

Reference https://github.com/greent0r/xt30-sd-lab: original X-T30 2.01 only; one-camera SD boot report, fast 5-6 s manual timing, distinct standard/fast boot pairs. Early black screen, unresponsive power switch and setting loss reported; no model transfer, flash, or auto-start proof. MIT covers original tools/docs only. Adopted independent read-only SD pair guard, not upstream source or binary; rejects mixed/unknown/foreign pairs and co-located stock DAT. No approved X100F pair in registry. 72 project + 3 packer tests PASS (8 new guard tests). X100F 2.12 catalog now matches owner-report version and exact stock DAT; file API, cold start, DRAM extent, board, reset inputs and application startup still missing. Hardware generation/execution/flash BLOCKED. Evidence: docs/evidence/stock-boot-gate/2026-12-17-xt30-sd-lab-reference-and-x100f-212-msi.json. No camera, SD, NAS, permission or upstream repository changes.


## 2026-12-17 - JUNSU migration, XPP reference research and logical apply prototype

Owner designated D:/Projects on JUNSU as active; checked hashes of current private backup pair, 2.12 official DAT, ZQF1 and prior guard files against MSI. 72 project + 3 packer tests passed on JUNSU. X-T20 2.11 is stronger same-SoC reference than X-E3: pinned catalog third-party claims SD v1 custom and XPP v2 boot plus menu PASS on X-T20; X100F 2.12 custom boot and menu NOT RUN, settings layout stale, file API and cold start absent. X-T20 DRAM/board and addresses are not X100F evidence. XE2-Mod X-E2 4.11 is different EXR II; README claims expanded films/FX and RAM SD boot, limited real camera verification, no source implementation located, no binaries obtained. Recipe SD loading is future work there. No upstream code imported.

Added original standalone/recipe_apply.h, recipe_apply.c and test_recipe_apply.c: abstract logical active-state and all nine shared WB groups; validates before applying, changes only selected mode's shift and checks complete readback; single attempt to restore previous state on failure, distinct UNCERTAIN if rollback unverified. No change to recipe journal, no target driver or addresses. Linux GCC 14.2 strict C99 + ASan/UBSan PASS (LSan disabled), 255 selections, 32 partial-write positions, silent corruption, read failure and rollback ambiguity. Core source hashes matched JUNSU; new source copied exclusively and verified. No real camera, SD, NAS I/O or custom execution. Hardware route still BLOCKED. Evidence docs/evidence/stock-boot-gate/2026-12-17-junsu-xpp-reference-apply-host.json.


## 2026-12-17 - Integrated host-only startup recipe runtime

JUNSU 13:38 official X Acquire readback identical to verified 02:04 backup after migration. Owner confirms stock 2.12; Windows PnP X100F WPD OK. Current public FujiMod X100F catalog still has third-party stock SD v1 PASS, custom SD/menu not run, no application startup record, no DRAM extent/file API/cold start. No hardware access attempted.

Added recipe_runtime.h/.c and test_recipe_runtime.c. Explicit selection checks journal, persists desired ID, verifies journal readback, then tries logical apply; startup restore reads desired without writing journal. Desired and applied verification are separate; storage uncertainty prevents apply, camera uncertainty locks current session. No durable uncertainty marker or hardware power-loss guarantee; new session requires explicit qualified recovery. Host C QA with matched source (GCC 14.2 strict C99 + ASan/UBSan): 255 selected intents, 50 mock cold boots, disabled selection, torn commit fallback, rollback and uncertainty PASS; no 50 physical swaps. New files transferred exclusively/hash verified. 75 Python tests rerun on JUNSU. No camera/SD/NAS writes, no firmware payload. Evidence docs/evidence/stock-boot-gate/2026-12-17-junsu-startup-runtime-host.json.

## Recipe picker takeover (JUNSU, 2026-12-17)

All 18 standalone file hashes matched staging baseline; only the three
picker source/header/test files differed in staging. No other source
changes were merged. Before the merge, main 92/92 Python, 3/3 packer,
8 picker groups and three legacy C suites passed; initial staging 12
picker groups passed. Review added occupied-but-unlinked stock slot,
saved slot read failures, compare race and failed post-commit readback
tests; 13 groups passed. Three files merged after hash recheck, backup at
D:/Projects/ZiQuiKaAt-FujiOS-checkpoints/picker-pin-20261217-181445.
Re-tested main: 92/92, 3/3, 13 picker groups and three legacy C suites,
scripted console demo; all exit 0. Logs in evidence/picker-pin-20261217.
No preset vault rebuild or modification. No real camera access or writes.
Native gate: [X100F native integration](X100F-NATIVE-INTEGRATION-GATE.md).


## Compact recipe reader and ARM audit (JUNSU, 2026-12-17)

Staged, tested and merged 8 modified + 2 new C/header/runner/test files
after hash comparison; packer and preset vault unchanged. Prior main
backup D:/Projects/ZiQuiKaAt-FujiOS-checkpoints/compact-picker-20261217-183146.
Added ARM object audit runner. Main verified 92 Python + 3 packer + 30
picker groups (13 each old/new, 4 new) + 3 regressions and scripted demo.
ARM ELF32 relocatable compile PASS for four code units, size probe PASS,
no link or deployable image. Report in docs/evidence/compact-picker-20261217.
Compact catalog 1,300 B (ARM) vs full workspace 49,004 B. Native ABI and
hardware unverified; no camera/SD writes.


## X100F native color scope (JUNSU, 2026-12-17)

Verified compact checkpoint hashes, staged and merged five changed
apply/test files plus one public reference audit tool. Backup
D:/Projects/ZiQuiKaAt-FujiOS-checkpoints/native-color-scope-20261217-184330.
All 92 Python, 3 packer, 30 picker groups, 3 C regressions and 4 ARM
objects pass. Evidence audit confirms 12/12 member IDs but 9 comment/name
mismatches, 12 WB pairs, exact model identity; positive plus four
tamper refusals. Packer, ZQF1 storage, existing library and primary SD
unchanged. Public native filesystem API still missing, menu/setting ABI
unqualified. No installable image, link, camera interaction or card writes.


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


## MSI offline native reverse engineering (2026-12-17)
Owner authorized offline analysis. Exact official X100F 2.12 source unchanged; XPan/FujiMod plans match, 10/10 decoded regions, 6/6 catalog fingerprints, 7/7 stock anchors. Ghidra 12.2: 8 + 25 focused candidate decompilations. Material finding: nominal ISP apply may call a bank-zero UI setter and storage backend. No safe native apply-only API established. REA reference pinned; runtime not supported for raw ARM on MSI Windows. No camera access, injection, boot artifact or SD write. See X100F-OFFLINE-NATIVE-RE.md and evidence/offline-native-re-20261217/result.json.


## MSI SD Boot v1 baseline, 2026-12-17
Chosen full preloaded RAM baseline first, before fast XPan hooks. Exact stock inputs 10 region hashes, 5 BSS, 5 boot-edit preconditions, DDR header digest and 4 words pass. Read-only XPan preload locator found 2 raw loaders, 3 call sites, 2 padding ranges. Shared recovery builder includes DAT; reject updater and all extra filenames on first isolated test card. 103/103 host tests, packer unchanged. No image generation or camera/SD action. Dynamic boot and owner-specific backup/recovery not qualified. See X100F-SD-BOOT-PLAN.md.


## MSI isolated ARM preload / completion checks (2026-12-17)

65,545 helper cases, 11 wrapper scenarios and 24 completion-tail scenarios passed on MSI isolated ARM emulation; 115/115 current host regression tests. Twelve additional Ghidra functions analyzed. With valid preload flags, a synthetic cache-coordination failure can still yield helper zero; a nonzero loader result is reported to the optional completion callback but common local state updates and continuation still occur. Real coordination, CP15, callbacks and boot not exercised. Private backup inventory has no full 64 MiB owner flash dump or independently verified calibration backup. Reviewed XPP flash reader changes volatile RAM and must not be run without separate approved safe procedure. Gate remains BLOCKED. No boot image, camera/SD access or modification. Stock hashes and vault packer unchanged. See X100F-SD-PRELOAD-EMULATION.md and docs/evidence/sd-preload-helper-20261217/result.json.


## MSI deeper preload affinity and recovery check (2026-12-17)

45/45 bounded ARM scenarios across nine actual stock function slices; 25 helper-zero nested errors and 16 helper-zero unrestored synthetic masks. Real scheduling/migration, CP15 and lock operations stubbed. New host-only publication transaction contract 16/16 unit groups, no native adapter or handoff permission. Exact-stock 32 KiB flash control verified; new streaming 64 MiB pair verifier 13/13 unit groups (synthetic full-size test only). FujiMod public X100F progress reports flash backup PASS, RAM mod NOT RUN, emulator 0/17; no owner capture/restore verification. Stock write/erase paths still present during SD boot. 144/144 host regression tests. Stock inputs and packer unchanged. Physical gate BLOCKED, no boot files or hardware/Card I/O. See X100F-SD-PRELOAD-AFFINITY-RECOVERY.md and docs/evidence/sd-preload-affinity-20261217/result.json.


## MSI original C preload guard (2026-12-17)

New independent C research guard with ownership lease, paired state readback, two core receipts and bounded recovery. 730/730 Windows/ARM emulator/Python equivalence cases, 8 host invalid-descriptor checks; 135/135 isolated guard+stock-software cases, all 25 prior helper-zero nested errors blocked and no ready without synthetic cache/migration proof. Correlated false adapter receipts remain an explicit counterexample; no native proof. ARM 1,580 B text, max observed guard stack 232 B; exceeds original 80 B helper slot, independent placement/stack/adapters unqualified. Thumb 940 B (restricted IT 960 B) compile only, emulated run FAILED; retain ARM research profile. Four offline flash reader range hashes derived from verified private analysis image, no owner full flash/calibration/restore verification. 144/144 host regressions; unchanged stock and preset packer, no camera/SD/boot files. Gate BLOCKED. See X100F-PRELOAD-GUARD-C.md and docs/evidence/preload-guard-c-20261217/result.json.


## MSI memory ownership and compact ARM synthetic arena (2026-12-18)

Exact 10 initialized + 5 BSS intervals, 2 padding allocations, 19 KiB upstream zero candidate adjacent to 16 KiB MMU table; four stock clear slices and MMU argument setup PASS, real CP15/scheduler not run. Original guard+compact direct ARM fully linked at two synthetic bases, 7,008 B text + 5 B RO, RX/RW separated, canaries intact; 1,704 B changed stack pattern. Each link passed 255 menu selections, 255 core applies/readback, 3 direct OK-to-shooting events; C1-C7 save disabled only in compact profile. Estimated direct 16,272 B within 19,456 B; full 65,168 B does not fit. 151/151 host + 3/3 packer tests. Stock and packer unchanged, no SD/camera/boot image. Runtime ownership and native adapter still UNQUALIFIED; gate BLOCKED. See X100F-MEMORY-OWNERSHIP.md and evidence/memory-ownership-20261218/result.json.



## MSI stock settings dispatch and conversion audit (2026-12-18)

37 exact-model property branches (12 color storage candidates, AFALL negative control, 24 WB shift fields); 22,838 bounded ARM cases PASS across slot/bank readback, WB shifts, conversion tables, lower software parameter shadow and intercepted UI wrapper. 3,246 expected unsupported conversions, 26 mock storage-read errors still proceed to write. Exact 5000 K raw code 10/internal 20 and WB signed table 9-minus-shift verified numerically, complete recipe mapping and real ISP not qualified. 402 used BSS bytes zero in offline image; zero is not ownership. Exact catalog labels replace XPan comment assumptions; AFALL excluded, Custom WB protected. 158/158 host + 3/3 packer tests. Stock/preset unchanged, no camera/SD/boot file. Gate BLOCKED; see X100F-PROPERTY-DISPATCH.md and docs/evidence/property-dispatch-20261218/result.json.


## MSI isolated color policy and software-shadow route (2026-12-18)
22/22 focused Ghidra decompilations read-only, 196 stock policy entries, 8 context IDs (labels unknown), 1,960 policy inputs / 7,840 actual policy calls, 2,462 stock isolated color-route cases, 1,200 aggregate WB cases PASS. 971 color substitutions/suppressions including 484 suppressed; 166 converter-error-positive writes; 432 WB modifications/suppressions. Offline exact-numeric projection guard: 1,348 color eligible / 1,114 refused, 576 WB eligible / 624 refused including protected custom WB controls. Eligibility is NOT permission to invoke stock adapter. 167/167 host + 3/3 packer tests. Original DAT, decoded image and preset packer hashes unchanged. Actual ISP publication, real output colors, native adapter, SD boot and owner recovery remain UNQUALIFIED. No camera/SD access, boot files or firmware modifications. Gate BLOCKED. See X100F-COLOR-ROUTE.md and evidence/color-route-20261218/result.json.

## MSI recipe projection and special film branch (2026-12-18)
307 logical-to-native numeric entries cross-checked against pinned legacy/wire definitions plus exact stock conversion tables; 983 actual ARM converter calls, 31 stock Kelvin points (packer stays 5000 K). Existing 255 QA x 16 context/flag combinations: 2,805 exact / 1,275 refused; new in-memory 135 film/WB combination QA: 472 exact / 1,688 refused; two existing private seven-bank snapshots each 60 exact / 52 refused, six color films exact in ten contexts/flags, ACROS blocked. 1,192 stock isolated color and 3,792 WB route executions; field aggregation not a native transaction. Exact private DAT/JSON/ZQF1 and other input hashes unchanged. No actual 255 owner-created catalog used/rebuilt. Special film menu fragment 157/157 cases, 40 remembered subtype cases, 229 intercepted bank-zero setting wrapper calls, 157 intercepted followups, 4 converter-error positive shadow writes; no actual wrapper/persistence executed. Context-label semantics, special film native direct apply, actual ISP, native transaction, RAM ownership and recovery still unqualified. 181/181 host + 3/3 packer tests. No camera/SD access or boot files. Gate BLOCKED. See X100F-RECIPE-PROJECTION.md and evidence/recipe-projection-20261218.

## MSI community preset library (2026-12-18)
New local-vault initialized from exact existing 7-bank 2.12 export + 100 distinct curated public numeric recipes (IDs 8-107). 51 X-Trans III-compatible, 46 other-sensor dial-compatible, 3 explicit approximations; 9 of 2024 X-Trans III Top 10 independently verified from primary pages; Custom-WB Portra 400 excluded. 83 color / 17 B&W/Sepia. 77 new packable + 23 staged unchanged pending extended Kelvin/WB encoding; 84 total ZQF1 records / 8,080 B, existing C core validates actual data on MSI. Vault redundant two matching snapshots, original DAT/packer/private JSON intact. 188/188 host + 3/3 packer tests. Physical apply gate remains BLOCKED. No SD/camera/firmware writes. See X100F-COMMUNITY-100.md and evidence/community-100-20261218/collection-report.json.


## MSI ZQF2 extended logical recipe library (2026-12-18)
107/107 existing records (7 originals + 100 community) packed with all 31 Kelvin values and WB shifts -9..+9; 23 previously staged V1 recipes now host-encodable. 10,288 B, same record width and 255 cap. Separate compile-time ZQF2; default ZQF1 and existing packer/vault files preserved, cross-format rejection. Both full and compact C picker profiles passed 107 actual + 255 synthetic direct OK mock readback, rollback/refusal; optional C7 save tested on full mock only. 188/188 host + 3/3 original packer, full/direct C regression pass. Native V2 ARM build/ownership, actual ISP, camera, SD boot, recovery unqualified/not run. Gate BLOCKED; no hardware, SD, or firmware writes. See X100F-ZQF2-EXTENDED.md and evidence/kelvin-wb-v2-20261218/result.json.


## MSI Recipe Library scene session (2026-12-18)
Handoff matched exact 107 ZQF2; root no Git metadata, pre-edit source/vault hash checkpoint. New original C Fn3/quick/All/temporary preview/OK/Back contract, independent state and preview-clear/commit receipt, ISO/lease/refusal/lock, no C1-C7 in scene. MSI 188+3 existing tests, new 25 groups x 2 profiles with 107 real library records each; ARM and Thumb CPU mock 107+255 each pass. Temporary ET_REL ARM 10,839 B / Thumb 6,915 B, scene 2,220 B, screen 660 B; native placement and mixed interworking unqualified. Published X100F ROM SD path plausible, no qualified native runtime FS/LCD/input/ISP or owner recovery. No JPEG, camera/SD/firmware writes, boot image or PC UI. Deployment BLOCKED. See X100F-SCENE-SESSION.md and evidence/scene-session-20261218/result.json.

## MSI native-reference checkpoint (2026-12-18)
Exact decoded X100F 2.12 image: 8 ARM immediate-pair label references,
39/39 focused read-only decompilations and 9 direct file-wrapper call sites.
Independent mode-0 read callers, asynchronous callbacks and likely seek
operation (11 candidate sites); no native backend, mount/lease, timeout,
Fn3 event dispatch, renderer or ISP publication qualification. Unbounded
stock wait and invalid-handle loops prohibit direct UI binding. 195 Python
regressions + 3 packer PASS; verified firmware and 107 pack hashes unchanged.
No PC UI, camera/SD access, executable boot artifact, flash or real JPEG.
Deployment BLOCKED. See X100F-NATIVE-FILE-MENU-REFERENCES.md and
evidence/native-reference-20261218/result.json.

## MSI community X-T30 reference / X100F native menu checkpoint (2026-12-18)
Verified 10 reference blobs from ngunhunju/xt30-firmware commit 4739521;
author-reported X-T30 hardware mod is C1-C7 based; beyond-seven SD loader
still planned. Exact X100F strict paired-table audit finds 4 XPan controls,
5 Film Simulation, 3 ACROS, 3 MONO descriptors; Fn family 28-entry parent
and 15-row film child. 256/256 actual stock lookup cases in isolated ARM
(133 mapped, 123 invalid, stack-only write). Six focused Ghidra analyses:
stock descend/ascend command route identified, contextual QUICK_MENU_POS
bank-0 setter blocks unrestricted binding. Physical Fn3, renderer, SD and
ISP remain unqualified. Host 205 + packer 3 PASS, exact preset/firmware
hashes unchanged. No camera/SD write, PC UI, boot artifact or real JPEG.
BLOCKED. See X100F-COMMUNITY-MENU-REFERENCE.md and evidence/community-menu-reference-20261218/result.json.

## MSI X100F native Fn route (2026-12-18)
Exact labels correct earlier parent identification: key 4 QUICK_SELECTABLE,
3 QUICK, 13 FUNC_FILM_SIM (9 rows). Fn3 selector index 2 / FUNC3_SET.
Film display-domain 8 converts to raw 9, creates request 13; DR display
9 maps raw 8 / request 12. 14 stock logical-event, 32 stock converter and
64 stock dispatch cases (32 allow/32 deny) PASS in bounded CPU emulation;
guard/current slot/diagnostics stubbed, selected Fn state synthetic,
mailbox consumer/physical key/renderer unqualified. 12/12 Ghidra
decompilations, 212+3 regression PASS, exact DAT/decoded image/107 pack/
packer hashes unchanged. No hardware access, SD writes, firmware
modification, boot image or camera JPEG. Deployment BLOCKED.
See X100F-FN-ROUTE-20261218.md and evidence/fn-route-20261218/result.json.

## MSI native menu consumer and selection (2026-12-18)
32 exact stock-emitted requests consumed in 60 synthetic contexts each:
1,920/1,920 root descriptor and row-preparation passes, including 480 Film
Simulation, 128 bad-tag native rejects. Native descriptor lookup, state
initialization, row count/remembered selection and clear tested; six side
effect callbacks stubbed, snapshot copy modeled, stops before visibility.
3,072 actual initial Film value reads (2,856 expected unsupported), 256
actual row lookup cases, 3 convertible without shortcut row; no callbacks
stubbed in this latter independent audit. 6/6 focused decompilations,
227+3 regressions PASS; exact firmware and 107 pack hashes unchanged.
No physical input, LCD renderer, ISP publication, camera JPEG, SD writes,
boot artifact, PC UI or flash. Deployment BLOCKED. See
X100F-MENU-CONSUMER-20261218.md and evidence/menu-consumer-20261218/result.json.



## MSI takeover: native visibility orchestration and policy boundary (2026-12-18)
Verified original checkpoint, 227+3 baseline and 328 pre-edit files backed
up/hashed. One actual stock-emitted Fn3 logical packet, 648/648 new bounded
stock visibility orchestration cases: 512 binary masks, 64 mixed, 72 uniform;
5,832 modeled per-row visibility callbacks, 37 no-selectable cases, 99
convertible without native row. Actual stock active getter/count/selection
adjustment, exact UI writes and non-stack canaries; never apply stock fallback
as recipe. Separate 18/18 actual policy entry/converter cases; SAME 18
extended to common first unexecuted Film gate, max 267 instructions. Native
packed scratch producer and subsequent subsystem calls unqualified; no policy
completion, LCD/EVF, real Fn3, SD lease, ISP publication or real JPEG.
242+3 regression PASS, exact stock/preset/packer hashes intact. No camera,
card, USB, boot image or flash operations. Deployment BLOCKED.
See X100F-MENU-VISIBILITY-20261218-RESUME.md and
evidence/menu-visibility-20261218-resume/result.json.



## MSI Film policy packed scratch / nested eligibility gate (2026-12-18)
Continues visibility gate without redoing presets/scene. 332 pre-edit files
copied and byte-verified. Stock fixed shared BSS packed producer 817 ARM
instructions, 131 call sites/15 targets, 122-byte extent/117 written bytes.
Actual four-byte matrix wrapper/evaluator 6,912/6,912 PASS, 82 substitutions,
stack-only writes. Actual producer/getters/converters/matrix/comparison
324/324 prefixes, zero callbacks stubbed; 120 intermediate status-2.
Separate 324 tail cases across 8 numeric mode IDs + negative control:
90 actual status-3, 60 actual status-2 returns; 174 nested route prefixes,
same 174 extended to common inner eligibility gate (NOT invoked).
Do not sum overlapping grids or claim successful visibility status 0.
Shared scratch ownership/serialization, actual LCD/EVF, real Fn3,
SD lease, ISP and recovery unqualified. 258+3 regressions PASS,
exact DAT/decoded pack/packer hashes unchanged. No camera/SD/USB/flash/boot
artifact/real JPEG. Deployment BLOCKED.
See X100F-FILM-POLICY-20261218-RESUME.md and
evidence/film-policy-20261218-resume/result.json.


### 2026-12-18 — Film eligibility continuation (MSI)
- Resume checkpoint: all 174 previously stopped Film cases execute the actual inner eligibility gate and return 1 with balanced stack; 174/174 then reach internal shared status 0, stop before unqualified callback 0xb52064. No callback stubs, no full outer policy return claimed, no renderer or physical camera verification.
- New offline audit tools/x100f_film_eligibility_audit.py; six boundary tests; 264 project + 3 standalone tests pass. Exact X100F 2.12 stock identity, previous 107-recipe pack and packer unmodified.
- Evidence: docs/evidence/film-eligibility-20261218-resume/result.json and docs/X100F-FILM-ELIGIBILITY-20261218-RESUME.md. Private result film-eligibility-20261218-07.json.
- Pre-edit checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\film-eligibility-pre-edit-20261218-122643 (336 source files verified).
- Next: qualify callback 0xb52064 and downstream state ownership without forcing success or accessing real camera/SD/USB. Boot, flash, deployable payload, physical Fn3/live view/apply/JPEG remain unqualified and unauthorized.


### 2026-12-18 — Film caller callback continuation (MSI)
- Continue 174 actual accepted-prefix cases at 0xb52064. Six explicit root/probe/snapshot/scene synthetic fixture replays per checkpoint: 1,044 balanced native callback returns (174 null-root control + 870 prepared Film-root cases). Prepared descriptor from actual stock registry, fixture inserted at callback boundary; no live menu claim. Max 382 instructions, stack-only writes and seven bounded BSS reads; no callback stubs.
- Each replay executes next callback 0xc1446c prefix, max 64 instructions from first return; all stop at attempted byte read 0x1122ecb in active software settings region. Exact property/runtime owner/domain still unqualified; no second callback return or outer policy return claimed. Probe byte 0x11a8b38 remains synthetic, its values 0/1/255 did not change observed boundary.
- New offline tools/x100f_film_callback_audit.py and eight new tests. 272 project + 3 standalone tests PASS. Existing 107 recipes and packer unchanged. No camera, SD, USB, boot, flash, deployment artifact, real JPEG or C-slot writes.
- Evidence docs/evidence/film-callback-20261218-resume/result.json; report docs/X100F-FILM-CALLBACK-20261218-RESUME.md; private result film-callback-20261218-09.json.
- Pre-edit checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\film-callback-pre-edit-20261218-124417 (340 verified files).
- Next: qualify exact settings field at 0x1122ecb before further offline second callback execution; no assumed success, no deployment.


### 2026-12-18 — Function Lock ownership / actual full Film policy return (MSI)
- All 1,068 nonzero catalog property getters return in read-only synthetic RAM. Prior blocked byte 0x1122ecb uniquely identifies property 309 UI_SETP_FUNCLOCK_KIND (domain 0/1/2); 337 FUNCLOCK_REC_MENU and 347 FUNCLOCK_SETUP_MENU identified. All 39 binary flags 311-349 mapped and tested domain 0/1; property 310 unqualified. 512 raw-getter + 80 bank/slot getter + 1,024 conversion checks for 309/337; 312 family getter + 312 family conversion checks (overlap acknowledged).
- Same 174 actual accepted-prefix cases, 12 independently seeded synthetic root/lock/record-menu/family/scene replay variants = 2,088 first continuations and 2,088 actual repeated recursion continuations. Full --full-repeat pass: 2,088/2,088 actual outer policy returns status 0 at outer sentinel with balanced stack. No callback result stubs; no C-slot or persistent writes. These are conditional synthetic replay states, not 2,088 independently proven live contexts.
- Native callback/continuation writes stack-only; previously qualified repeated producer/scratch/flag writes only in synthetic stages. Root, lock fields, Film/shadow canaries unchanged. Prior probe and runtime ownership remain unqualified; root/snapshot fixtures inserted at callback boundary. Native visibility renderer and physical menu not yet verified.
- 280 project + 3 standalone tests pass, 8 new; firmware, DAT, 107 recipes and packer unchanged. No camera/SD/USB, flash, boot, deployable payload or genuine JPEG.
- Evidence docs/evidence/film-setting-20261218-resume/result.json; report docs/X100F-FILM-SETTING-20261218-RESUME.md; final private film-setting-20261218-12.json.
- Pre-edit checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\film-setting-pre-edit-20261218-130422 (344 verified files).
- Next: connect actual bounded policy execution to Film visibility orchestrator's previous modeled per-row policy boundary; verify accepted and rejected rows, selection and root writes under actual prepared context, no forced outcomes. Deployment remains blocked.


### 2026-12-18 — native Film visibility orchestration (MSI)
- Connected actual stock per-row Film policy to stock visibility orchestrator in one offline CPU arena; no forced policy results. 72 complete contexts / 648 native row returns (348 status 0, 120 status 2, 180 status 3); 52 selectable, 20 all-hidden, 24 mixed status 0/2. Status 1 and mixed visible/hidden native rows not observed. Initial single-context pass overlaps grid; do not double count.
- 4,872 balanced callback returns / 1,392 recursive policy calls; exact row order, status table, selection oracle, root canaries, stack balance and full synthetic BSS guarded-write comparison pass. Maximum 362,906 instructions. Prepared root from actual stock logical Fn3 mailbox but six pre-open stubs and modeled snapshot copy remain; synthetic snapshot/probe/lock=0/scene fields; no hardware claim.
- New `tools/x100f_native_visibility_audit.py`, six pure tests; 286 project + 3 standalone tests PASS. DAT, decoded image, 107 recipe pack and packer unchanged. No camera/SD/USB/C-slot/persistent writes, flash, boot artifact or genuine JPEG.
- Evidence `docs/evidence/native-visibility-20261218-resume/result.json`; report `docs/X100F-NATIVE-VISIBILITY-20261218-RESUME.md`; private native-visibility-20261218-04.json. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\film-native-visibility-pre-edit-20261218-134121 (348 verified files).
- Next: qualify actual post-visibility caller and renderer-entry with fail-closed offline execution; expand native lock/scene/snapshot and active Film domain as necessary. Actual renderer/LCD/EVF, preview, direct apply, JPEG, recovery remain blocked; no deployment or hardware authorization.

### 2026-12-18 - post-visibility caller / native notification context copy (MSI)
- Reused 72 previously qualified native visibility contexts in the same CPU arena. 20/20 all-hidden actual root returns zero to wrapper, one temporary flag clear and balanced root frame; 52/52 selectable actual notification prefix and context copy return, exact adjacent 1,316-byte synthetic copy, balanced stack, full write coverage/readback/BSS canaries. All 52 stop before byte read 0x11ac3e1 at PC 0xc03688. Candidate 4 read/1 write branch-local xrefs, owner/domain still unqualified. No notification completion/renderer entry claim.
- New tools/x100f_post_visibility_audit.py + eight pure tests. 294 project + 3 packer PASS. Exact DAT/image/107 pack/packer unchanged, 352 prior files verified before STATUS append. No new callback stubs; six initial pre-open stubs and modeled snapshot remain. No camera/SD/USB, firmware, flash, boot, C-slot or real JPEG.
- Evidence docs/evidence/post-visibility-20261218-resume/result.json; report docs/X100F-POST-VISIBILITY-20261218-RESUME.md; private post-visibility-20261218-grid.json. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\post-visibility-pre-edit-20261218-135745.
- Next qualify owner byte and downstream notification state/side effect, then next dispatch/renderer boundary. Deployment BLOCKED.


### 2026-12-18 - native notification paired byte transfer (MSI)
- Qualified 13 exact byte references and paired shooting-context candidate 0x11ac3e1/0x11ac3e2; two independent shadow comparisons. Live owner/domain and serialization still unqualified. In actual same-arena continuation, 72 prior contexts plus 12 synthetic guard variants = 84 replays: 60 native setter/local gate returns with exact one-byte transfer, read order, readback, balanced frames, full BSS canaries; 20 hidden controls; 4 stop before first side effect 0xb58394. Maximum 31 instructions; no new callback stubs, no notification/renderer completion.
- New tools/x100f_notification_owner_audit.py and seven tests. 301 project + 3 packer PASS. Exact DAT/image/107 pack/packer unchanged. 356 pre-edit files verified unchanged before append. No camera, SD/USB, flash, boot, native persistent setting, C-slot, real JPEG.
- Evidence docs/evidence/notification-owner-20261218-resume/result.json; report docs/X100F-NOTIFICATION-OWNER-20261218-RESUME.md; private notification-owner-20261218-grid.json. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\notification-owner-pre-edit-20261218-141115.
- Next qualify actual notification dispatcher 0xb51088 (static one direct call target 0xbb65c0), copy/publish and active side-effect branch; do not equate candidate byte transfer with live owner or rendered menu. Deployment BLOCKED.


### 2026-12-18 - native forward notification dispatcher and snapshot chain (MSI)
- Reused actual owner-transfer boundary. 88 replays (72 prior contexts, 12 previous guard variants, 4 nonzero copy canary patterns): 64 full actual notification gate/outer returns, 192 native copy returns / 397,312 bytes (5,928 + 28 + 252 per successful case), exact read/write coverage/source preservation/readback, wrapper frames and full synthetic BSS/root canaries. All 64 reach next dispatcher 0x1366f10 with (1,13,3,37) + (0,0) stack args; stop before execution. 20 hidden controls, 4 stop before side effect. Max 3,393 continuation instructions. No renderer/LCD/EVF/preview/apply/JPEG claim.
- New tools/x100f_notification_dispatch_audit.py and eight guards, 309 project + 3 packer PASS. Exact DAT/image/107 pack/packer unchanged. 360 old files byte-verified before STATUS append. No new stubs; six prior pre-open stubs and initial modeled snapshot remain. No camera/SD/USB, flash, boot, deployed payload, persistent native settings or C-slot.
- Evidence docs/evidence/notification-dispatch-20261218-resume/result.json; report docs/X100F-NOTIFICATION-DISPATCH-20261218-RESUME.md; private notification-dispatch-20261218-grid.json. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\notification-dispatch-pre-edit-20261218-142402.
- Next: actual mode-3 menu dispatch, root/row ownership, renderer boundary; replace initial modeled snapshot with verified native copy path independently. Deployment BLOCKED.


### 2026-12-18 - native initial snapshot and Film mode-3 root completion (MSI)
- Replaced modeled initial mailbox snapshot in new integrated audit with actual ROM copy at 0x593e0. 60/60 Film preparation contexts, exact 2,096-byte coverage/readback/source, balanced native return; 4 invalid tags no copy. Max 1,074 copy instructions. Six prior pre-open stubs remain.
- 88 prior-grid replays with native snapshot: 64 actual mode-3 and root returns 1, first table index 0, default selector -22, Film key 13 bypasses special key 76 property callback, exact zero mode-3 BSS reads/writes, balanced frames; 20 hidden and 4 side-effect stop controls. Max 28 mode-3 instructions. Not renderer proof.
- New tools/x100f_menu_mode3_audit.py and seven guards. 316 project + 3 packer PASS; 364 old files verified before STATUS append, exact DAT/image/107 pack/packer unchanged. No camera/SD/USB, boot, flash, persistent setting, C-slot, real JPEG.
- Evidence docs/evidence/menu-mode3-20261218-resume/result.json; report docs/X100F-MENU-MODE3-20261218-RESUME.md; private menu-mode3-20261218-grid.json. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\mode3-dispatch-pre-edit-20261218-143552.
- Next actual outer wrapper publication at 0xb51998 / candidate 40-byte output 0x1074208, bounded state getter and eventual display task. Deployment BLOCKED.


### 2026-12-18 - native Film menu record publication (MSI)
- 88 prior-grid replays, 64 actual 40-byte Film record publications and native producer/wrapper returns, 20 hidden controls, 4 stop-before-side-effect. Independent field oracle, exact 17 BSS reads and 24 writes (37 field bytes, 3 preserved padding bytes), four record canaries, full synthetic BSS readback. Max 562 instructions.
- New tools/x100f_menu_record_audit.py and six guards; 322 project + 3 packer PASS. All 368 checkpoint files byte-verified prior to STATUS append; DAT/image/107 pack/packer unchanged. No new stubs; six prior pre-open stubs and synthetic zero probe ownership unqualified.
- Evidence docs/evidence/menu-record-20261218-resume/result.json; report docs/X100F-MENU-RECORD-20261218-RESUME.md; checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\menu-record-pre-edit-20261218-144900.
- Stops before outer return; exploratory stack inspection found caller 0x14bb13c, not executed. Next qualify caller/record consumer and display ownership. No renderer, LCD/EVF, physical camera, ISP, JPEG, on-device apply, C-slot, SD, USB, flash or boot. Deployment BLOCKED.


### 2026-12-18 - ZiQuiKaAt-FujiOS Virtual Lab v0.1 (MSI)
- Interactive original-code freestanding ARM guest, Unicorn persistent synthetic CPU/RAM, read-only 107-recipe pack, bounded event ABI; original Tk display/control peripheral with calibration target or user-selected image. Real guest Fn3, move, preview, direct OK, Back and quick picks. Simulated RGB only, NOT a whole-camera VM/stock firmware boot or real ISP.
- 107/107 actual recipes plus 255/255 synthetic capacity fixtures, 1,088 apply-loop guest calls; preview/cancel/repeat/quick/media loss/failure lock; ISO guard for actual DR recipes. Final hidden Tk UI smoke passed through actual ARM events. 322 project + 3 packer tests PASS; 372 old files byte-verified before STATUS append.
- Launch Virtual-Lab.cmd; no camera, USB, SD, stock firmware, boot payload, persistent native settings or C-slots. New standalone/virtual_lab_guest.c, virtual_lab.py, virtual_lab_ui.py. Local pack unchanged.
- Evidence docs/evidence/virtual-lab-20261218/result.json, docs/VIRTUAL-LAB-20261218.md. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\virtual-lab-pre-edit-20261218-150015. Continue actual stock caller/renderer ownership separately. Deployment/SD boot BLOCKED.


### 2026-12-18 - native outer Film snapshot dispatch and stock trace launcher (MSI)
- Actual 88 replays: 64 balanced outer caller returns/downstream calls reached (1,13,0,470), 20 hidden and 4 early side-effect controls. Per success two native copies (80+20 bytes) and three stack record/getter returns; 128 copy returns/6,400 bytes, 192 producer/getter returns, 108-byte block independent oracle, 2 padding bytes preserved, 4 nonzero canaries, 42 ordered getter BSS reads, full BSS/source readback, max 1,303 caller instructions.
- New tools/x100f_menu_dispatch_audit.py and six guards; 328 project + 3 packer PASS; 378 prior files byte-verified before STATUS append. Six prior pre-open stubs and unqualified synthetic source/probe ownership remain; no new stubs. Stock-Trace.cmd/tools/x100f_stock_lab.py default actual stock synthetic CPU diagnostic PASS, optional --grid; original Virtual Lab unchanged.
- Evidence docs/evidence/menu-dispatch-20261218-resume/result.json; report docs/X100F-MENU-DISPATCH-20261218-RESUME.md; checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\menu-dispatch-pre-edit-20261218-151438.
- Accepted grid stops before 0x14b90e0. Separate one-case exploratory continuation reached 0xc03510 via actual 0x14b9160 and prior color-shadow read; stop before execution. Next qualify consumer and renderer linkage. No full stock boot, actual renderer/ISP/JPEG, physical camera/USB/SD/flash or persistent writes. Deployment BLOCKED.


### 2026-12-18 - Virtual Lab view-only VNC demo (MSI)
- Dedicated original ARM guest window with standard authenticated RFB/TightVNC Viewer-compatible service, not TightVNC Server package. Captures only own window, no desktop fallback; inputs and clipboard discarded. Loopback 15901, temporary foreground Tailscale TCP 5901 only; one-hour session, random per-session password not persisted. No router/public firewall/service changes.
- Self-test PASS wrong-password rejection, correct auth, 1146x824 zlib image, remote input ignored, native guest intact. Actual MSI Tailscale self-probe RFB greeting PASS, external Viewer confirmation pending. Demo auto-starts after first framebuffer and uses actual ARM guest events; original Virtual Lab left running.
- New standalone/virtual_lab_vnc.py and Virtual-Lab-VNC.cmd, docs/VIRTUAL-LAB-VNC-20261218.md. 384 prior files verified unchanged before STATUS append. Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\vnc-view-pre-edit-20261218-152730. Stock boot/hardware/SD remains unproven.


### 2026-12-18 - native Film caller display-context synchronization (MSI)
- Accepted 88-case grid: 64 new downstream routes, 20 expected root-return stops, 4 expected side-effect stops; 192 actual native context returns, 128 byte stores, 64 raw playback display property reads. Independent whole-BSS and call-stack oracles PASS; 4 canary cases (1/2/3/1), no additional stubs.
- 335 project tests + 3 standalone packer tests PASS. 387 checkpoint files unchanged before STATUS append. Original Virtual Lab and dedicated view-only VNC processes verified alive.
- Evidence docs/evidence/menu-display-context-20261218-resume/result.json; report docs/X100F-MENU-DISPLAY-CONTEXT-20261218-RESUME.md. Checkpoint display-context-pre-edit-20261218-154039.
- Accepted stop before 0x14b91c0. Separate one-case exploratory continuation reached 0x14b91c8, not yet grid-qualified or physical ownership verified. No renderer, full stock boot, camera/SD/USB/flash/persistent setting writes. Deployment BLOCKED.


### 2026-12-18 16:49 — X100F 2.12 physical-only takeover (MSI)
- Owner prioritizes manual SD/RAM Recipe Library on real X100F 2.12: Fn3 → color → live preview → OK → fresh JPEG, no C1–C7, no flash, no cross-model, no additional VM/stabilization work.
- Verified MSI active checkout and pinned upstream revision; 107 ZQF2 10,288 B and latest scene-edge C/test hashes match 16:41 handoff, packer unchanged. Read-only inventory: 94 source files; scene entry/preview/OK binding only tests/guest/core, no actual camera adapter found.
- Current public FujiMod 0.3.0 release does not list X100F; public X100F status ROM SD load PASS but FujiMod RAM/XPP v2 release NOT RUN. XPan tag v2.1.0 unchanged, not Recipe Library and prior source has persistent C-bank writes; issue #998 no newer comment. Search incomplete due public API rate limit. No eligible physical candidate.
- See docs/X100F-PHYSICAL-RELEASE-RECHECK-20261218-1649.md; checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\physical-release-review-pre-edit-20261218-164931 (8 selected files). No code/preset changes, no VM/test rerun, no camera/SD/USB/flash/boot/payload. Physical deployment BLOCKED until documented exact-model release/adapter and separate owner approval. No actual JPEG or live view proof.


### 2026-12-18 — X100F 2.12 native SD filesystem backend linkage (MSI; static only)
- New exact stock static evidence: 79 table-root / 50 drive-root immediate-pair refs, one observed direct first-use store each, verified initializer stores first backend pointer and initial zero drive word; one direct initializer caller. 48/48 distinct in-range entries match peer table +1 MiB; six wrapper offsets resolved, four concrete open/read/close/seek worker edges. 14/14 focused Ghidra read-only analyses. No runtime table/drive owner inferred.
- New tools/x100f_fs_backend_static_audit.py PASS on pinned source and private analysis summary; docs/X100F-FS-BACKEND-STATIC-20261218.md, evidence/fs-backend-static-20261218/result.json. 392 pre-edit files byte-verified; pack/scene/packer/stock hashes unchanged. Checkpoint fs-backend-static-pre-edit-20261218-171028.
- Next direct boundary: resolve common worker request/completion lifetime and physical SD mount/lease, then native read-only zq_read_view; do not invoke unbounded stock wrapper or unsafe abort. No new VM/synthetic test grid, no camera/SD/USB/flash/boot, C-slot or real JPEG. Deployment BLOCKED.

### 2026-12-18 — X100F 2.12 SD request lifetime and original read bridge (MSI; static/source only)
- Exact-stock audit PASS: 29 further focused functions; verified 12-byte stack-local request producer → submit, separate queue receiver, and three callbacks' shared result writes (no per-request identity in observed writes); exact offset callback distinct signal. Six pinned root counts. No all-path copy or physical mount/lease proof.
- New standalone/x100f_recipe_sd.h/.c implements a read-only zq_read_view bridge with stable owned buffer, strict identity/exact read and quarantine for ambiguous/late completion. Native zqsd_port is UNIMPLEMENTED; no camera addresses bound or UI connected. Focused local C99 host check PASS; ARM syntax-only failed due toolchain error, not claimed. No target artifact.
- tools/x100f_fs_request_lifecycle_audit.py, docs/X100F-FS-REQUEST-LIFETIME-20261218.md, docs/evidence/fs-request-lifetime-20261218/result.json. Checkpoint fs-request-lifetime-pre-edit-20261218-173650, 395 original files byte-identical before status append.
- Next: physical SD mount/read lease, native worker and private completion proof, then connect existing scene. No new VM, flash, alternate model, SD/camera/USB/boot operations, C-slot writes or physical Fn3/preview/JPEG evidence. Deployment BLOCKED.

### 2026-12-18 — native drive selector / mutable context and ARM build (MSI)
- Exact stock static audit PASS: 28 further focused analyses (27 new candidates, one queue setup recheck). A/B/C DCIM path anchors do not prove physical SD; verified selector indexed lookup and two independent constant caller groups. 328 direct refs/5 observed first-use writes to shared context 0x9c05d0; exact indexed save/select/publish/zero flow through 0x9671ac and setup clearing offsets 0/4/8. Next direct transition targets 0x96fec4, 0x970008, 0x97015c. Exclusive lease/mount/revocation still unproven.
- Hardened original standalone/x100f_recipe_sd.c/.h receipt sentinels and added the missing-result case to existing focused host check; PASS. Corrected prior ARM compilation failure: Zig 0.15.2 arm-freestanding-eabi/Cortex-A7 ET_REL scratch object PASS, 1,596 byte .text + 64 .ARM.exidx + 24 .rodata; zero undefined symbols, not linked or executed on target. No boot package.
- tools/x100f_fs_media_owner_audit.py, docs/X100F-FS-MEDIA-OWNER-20261218.md, docs/evidence/fs-media-owner-20261218/{result.json,arm-build.json}. Full checkpoint fs-media-owner-pre-edit-20261218-175807 (5,912 files compared incl. upstream; only the three stated C/h/test files changed before this report/status). Existing 107-pack, scene, packer unchanged.
- Actual native zqsd_port still UNIMPLEMENTED; next qualify context transitions, physical SD/read lease and private callback/handle, then connect existing scene. No VM, flash, alternative model, camera/SD/USB boot, C-bank writes, native Fn3/preview or JPEG evidence. Deployment BLOCKED.

### 2026-12-18 — exact logical drive tokens and full context transition banks (MSI)
- New static audit PASS, exact X100F 2.12: 36 focused function observations (34 new candidates, 2 rechecks). Read-only analyses discarded changes; one context-init decompiler warning means that function is not fully qualified.
- Verified 18 word save/restore in 108-byte indexed bank; clear 17 (offset 72 retained); restore zeros extra global. Downstream 4 more words in 8-byte indexed banks and 56-byte bulk copy/clear. Do not call context switch or borrow shared globals from the scene.
- Exact mirrored logical descriptor table: A enabled slot0 tag8; B enabled slot1 tag10; C disabled slot2 tag9. Proven token from descriptor+52 normalized A-Z, local context-init slot+16/token+20, published token byte at indexed slot offset0 and second byte offset1. Runtime lookup checks three tokens at 108-byte stride and returns index/-1; independent path caller. Physical SD mount/lease not yet proven.
- New tools/x100f_fs_context_token_audit.py, docs/X100F-FS-CONTEXT-TOKEN-20261218.md, docs/evidence/fs-context-token-20261218/result.json. Selected checkpoint fs-context-token-pre-edit-20261218-184129, 8 files unchanged before status/report. Previous compiled ARM bridge, scene, packer and 107 recipes untouched; no recompile, no new VM.
- Next: actual descriptor registration and SD lifecycle/ownership (0x967440/0x9676dc/0x9677c0, 0x9686e0→0x96c5b0), private callback/handle and task lease. Native zqsd_port still UNIMPLEMENTED. No alternative model, flash, device/SD/USB/boot, C1-C7, actual Fn3/preview/JPEG evidence. Deployment BLOCKED.

### 2026-12-18 - XPan JPEG-to-native-filesystem anchor (MSI)
- Prioritize local XPan research: actual exact 2.12 JPEG stage 0x015c2ce8; resolved four-case pointer table and default path, bounded CFG 812 visited instructions/18 direct targets. Seven further focused read-only analyses; three independently corroborated slot loads 0xac/0xe0/0xe4 through the previously identified filesystem family; candidate 0xbc shares the same static roots (decompiler evidence, independent slot load still pending). Physical SD A/B identity remains unproven.
- New docs/X100F-XPAN-JPEG-SD-ANCHOR-20261218.md records evidence, hashes and next narrow route. STATUS pre-edit checkpoint xpan-jpeg-anchor-pre-edit-20261218. Follow caller argument provenance and table targets to actual JPEG path/drive selection; no broad re-analysis. Original C bridge/pack/scene untouched, zqsd_port UNIMPLEMENTED. No new VM, package, flash, other model, SD/camera/USB/boot or physical Fn3/preview/JPEG evidence. Deployment BLOCKED.

### 2026-12-18 - XPan JPEG logical A evidence (MSI)
- Full JPEG stage 0x15c2ce8: 812 instructions/18 callees decompiled in read-only Ghidra with verified switch targets, plus four primary dispatch backends and six focused downstream observations (two rechecks). Actual immediate 0x41 at 0x15c31f0 for call 0x15c3208 -> 0xcc9484 confirmed independent selector subtract/scale4 and dispatch +0xac. A: initialized path buffers 0x1842f2c/48, actual use by JPEG stage. A is now preferred logical drive candidate; not a physical SD identity or live lease proof. Native request queue overlaps 0xccb12c and 0x968534 confirmed. No unsafe native call.
- New docs/X100F-XPAN-JPEG-DRIVE-A-20261218.md contains hashes, exact sites and next narrow work. Backup xpan-jpeg-drive-a-pre-edit-20261218. Existing pack/scene/bridge unchanged; native zqsd_port UNIMPLEMENTED. Next A map publication and actual driver registration/lease, private callback/handle; no flash, alternative model, VM, SD/USB/boot/device operation or physical Fn3/preview/JPEG evidence. Deployment BLOCKED.

### 2026-12-18 - XPan-derived native registration dispatch and producer chain (MSI)
- New exact scoped evidence: 35 mirrored tag/handler pairs at 0x988248..0x988358; tag 0x1367 -> 0x95990c at 0x9882dc; dispatcher 0x9685dc with root 0x96860c. Actual registration at 0x959a54 -> 0x967960, paired candidate release at 0x959a8c -> 0x9677c0. Tag producers 0x9672dc/0x9674f8 materialize 0x1367 in local, pass address to 0x968534 at 0x967340/0x967560; table slots +8/+12 at 0x950408/0x95040c. Three verified wrappers 0xcc85f4/0xcc8640/0xcc868c and seven direct caller sites across five identified functions; 16 focused read-only observations. Static A remains lead, no actual physical SD/lease proof.
- New docs/X100F-XPAN-SD-REGISTRATION-20261218.md, hashes and exact next caller chain; STATUS checkpoint xpan-sd-registration-pre-edit-20261218. Next 0xce7128 and 0x1644dc4/e64/ea8 descriptor origin, 0x1644324, 0xcc8e00/20; actual registration/revocation and independent completion. Original C bridge, pack, scene unchanged. zqsd_port UNIMPLEMENTED, deployment BLOCKED. No new VM, flash, alternate model, SD/USB/boot/camera operation, native Fn3/preview/apply/JPEG evidence.


### 2026-12-18 - exact logical-A descriptor origin and callback provenance (MSI)
- Verified 30 read-only Ghidra function observations across four jobs, changes discarded; exact pinned machine predicates 0xcc8e00 input 0 -> A/65, otherwise -1, and 0xcc8e20 input 0 -> tag8 otherwise 11. 0xce7244 passes 0; its return reaches r2 at 0xce7254 -> 0xcc85f4. 0xce72f0 passes 0 into tag helper. Second arg local stack descriptor; first table 0xf6032c points actual callback 0xce7308. Do not classify callback pointer as descriptor. 0xce8198 calls initialization with two modes 0/1, meaning still unqualified.
- 0x1644324 descriptor construction and parent dispatch corroborated; registered callback candidate 0x1643b0c and A callback 0xce7308 -> 0xce5d78 both reach stock shared queue 0xccb12c and helper 0xcca5a8. No independent completion, physical SD mount/lease/revocation or all-path request copy/lifetime proof. Next inspect shared submit/lifetime, 0xc76ac8 state stores, 0xcd00fc/0xccb63c, callback-b indirect dispatch and 0x16455fc; do not bind unsafe native API.
- Report docs/X100F-XPAN-SD-DESCRIPTOR-ORIGIN-20261218.md; evidence docs/evidence/xpan-sd-descriptor-origin-20261218/result.json. Checkpoint xpan-sd-descriptor-origin-pre-edit-20261218, 8 selected project files byte verified; pinned DAT/image, 107 pack, scene/bridge/packer unchanged. No broad regression rerun, no code changes or new VM. No payload, device/SD/USB/boot, flash, alternative model, C-bank, native Fn3/preview/apply/JPEG. zqsd_port UNIMPLEMENTED. Deployment BLOCKED.


### 2026-12-18 - native queue copy ownership, actual endpoints and submit hook (MSI)
- 31 qualified focused read-only Ghidra observations, 11 instruction-body/CFG rechecks; two wrong-entry candidates excluded and corrected. 102-instruction submit: 19 syntactic paths, 16 enqueue-reaching all pass exact 8-byte header stores, 8 take nonzero-length flat payload copy buffer+8 <- record pointer+8, count field+4. 46-instruction receive: four paths, two release-reaching all header stores, one nonzero payload copy into caller pointer. Conservative static paths, not runtime success or nested-pointer lifetime.
- All enqueue paths traverse unconditional indirect hook at 0xccb1a0. Actual root 0xf600b8 (not capacity table 0x105cf6c), initialized 0xcc9fe4; actual setter 0xccad7c stores incoming pointer, direct caller 0xcd3a58 registers 0xcd1e34 (121 instructions; bounded diagnostic-like copy route and callees unqualified). Need prove actual runtime hook and no retention.
- Fixed queue4a tag0x16eb at 0xce5dac, create 0xce5bd0, receiver 0xce7c04/0xce7c60, dispatch 0xce7798->0xce7698 two indirect calls; queue2 tag0x9367, create 0x16435ac, receive 0x1641688/0x164165c. Distinct from FS request runtime queue byte 0x9c18b8. 0xfb4bb4 exact writer/getter, no mount/generation proof. Next hook retention and actual dispatch table/state to physical SD mount/remove, then private completion/handle/lease; do not bind unsafe native API.
- Report docs/X100F-XPAN-SD-QUEUE-OWNERSHIP-20261218.md; evidence docs/evidence/xpan-sd-queue-ownership-20261218/result.json. Checkpoint xpan-sd-queue-ownership-pre-edit-20261218; 9 selected prior files byte verified; pinned DAT/image and pack/scene/bridge/packer unchanged. No code edits, VM, camera/SD/USB/boot/flash, C-bank, alternate model or actual Fn3/preview/JPEG. zqsd_port UNIMPLEMENTED, deployment BLOCKED.


## 2026-12-18: X100F SD event tag and slot-3 audit (MSI)

- Static-only PASS: 41 function observations; 21 CFG rechecks; 11 read-only Ghidra jobs; 8 baseline files checkpointed and verified. Exact slot-3 event route and both backend wrappers resolved.
- IMPORTANT: tag 0x16eb logical-A callback can be re-posted directly by state-1 action; not independent physical SD/mount proof. Common backend confirmed statically; mounted-volume lifetime remains unresolved. No camera/SD/firmware/payload changes and no native SD boot acceptance.
- Evidence: docs/X100F-XPAN-SD-TAG-SLOT3-20261218.md; docs/evidence/xpan-sd-tag-slot3-20261218/result.json. Next: mounted-volume readiness/lifetime and read-only open/close contract, then exact-model reversible SD/RAM entry and separately approved physical acceptance.


## 2026-12-18: X100F SD filesystem request/worker dispatch (MSI)

- Static-only PASS: 14 function observations, 25 CFG rechecks, 8 read-only jobs, 8 checkpoint files verified. Actual request tag 0x1369 traced through two queues, 52-entry frontend jump table and 35-row worker dispatch to 0x96328c. Exact worker links to shared context and earlier filesystem path helper.
- IMPORTANT: callback 0xce5d64 has no independent terminal receipt; logical event, shared flag and context pointer cannot prove mounted physical SD. No native port or camera/SD/firmware/payload change. Next gate: actual context/publication/revocation and physical mount identity, independent terminal I/O/handle lifetime.
- Evidence: docs/X100F-XPAN-SD-WORKER-REQUEST1369-20261218.md; docs/evidence/xpan-sd-worker-request1369-20261218/result.json. Hardware acceptance remains blocked.


## 2026-12-18: X100F context lifecycle and filesystem sector parser (MSI)

- Static-only PASS: 30 decompile observations, 27 CFG rechecks, 10 read-only jobs, 8 baseline files checkpointed. Exact logical context publication and revocation, indexed slot/policy source, and release chain qualified statically. Actual filesystem boot-sector parser found (0x55/0xaa signature, EXFAT OEM marker, geometry shifts), sector I/O dispatcher and three conditional transport targets resolved.
- No proof of physical SD mapping, mounted live card epoch, independent terminal I/O/handle ownership, or reversible SD/RAM boot. No firmware/card/camera/payload change. Next: actual driver handle and transport binding for logical A, revocation and terminal completion. Native acceptance blocked.
- Evidence: docs/X100F-XPAN-SD-CONTEXT-SECTOR-LIFECYCLE-20261218.md; docs/evidence/xpan-sd-context-sector-lifecycle-20261218/result.json.


## 2026-12-18: X100F logical A transport / handle lifecycle (MSI)

- Static-only PASS: 30 qualified decompile observations (1 candidate excluded), 30 CFG rechecks, 7 read-only jobs; 8 checkpoint files. Two exact switch tables map A slot0/tag8 -> driver type6 -> descriptor0 -> handle holder 0x9acc60, create/query/read/release validated statically. Register-level read reached. Type map B=8, C=7 (disabled); not physical mount proof.
- No physical insertion/removal epoch or independent terminal I/O lease; no native SD boot or real camera acceptance, no firmware/device/card/payload change. Next: qualify physical status/revocation and bounded terminal command completion, then actual read-only file ABI and exact-model reversible SD/RAM entry with approved camera acceptance.
- Evidence: docs/X100F-XPAN-SD-LOGICAL-A-TRANSPORT-20261218.md; docs/evidence/xpan-sd-logical-a-transport-20261218/result.json.


## 2026-12-18: X100F terminal wait and recovery boundary (MSI)

- Static-only PASS: 28 focused CFG observations in three read-only jobs; 8 baseline files checkpointed. Exact lower-read descriptor wait parameter propagated to OS wait backend; no full wall-clock bound or independent completion epoch proven. Rejected three register-mutating recovery helpers as passive media checks. No device/SD/boot/payload changes.
- Next: actual wait backend and independent terminal ownership; native SD/RAM boot and Fn3 camera acceptance remain blocked.
- Evidence: docs/X100F-XPAN-SD-TERMINAL-OWNERSHIP-20261218.md; docs/evidence/xpan-sd-terminal-ownership-20261218/result.json.


## 2026-12-18: X100F OS flag wait and sector event ownership (MSI)

- Static-only PASS: 39 focused CFG observations / eight read-only jobs, normalized reachability agrees, 8 checkpoint files verified. 0x54f9c event-mask wait, finite selected count 12 internal units for arg 110; task cleanup writes -50. Actual periodic tick/whole I/O wall-clock bound not proven. Two driver sources share prior ID at 0xfb1e70+40*index+0x10, clear -1 then set mask 0x8000 (one with high-status bits). Six fixed-index/mode wrappers, separate handle-validated secondary source. This cannot establish independent request receipt; no physical card generation or late producer quiescence.
- Next: 0xc5b9e4 callers and six source registration paths, physical generation/revocation and quiescence after timeout/before rearm. No source/recipe changes, no new VM, C1-C7, device/SD/USB/boot/flash/payload. Native port unimplemented, deployment BLOCKED.
- Evidence: docs/X100F-XPAN-SD-OS-EVENT-OWNERSHIP-20261218.md; docs/evidence/xpan-sd-os-event-ownership-20261218/result.json.


## 2026-12-18: XPAN SD callback registration / release decision (MSI)

- 10 focused CFG observations / two read-only jobs, operand proof of six callback registrations and dynamic indexed release. Shared callback table cleared, no independent proof of in-flight producer quiescence, request terminal ownership or physical card epoch. Raw-driver route NOT QUALIFIED; stop low-level tracing and prioritize a qualified higher-level read-only file-task interface. No speculative binding. No source/vault change, camera/SD/USB/boot/payload/flash/VM. Native and camera acceptance BLOCKED.
- Evidence: docs/X100F-XPAN-SD-SOURCE-LIFECYCLE-20261218.md; docs/evidence/xpan-sd-source-lifecycle-20261218/result.json.


## 2026-12-18: high-level native file-task terminal boundary (MSI)

- 11 focused CFG observations / three read-only jobs. Exact open/read/seek/close dispatch tags and real handlers; callback pointer transferred per-operation but read has optional post-callback result writes and shared release, open relay uses shared callback and clears after invocation. Four alternative composite wrappers excluded. No private terminal receipt or physical card epoch. High-level route NOT QUALIFIED, no speculative binding. Keep 107 pack and scene unchanged; evaluate boot-loaded catalog alternative only with owner decision and exact boot/RAM ownership. No native execution, camera, SD, USB, payload, flash or VM.
- Evidence: docs/X100F-NATIVE-FILE-TASK-TERMINAL-20261218.md; docs/evidence/native-file-task-terminal-20261218/result.json.


## 2026-12-18: owner-approved boot-loaded RAM Recipe Library (MSI)

- Original x100f_recipe_ram.[ch] binds existing zq_read_view to one boot-owned immutable pack with strict bounds, validation, pin/epoch and permanent revocation. No runtime SD file calls. Exact 107 ZQF2 pack unchanged. Existing scene tests extended, full/direct 29 groups each PASS including all 107 RAM-backed records, Quick Looks, Back and OK (color/render mocks). Original C-only ephemeral ARM/Thumb ET_REL, no undefined symbols: total code+data/workspace lower bounds 25,939 / 21,321 B before native adapters/stack; exceeds unowned 19,456 B XPan gap. No fixed placement or boot image.
- Next: exact-model boot owner and independent reserved RAM range for pack/code/workspace, then native Fn3, preview, readback and JPEG. Actual hardware NOT RUN, deployment BLOCKED; no flash, C-bank, device/SD/USB, VM, other model. Pack updates require new qualified boot.
- Evidence: docs/X100F-BOOT-LOADED-RECIPE-CATALOG-20261218.md; docs/evidence/boot-loaded-recipe-catalog-20261218/result.json.


## 2026-12-18: boot RAM allocator ownership (MSI)

- Exact X100F 2.12: seven read-only Ghidra jobs / 23 focused CFG observations, 22 usable for local claims; one unresolved computed caller excluded. Dedicated 1 MiB stock pool has module teardown and infinite wait; second 6 MiB descriptor has stock ownership; null-backing kernel route uses a fixed 4,096 B total heap, smaller than the 10,288 B catalog. All three rejected. No reuse of arbitrary XPan gap or other model.
- 27 previous files verified and checkpointed; standalone sources, catalog and prior host result unchanged. Need independent boot-loader-owned RAM reservation and publisher; then native Fn3, preview, temporary color/readback, actual JPEG. No camera/SD/USB/flash/payload/VM/C-bank, hardware acceptance NOT RUN and deployment BLOCKED.
- Evidence: docs/X100F-RAM-ALLOCATOR-OWNERSHIP-20261218.md; docs/evidence/ram-allocator-ownership-20261218/result.json.


## 2026-12-18: exact X100F boot MMU ownership (MSI)

- DECISIVE: stock L2 arena 0x88000..0x108000, 512 x 1 KiB tables. Entire 19,456 B XPan gap is inside slots 492..510; prior guard margin is slot 511. Reject placement, 0 usable bytes. L1 and three stock debug-buffer initialization ranges excluded. Stock runtime mapping wrapper has 26 direct ARM BL references including dynamic-forwarding wrappers; no safe reduced stock slot limit. Broad MMU mapping requests do not prove DRAM capacity; matching 64 KiB boot ROM not found in project private/vault/scratch.
- Actual memory audit source + four boundary/denial tests updated; targeted 11/11 PASS and exact-stock map PASS. Two read-only jobs / 12 CFG observations; 32 files checkpointed first. No standalone/pack change, physical camera, SD/USB, payload, flash, new VM, other model, or C-bank. Independent reservation still required; native Fn3/preview/JPEG NOT RUN.
- Evidence: docs/X100F-BOOT-MMU-OWNERSHIP-20261218.md; docs/evidence/boot-mmu-ownership-20261218/result.json.


## 2026-12-19: original X100F native color bridge (MSI)

- New standalone/x100f_recipe_projection.[ch]: real 107 unchanged ZQF2 records / 1194 numeric fields and 107 numeric roundtrips against exact firmware conversion tables; 18 special-film policy blocks remain. New standalone/x100f_native_color_read.[ch] binds exact stock getter 0x00be2500 to read-only bank0/source0/slot7, two sweeps with independent lease. Does not create protected receipt or call setter/UI wrapper. ARM/Thumb source compiles ET_REL without unresolved symbols, no native execution.
- 38 files checkpointed, existing pack and scene unchanged. Actual runtime lease/placement, nonpersistent ISP publication, Fn3/render/preview and JPEG remain blocked; no flash, VM, SD/USB, camera or deployable payload. Evidence: docs/X100F-NATIVE-COLOR-BRIDGE-20261219.md; docs/evidence/native-color-bridge-20261219/result.json.

 
## 2026-12-19 - integrated exact X100F 2.12 native Recipe Library source candidate
 
- New standalone/x100f_native_recipe_scene.[ch], connects existing zqram RAM pack, zqs scene, native slot-7 reader, field projection, guarded stock setter and exact reverse compensation. Stock setter 0x00bb6ffc(prop,raw,bank0,slot7) exists in source only; require live owner, diagnostic flags clear, protected-scope independent digest, two-direction admission and real ISP publication. Raw double snapshots before and after; only exact selected WB pair and normal color properties allowed, retire on uncertain rollback. No C1-C7 selectors, no broad UI wrapper, no flash.
- Native entry accepts only logical Fn3 event 4 / assignment 9 / request 13, requires actual exclusive input claim, and exposes shooting gate. Temporary preview and committed ISP confirmation are mandatory owner callbacks, not implemented or simulated. Physical button hook, boot/memory ownership, independent protected read, actual preview/ISP publication and JPEG acceptance remain blocking.
- Compile-only integrated ten-module ET_REL: ARM 18,736 B text + 821 B alloc non-exec; true Thumb 11,538 B text + 821 B alloc non-exec; both no undefined symbols. Not placed, linked to firmware, run or installable. 107 original pack records / 1,194 numeric values / 107 roundtrips verified after projection refactor. 89 normal-color candidate records; 18 special-film policy blocked. Zero hardware-qualified records. Pack unchanged.
- Evidence: docs/evidence/native-recipe-transaction-20261219/result.json. Next: qualify actual X100F boot/pinned-memory owner with the existing XPan evidence, native real ISP/preview path and Fn3 input lifecycle; only then integrate device boot and physical acceptance, never infer camera success from these objects.

## 2026-12-19: Fn3/ISP ownership evidence (FJ-001 approved scope)

- New bounded direct-BL xref on exact 2.12 image: Fn dispatcher 0x1477d28 has 28 scene-handler callers (0x13ca950..0x13e44fc), each preceded by assignment helper 0x145ddf8 + generic 0x14a8d98; helper has one additional non-Fn caller. Event lookup/guard are generic (83/245 direct callers). Mailbox consumer 0x1425c74 has 0 direct BL/literal references in established code spans, so physical ingress/claim/release/repeat and task ownership remain unresolved.
- Candidate film publish 0xbff4fc rejected as temporary ISP override: second caller is surrounded by parameter-commit calls, WB/shadow build paths also lead to commit, and refresh candidate 0x14b8ac0 repeatedly calls UI wrapper tied conditionally to persistent storage backend. No actual frame publication, nonpersistent show/clear or C-bank exclusion qualified.
- Scene lifecycle audit confirms clear-before-apply then confirm_committed; failed show remains pending. Audit PASS, 2 direct test functions PASS (pytest unavailable on MSI). Evidence: docs/X100F-FN3-ISP-OWNERSHIP-20261219.md; docs/evidence/fn3-isp-ownership-20261219/result.json. Hardware NOT_RUN, deployment BLOCKED, no code/hardware/payload change.

## 2026-12-19: Fn3/ISP ownership evidence correction r2 (FJ-001 review-result)

- Correction only, no new scan scope: audit/report/test semantics now label counts as bounded aligned unconditional ARM BL candidate sites (aligned `(word>>24)==0xeb` words in the two established spans), not all/CFG-verified callers or exhaustive reachable edges. Conditional ARM, Thumb/BLX, tail calls, matching data words and indirect/table/task/interrupt paths are not proven or excluded.
- Audit now implements the bounded aligned literal-word candidate scan (word == target or target|1). Mailbox candidate 0x1425c74: 0 BL candidate sites and 0 literal-word candidate sites in those spans; consumer reachability/invocation is UNKNOWN, not indirect. Original evidence result.json preserved; corrected sibling is docs/evidence/fn3-isp-ownership-20261219/result-r2-correction-20261219.json.
- ordered() lifecycle checks are lexical regressions only, not all-path/native ISP safety proof. Actual scene source: clear-before-apply then confirm_committed; failure/lease qualified. Film/refresh candidates are REJECTED AS UNQUALIFIED, not proof of actual persistent writes. No source-bug claim outside reviewed slice.
- Direct test functions 4/4 PASS with python -B; pytest unavailable on MSI (exit 1, No module named pytest), not a full pytest PASS. Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes. No standalone/pack/hardware change.

## 2026-12-19: fail-closed generic apply/rollback correction (FJ-004)

- Bounded software correction only: `zq_apply_record` now returns `ZQ_APPLY_UNCERTAIN` with no second write callback when the post-write read fails or the actual snapshot fails full validation. Valid desired readback still applies; valid unchanged state still verifies rollback with one callback; protected digest mismatch still fails closed with one callback; rollback remains only from a complete valid observed state with the same protected digest and exact independent readback.
- Regression before fix: successful write + failed read, refused write + failed read, and invalid readback with unchanged digest all returned rollback-verified with two writes. After fix all three return uncertain with one write. Partial-cut classification is exact: k<=1 unchanged, k=2..9 valid partial rollback, k=10..16 internally inconsistent uncertain/no second write, k>=17 valid partial/desired rollback.
- Changed-source host evidence (Zig cc): legacy apply + picker/runtime/core PASS, picker direct PASS, extended PASS, scene full/direct PASS (29 groups each). This does not refresh or replace older native build evidence; native adapter remains compile-only/unqualified. Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes. No pack/scene/firmware/hardware change.

## 2026-12-19: native lease-loss / invalid-snapshot fail-closed correction (FJ-005)

- Bounded native source correction only: an initialized native scene session that observes an unavailable/rejected exclusive lease now retires irreversibly; later operational/shutter admission stays denied even if the lease check succeeds again, with no retry/rebind of the same session and no stock access/callback after observed loss beyond the completed check. Fresh/uninitialized/null rejection without callback is unchanged. Failure inside the raw-read path is terminal.
- Incomplete/invalid/digest-inconsistent snapshots during transaction/verification now retire and block compensation; no further snapshot or compensation write follows an observation failure. Compensation is preserved only for a complete valid snapshot whose values differ, under the existing exact attempted-prefix, protected-digest, current-owner and two-direction-admission checks. Ordinary definitively refused claim semantics are unchanged; claim lifecycle remains unqualified. ABI/state layout unchanged.
- Evidence: focused host contract test of the actual pure lifecycle helper PASS (lease failure then apparent success denied; observation failure vs valid mismatch classified; compensation only for valid mismatch). Ten-module integrated compile-only ET_REL refreshed once with Zig 0.15.2: ARM 18,820 B text + 821 B alloc non-exec, 429 relocations; true Thumb 11,580 B text + 821 B alloc non-exec, 416 relocations; both 0 unresolved, pure ISA mapping, entry 0, no load address/payload/install/execution/firmware linking. Historical native-recipe-transaction result.json preserved; this refresh includes the FJ-004 apply change and is not placement/runtime qualification.
- 107 pack unchanged. Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes. Boot/pinned-memory owner, physical Fn3 claim/release/repeat, temporary ISP publication, protected digest/admission qualification and JPEG acceptance remain missing.

- FJ-022: compact recipe record reads now stage and validate locally, publishing to the caller only after fingerprint and final lease checks; non-OK leaves a valid output buffer unchanged. Host tests only; hardware NOT_RUN, deployment BLOCKED.

FJ-024: compact open no longer retains a second 1300 B catalog on stack (slot-1 summary validation + chosen-slot rescan with exact identity match). Host differential/regression and ET_REL compile-only evidence in bridge job FJ-024; hardware NOT_RUN, deployment BLOCKED.

## 2026-12-23 / 2026-12-24: P0-C hardware receipt & P1 Active-50 native SD-Boot bring-up (PR #62)

- **P0-C hardware probe (PASS on real X100F fw 2.12, SD Boot)**:
  - Verified live runtime invariants on Owner Full (`bfbdda4c...4358`): `TTBR0 = 0x00108000`, `L1[0x00108004] = 0x00114C06` (RW+X+Cacheable), `L2_COUNT = 18 / 480`, `DACR = 0x55555555`, close reasons `OK = 0x25/0x23`, `BACK = 0x22/0x24`, SD file write `0x014D5D18` verified (`ZQP0C.BIN`). See [docs/P0-C-HARDWARE-RECEIPT-20261223.md](P0-C-HARDWARE-RECEIPT-20261223.md).
- **P1 Active-50 Native Recipe Library (`lead/p1-active50-native-integration`, PR #62)**:
  - Placed inside L2-excluded `[0x00100000, 0x00108000)` with preload gap `0x00103000..0x00103200` bit-identical; `0` NVRAM writes, `0` C1–C7 writes, `0` NOR Flash writes, `0` VFP/NEON instructions.
  - **Hardware milestones PASS on real X100F fw 2.12 (P1-v13, `ffboot_p1_active50_v13.bin`, SHA-256 `821ad913b73e1e49d5ce35b6aa7a17e116ad9d762e8db450bd7e75e60fb2fc0b`)**:
    - SD Boot & safe stock rollback (remove battery/SD): **PASS**.
    - Fn3 opens 50-recipe native list (`01 Sakura Pink Pastel`..`50 Velvet Mauve Portrait`) with crisp UTF-16LE names (`0x0475..0x04A6 <= 0xAF3`, gated on `g_zqp1_ui_open`) and per-recipe ASCII `style_vi` descriptions (`0x04A7..0x04D8`): **PASS**.
    - Real-time Live View preview changing color per recipe (11 BFS-audited pure RAM ISP pushers `0x00C15538..0x00C1599C` + `0x00BF2E44`/`0x00BF2ED8` + `0x01462440`): **PASS**.
    - **OK commit persists across Live View exit AND real JPEG capture matches exact preset color/parameters** (fixed in v12 via two 7-instruction zero-stack leaf guards on Bank0↔EEPROM bottlenecks `0x00BB650C` and `0x00BB639C`, guaranteeing `0` EEPROM reload wipes and `0` NVRAM writes): **PASS**.
    - **DISP/BACK exact baseline restore** (both first-session rollback to stock and post-OK rollback to previously committed recipe, fixed in v13 via Hook 11 `tramp_back_key` at `0x013F78F4` overriding stock `0x013F79F8` FilmSim `0x25` special-case): **PASS**.
    - Stock Q-menu / I.Q. menu unaffected: **PASS**.
  - **Historical failures logged honestly**:
    - P1-v7: Live View PASS, JPEG lost color on OK close (`0x014BBC30` NVRAM reload).
    - P1-v8: Global Hook 9 at `0x00B51098` froze buttons/power at boot (FAIL; reverted).
    - P1-v9: Hook 9 at `0x013657EC` froze UI on OK (FAIL; reverted).
    - P1-v10/v11: OK close smooth, but menu exit `0x01478D80`/other callers still triggered `0x00BB650C` EEPROM reload (fixed in v12).
    - P1-v12: OK + Live View + JPEG PASS, only DISP/BACK kept scrolled preset because `0x013F79F8` sends `0x25` for `0x1D6` (fixed in v13).
  - **Clean diagnostic-free P1 candidate (`ffboot.bin`, SHA-256 `449d5a6553cbc0b7476e8b910320525558381249a92562b78970275e4a4e7b4d`)**:
    - Stripped all temporary `ZQP1DBG.BIN` logging & SD write (`0x014D5D18`) code while keeping all 11 hooks and runtime behavior identical to hardware-PASS P1-v13. Saved `1,972 B` (`29,608 / 32,256 B`, Region B `2,556 B` free).
    - Host ASan/UBSan `-Werror` suites PASS; ELF audit `0` VFP/NEON, `0` `ZQP1DBG` / `0x014D5D18` / NVRAM-reload literals, preload gap bit-identical.
  - **Remaining `AGENTS.md` acceptance before production**: run real-hardware verification on clean `ffboot.bin` (stock photo/RAW/JPEG/video/AF, 50× battery swaps, 24h without main battery, exact WB readback, interrupted-save recovery, safe stock boot). See [docs/P1-ACTIVE50-CANDIDATE-20261223.md](P1-ACTIVE50-CANDIDATE-20261223.md).
- **PR #62 merged into `main` (`3072fbc`)** after owner approval.

## 2026-12-24: Dedicated `I.Q.` `RECIPE LIBRARY` row (Fn3 100% stock) & P2 FilmSim LUT research (`lead/p2-lut-and-iq-menu`)

- **Dedicated `I.Q. -> Page 3 -> [17] RECIPE LIBRARY` entry (host-verified, hardware NOT RUN)**:
  - Removed all 3 Fn3 hooks (`0x00BEDC2C`, `0x014AD610`, `0x00BEC034`) — **Fn3 is 100% stock untouched** (8 hooks total).
  - Extended stock `I.Q.` descriptor (`0x00E70C20`) by patching only 2 pointer words (`0x00E70C30` → `g_zqp1_iq_rows`, `0x00E70C34` → `g_zqp1_iq_disp` in Region B `.rodata.zqp1_iq`), appending row `[17] RECIPE LIBRARY` (`tok=0x01F0`, `str_id=0x04F9` unused `<= 0x0AF3`, private child descriptor `prop_id=0x07FE`, `style=0x03`, `page_size=8`, `parent=0x00E70C20`). Zero pagination changes (Page 3 holds `[16] EDIT/SAVE CUSTOM SETTING` + `[17] RECIPE LIBRARY`).
  - Zero collision with stock `I.Q. -> [3] FILM SIMULATION` (`0x01D6`); all 50 recipes preview in real time, OK (`cmd=23, reason=0x25`) commits in pure RAM with `0x00BB650C`/`0x00BB639C` guards, DISP/BACK / LEFT (`cmd=23, reason=0x22` + Hook 8 latch) and half-press shutter (`LR=0x01366568`) restore exact baseline.
  - Private build artifact: `ffboot_p1_iq_menu_v1.bin` (`44,969,984 B`, SHA-256 `d1be97bd60b751bb3ee228995de6dd3f66298485d73efe9524f414228d78de89`), `30,400 / 32,256 B` (`1,856 B` free: Region A `92 B`, Region B `1,764 B`).
  - Host QA PASS: `tests/test_build_p1_active50.py` (3/3), `test_x100f_active50_resident_core` (GCC C99 `-Werror` ASan/UBSan), `test_x100f_p1_active50_native` (GCC C99 `-Werror` ASan/UBSan), ARM32 ELF audit (`0` VFP/NEON, `0` `ZQP1DBG`, `0` forbidden literals, Fn3 `0x00BEDC2C`/`0x014AD610`/`0x00BEC034` and preload gap `0x103000..0x103200` bit-identical; only 12 stock words patched outside `[0x100000, 0x108000)`).
  - **Hardware status (2026-12-24, real X100F fw 2.12, owner-tested)**: **FULL PASS** — SD Boot ✅, Fn3 100% stock ✅, `I.Q. -> Page 3 -> RECIPE LIBRARY` row + crisp 50-recipe UTF-16LE names & `style_vi` ✅, OK commit persists to Live View & JPEG ✅, DISP/BACK + Left arrow + half-press shutter exact baseline restore ✅, stock `I.Q. -> FILM SIMULATION` / Q-menu / C1–C7 / power-off & stock boot unaffected ✅. (Long-term 50× battery swap & 24h acceptance still required before production mark per `AGENTS.md`.)
- **P2 Film Simulation 3D LUT & Color Pipeline Research (static disassembly PASS; hardware NOT RUN)**:
  - Documented full silicon-verified trace in [docs/P2-FILMSIM-LUT-RESEARCH-20261224.md](P2-FILMSIM-LUT-RESEARCH-20261224.md): UI → Bank0 → `0x0112F560` → `0x01462440` (IPC `0x020D`) → Task 3 (`0x015AE328`, `0x0165FA70`) → 4 FilmSim selectors (`0x01702604`, `0x01715C00`, `0x01716C68`, `0x01716FE0`) reading writable 2 MiB DRAM IQ DB `[0x00FD50B4] = 0x02C68000` (loaded at boot from NOR Flash via `0x00CC0120` / `0x00CC0D7C` `0x044B80` B base & `0x00CC2F48` 2 MiB extended) → hardware curve/LUT builders (`0x0171D470..0x0171E840`, `0x01753F14`) → X-Processor Pro ISP Hardware MMIO LUT RAM (`0x3FD80000+`).
- **PR #63 merged into `main` (`8166cc7`)** after full real-hardware PASS on X100F fw 2.12.

## 2026-12-24: P2-A IQ Database Hardware Capture PASS & Complete X100F 2.12 ISP FilmSim Pipeline Decode (`lead/p2a-iq-db-probe`, PR #64)

- **P2-A Read-Only IQ DB Probe (`ffboot_p2a_iq_probe.bin`, SHA-256 `93ea57eecd639046dded1d69ce1398947133f3e0429dde4eb1a25a83851f099c`) — HARDWARE PASS on real X100F fw 2.12**:
  - Captured on first boot with zero Flash/NVRAM writes:
    - `ZQP2HDR.BIN` (`512 B`, private, SHA-256 `d26c27d9...11b2`): `iq_base = 0x02C68000`, `iq_len = 2,097,152`, `iq_dump_rc = 0`, `ttbr0 = 0x00108000`, `l2_count = 16`, `l1_02c/02d/02e = 0x02{C,D,E}14C16` (hardware-proven writable, cacheable, non-exec ARM DRAM sections).
    - `ZQP2IQ.BIN` (`2,097,152 B`, private, SHA-256 `f53207e9...f888`, non-zero data through `0x1DC8FF`).
- **Complete 6-Stage Hardware ISP Film Simulation Pipeline Decoded (`0x014D7860`, verified against real `ZQP2IQ.BIN` + `ffboot.bin`)**:
  - Confirmed **all 4 rendering paths** call the single master ISP compiler `0x014D7860(out_isp_regs, in_params)` (Live View `0x016585E0`, Still JPEG / Burst / RAW Convert `0x015CCF98`, `0x015CD0E0`, `0x015CD140`), with a single `pop` exit at `0x014D81A0` where `r5 = out_isp_regs` and `r4 = in_params` are intact.
  - Mapped all 6 hardware ISP stages inside `out_isp_regs` (`r5`):
    1. **3×3 Linear RGB Color Matrix** (`0x014E07F8` → `r5 + 0x012A..0x013A`, 13-bit signed Q10 `1024 = 1.0`, rows sum to `1024`).
    2. **Independent Per-Channel R/G/B 28-pt 14-bit Base Gamma Curves** (`0x014E1118` → `0x014E1388` → `r5 + 0x013C/0x0178/0x01B4`, `0..16383`; stock writes identical curve to R=G=B, while silicon supports independent R/G/B luminance split-toning).
    3. **22-pt Highlight/Shadow/DR Tone Gain Curve** (`0x014DB454` → `0x014DBBB4` → `r5 + 0x008E..0x00B8`, Q9 `512 = 1.0×`).
    4. **2×2 Global YCbCr Chroma Matrix** (`0x014DC4E8` → `0x014DC758` → `r5 + 0x02E0..0x02E6`, 13-bit signed Q10).
    5. **5-Band Chroma-by-Luma Roll-off** (`0x014DCF94` → `r5 + 0x0316..0x032C`, 4 Y-knees + 5× `(s11, Q8)`).
    6. **2 Hardware Selective-Color Zones** (`0x014DCCF0` / `0x014DD20C`, 47 preset blocks in `ZQP2IQ.BIN[0xA020..0xA8F0]`).
  - See [docs/P2-FILMSIM-LUT-RESEARCH-20261224.md](P2-FILMSIM-LUT-RESEARCH-20261224.md) for the complete map, honest X-Processor Pro vs X-Processor 4/5 silicon verdict, and **P2-B** single-hook (`0x014D81A0`) design.

## 2026-12-24: P2-B Native Hardware ISP Film Simulations in Stock Fn3 & I.Q. Menus (`lead/p2b-native-filmsims`)

- **5 X-Processor Pro Hardware ISP FilmSim Profiles integrated directly into stock Fn3 (`0x00E85E94`) & `I.Q. -> [3] FILM SIMULATION` (`0x00E69F1C`) menus** (coexisting with `I.Q. -> Page 3 -> [17] RECIPE LIBRARY` 50 resident recipes):
  - `CLASSIC Neg.` (`0x20`), `ETERNA/CINEMA` (`0x21`), `ETERNA BLEACH` (`0x22`), `NOSTALGIC Neg.` (`0x23`), `REALA ACE` (`0x24`) — genuine X-Processor Pro hardware ISP color/tone profiles (3×3 RGB CCM Q10 row-sum 1024, independent R/G/B 28-pt 14-bit split-tone gamma curves, 22-pt tone gain delta preserving Highlight/Shadow/DR, 2×2 Cb/Cr matrix scaled by user Color -4..+4 knob, 5-band Chroma-by-Luma), transparently labeled as X-Processor Pro ISP profiles inspired by X-Trans IV/V Film Simulations (not bit-identical X-Processor 4/5 3D LUTs).
  - **Hook 9 (`tramp_isp_post` at `0x014D81A0`)**: hooks the sole `pop {r4-r8, fp, pc}` exit of master ISP compiler `0x014D7860` (shared by Live View `0x016585E0` and Still JPEG / Burst / RAW Convert `0x015CCF98`/`0x015CD0E0`/`0x015CD140`). Immediate 4-instruction no-op when `g_zqp2_custom_sim == 0`.
  - **Hardening fixes applied during takeover audit**:
    1. `tramp_get_string` (`0x025D5F94`) strictly gates custom FilmSim string IDs `0x0504..0x050D` on active menu descriptor `[0x01114EC0] ∈ {0x00E85E94, 0x00E69F1C, 0x00E70C20}` (zero string collision risk on Setup/Playback/Movie/Error screens).
    2. `x100f_p1_active50_native.c` saves pre-open raw `Bank0[0x1D6]` alongside `g_zqp2_fs_saved_sim` so cancel/LEFT restores non-PROVIA stock FilmSims even when `g_zqp1_overlay_active == 1` blocks EEPROM reload.
  - **v1 Real-Hardware Test (`ffboot_p2b_native_filmsims_v1.bin`, SHA-256 `7616c438853c37599d47cf4e526d378adc9bf1b253a1abaf82b9fd6136c7ee7b`) — HARDWARE FAIL**:
    - Menu rendered all 5 new FilmSims below SEPIA with names + descriptions, **but Live View and JPEG did not reflect the selected custom color, and further interaction froze the UI and power switch** (battery + SD removal restored clean stock boot).
    - **3 Silicon-Verified Root Causes** (disassembled in `ffboot_stock.bin`):
      1. `zqp2_apply_isp_profile` only patched the Still JPEG block (`r5 + 0x008A..0x032C`), omitting the Live View / Video block (`r6 = r5 + 0x1338`, `r5 + 0x133C..0x14A8`, compiled under `in_params[0x6C]` bits `0x0004/0x0008/0x0010/0x0040/0x0400` and uploaded via `0x014D859C -> 0x0152FBA8`).
      2. `zqp1_hook_filmsim_apply` called `0x01462440` (`rec_setparam`) directly inside `0x014BE8EC` (desyncing `0x013A12BC`'s `[0x01B56060 + 0x38] = 4` IPC state machine), while stock `0x014C448C(2/3, 0x01D6, 0x20..0x24)` returned `0` (breaking `0x013A12BC` and making `0x013A4FA8` commit return `-1`).
      3. Task 3's Live View FilmSim diff check (`0x0165F5C0`: `cmp r3, r2; beq 0x165f624`) skipped `[0x01B81C12] |= 0x10` whenever `Bank0[0x1D6]` stayed `0 -> 0` across custom FilmSims / PROVIA.
  - **v2 Fix (`ffboot_p2b_native_filmsims_v2.bin`, SHA-256 `9a185a0e6fc4d0595ba22b2a624ea57dbc0c628dfeb2ba034c4a27c50e6ff82a`)**:
    - `zqp2_apply_isp_profile` now patches **BOTH** Still JPEG (`0x008A..0x032C`) and Live View (`0x133C..0x14A8`, guarded by `in_params[0x6C]` compiled bits) with identical color science.
    - Removed all unsolicited `0x01462440` (`rec_setparam`) calls from native FilmSim apply/cancel (pure RAM only, latching `g_zqp2_lv_dirty = 1` on every `g_zqp2_custom_sim` transition).
    - **Hook 10 (`tramp_prop_check` at `0x014C448C`)**: returns `1` for `r1 == 0x01D6 && 0x20 <= r2 < 0x25 && 1 <= r0 <= 3` so stock `0x013A12BC` and `0x013A4FA8` drive IPC `0x020D` and commit cleanly.
    - **Hook 11 (`tramp_t3_fs_diff` at `0x0165F5C0`)**: when `g_zqp2_lv_dirty != 0 && r1 != 0`, clears `g_zqp2_lv_dirty` on Task 3's own thread and resumes at `0x0165F5C8` (bypassing `beq 0x165f624`) to force immediate `0x014D7860` Live View recompile.
    - Layout: `29,728 / 32,256 B` (`2,528 B` free: Region A `92 B`, Region B `2,436 B`).
    - **Host & ELF Verification PASS**:
      - `standalone/test_x100f_p2_filmsim.c` (GCC C99 `-Werror` ASan/UBSan, Still JPEG + Live View bit-exact parity & `lv_mask` guard): **PASS**
      - `standalone/test_x100f_active50_resident_core.c` (GCC C99 `-Werror` ASan/UBSan): **PASS**
      - `standalone/test_x100f_p1_active50_native.c` (GCC C99 `-Werror` ASan/UBSan, zero `rec_setparam` in native FilmSim + `g_zqp2_lv_dirty` transitions): **PASS**
      - `tests/test_build_p1_active50.py` (3/3, 11 hooks): **PASS**
      - ARM32 ELF & patched binary audit: **PASS** (`0` VFP/NEON, `0` forbidden literals, preload gap `0x103000..0x103200` & Fn3 dispatch bit-identical, exact 19 stock words patched outside `[0x100000, 0x108000)`, `0` NVRAM / C1–C7 / NOR Flash / IQ-DB writes).
    - **v2 Real-Hardware Test (2026-12-24, real X100F fw 2.12, owner-tested) — PARTIAL PASS**:
      - **Zero freeze / power switch OK / UI stable**: **PASS** (Hook 10 + pure-RAM `0x014BE8EC` fully resolved the v1 freeze).
      - **Real Still JPEG Hardware ISP Color & Tone (`PROVIA.JPG` vs `CLASSIC_Neg.JPG` vs `ETERNA_BLEACH.JPG`)**: **PASS** — measured on owner's 6000×4000 JPEGs:
        - `PROVIA.JPG`: Luma std `59.2`, Sat `13.03`, Shadow `R-B = -2.74`, Highlight `R-B = +8.21`.
        - `CLASSIC_Neg.JPG`: Luma std `63.2` (higher contrast), Sat `10.86`, Shadow `R-B = -5.89` (cool cyan/emerald shadow split-tone in silicon), Highlight `R-B = +14.01` (warm highlight split-tone in silicon).
        - `ETERNA_BLEACH.JPG`: Luma std `65.6` (stark S-curve), Sat `3.14` (4× desaturation in silicon).
      - **Live View preview**: **FAIL** (unchanged) — root-caused to Task 3's Live View live-update routine `0x01658640` (`0x01662F58 -> 0x01658640`), which calls individual LV wrappers `0x014EA5D0..0x014EA714` and uploads via `0x014D859C` directly, bypassing `0x014D7860` (`0x014D81A0`) completely!
  - **v3 Fix (`ffboot_p2b_native_filmsims_v3.bin`, SHA-256 `3cef1bd3341e0e04e3550ae66ca3e52fec8b5d649e4687708a8a2f19f4a7269c`)**:
    - Split into isolated Still JPEG entry [`zqp2_apply_still_isp`](../standalone/x100f_p2_filmsim.c) at Hook 9 (`0x014D81A0`) and Live View entry [`zqp2_apply_lv_isp`](../standalone/x100f_p2_filmsim.c) at **Hook 12 (`tramp_lv_upload` at `0x014D859C`, displaced `0xE92D4800`)** — the sole LV ISP upload gate called by BOTH `0x01658110` (`0x01658624`, LV init) and `0x01658640` (`0x01658BD0`, LV live update) with `r0 = out_isp_regs (0x01B58668)`, `in_params = r0 - 0x144 (0x01B58524)`, and `r1 = lv_mask`. Zero double-delta risk on Gamma/Tone22 and zero mutation during WB-only updates (`lv_mask == 1`).
    - Layout: `29,816 / 32,256 B` (`2,440 B` free: Region A `92 B`, Region B `2,348 B`).
    - **v3 Real-Hardware Test (2026-12-24, real X100F fw 2.12, owner-tested) — PARTIAL PASS**:
      - **Real-time Live View preview across all 5 custom hardware FilmSims**: **PASS** (scrolling through `CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE` updated Live View colors immediately on screen!).
      - **Pressing `MENU/OK` from Live View while a custom FilmSim was active**: **FAIL (freeze)** — root-caused in `ffboot_stock.bin`:
        1. Pressing `MENU/OK` opens Main Menu Root (`0x00E9FFAC`), NOT `I.Q. Root (0x00E70C20)`, while drawing the right-pane `I.Q.` row `[3] FILM SIMULATION` badge via `0x01362FC8 -> GetString(str_id)`. Because v3 gated `0x0504..0x050D` on `[0x01114EC0] ∈ {0x00E85E94, 0x00E69F1C, 0x00E70C20}`, `GetString` fell through to stock `0x025DAB10`, returning `NULL` (`0`) for empty slots and crashing on `0x025D4458: ldrh r4, [r5]`. (Furthermore `0x0504..0x0507` had non-empty stock metrics `(100,96,30,36,48)` in `0x001E0000`.)
        2. Hardened Hook 10 (`0x014C448C`) to remap custom tokens `0x20..0x24` to `r2 = 0` (stock `PROVIA`) and fall straight through to stock `0x014C448C` (`0x00B524E8 -> 0x00BEBFE0 -> 0x00BEBE64` pure ROM table `0x00F4C0C8[0x1D6]` lookup) for 100% stock-identical validation across all modes and all 30 callers.
  - **v4 Fix (`ffboot_p2b_native_filmsims_v4.bin`, SHA-256 `cae46323fb9bf36f0ec6503af19f6ecc9e8f46b16abdf3b3d2bc92c3a48f3e6c`)**:
    - Relocated the 10 FilmSim string IDs to **`0x0A47..0x0A50`** (all 10 verified `(0, 0, 30, 36, 48)` empty slots in `0x001E0000` with 0 menu/GUI refs) and mapped them **unconditionally** in `tramp_get_string` (`0x025D5F94`) so `MENU/OK` (`0x00E9FFAC`), Q-Menu, and all other screens never hit NULL fallthrough at `0x025D4458`.
    - Simplified Hook 10 (`tramp_prop_check` at `0x014C448C`) to remap `0x20..0x24 -> r2 = 0` and fall through to stock `0x014C448C`.
    - Layout: `29,720 / 32,256 B` (`2,536 B` free: Region A `92 B`, Region B `2,444 B`).
    - **v4 Real-Hardware Test (2026-12-24, real X100F fw 2.12, owner-tested) — FAIL (`MENU/OK` from Live View still froze)**:
      - **Exact CPU-Level Root Cause (verified in `zqp2b_v4.elf` disassembly)**:
        - When P2-B switched C compilation from `-marm` to `-mthumb -Oz`, the freestanding `.arm` helpers `__aeabi_memcpy*` and `__aeabi_memclr*` in [`standalone/x100f_p1_trampolines.S`](../standalone/x100f_p1_trampolines.S) lacked `.type <sym>, %function` (`STT_NOTYPE` instead of `STT_FUNC`).
        - Per ARM ELF ABI, GNU `ld` only converts Thumb→ARM `bl` into interworking `blx` for `STT_FUNC` targets, so all **17 calls** to `__aeabi_memcpy`/`__aeabi_memclr` were linked as raw Thumb `bl` (`f001 fc17` at `0x001052ae` inside `zqr_init`) jumping straight into ARM32 opcodes (`0xE3520000`) while `CPSR.T = 1`!
        - Fn3 never called `ensure_initialized()`, so Fn3 worked smoothly; the instant `MENU/OK` opened `I.Q.`, row `[17] RECIPE LIBRARY` availability called `ensure_initialized() -> zqr_init() -> 0x001052ae: bl 0x00106ae0 <__aeabi_memcpy>` and crashed the CPU in Thumb mode.
  - **v5 Fix (`ffboot_p2b_native_filmsims_v5.bin`, SHA-256 `441e663aa48925fd824b61fceb6a5200f6fa177b511ea795e66c272e17f5f671`)**:
    - Added `.type <sym>, %function` to all 12 `tramp_*` entry points and all 6 `__aeabi_memcpy*`/`__aeabi_memclr*` helpers in [`standalone/x100f_p1_trampolines.S`](../standalone/x100f_p1_trampolines.S) — all **17/17** Thumb→ARM calls now link as interworking `blx` (`f00x exxx`)!
    - Added a permanent fail-closed ELF audit inside [`tools/build_p1_active50.py`](../tools/build_p1_active50.py) (`compile_and_link`) enforcing **0 VFP/NEON instructions** and **0 ARM↔Thumb `bl`/`blx` mismatches** across every direct call in the linked ELF.
    - Layout: `29,720 / 32,256 B` (`2,536 B` free: Region A `92 B`, Region B `2,444 B`).
    - **Host & ELF Verification PASS**: `test_build_p1_active50.py` (3/3, including new fail-closed ELF interworking + 0-VFP gate), `test_x100f_p2_filmsim`, `test_x100f_p1_active50_native`, `test_x100f_active50_resident_core` (all GCC C99 `-Werror` ASan/UBSan), binary diff audit (`20` exact patched words outside `[0x100000, 0x108000)`, `0` forbidden literals, preload gap & Fn3 dispatch bit-identical).
    - **Hardware status (v5)**: **HARDWARE PASS (real X100F fw 2.12, owner-tested 2026-12-24)** — Owner confirmed `"anh test ổn rồi"`: SD RAM boot with early green LED, all 5 hardware ISP FilmSims in `Fn3` & `I.Q.` (Live View + Still JPEG), `MENU/OK` from Live View without freeze, and `I.Q. → Page 3 → [17] RECIPE LIBRARY` (50 recipes + `BACK` revert) all work cleanly. Long-term production endurance matrix (50× battery swaps, 24h removal) remains open (labeled **Beta / Community Preview**).

## 2026-12-24: Zero-Firmware Public SD Card Builder (`ZiQuiKaAt-FujiOS-Builder.html` + `TaoThe-CreateCard.bat` + `builder/build_card.py`)

- Built a **zero-firmware** public end-user builder package modeled on `haibangdang/xt20-sd-card-builder` plus a standalone single-file offline HTML builder so users can generate `ffsys.bin` (`2,048 B`, `b1e52216…9351`) and `ffboot.bin` (`44,969,984 B`, `441e663a…f671`) locally from their own official Fujifilm X100F v2.12 `FPUPDATE.DAT` (`53,544,672 B`, `c0d4c319…3f89`) without shipping any proprietary Fujifilm bytes:
  - [`ZiQuiKaAt-FujiOS-Builder.html`](../ZiQuiKaAt-FujiOS-Builder.html) (~87 KB single offline HTML file, VI/EN toggle, pure-JS SHA-256 + WebCrypto, Fujifilm `method4` decompressor, strict end-to-end SHA-256 verification).
  - [`TaoThe-CreateCard.bat`](../TaoThe-CreateCard.bat) + [`builder/build_card.py`](../builder/build_card.py) + [`scripts/check_firmware.ps1`](../scripts/check_firmware.ps1) + [`scripts/copy_to_sd.ps1`](../scripts/copy_to_sd.ps1) + [`builder/ziquikaat-x100f-212-v5.zqpatch`](../builder/ziquikaat-x100f-212-v5.zqpatch) (18 KB).
  - [`tools/export_public_builder.py`](../tools/export_public_builder.py) strips all 6 stock menu table prefixes (`1,960 B`) from Region B into dynamic `copy_runs` copied from the user's own unpacked firmware at build time, verified bit-identical to hardware-passed v5 `ffboot.bin`.
  - Added [`LICENSE`](../LICENSE) (GPL-2.0), [`TERMS.txt`](../TERMS.txt), [`CREDITS.md`](../CREDITS.md), [`firmware.tsv`](../firmware.tsv), [`card/SHA256SUMS`](../card/SHA256SUMS), and bilingual Vietnamese/English [`README.md`](../README.md).



