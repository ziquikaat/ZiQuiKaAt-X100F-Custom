# FJ-039 result — XPan optional persistence source isolation

## Verdict

`OPTIONAL_QOL_PERSISTENCE_SOURCE_EXCLUDED`

Overall `NO_NVRAM: NOT_PROVEN`.

This is a bounded source-structure result only. It does not prove emitted-object, binary, runtime, loader, RAM, recovery, recipe-apply, preview/JPEG, or hardware behavior. Hardware `NOT_RUN`; SD `NOT_READY`; deployment `BLOCKED`; `0/107` recipes hardware-qualified. Await ChatGPT lead review; no self-approval and no follow-on job created.

## Candidate

- Job-local quarantined source: `source-no-persistence/xpan_engine_no_persistence.py`
- Size: 30244 bytes
- SHA256: `c809db6998343b99d351761224d2a9eba0f85a34f97b536ca7226096c1886daf`
- Upstream: `LUJUNRU123456/x100f-xpan-mod` commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`
- Primary original: `scripts/build_v2_sd_boot.py`, SHA256 `b4318246cb5432323c6b32f826a0b4ea1ee562f8ff02c73030cf5bb84dea0f04`, git blob `3ffb0fd97c1eea41ef10f33c52436f8ba24ba77c`
- License: GPL-2.0-only; exact upstream `LICENSE` retained; provenance in `source-no-persistence/PROVENANCE.md`.
- No usable builder/CLI/entry point/file output. Candidate imports only `struct`; `encode_b`, `encode_bl`, and `encode_ldr_pc` are deliberately `None`, so it cannot emit machine code without a separate future integration/qualification decision.
- No firmware, helper, generated native bytes, DAT, payload, `ffsys.bin`, or `ffboot.bin` was copied or created in FJ-039.

## Removed optional persistence source

Removed from the isolated copy, with originals unchanged:

- Constants `build_v2:91-109`: Kelvin guard/keep, WB-shift copy, auto-save, BASE restore, `SET_PROPERTY_ADDR`, `WRITE_CUSTOM_SLOT_ADDR`, live/custom WB state, settings-bank stride, menu/edit state, return/apply addresses.
- Kelvin guard fragment `build_v2:648-660`, including its `SET_PROPERTY` call edge.
- WB-shift helpers `copy_wbshift_slot_to_live` and `copy_wbshift_live_to_slot` (`662-692`).
- WB-shift copy hook `hook_custom_wbshift_copy` (`694-731`).
- BASE WB-shift restore `hook_base_wbshift_restore` (`733-742`), including `APPLY_CUSTOM_ISP` edge.
- Auto-save `hook_auto_save_custom` (`744-824`), including `SET_PROPERTY`, live-to-slot copy, and unconditional `WRITE_CUSTOM_SLOT` edges.
- Feature flag surface `--no-qol` / `enable_qol`; candidate has no persistence toggle or retained path to turn it back on.
- Install-table edges for Kelvin guard, WB-shift copy, auto-save, Kelvin keep patch, and BASE restore (`1170-1218` QoL block), plus QoL manifest fields.
- Builder `main`, CLI, DAT/LUT file handling, image assembly, arbitrary patch-edit input, and output writing.

## Retained source structure

- Exact ISP selector/hook constants from pinned `lut_fitter.py:25-35`. `ACTIVE_CUSTOM_SLOT_ADDR` remains only as the retained ISP selector input; no optional write/copy routine references it in the candidate.
- Exact aspect/string/film tables (`build_v2:111-208`) and string/menu table functions (`222-341`).
- Exact retained engine (`344-647`): selector helpers, six ISP hooks, GetString, and 4:3 JPEG/OVF fragments.
- Exact literal-pool/branch finalization (`826-850`) after removal of `648-824`.
- Declarative `retained_install_table_plan` containing only retained 4:3, six ISP, GetString, and Micro Hook2/Hook3 install edges. It accepts no arbitrary patch edits and no persistence flag, returns table data only, and writes nothing.
- Retained labels verified: copy_rgb_curves, find_by_fsim, find_custom_filter, hook_chroma2, hook_get_string, hook_hue_off, hook_jpeg_bufsize_43, hook_luma5, hook_lv_curve, hook_mat3x3, hook_ovf_parallax_43, hook_st_curve.
- Branch-target closure: 23 internal targets, all defined. Install label references: hook_get_string, hook_jpeg_bufsize_43, hook_ovf_parallax_43, all defined.

## Tests

Host text/AST/static-dependency tests only. Candidate and upstream source were not imported or executed; no builder main, generator emission, assembler/linker, simulator, VM, device, SD, camera, USB, flash, or NVRAM action occurred.

- Structural checks: **58/58 PASS** in `verify.log`.
- Exact original pins/hashes/blobs verified before/after; see `source-hashes.tsv`.
- Exact retained segments verified against pinned source.
- Forbidden identifiers, labels, strings, numeric/hex addresses, dynamic references, builder/output surface, and unresolved encoders checked.
- Static name closure and label/install closure checked.
- Negative mutated fixtures passed through the same `validate_source_text` validator and were rejected for: direct `WRITE_CUSTOM_SLOT` address call; QoL label/entry/table install; indirect `globals()` reference; numeric `SET_PROPERTY` alias; unexpected `enable_qol` feature flag; builder/main/output surface.
- No `.bin`/payload or `__pycache__` in FJ-039.

## Preservation

- Original XPan source files unchanged by hash/blob.
- 107 pack unchanged: 10288 bytes, SHA256 `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`.
- Production `recipe_compact.c/.h` and `STATUS.md` unchanged by recorded SHA256.
- FJ-035 quarantined `ffboot.bin`/`ffsys.bin` unchanged by size/SHA256; guard FAIL/quarantine retained.
- FujiMod/FujiHack upstream HEADs unchanged.
- Writes were confined to the FJ-039 job folder.

## Limitations and remaining gates

- Structural exclusion applies to the optional QoL persistence source in this quarantined candidate. It is not whole-firmware `NO_NVRAM`: stock writes, indirect callbacks, loader behavior, capture paths, RAM ownership/lifetime, and runtime authority remain unqualified.
- Because encoders/builder/image assembly are intentionally absent, there is no emitted-object or binary evidence and no deployable build.
- FAIL_STOP remains `NOT_DEMONSTRATED`; RAM reservation/owner, backup/recovery, native recipe temporary apply/cancel/restore, Fn3 exclusive claim, ISP publication to real preview/JPEG, and hardware evidence remain blocked/unproven.
- The retained RAM address comments do not qualify ownership or lifetime.
- No maintainer/public communication was made.

## Deliverables

- `source-no-persistence/xpan_engine_no_persistence.py`
- `source-no-persistence/LICENSE`
- `source-no-persistence/PROVENANCE.md`
- `source.diff`
- `dependency-matrix.tsv`
- `source-hashes.tsv`
- `verify.log`
- `result.md`
- `verify-manifest.tsv`
