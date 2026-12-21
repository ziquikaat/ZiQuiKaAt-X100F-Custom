# FJ-002 result — provenance of upstream X100F `mod-memory` PASS

Date: 2026-12-19  
Scope: bounded read-only source/document provenance review on MSI.  
Decision: **BLOCKED**

## Direct answer

No. In the pinned public/local evidence inspected, the X100F 2.12
`mod-memory` PASS does **not** establish an independently reserved,
mod-owned RAM region or a loader contract. It is an **unsupported generated
milestone** for FujiOS placement purposes: the generated progress document
records the label/result, but the pinned checkout contains no exact-model
evidence artifact linking that result to an address, size, owner, lifetime,
loader, permissions, or rollback rule.

This does not prove the upstream maintainers lack private evidence. It proves
only that the admissible pinned/public artifacts available here do not carry
the contract FujiOS needs.

## Exact source identity

- Project: `C:\Projects\ZiQuiKaAt-FujiOS`
- Pinned upstream: `C:\Projects\ZiQuiKaAt-FujiOS\upstream\fujimod`
- Remote recorded in checkout: `https://github.com/justjake/fujimod.git`
- Verified HEAD: `d2310b0f505337023f3e41883c2ecd9c15c56337`
- HEAD commit date/subject: `2026-12-15T08:27:17Z`,
  `emulator-javascript: initialize film_lut in xp5 board::Resources`
- Upstream `git status --porcelain=v1`: clean before this report.
- Root upstream license file: GNU GPL version 2 (`LICENSE`). No per-file
  license claim is made here for generated JSON.
- Firmware identity: `catalog/firmware/x100f/2.12/firmware.json`
  - `id`: `x100f-212`
  - `body_id`: `x100f`
  - `version`: `2.12`
  - `start.kind`: `loader`
  - SHA-256 of file: `B618B3839791B739767F788F34B05A3A5D5FAD0DF8ED157BA4AF62941117E365`
- Body identity: `catalog/bodies/x100f/body.json`
  - `id`: `x100f`
  - `soc_id`: `xpp`
  - No DRAM capacity or mod-memory range is stated there.

## What the PASS actually is

File:
`catalog/progress/x100f/2.12/progress.generated.json`

- SHA-256: `0B5CB5B3FFDBF54CC514C1C45E31288D97F1263893CF8ED2868AFE118458CFBC`
- Header identity: `firmware_id=x100f-212`, `model=X100F`, `version=2.12`,
  `boot_rom=null`, facts `31/32`.
- FujiMod track stage at lines 664–668:
  - `id=mod-memory`
  - `title=Memory for mods located`
  - `result=pass`
- Matching step at lines 719–727:
  - `result=pass`, `passed=1`, `total=1`, `milestone=true`
- Adjacent exact-model states weaken any placement inference:
  - `language-font-bank` is `stale` (lines 659–663 and 711–718).
  - `mod-target` is `not-run` (lines 669–673).
  - The same progress document contains no address, size, reservation owner,
    lifetime, loader, permission, or rollback field for `mod-memory`.

The progress schema/type is only a recorded-result container:

- `crates/catalog/src/progress.rs` describes it as “Recorded bring-up progress
  for one firmware” and stages as latest recorded results. `StageEntry` has
  only `id`, `title`, and `result`; `StepProgress` adds counts/milestone/detail.
  Neither type carries a memory range or ownership contract.
- In the pinned checkout, literal `mod-memory` / `Memory for mods located`
  occurs in generated progress documents, not in a tracked generator or stage
  definition outside `catalog/progress`.
- `apps/web/src/dev-tools/bringup-stages.generated.json` does not define
  `language-font-bank`, `mod-memory`, or `mod-target`.
- No tracked progress generator was found in the pinned checkout that maps an
  exact X100F evidence input to this stage result. The web app consumes the
  generated progress JSON; consumption is not provenance.

## Generation record contradicts a current machine-checkable derivation

File: `catalog/generation.generated.json`

- SHA-256: `E4B9862D58886E494D8A3D96CFF77F9CFFAD467857BF2B56D807D8A4F7067EB7`
- Exact entry: `firmware_id=x100f-212`, `product=X100F`, `version=2.12`,
  `internal_version=1.68`.
