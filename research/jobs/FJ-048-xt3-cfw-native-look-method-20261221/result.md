# FJ-048 — Cross-model look selector / colour-consumer method transfer

## Verdict

**SOURCE_METHOD_ONLY_PARK**

No concrete new exact X100F 2.12 semantic edge was established within the bounded available evidence. The X-T3 and X-T30 SD Lab references supply useful method distinctions, but they do not supply a native exact-X100F shared identity colour-table consumer, a RAM-only look selector, or a configuration-reader/film-mode anchor that closes Live View plus still/JPEG linkage without C1–C7/persistence.

- Overall **NO_NVRAM: NOT_PROVEN**
- Hardware **NOT_RUN**; SD **NOT_READY**; deployment **BLOCKED**; **0/107 qualified**
- Await ChatGPT lead review. No self-approval and no follow-on opened.

## Scope and provenance

Only the 18 selected pinned public text/license files in `pinned-source-manifest.tsv` were retrieved into isolated `reference-xt3-cfw/` and `reference-xt30-sd-lab/` folders. Every file matched the lead-provided Git blob SHA1 before writing; byte counts and SHA256 are recorded. No compressed recipe, archive, image, font, machine-code data, donor firmware, binary or patch artifact was fetched. No upstream code was imported, executed or emulated.

Pins:

- `johnborillo/xt3-cfw` commit `1ac513674cdf533cf106d89f865aaf309bf04c20`, MIT original materials only.
- `greent0r/xt30-sd-lab` commit `1447c8cf9bf265295fefdb03ace56e5f2afdeb41`, MIT original materials only.
- XPan remains primary exact X100F 2.12 reference at `c2c7eccc37d99e5ae51885f0a03499eb556bff02`.
- FJ-045, FJ-046 and FJ-047 remain parked and were not rerun.

## What the references actually prove

### X-T3 CFW

The strongest transferable idea is architectural: a stock base film plus a volatile row marker, with a 16×16×16 colour table claimed to be shared by live view, JPEG and RAW conversion. The selected text supports the host-side table representation: Palette constructs an identity table, converts between host and camera order as 4096×3 data, and enforces data-only change boundaries. It does **not** expose readable native hook source; the hooks/code/data are inside the compressed firmware recipe, which was not retrieved.

Evidence must stay split:

- **Author-reported one X-T3:** 16 rows, live preview, JPEG/RAW conversion, playback markers and related behaviour.
- **Doc-only native consumer claim:** choosing a row stores PRO Neg. Std plus a RAM-only marker and the colour pipeline applies the row table.
- **Source-supported host boundary:** identity-table construction, table ordering, base-film data, checksum/range refusal and data-only Palette updates.
- **Emulator-only parts:** some names/icons/colour-processing and loader cases are explicitly emulator evidence.

Persistence is not clean enough to transfer as a no-NVRAM method. The row marker is described as memory-only, but the stock base film is saved. Extra films/settings can save unsupported values and carry an explicit safety caveat. Cancel/rollback and behaviour after leaving unsupported values selected are not qualified. The optional flash stub was excluded.

### X-T30 SD Lab

SD Lab is more explicit at generator-source level: film-mode/conversion table expansion, menu staging, a configuration-reader lookup hook with fallback to the original reader, gamma-table expansion and split-tone mapping. That gives a clear semantic pattern—lookup boundary, added-mode mapping and stock fallback—but it is other-model generator code with other-model addresses, keys, IDs and layout. None of those transfer as X100F facts.

Its evidence is also split. STATUS reports author camera evidence including NC JPEG/RAF and icon checks, while broader four-mode colour invocation, names, icons and tags are emulator checks. The verify script imports an emulator and was not executed. Overlay/icon/display evidence is not colour-pipeline proof. The memory module's zero-byte arena check and MMU hook staging are not ownership/lifetime proof and do not reopen FJ-045/FJ-046.

## Exact X100F comparison

The previously established XPan edge is real but different from the X-T3 hypothesis:

- Input is a 256-byte BASE entry containing matrix/chroma/luma/curve parameters, not a 16³ identity LUT.
- Selector predicate is active slot `7` plus film-ID match and per-stage flags.
- Six parameter-builder hooks write parameter structs and skip stock builders on match; per-stage miss/flag-off falls back to stock.
- `lv_curve` and `st_curve` have distinct destinations/caller clusters. That separation argues against treating them as one already-proven shared identity consumer.
- FJ-028 found a conditional Live View publication chain; FJ-029 mapped full/incremental downstream lifecycles. Still capture/JPEG consumption and the film/BASE trigger remain unknown from FJ-028–FJ-030.
- FJ-031 is the negative contrast: STILLCOLOR policy reaches a software shadow, but no downstream ISP/still/JPEG edge was established.
- FJ-038 `APPLY_CUSTOM_ISP` takes no recipe argument and only reapplies current native property state; it is not a new consumer edge.
- FJ-041–FJ-043 qualify only the synthetic BASE six-hook fragment/entry/plan. FJ-044 maps carrier wiring but publication is blocked. FJ-045 proves the Micro interval occupies stock L2 slots 492–510, so RAM ownership remains blocked.
- FJ-047 leaves normal I.Q. FILM_SIM dispatch/refresh and `SAVE_PROPERTY` persistence unresolved. SD Lab's configuration-reader pattern does not fill that exact-model gap by analogy.

Therefore the bounded hypothesis fails at the exact-model boundary: no shared identity table/equivalent consumer, no RAM-only selector producer/owner, no normal-selection predicate/context, no refresh/publication edge closing both Live View and still/JPEG, and no persistence exclusion.

## Product-track separation

The 107 native recipes remain a separate parameter-recipe track. X-T3's 16 LUT rows and SD Lab's added film modes belong, at most, to an optional advanced-look/ISP track; they do not encode the 107 full native recipes and do not change capacity, menu or Fn3 goals. The 107 pack is preserved unchanged.

## Decision

Park this transfer track as **SOURCE_METHOD_ONLY_PARK**. No minimal hardware experiment is justified from FJ-048 because the exact consumer/selector edge and prior independent RAM/publication/recovery gates are absent.

Smallest missing artifact: one exact X100F 2.12 evidence record binding a single look-selection path end to end—input representation, selector producer and predicate, consumer identity, stock-miss fallback, refresh/publication, Live View consumer, still/JPEG consumer, persistence side effects/C1–C7 exclusion, and one negative contrast. A maintainer answer could substitute only if it identifies that exact consumer/selector semantics for X100F 2.12, not merely another model's labels or addresses.

## Preservation

Preservation hashes and upstream HEAD/clean checks are recorded in `verify-manifest.tsv`. FJ-035 quarantine, FJ-041–FJ-047 evidence, the 107 pack, production source/`STATUS.md`, and FujiMod/FujiHack upstream were checked unchanged. No production modification, install, emulator/VM, native execution, SD/USB/camera/flash/NVRAM, payload/object/binary/code emission, firmware download, other-body transfer or external posting occurred.
