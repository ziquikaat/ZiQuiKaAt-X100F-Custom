# X100F 2.12 native integration gate - 2026-12-17

Status: host application logic PASS; native adapter and hardware NOT RUN.
No camera command, firmware build, boot file, card or flash/NVRAM write
was performed in this takeover. No real preset library was regenerated.

## Exact-model reference audit from JUNSU
Read-only GitHub API source/tree/README inspection, not executed:
- XPan: https://github.com/LUJUNRU123456/x100f-xpan-mod/tree/c2c7eccc37d99e5ae51885f0a03499eb556bff02
  README identifies X100F 2.12 and SHA-256
  c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89
  for the 53,544,672-byte official update, consistent with earlier identity
  evidence. The author reports real hardware SD RAM boot. Public tree
  contains builders, static verification, patches, reverse-engineering notes,
  upstream recovery attribution. These are third-party claims and evidence,
  not FujiOS hardware acceptance. GPL-2.0; review terms before reuse.
- XPan GetString hook and image-size descriptors give exact-model menu
  evidence, not a generic 255-row menu, event dispatch, filesystem or
  allocator contract. The documented SD capture hang caused by mismatched
  camera paths is a warning to preserve the complete stock shooting path.
- XPan v2.1 explicitly uses Fujifilm NVRAM APIs to autosave active C-bank
  tweaks. Its builder header claims no NVRAM writes but its implementation
  and technical notes describe these persistent operations. Do not enable
  its QoL/autosave hooks for FujiOS direct apply. RAM-only boot != absence
  of settings writes. No XPan binaries copied, built, installed or executed.
- X-E3: https://github.com/nstarinsky/fuji-xe3-custom/tree/67f05ce2ce78da8b240e292643f8afb108f5b0c2
  README reports a library and save-to-slot for X-E3 1.32. Tree has compiled
  boot files and recipe data, not portable native adapter source to transplant.
  NOR-autostart branch expressly writes flash. Neither branch is suitable
  for the X100F; reference UX only.

## Integration stages (each gated; no assumptions from other models)
1. SD loader: candidate exact model/version, independent static checks,
   stock update identity and licensing, safe nonpersistent boot and documented
   stock-return/backup route. Separate any actual device-test approval.
   Use a new dedicated test SD; never access the primary image card.
2. RAM budget: ZQF1 record bytes 96, header 16; max file 24,496 bytes.
   Existing workspace holds two files (48,992 bytes before metadata), plus
   picker state, buffers and stack. XPan's documented example free gap
   0x4c00 = 19,456 bytes is insufficient even for one max size file.
   Do not assign arbitrary addresses or expand the gap. Need proven allocator
   and lifetime, or a separately validated bounded-memory read design with
   same existing ZQF1 format and generation/checksum semantics.
3. Native SD read: qualify exact X100F 2.12 file API, mount lifecycle,
   resource limits, failure/SD removal behavior. Read both ZQF1 files without
   writes; use stock DCIM path unchanged. No autoapply on boot/open.
4. Native menu and input: prove entry/exit, renderer/widget ABI and key
   ownership (MENU/OK, DISP/BACK, directional and dial events), UTF-8 to
   supported glyphs, no event leaks to stock menu or shutter. Do not reuse
   existing menu IDs/icons blindly; no physical C1-C7 shortcut chosen yet.
5. Native color: prove full logical-to-native mapping, active WB mode/Kelvin
   and independent R/B, readback and rollback for complete scope, with no
   unintended writes to C1-C7 or settings persistence. Verify stock AF,
   shutter, JPEG/RAF/video, photo save to the same dedicated test SD.
6. Optional C1-C7: only enable after separate native full-bank read,
   compare-replace and reread qualification, including stock unlinked slots,
   confirmation and all other settings preserved. Never silently overwrite,
   auto-save, or require C slot as intermediary for direct apply.
7. Camera acceptance requires explicit approval after steps 1-5 are
   independently verified and a proper recovery plan exists. On hardware:
   browse 1..255, apply two AUTO recipes with distinct R/B, cancel without
   change, take photos on same dedicated SD, normal power-on to stock;
   optional save separately. Battery-related retention and 50-cycle/24-hour
   checks are separate. Do not conflate X Acquire backup restore with SD boot.

## Current missing evidence
Native executable/boot for FujiOS, per-model runtime RAM ownership, generic
menu/input adapter and exact file API, active-color API with no unintended
persistence, hardware-approved recovery path. No installable build. Updating
the emulator with synthetic reset parameters does not establish these facts.


