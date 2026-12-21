# ZiQuiKaAt Fuji OS — X100F Edition

The current build is an offline Windows host tool and an X100F research workspace.
The target is stock firmware 2.12. See [project status](docs/STATUS.md) and
[firmware and recovery evidence](docs/X100F-2.12.md).

## Host preset library

Run from the project directory with Python 3.14, the version verified on JUNSU.
The tool uses the Python standard library and local files.

~~~powershell
python -B -m unittest discover -s tests -v
python -B tools/preset_vault.py --root local-vault import recipes.json
python -B tools/preset_vault.py --root local-vault list --category "Street"
python -B tools/preset_vault.py --root local-vault export recipes-export.json
python -B tools/preset_vault.py --root local-vault status
~~~

Import replaces the library with the complete JSON list. Input can contain up to
255 distinct IDs from 1 to 255. Names and optional categories support UTF-8.
The settings object holds portable application data. X100F parameter mapping is
still under research.

~~~json
[{"id":1,"name":"Evening walk","category":"Street","settings":{"example":1}}]
~~~

The first save writes two checksummed copies. Later saves alternate between the
two slots so the previous generation stays available. If one slot fails checksum
or disappears, the library loads the highest valid remaining generation. Run
`repair` to rebuild redundancy from that generation. A power or storage failure
after one initial write may require `status` followed by `repair`.

~~~powershell
python -B tools/preset_vault.py --root local-vault repair
python -B tools/preset_vault.py --root local-vault backup "E:/YOUR-BACKUP-FOLDER/recipes.fuji-backup.json"
python -B tools/preset_vault.py --root restored-vault restore "E:/YOUR-BACKUP-FOLDER/recipes.fuji-backup.json"
~~~

Use an existing folder on a separate volume for the backup. Export and backup
require a new output file. Backup preserves the snapshot generation and includes
a SHA-256 checksum. Restore seeds both copies in a fresh vault and preserves the
source snapshot generation. Keep the original vault if both copies are damaged.
Version 1 snapshots and the original recipe-list format remain readable. The
original bootstrap can only read version 1 snapshots.

## Firmware evidence

~~~powershell
python -B tools/verify_firmware.py --catalog-only
python -B tools/verify_firmware.py "PATH_TO_OFFICIAL_FPUPDATE.DAT"
python -B tools/verify_firmware.py --boot-rom "PATH_TO_LOCAL_BOOT_ROM.BIN"
python -B tools/verify_firmware.py "PATH_TO_OFFICIAL_FPUPDATE.DAT" --boot-rom "PATH_TO_LOCAL_BOOT_ROM.BIN"
~~~

The first command reports upstream catalog entries. The second verifies the length
and SHA-256 of a local update file. The Boot ROM option checks a raw 65,536-byte
image. With both files the result shows each check independently. Exit 0 means
all selected files matched, exit 1 means a mismatch, and exit 2 means an input or
usage error. Store proprietary firmware and private camera backups outside the
project. See [AGENTS.md](AGENTS.md) for camera test boundaries.

## X100F 2.12 application startup probe