- Its `progress` table outcome is `unavailable`, with locator `progress` and
  reason `ValueError: No catalog firmware and body record is published`.
- Its table outcomes contain no `memory-reservations` outcome for `x100f-212`.

Therefore the retained progress PASS cannot be reproduced or qualified from
the pinned generation record. At most it is a retained/generated milestone
whose originating input is absent from this checkout.

## Exact memory-reservations artifact is absent

The pinned checkout has a general schema/type for generated stock reservations:

- `crates/catalog-memory-reservations/src/lib.rs`
  - SHA-256: `362243F0F5B1F8D3D8ACFBDA93C26A577A4F2DB6B376D30BACF0E218112BD9E6`
  - Header semantics: “Generated fixed DRAM reservations for one firmware.”
  - It explicitly says the **stock firmware owns these buffers** while it runs
    (heaps, font library, UI language font bank, debug rings, configuration
    storage), and “Mod memory must avoid every reservation.”
  - A locator failure is recorded by name “so no reservation is implied.”
  - `FirmwareMemoryReservations` can record `dram_size`, stock reservation
    name/address/size, and locator failures. It does not define a mod-owned
    region, loader, lifetime, permissions, or rollback contract.

But the exact firmware directory contains only:

- `bulk.generated.json`
- `firmware.json`
- `flash.generated.json`
- `ui-scene-names.generated.json`
- `ui-setting-names.generated.json`

There is **no**
`catalog/firmware/x100f/2.12/memory-reservations.generated.json`
in the pinned checkout. Other models’ reservation files were not used as
placement evidence.

Even if an X100F stock-reservations file existed, by the schema’s own semantics
it would primarily identify stock-owned ranges to avoid. It would not, without
additional exact contract evidence, prove an independently reserved mod region.

## Public corroboration

Accessed 2026-12-19: <https://fujimod.com/bodies/x100f/>

The public X100F page repeats “Memory for mods located — Passed”, while also
showing “Mod target generated from facts — Not run”, “FujiMod runs from RAM —
Not run”, and XPP SD boot v2 release boot/qualification as Not run. This is a
publicly reported progress label, not evidence from the owner’s physical camera
and not a reservation/load contract.

FujiHack issue 23 was not used as a placement source.

## Classification

- Located range: **not established** — no exact address/size artifact.
- Stock allocator: **not established by this PASS**.
- Approved mod-owned reservation: **not established**.
- Unsupported generated milestone: **yes, in pinned/public evidence**.

Because no new exact admissible reserved-region source was found, no comparison
against the 22,647 B lower bound (before owner/stack/guards), stock exclusions,
lifetime, loader, permissions, or rollback requirements is warranted. No trial
boot or code is proposed.

## Single missing dependency

One machine-checkable exact `x100f-212` provenance/contract artifact for
`mod-memory` that identifies its generator/input and the claimed range’s
address, size, owner/reservation mechanism, lifetime, loader, permissions,
non-overlap basis, and rollback/recovery rule — or an explicit maintainer
statement that the PASS means something narrower and does not establish such a
reservation.

## Draft question for public maintainers (not sent)

> For X100F firmware 2.12 (`x100f-212`) at FujiMod commit
> `d2310b0f505337023f3e41883c2ecd9c15c56337`, what exact artifact/input makes
> `mod-memory` (“Memory for mods located”) pass? The pinned checkout has no
> `catalog/firmware/x100f/2.12/memory-reservations.generated.json`, and
> `catalog/generation.generated.json` marks `progress` unavailable for
> `x100f-212`. Does the PASS identify a specific mod-owned reserved range
> (address/size/lifetime/loader/permissions/rollback), or is it only a retained
> discovery milestone? If the former, which public file or generator output
> should downstream projects cite?

## Changed files and gates

- Changed file: only this job `result.md`.
- No project source/report/upstream changes were made by this investigation.
- Verification limit: upstream is a Git checkout and was clean; the FujiOS root
  is not a Git repository, so root-wide diff proof is unavailable. No root
  project writes were issued.
- Hardware: **NOT_RUN**
- Deployment: **BLOCKED**
- No self-approval. Await lead decision.
