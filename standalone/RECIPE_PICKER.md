# X100F · menu 255 preset (portable C)

This is the actual picker state/view/event logic intended for an embedded UI.
It is not a camera executable, SD boot file, or external site. X100F 2.12
native display/input/active-color adapters are not implemented or qualified.

## Intended camera interaction

- Show seven rows at a time, sorted by stable recipe ID with UTF-8 display
  names. The cursor previews film/WB mode, Kelvin and signed R/B. The active
  marker only appears after verified application; the cursor is independent.
- Drive Up/Down or one rear-dial detent with move events; Left/Right page by
  seven rows. An app shell can optionally expose First/Last. At both ends
  movement clamps. MENU/OK applies the highlighted recipe to current shooting
  colors, not to a C1–C7 slot. Ignore held-button OK repeats.
- DISP/BACK closes without any apply or load-on-next-boot. No SD write,
  autosave, or automatic application on open. An OK event sends one logical
  apply that verifies readback; the existing adapter also handles rollback.
- Opening loads and verifies the existing two-slot ZQF1 store. Selection is
  stable ID, not storage order, name or bank number. Unknown versions,
  generation conflict and I/O errors fail closed.
- If the adapter is absent no settings are changed; if application fails
  and rollback can't be proven, further apply is locked in that session.
  Report external setting changes so the active badge does not go stale.
  A real renderer must clip whole UTF-8 glyphs; the core gives a bounded view.

## Build and verify locally

Run from a host compiler shell (Windows x64 Developer Command Prompt with
MSVC, or GCC/Clang on another platform), starting in the project root:

```sh
python -B standalone/run_recipe_picker_host_test.py
python -B standalone/run_recipe_picker_host_test.py --demo
```

The runner builds in an OS temporary directory and writes only synthetic ZQF1
fixtures there. The demo accepts U/D, P/N, H/E, O, B, A, Q. The same C state is
used for renderer and behavior; its receiver is in memory, no hardware I/O.

JUNSU MSVC QA: eight scenario groups including #255 reachability, shuffled and
sparse IDs, long/Unicode row boundaries, highlight vs active, same-mode
independent WB application, no write on cancel/browse, rollback/uncertainty,
missing adapter, corrupted copy fallback, unsupported generation conflicts,
and invalidation when an active ID now contains changed colors. Existing
C storage, apply, and startup regressions are included.

## Reference and hardware boundary

[FujiMod X-E2](https://github.com/pmmesfrites091/fujimod-model-x-e2) shows a
native-style film menu; its multiple-recipe browser is listed as D3 roadmap.
No X-E2 code/binaries are used. Button names match the
[X100F owner manual](https://app.fujifilm-dsc.com/en/manual/x100f/parts/parts_camera/index.html).
These references do not supply a sanctioned X100F display/input/apply hook;
the [Fujifilm Camera Control SDK](https://www.fujifilm-x.com/global/camera-control-sdk/)
does not list X100F. Physical acceptance remains blocked until a supported
camera-side adapter can be demonstrated: open real menu, reach #255, apply
two AUTO recipes with distinct R/B and verify current shooting settings,
cancel without change, then confirm normal stock shooting and DCIM behavior.

## Optional C1-C7 (2026-12-17 host QA)

The separate SAVE action (S in the host demo; physical X100F shortcut is not
assigned) opens a seven-slot chooser. OK first asks confirmation, next OK
commits, while BACK cancels confirmation or returns to the library. No
automatic save to a C slot when applying a highlighted recipe. Existing
unlinked stock settings are occupied and require overwrite confirmation.
All seven banks are compared before commit and reread after commit. Missing
readback locks the save action until a fresh verified session; it does not
disable the independent direct apply path. Only an in-memory bank receiver
exists. A native adapter must accurately read all existing banks, preserve
active settings and the other six banks, and refuse when it cannot prove
these guarantees. C1-C7 is optional and must stay disabled on the camera
until qualified. The mock's retained memory across picker reinit is not
proof of camera NVRAM persistence.

JUNSU MSVC: 13 picker scenario groups and the three existing C suites pass.
92 project Python tests and 3 packer tests pass. Demo reached #255, applied
it without C1-C7, canceled C7 confirmation, saved to C7 in memory, selected
#1 without changing active #255 until OK, then closed. See
[checkpoint evidence](../docs/evidence/picker-pin-20261217/) and
[native integration gate](../docs/X100F-NATIVE-INTEGRATION-GATE.md).


## Compact read-only picker (2026-12-17)

zqp_open_compact selects the same ZQF1 current generation using bounded
random access to an externally held immutable media lease. Every record is
validated, file CRC computed, duplicate/missing selected ID rejected, and
same-generation copies compared byte-for-byte (not CRC alone). Corrupt
copies fall back just as zq_load does; any I/O/incompatible error refuses.
The index stores a per-record CRC for accidental changed-data detection.
This does not authenticate untrusted input and does not replace the lease.
The caller must acquire and release the lease, and implement check() so
media removal/replacement/mutation immediately invalidates access. No real
camera implementation currently exists. zqp_view can close the menu and
return storage error if a range read fails. It may call I/O and is no
longer const; invoke on the serialized menu thread, not a paint ISR.
Optional save and direct apply reuse checked records, the existing logical
validation and rollback. The original full-workspace API remains available
for journal/host use. No file format, recipe data or packer changed.

Host demo now uses compact mode. All 13 original scenario groups were
replayed in each mode; 4 additional compact groups (lease revoke, read
failure, changed record, reentrant read, pre-commit revocation, generation
fallback/conflict and actual temporary read-only files). Total 30 PASS.
Host x64: workspace 49008 B, index 1304 B, picker 720 B, screen 660 B;
maximum callback read 96 B. ARM object audit: workspace 49004 B, index
1300 B, picker 700 B, screen 660 B. ARM figures from compiled object
symbols, not hardware execution. See evidence/compact-picker-20261217.


## Color-scope extension (2026-12-17)

The common zq_color_adapter now requires all 12 stock WB shift pairs,
last manual Kelvin, and a complete independently read protected-scope
digest. The 9 supported ZQF1 recipe modes and 5000K restriction are
unchanged. Extra custom shifts and calibration must be preserved; an
unsupported current active Custom WB or unqualified Kelvin is rejected
without writing. The mock test suite includes protected content change
or unverifiable readback, which locks without blind rollback. This does
not implement a native digest reader or writer. Native adapter must
independently qualify all fields and guarantee guarded write/rollback.
See docs/evidence/native-color-scope-20261217/native-evidence.json.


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
