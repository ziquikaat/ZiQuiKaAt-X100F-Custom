# FJ-038 — XPan Micro Stage-1 source / stock-anchor audit

Date: 2026-12-21
Implementer: Muse (bounded read-only audit)
Lead review: PENDING — await ChatGPT lead review; no self-approval
Hardware: NOT_RUN
SD: NOT_READY
Deployment: BLOCKED
Recipes hardware-qualified: 0/107

## Verdicts

- DISTINCT_PATH_PROVEN
- FAIL_STOP: NOT_DEMONSTRATED
- APPLY_ANCHOR: UNKNOWN/PARK
- NO_NVRAM: NOT_PROVEN
- Direct RAM native-recipe apply without C1–C7/NVRAM: NOT_PROVEN

Distinct Micro architecture is proven at source/stock-anchor level. That is not safety, bootability, ownership, recovery, preview/JPEG, or deployment permission.

## Scope and method

Read ACTIVE-FUJIOS, FJ-038 task, FJ-037 lead review, and prior relevant closures/results FJ-001, FJ-008, FJ-019, FJ-020, FJ-021, FJ-027, FJ-028, FJ-029, FJ-030, FJ-031, FJ-033, FJ-034, FJ-035, FJ-036. No FJ-001–FJ-037 scan was repeated as a new job; prior conclusions were cited and only the Micro hooks plus one APPLY anchor were bounded-traced.

Used existing pinned local XPan source first: commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`. `scripts/build_v2_sd_boot.py` blob `3ffb0fd97c1eea41ef10f33c52436f8ba24ba77c` equals the lead-observed current public blob; other files are pinned local only and were not silently mixed with a newer main. No public source retrieval was needed. No builder/source was imported or executed; Python AST/text checks only. No payload, `ffsys.bin`, or `ffboot.bin` was generated. No firmware was fetched. Exact stock analysis image was read in place: 44,969,984 bytes, SHA256 `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`. No SD/camera/USB/flash/NVRAM/VM/install/public communication.

Decoder known-answer checks passed for BL targets, pop words, and UBFX field extraction before stock conclusions. Direct BL scans are bounded aligned ARM scans only; indirect, table, and Thumb reachability are not excluded.

## A. Distinct Micro Stage-1 path

Route dispatch is real control flow, not README labels: `build.py:118-120` `--full` calls `build_sd_boot.main`; `build.py:121-123` `--v1-fast` calls `build_fast_sd_boot.main`; default `build.py:133-136` forwards `--no-qol` only on the v2 route and calls `build_v2_sd_boot.main`.

Full route assembles the 44,969,984-byte RAM image and installs the 80-byte `xpp-preloaded` helper into the raw-section-1 loader body, redirecting MAIN/raw-section-2 BL sites (`scripts/build_sd_boot.py:145`, `341-365`, `758`). That is the FJ-035/FJ-036/FJ-037 architecture, quarantined `NOT_FOR_SD`, original FJ-035 guard FAIL retained.

Micro routes do not contain `locate_and_install_xpp_preload` or `xpp-preloaded`. v1-fast is a 1,073,152-byte image (`FAST_IMAGE_SIZE=0x00106000`, `build_fast_sd_boot.py:54`). Default v2.1 reuses the same Hook1/Hook2/Hook3/apply-table primitives and adds engine/filter/string/menu data with image limit `SAFE_RAM_LIMIT=0x00107c00` (`build_v2_sd_boot.py:75-77`, `1063-1065`, `1249-1265`).

Micro boot chain: stock loader BL at `0x00000698` originally targets stock section-5 load `0x00000910` (stock word `0xeb00009c`); builder replaces it with BL to Hook1 `0x00103400` (`build_fast_sd_boot.py:343-345`; v2 `1264-1265`). Hook1 calls stock `0x910`, checks sentinels `[0x00f3c164]==6000`, `[0x00cc0b5c]==0xe8bd89f0`, `[0x00cc0c38]==0xe8bd88f0`, then applies the section-5 table including branch installs at the section-6/7 loader epilogues (`build_fast_sd_boot.py:140-200`, `312-335`). Stock anchors match exactly. Hook2/Hook3 replace displaced pops `pop {r4-r8,fp,pc}` at `0x00cc0b5c` and `pop {r4-r7,fp,pc}` at `0x00cc0c38`; sentinels `[0x015c1944]==0x1a000011` and `[0x028b7ae0]==0x0d301770` match stock words.

Therefore FJ-037's overwritten raw-section-1 helper and its two redirects are absent from Micro source construction; stock NOR/stock-loader section loading plus runtime RAM patching is the distinct architecture. This does not prove the stock helper slot is dead/owned in every runtime state, nor that Micro is safe.

## Failure / publication boundary

FAIL_STOP is NOT_DEMONSTRATED.

- Stock section-5 loader `0x910` returns `r0=0` on normal return (`0x998 mov r0,#0; 0x99c pop`). Descriptor-null path hangs inside stock. Hook1's nonzero branch therefore is not a new stage-specific error path on the traced normal stock return.
- Hook1 sentinel mismatch skips the section-5 patch table and returns stock `r0` (normally 0). Boot continues. That is a patch-skip, not qualified stock fallback and not terminal fail-stop.
- Loader caller stores descriptor pointers to `0xeeb0`/`0xeeb4` before comparing Hook1 return in `r6` (`0x6c0`, `0x6d4`, then `0x6d8 cmp r6,#0`). Nonzero goes to `bl 0x3a0; b .` at `0x70c-0x710`, but publication already happened and the nonzero status is not produced by the traced stock callee/sentinel paths. Failure handling does not dominate publication/notification as required by the FJ-037 lead correction.
- Hook2/Hook3 check only their sentinel. They do not check section-6/7 loader return status before applying tables. Sentinel mismatch silently skips the table, restores registers, and executes the displaced pop. No new error is returned or notified.
- `apply_patch_table` writes u32 then u16 entries directly, cleans D-cache lines, then DSB/ICIALLU/DSB/ISB (`build_fast_sd_boot.py:78-137`). It has no read-back verification, transaction, rollback, status return, or partial-write recovery. Pack order preserves append order; in v2, feature/QoL section-5 edits are appended before Hook2/Hook3 branch installs (`build_v2_sd_boot.py:1170-1225`), so a fault during table application could leave partial section-5 state without tail hooks. This is a static failure-mode observation, not hardware evidence.
- FJ-008 loader publication, FJ-019 backup/recovery, and FJ-020 ownership/transaction remain independent blockers.