The [X100F startup evidence](docs/X100F-2.12.md#x100f-application-plan-with-a-1-gib-dram-hypothesis)
records the emulator trial at 1 GiB. Generate its synthetic application plan in
a new host directory with `python -B tools/x100f_startup_probe.py PATH_TO_NEW_DIRECTORY`.
The command writes the plan, a small ARM guest and an erased NOR fixture. The
[Rust probe](tools/x100f_dram_probe.rs) tests the primary DRAM mapping in a scratch
Fujimod build.


## Import settings from an X100F backup (offline, read-only DAT)

`python -B tools/x100f_recipe_export.py "PATH_TO_PRIVATE_COPY.DAT" --out "NEW_PRIVATE_RECIPES.json"`

Exports seven C1-C7 recipes with generated names, field provenance, independent snapshots of shared white-balance values, and `unresolved_fields`. Use `--start-id` to choose the first ID (1-249), `--category` to name the group, and `--require-complete` to refuse any unresolved active field. `portable_complete` describes only the currently supported recipe fields; it never authorizes camera apply. The DAT stays unchanged; existing JSON outputs are refused. Keep exported settings private. To import, use a fresh host vault root, as the existing vault import action replaces its list. No camera restore, PTP write, or standalone support.


### Current active development copy

As of 2026-12-16 23:38, the working copy is `C:/Projects/ZiQuiKaAt-FujiOS` on MSI; Python 3.12.10 verified. JUNSU is the historical source and not concurrently edited. The read-only inspector supports all nine standard WB modes in the tested raw span 3..15. Custom measured WB1/2/3 and other raw values remain unqualified, and neither recipe export nor host QA authorizes a device restore or firmware change. See STATUS for the real backup evidence and private output location.


### Retention failure confirmed on owner camera

A 120-second main-battery removal reproduced startup language selection and loss of every tested standard WB shift; C2-C4 WB modes reset, seven film simulations retained. See [STATUS](docs/STATUS.md) and [redacted evidence](docs/evidence/xacquire-backup/2026-12-16-retention-confirm-2350-msi.json). Keep original pre-loss backup and exported recipes; do not treat the post-loss diagnostic backup as a recovery source. No restore or firmware changes authorized.


### Verified stock settings recovery

Owner-performed official X Acquire restore of the original unmodified same-camera DAT achieved bit-identical fresh readback (5660 bytes, zero difference). See [restore evidence](docs/evidence/xacquire-backup/2026-12-16-restore-confirm-2356-msi.json). This is a stock USB settings recovery path, not independent camera-side persistence or a firmware rollback route.


## Standalone recipe storage prototype

See [standalone/README.md](standalone/README.md) for the freestanding C99 journal and strict private ZQF1 packer. Host-only; no device HAL, firmware image or camera/SD installer.


## SD/RAM route evidence audit

Read-only: python -B tools/x100f_sd_route_audit.py upstream/fujimod --owner-version 2.11. Reports third-party catalog claims separately from owner-device evidence. Hard-blocks generation, SD writes, execution and flash, even for exact reference version. See docs/STATUS.md.


### Physical FAT32 card storage QA

Owner authorized a new isolated QA directory on E:, retaining photos. Host Python two-slot ZQF1 adapter with 255 synthetic recipes passed 50 actual SD file writes/readbacks and simulated partial-slot fallback. See STATUS. No camera boot, firmware or physical power-loss test. Do not rerun the archived one-time write script.


### X100F 2.12 reference and SD pair guard

Owner reports stock 2.12; retention loss reproduced, official settings restore bit-identical. Read-only python -B tools/sd_pair_guard.py <host-directory> identifies known X-T30 reference file pairs and rejects mixed/unknown sets; does not authorize any camera action. X100F standalone boot remains blocked. See STATUS and evidence.


### Logical recipe apply prototype

Host-only C mock transaction for applying recipe color settings and reading back all nine WB groups; verifies rollback or reports uncertainty. See standalone/README.md. No actual camera apply adapter.


### Startup runtime (host only)

The journal and logical apply adapter are integrated in standalone/recipe_runtime.c. Simulated startup restores desired recipe once, verifies full modeled state and does not modify journal. No camera boot hook/driver supplied; actual X100F boot blocked.


## SD to C1?C7, host-only

The read-only `preset_vault.py sd-plan` command validates a two-slot ZQF1
store beside DCIM and explicitly maps seven recipe IDs into C1?C7. With
`--simulate-restart` it exercises an in-memory receiver, not the camera.

```powershell
python -B tools/preset_vault.py sd-plan PATH_TO_MOUNTED_OR_TEST_FOLDER --banks 7 11 55 100 4 27 255 --simulate-restart
```

Default data directory: ZQPRESET. IDs are examples and must exist in the store.
No card writes, native application or SD boot. See
[design, fixture test and native acceptance boundaries](docs/sd-seven-bank-bridge.md).

## Private source snapshot
See [export scope and current status](docs/EXPORT-NOTES.md) and [FJ-050 source-only experiment](experiments/fj050-base-mono/README.md). No proprietary firmware, boot binaries or camera backup is included. The 107 recipe dataset, research history and cloud handoff are in [recipe-library](recipe-library/), [research](research/), and [CLOUD-HANDOFF.md](CLOUD-HANDOFF.md).