## Compact reader and object-only checkpoint (2026-12-17)

The bounded read-only approach for stage 2 is now implemented in
standalone/recipe_compact.[ch] and the existing picker. No data conversion,
new format or actual card access. Both old and new picker modes preserve
the direct OK path and optional C1-C7. Synthetic file-backed test also
passed on JUNSU. RAM budget on object-only ARM Cortex-A7:
- full workspace 49,004 B; compact catalog 1,300 B (97.35% reduction)
- compact + picker + screen 2,660 B, excluding I/O/renderer/stack
- four ARM object executable sections total 8,836 B; alloc nonexec 286 B
  (not linked; possible section GC/alignment and runtime helpers omitted).
- reported static stack frame of zq_compact_open 1,328 B; nested frames
  are additional; no established worst-case adapter stack.
- compiler-generated __aeabi memory and unwind dependencies remain.
  Not an installable module or candidate SD boot image; size is not proof
  XPan's 19,456 B gap belongs to FujiOS or that a native stack is safe.

Toolchain: portable Zig 0.15.2 downloaded into project scratch only from
https://ziglang.org/download/0.15.2/zig-x86_64-windows-0.15.2.zip
92,614,574 B, SHA256 3a0ed1e8799a2f8ce2a6e6290a9ff22e6906f8227865911fb7ddedc3cc14cb0c
matched official https://ziglang.org/download/index.json. No installation,
PATH change, or WSL feature enablement; existing WSL failed to start, so
portable compiler used. Reproduce with standalone/run_recipe_arm_object_audit.py
--zig <verified zig.exe> --out <new host scratch directory>.
ELF32 ARM relocatable objects only, no link/firmware inputs/boot files.

Pinned Fujimod catalog (d2310b0f505337023f3e41883c2ecd9c15c56337)
rechecked: X100F 2.12 firmware identity matches XPan reference. Its SD load
map stage is pass but XPP SD-v2 ROM-release handoff is not-run; card-files
not-run; controls/settings-layout stale; emulator REC/menu/stock not-run.
Physical button labels and named UI settings alone do not provide callable
native UI/FS/active-color ABI. Native SD adapter needs a proven exclusive
read view that prevents mutations and detects revocation across all reads.
Do not substitute C-library fopen or a guessed firmware address on device.
Remaining priority: qualify native file API, menu entry/events/display,
and active-property read/write without persistence. No camera or primary
SD changes, service-mode or hardware experiments performed.


## Public exact-model native evidence and extended color scope (2026-12-17)

Latest public source inspected from JUNSU: FujiMod commit
657af77927051d2ea51a36ed4a8b67301cddd01b, XPan commit
c2c7eccc37d99e5ae51885f0a03499eb556bff02. Pinned original upstream
checkout unchanged. Public source text/metadata and GPL license are kept
separate in project scratch/native-evidence-20261217; only derived audit
JSON in this project. Tool tools/x100f_native_evidence_audit.py validates
pinned hashes, tree, identity and compares the 12-entry XPan property
table with exact-model catalog names. The set of 12 IDs agrees; 9 of
the inline descriptive labels disagree with catalog names. This is
not a finding that XPan's code is broken: its table checks membership,
but labels must not be trusted to select per-property writes.
Catalog names for film base/ACROS/mono are separate, and physical WB ID
order is not the order of our ZQF1 logical enum. No callable native mapping
or numeric value encoding has been inferred. 12 stock WB R/B pairs
(including three custom) identified; all 24 names cross-checked.
Public tree still has no X100F 2.12 card-files.generated.json.
Progress JSON: card-files not-run, controls/settings-layout stale,
SD load map pass, XPP SD v2 ROM/release handoff not-run;
emulator REC/menu and camera menu/mods not-run.
Web public model status: https://fujimod.com/bodies/x100f/.
No call, SD boot, source builder execution or proprietary binary analysis.

Color adapter contract now includes 12 normalized WB shift pairs;
retained manual Kelvin separate from active selection; independently
read protected scope digest (C1-C7, measured custom WB and other protected
settings). This is a logical interface, not a physical layout. Direct
apply must preserve protected data; if verified digest differs or readback
is incomplete, lock without blind rewrite. Rollback only via a qualified
adapter that independently verifies protected scope before each write.
When active mode is not Kelvin preserve remembered Kelvin; when qualified
Kelvin recipe selected update it. Current ZQF1 still accepts nine modes and
only 5000K for Kelvin. Unsupported stock active Custom WB or unsupported
active Kelvin must fail precheck without writes until representation and
native conversions are qualified. Do not fake digest or forward logical
bias/enum into native calls. The measured calibration data is protected
rather than represented as shift pairs, so optional save remains separate.