## RAM placement

Source/docs claim Micro code/tables/engine/filter/string/menu live in `0x00103000..0x00107c00`, below the L1 MMU table at `0x00108000` (`build_fast_sd_boot.py:53-59`; `build_v2_sd_boot.py:75-77`; `docs/REVERSE_ENGINEERING.md:155-163`). Arithmetic bound is consistent (`0x107c00 < 0x108000`), but a gap/numeric bound is not ownership. Prior FJ-002/FJ-020/FJ-021 evidence still lacks an exact reservation/allocator/capacity contract for this range across stock boot, section loads, stacks, MMU, and later runtime. RAM ownership remains NOT_PROVEN.

## B. QoL / C1–C7 / NVRAM

Default v2.1 enables QoL (`enable_qol = not args.no_qol`, `build_v2_sd_boot.py:995`). Installed QoL edges include Kelvin guard, WB-shift copy, auto-save at `0x00be24e0`, WB Kelvin keep, and BASE WB restore (`1170-1218`). The generated auto-save hook guards reset sentinel, UI wrapper return, BASE restore caller range, custom-edit state, and slot `<7`, then for recipe properties calls `SET_PROPERTY_ADDR=0x00bb6ffc` and flushes with `WRITE_CUSTOM_SLOT_ADDR=0x00bb63f4`; WB-shift path copies live shift into the slot then flushes the same way (`744-822`). Source/README identify `write_custom_slot` as NVRAM `0x0f44 + slot*0x100` and default live C1–C7 tweaks auto-saving through Fujifilm's NVRAM backup API (`build_v2_sd_boot.py:98-99`; `README.md:17-21`; `docs/REVERSE_ENGINEERING.md:178-188`). Default v2.1 therefore violates the FujiOS no-C1–C7/NVRAM contract.

`--no-qol` removes installed QoL entry edges, but it does not eliminate the write routine from the artifact: `assemble_unified_engine` has no QoL parameter (`344`), is always called (`1069-1071`), and always emits `hook_auto_save_custom` including BLs to `SET_PROPERTY_ADDR` and `WRITE_CUSTOM_SLOT_ADDR` (`754-822`). This matches FJ-027; no concrete difference was found, so that branch stops here. Dormant emitted code plus unproven reachability/ownership means NO_NVRAM is NOT_PROVEN for the upstream artifact as a whole. A flag/default comment is not elimination of writes.

## C. APPLY_CUSTOM_ISP anchor and direct RAM recipe question

