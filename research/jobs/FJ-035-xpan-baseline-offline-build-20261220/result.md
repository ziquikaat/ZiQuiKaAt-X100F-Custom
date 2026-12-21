# FJ-035 — one exact XPan minimal baseline OFFLINE build (QUARANTINED, NOT_FOR_SD)

Verdict: **FAIL**

Label: **THIRD-PARTY XPAN BASELINE REPRODUCTION** — NOT a FujiOS recipe build, NOT_FOR_SD, not safe, not qualified.
Hardware NOT_RUN; SD NOT_READY; deployment BLOCKED. Awaiting ChatGPT lead review; not self-approved.

## Command / execution

- Wrapper: `C:\Users\mrhan\AppData\Local\Programs\Python\Python312\python.exe -B -I guard_build.py --build-once`
- Builder main argv: `['C:\\Projects\\ZiQuiKaAt-FujiOS-private\\official-x100f-2.12-20261217\\FPUPDATE.DAT', 'C:\\Users\\mrhan\\ChatGPT-Muse-Bridge\\jobs\\FJ-035-xpan-baseline-offline-build-20261220\\LAB_NOT_FOR_SD', '--no-green-led']`
- Builder invocations: 1; rc: 0; elapsed_seconds: 39.92200000002049
- Python: 3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]
- No patch, no early/green LED, no diagnostic-only, no alternate recipe, no QoL/crop/LUT/fast builder.

## Outputs (metadata only)

- `LAB_NOT_FOR_SD/build_manifest.json` size=1240 sha256=`32e35e9ced5a8db2120b631ad95db82c8886c11031fe12f39526878cd149cf30`
- `LAB_NOT_FOR_SD/ffboot.bin` size=44969984 sha256=`d3fd3cf9035b7095f96e7e813bb05204813634760f5e869495d8a960f33820b5`
- `LAB_NOT_FOR_SD/ffsys.bin` size=2048 sha256=`b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351`
- Manifest mode=`stock-baseline`, firmware_id=`x100f-212`, patch=`None`, early_green_led=`None`
- xpp_preload metadata: `{"byte_reader": "0x00cc03ec", "cache_maintenance": "0x00ccd8d4", "descriptor": "0x00c4d560", "enabled_byte": "0x00f5f9e4", "helper_installed_at": "0x00cc17a8", "main_loader": "0x00cc09e8", "padding_filled": [{"ram_addr": "0x00613c90", "section": 1, "size": 50032}, {"ram_addr": "0x00780330", "section": 2, "size": 64720}], "preloaded_byte": "0x00950008", "progress": "0x00cc0604", "redirected_bl_sites": ["0x00cc0b0c", "0x00cc1904"], "translator": "0x00c4db00"}`
- Expected/verified header size 2048 B and plan RAM size 44969984 B are checked in verify.log.

## Guard boundary

- Guard events: 51; violations: 2
  - `GUARD_DENY phase=import event=open read outside allowlist path=C:\Users\mrhan\ChatGPT-Muse-Bridge\jobs\FJ-034-xpan-materialized-build-reference-20261220\reference\scripts\__pycache__\build_sd_boot.cpython-312.pyc mode=r flags=32896`
  - `GUARD_DENY phase=import event=open read outside allowlist path=C:\Users\mrhan\ChatGPT-Muse-Bridge\jobs\FJ-034-xpan-materialized-build-reference-20261220\reference\scripts\__pycache__\inspect_dat.cpython-312.pyc mode=r flags=32896`
- Verify script was revised after the single build only to complete independent output inspection despite the recorded guard failure; verdict criteria were not weakened and no builder retry occurred.
- Limitations: Python same-process audit hook, not an OS sandbox; reviewed builder/inspect source only; native code, other processes, kernel/filesystem races and preloaded extension internals are outside the guard boundary. Dangerous imports/dlopen/subprocess/network/device audit events are denied during import+build phases.
- Observed boundary only; this does not claim unrestricted global write absence or OS sandbox certification.

## Preservation / gates

- Reference 12/12, exact DAT identity, protected 107 pack/compact/STATUS, scratch files and FujiMod/FujiHack pins/clean are rechecked in verify.log.
- Stock-baseline is not unchanged stock: plan edits, precompiled helper installation and control-flow redirects remain; native safety is not claimed.
- Unresolved: loader fail-stop, qualified backup/recovery, RAM reservation/owner/placement, helper regeneration-from-source, hardware evidence.
- No SD copy/format/attachment/upload/distribution, camera/USB/flash/NVRAM/VM, production modification or installation.