Host regressions 92 Python, 3 packer, 30 picker groups, three legacy C
suites. Apply suite exercised 255 selections and 40 partial-write cases
plus protected readback mismatch/absence, custom pair corruption, retained
Kelvin, unsupported active mode rejection. ARM object compile 4/4 pass
(no link). Evidence audit positive and 4 tampered-input refusals pass.
No native API, hardware, recovery or SD boot test. Next gate: acquire
authorized exact-model native SD file API, renderer/event ABI, and verified
active property transaction without persistence, with stock-return and
recovery evidence. Preboot SD load access is not runtime FS access.
No guessing. Public source audit alone cannot unblock this gate.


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


### Offline native disassembly, 2026-12-17 (MSI)
Exact update and decoded region verification PASS; 33 focused Ghidra candidate decompilations. Confirmed static call chain from ISP refresh candidate through a conditional bank-zero UI property setter to the common persistent-storage backend, separate from explicit custom slot writer. This is a **blocker**: neither the broad refresh nor stock UI property API may be considered an apply-only adapter. No firmware execution, native integration, patch, camera or SD write. See [Offline analysis](X100F-OFFLINE-NATIVE-RE.md).


### SD Boot baseline preflight (MSI, 2026-12-17)
The v1 full preloaded baseline is the preferred research route; all static input/locator checks and 103 host tests passed. The upstream XPP startup path is not a pristine unmodified RAM dump and generic recovery packaging appends the update. No hardware approval, boot files, or card access. Gate remains blocked for generation/deployment; see [SD Boot plan](X100F-SD-BOOT-PLAN.md).


## MSI isolated ARM preload / completion checks (2026-12-17)

65,545 helper cases, 11 wrapper scenarios and 24 completion-tail scenarios passed on MSI isolated ARM emulation; 115/115 current host regression tests. Twelve additional Ghidra functions analyzed. With valid preload flags, a synthetic cache-coordination failure can still yield helper zero; a nonzero loader result is reported to the optional completion callback but common local state updates and continuation still occur. Real coordination, CP15, callbacks and boot not exercised. Private backup inventory has no full 64 MiB owner flash dump or independently verified calibration backup. Reviewed XPP flash reader changes volatile RAM and must not be run without separate approved safe procedure. Gate remains BLOCKED. No boot image, camera/SD access or modification. Stock hashes and vault packer unchanged. See X100F-SD-PRELOAD-EMULATION.md and docs/evidence/sd-preload-helper-20261217/result.json.


## MSI deeper preload affinity and recovery check (2026-12-17)

45/45 bounded ARM scenarios across nine actual stock function slices; 25 helper-zero nested errors and 16 helper-zero unrestored synthetic masks. Real scheduling/migration, CP15 and lock operations stubbed. New host-only publication transaction contract 16/16 unit groups, no native adapter or handoff permission. Exact-stock 32 KiB flash control verified; new streaming 64 MiB pair verifier 13/13 unit groups (synthetic full-size test only). FujiMod public X100F progress reports flash backup PASS, RAM mod NOT RUN, emulator 0/17; no owner capture/restore verification. Stock write/erase paths still present during SD boot. 144/144 host regression tests. Stock inputs and packer unchanged. Physical gate BLOCKED, no boot files or hardware/Card I/O. See X100F-SD-PRELOAD-AFFINITY-RECOVERY.md and docs/evidence/sd-preload-affinity-20261217/result.json.


## MSI original C preload guard (2026-12-17)

New independent C research guard with ownership lease, paired state readback, two core receipts and bounded recovery. 730/730 Windows/ARM emulator/Python equivalence cases, 8 host invalid-descriptor checks; 135/135 isolated guard+stock-software cases, all 25 prior helper-zero nested errors blocked and no ready without synthetic cache/migration proof. Correlated false adapter receipts remain an explicit counterexample; no native proof. ARM 1,580 B text, max observed guard stack 232 B; exceeds original 80 B helper slot, independent placement/stack/adapters unqualified. Thumb 940 B (restricted IT 960 B) compile only, emulated run FAILED; retain ARM research profile. Four offline flash reader range hashes derived from verified private analysis image, no owner full flash/calibration/restore verification. 144/144 host regressions; unchanged stock and preset packer, no camera/SD/boot files. Gate BLOCKED. See X100F-PRELOAD-GUARD-C.md and docs/evidence/preload-guard-c-20261217/result.json.