Source anchor is `APPLY_CUSTOM_ISP_ADDR=0x014b8ac0` with comment “applies loaded custom settings + WB shift to live ISP/UI” (`build_v2_sd_boot.py:109`). The BASE WB restore site `0x014b8f24` is stock `bl 0x014b8ac0`; the QoL hook replaces that site, copies slot WB shift to live RAM/shadow when slot `<7`, re-emits BL to APPLY, then branches back (`733-742`). That call was already known in FJ-027 and rejected as an unqualified temporary-ISP override in FJ-001.

Bounded stock trace: APPLY body `0x014b8ac0..0x014b8b38` takes no recipe struct argument. It reads byte `[0x0112f560]`, passes that byte to a sequence of property policy routes, passes `[0x0112f560+0x3e]` as second argument to one route, then calls final `0x00c161d8(0)` and returns. Callee sequence: `c15538, c15458, c150e0, c0bbbc, c151c0, c15608, c0c2c8, c153c0, c15a34, c15acc, c1599c, c161d8`. These routes read current native property values through getter/policy machinery and push converted values to lower setters; e.g. `c15608` is property `0x1ed` STILLCOLOR route to lower setter `0x00bf1e34`, whose shadow byte is `0x0112f5b9` per FJ-031. Final callee `c161d8` calls `0x00bff4fc` at `0x00c16374`, the film-publish candidate already rejected in FJ-001.

Direct aligned ARM BL scan of section-6 (`0x0135c000..0x01a00000`) finds exactly four APPLY callers: `0x014b8f24`, `0x014b9094`, `0x014b95d0`, `0x014b9660` — the same four as FJ-001. No concrete new edge from APPLY to the FJ-028/FJ-029 ISP builder/shadow/downstream chain, Live View frame publication, still/JPEG consumer, or FJ-030 film/BASE trigger was established within this bounded trace. FJ-031 STILLCOLOR downstream and FJ-030 trigger remain UNKNOWN.

Direct RAM native-recipe application without C1–C7/NVRAM is therefore NOT_PROVEN. APPLY reapplies current native property state; it does not accept a FujiOS recipe. To change recipe fields first, one would need to mutate native property storage/shadow through paths such as `0x00b51098 -> 0x00bb6ffc` or direct shadow writes, whose temporary ownership, persistence, cancel/restore, C1–C7 exclusion, and preview/JPEG consumption are unqualified. The QoL WB-shift copy is only WB shift slot→live before APPLY, is installed only with default QoL, and default QoL also auto-saves to C1–C7/NVRAM. BASE selector/LUT fitted parameters are not native recipe fields and cannot substitute for the 107 recipes.

APPLY_ANCHOR verdict: UNKNOWN/PARK. The property-route decomposition clarifies the anchor but does not create a new qualified consumer edge beyond FJ-001/FJ-027/FJ-031.

## Hardware evidence separation

README claims v2.1, ~1.03 MB, ~1 s boot, sample XPan JPEG, and lists real-hardware testing by the project initiator (`README.md:1`, `11`, `32`, `135`). FJ-027 lead closure accepted author-reported real X100F 2.12 boot and aspect-ratio/JPEG success in public issue #998 as valuable third-party evidence, not FujiOS runtime recipe success. This audit found no exact commit/config/build log tying a specific default v2.1, `--no-qol`, LUT, or no-LUT configuration to a reproducible hardware test, and no blanket v2.1 verification is claimed. Full-baseline/LED/crop observations are separate from Micro revision/config evidence. Maintainer outreach is recorded as posted on openfugaku-tools issue 998; no further public communication was made.

## Preservation and checks

Verify log and manifest are in this job folder. Protected identities checked: 107 pack, compact recipe source/header, `docs/STATUS.md`, FJ-035 quarantined `ffboot.bin`/`ffsys.bin`, pinned XPan source blobs, FujiMod HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, FujiHack HEAD `3f14615cf0c92e8a9d35aca00f67bb8f4733b2b3`, both clean. Synthetic sentinel/status fixtures are labelled synthetic and are not production fail-closed or hardware tests.

## Missing edges / blockers

- Qualified Micro fail-stop dominating publication/notification, with safe-stop or stock fallback and partial-write recovery.
- Exact low-RAM reservation/ownership/capacity contract.
- Qualified backup/recovery (FJ-019) and ownership/transaction (FJ-020).
- No-NVRAM artifact proof: remove or prove unreachable dormant auto-save/write code and all persistence reachability; default QoL is excluded by contract.
- APPLY -> concrete ISP consumer -> Live View preview and still/JPEG edge; native recipe temporary ownership/cancel/restore without C1–C7/NVRAM.
- Exact hardware evidence for a specific Micro revision/configuration before any owner test consideration.

No follow-on task is created here. Await independent ChatGPT lead review.
