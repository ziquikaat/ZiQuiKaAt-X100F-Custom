# FJ-032 result — upstream-first integration inventory + host build evidence

Lead ChatGPT, implementer Muse. One bounded pass, job-local writes only. No self-approval.
Hardware NOT_RUN. SD NOT_READY. Deployment BLOCKED. 0/107 recipes hardware-qualified.

## Verdict

- Exact native minimal stock-equivalent SD boot build target for X100F 2.12 in public FujiMod/FujiHack source: **MISSING**.
- FujiMod is usable now as host/catalog/SDK/emulator foundation (HOST_ONLY evidence below); its firmware-modification implementation is explicitly not yet open source.
- FujiHack is a separate GPLv3 RE/RTOS reference; it has no X100F model/stub header and cannot build an exact-body target as-is.
- XPan remains exact-body SD-boot reference only (GPLv2, pin verified); its build was NOT_RUN in this job because that would generate an SD payload.
- FujiOS 107-recipe extension preserved unchanged as separate original work.

## Pins verified (before and after)

- FujiMod `upstream/fujimod` HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337` rc=0, status porcelain `` (clean). Remote github.com/justjake/fujimod.
- FujiHack `upstream/fujihack` HEAD `3f14615cf0c92e8a9d35aca00f67bb8f4733b2b3` rc=0, status porcelain `` (clean). Remote github.com/fujihack/fujihack.
- XPan reference is not a git checkout; `source-pin.json` commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`, and sha256 of LICENSE, docs/REVERSE_ENGINEERING.md, scripts/build_sd_boot.py, scripts/build_fast_sd_boot.py all match the pin (summary7.txt).
- Submodules uninitialized: FujiMod dynarmic + unicorn vendor; FujiHack fffw. No fetch/update/install performed.

## PROVEN

- FujiMod catalog has exact entries: body `x100f` (soc `xpp`), firmware `x100f-212`, bulk and flash generated records, controls and UI scene/setting names, progress record (facts located 31/32).
- FujiMod catalog for x100f/2.12 contains only bulk, firmware, flash, ui-scene-names, ui-setting-names. There is **no** sd-boot, memory-reservations, execution or card-files entry for x100f/2.12, unlike e.g. x100s/x100t/x70/xa1/xe2 (sd-boot-v2-autostart + memory + execution) and x100vi/xs20 (sd-boot-v2 + memory).
- FujiMod progress for x100f/2.12: sd-facts pass, boot-rom-loads-sd-card-on-camera pass, sd-boot-v1-stock-boots-on-camera pass; but xpp-sd-boot-v2 facts/ROM handoff/rec/stock-fallback/autostart/boots all not-run, mod-target/mod-build/mod-effect not-run, sd-boot-v1-fujimod-built not-run, camera-mods not-run. `mod-memory` pass remains the generated milestone FJ-026 already found unsupported for placement.
- FujiMod README: open-source tooling/emulator/web SD-card builder for supported releases; "The Fujimod firmware modification itself is not yet open source". Web sd-boot-v2 plan processor map contains only EXR Processor II stage2; release cameras come from the patch catalog, and x100f is not an sd-boot-v2 release entry in this checkout.
- FujiHack model headers: hs20exr_104, xa1_150, xa2_130, xf1_101, xpro1_382, xt10_131, xt20_210, xt2_440, xt4_150, z3_102 (+template/stub). No x100f header. Its Makefile requires `model` selecting `model/$(model).h`, arm-none-eabi toolchain, and a `usb/` tool dir that is absent in this checkout. X100F appears only in etc/models.json/models.h camera-info lists (gps only; capture/firmware-update false).
- Licenses: FujiMod root GPL-2.0-only (LICENSE GPLv2 text; Cargo workspace, pyproject, package.json all GPL-2.0-only; no SPDX identifiers found in scanned source heads). FujiHack root GPLv3 (LICENSE + README). XPan LICENSE GPLv2. Keep FujiMod/FujiHack builds separate; do not merge/link into one executable until compatibility is confirmed. Preserve notices per file.
- Protected FujiOS files unchanged: pack 10288B sha256 `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`; recipe_compact.c `be3e7444484fbe2e7a74e528d1dc089f86cf0c2a751eb1ce6771d85bbda4bd6a`; recipe_compact.h `83d96428a062f545fda9020998bf49aa5db57b04de878134fef7b91a8e54b7a4`; docs/STATUS.md `25498fc67e755cb21599289f82a5b44a7304e20113380b92c92b9109f4fc54b8`.

## Host build evidence (existing tools only, job-local outputs)

MSI tools: Python 3.12.10, Node v24.19.0, git 2.55.0.windows.2. Absent: cargo, rustc, pnpm, mise, make, cmake, gcc, arm-none-eabi-gcc, clang. FujiMod pins (mise.toml) node 26.12.0, pnpm 12.18.0, python 3.14.8, rust nightly-2026-10-10, cmake/ninja/clang/emsdk — none installed in this job (installs not authorized). Full log: `host-build.log`.

- BUILT (host artifact): `host-catalog-check.json` (1205B, sha256 in host-build.log) — parsed and hashed the five exact x100f catalog/progress JSON files; asserts has_sd_boot_entry=false, has_memory_reservations=false. HOST_ONLY, not a camera build.
- HOST_ONLY: `node --experimental-strip-types --check` rc=0 for FujiMod apps/web sd-boot-v2 plan.ts, build.ts, selection.ts (syntax/type-strip compile only; imports not executed).
- HOST_ONLY: FujiHack etc/unicorn/main.py `python -m py_compile` rc=0 with job-local pycache.
- NOT_RUN (blocked, exact blocker): FujiMod upstream sd-boot-v2 web tests `node --experimental-strip-types --test build.test.ts plan.test.ts` rc=1, ERR_MODULE_NOT_FOUND `vite-plus`; node_modules absent at root and apps/web, pnpm/mise absent so frozen-lockfile install cannot run (and installs were out of scope). This is a dependency/toolchain blocker, not a test failure of the logic.
- NOT_RUN: FujiMod Rust workspace/emulator/SDK (no cargo), FujiHack native hack.bin (no make/arm toolchain, no x100f model), XPan SD boot build (payload generation excluded), any package/SD image generation (excluded).

## CONDITIONAL / UNKNOWN / MISSING

- CONDITIONAL: FujiMod catalog/progress + XPan reference together describe where an exact-body stage would plug in (XPP processor, sd-boot-v1 stock boot observed upstream, XPan exact 2.12 SD boot reference), but no public source target assembles it.
- UNKNOWN: whether upstream private FujiMod mod source supports x100f/2.12 internally; public progress says mod-build not-run for this body. Do not claim other-model features portable.
- MISSING (single smallest set that changes the verdict): (1) xpp-sd-boot-v2 facts / exact x100f-212 sd-boot + memory-reservations catalog contract with reservation owner/lifetime/non-overlap; (2) native stage source or licensed build contract producing a stock-equivalent stage; (3) loader pre-publication fail-stop and qualified backup/recovery (FJ-008/FJ-018/FJ-019 gates unchanged); (4) pinned host toolchain on MSI to run upstream tests/builds. FJ-029/FJ-031 ISP/JPEG unknowns unchanged.

## Exact-model integration plan (gated, no guessed addresses)

1. Host foundation first: with lead authorization, provision the pinned mise toolchain in an isolated location, run FujiMod apps/web sd-boot-v2 tests and catalog crate tests; keep FujiHack separate GPLv3 reference. No tree edits to pinned checkouts; work in fresh scratch/job-local outputs.
2. Catalog contract: author/derive exact x100f-212 sd-boot and memory-reservations entries only from primary evidence (XPan reference + FJ-001..031), with reservation owner/lifetime/exclusion and fail-stop semantics; lead review before any code.
3. Native stage: only if a licensed exact-body stage source/build contract exists, build a minimal stock-equivalent stage host-side, hash artifacts, and prove stock fallback on paper/host. No XPan feature defaults, no C1-C7 writes, no other-body payload.
4. Hardware gate remains separate: qualified backup/recovery, placement proof, loader fail-stop, and explicit owner approval before any SD/camera step. Recipe/Fn3/ISP integration only after native integration is proven (roadmap order).

## One next build action (evidenced)

Lead decision: authorize isolated provisioning of FujiMod's pinned mise toolchain (node/pnpm/python/rust) on MSI, then rerun the upstream sd-boot-v2 web tests + catalog host build with job-local outputs. This is the smallest step that turns HOST_ONLY syntax evidence into real upstream host build/test evidence; it does not by itself create the missing native target.

## Files

- result.md (this file), source-build-matrix.tsv, host-build.log, host-catalog-check.json, inventory.txt, inventory2.txt, inventory4.txt, summary.txt, summary6.txt, summary7.txt, probe.py..probe7.py, build_probe.py, verify.py, verify.txt — all in the FJ-032 job folder.
- No production/source/upstream/pack/XPan-reference modification; no VM/emulator run, payload, SD, USB, camera, flash/NVRAM, dependency install, or external posting/contact. Anonymous public HEAD check not performed (pins verified locally; updates require lead authorization).
- Await ChatGPT lead review. No self-approval, no automatic follow-on.
