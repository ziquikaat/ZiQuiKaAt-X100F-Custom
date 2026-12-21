# FJ-047 — X-T30 V3.0 native recipe method transfer (read-only)

## Verdict

`PARK_EXACT_NORMAL_UI_ANCHOR_REQUIRED`

- X-T30 method mapped at source level; no X100F native apply qualification.
- One-field exact components for `UI_SETP_FILM_SIM` exist, but the normal I.Q. selection → UI SET/policy → refresh/recalc chain is missing.
- Temporary/no-C1–C7/no-NVRAM apply: **NOT_PROVEN**.
- Cancel/rollback: **NOT_PROVEN**. Preview vs still/JPEG: **UNKNOWN**.
- Overall `NO_NVRAM: NOT_PROVEN`; hardware `NOT_RUN`; SD `NOT_READY`; deployment `BLOCKED`; `0/107` qualified.
- No self-approval and no follow-on opened. Await ChatGPT lead review.

## Source pin and provenance

- Public repo `ngunhunju/xt30-firmware`, tag `V3.0`, commit `d4a18305a754f9c304d45cb814abb38f95f62d4a`.
- Retrieved only the seven lead-selected text files plus root `LICENSE` and `v2.03/ext/LICENSE-xt3-cfw.txt` into `reference-xt30-v3/`; tag, commit, Git blob SHA1, byte counts, and SHA256 verified. No archive, firmware, binary, executable, import, execution, build, or emulation.
- Stock target is X-T30 first generation 2.01; mod version 3.0. Author-reported X-T30 behavior is not X100F evidence. XPan remains primary exact X100F 2.12 reference.

## X-T30 method found

1. **Boot catalog:** after ffboot verification and before firmware jump, loader reads SD `RECIPES/*.JSN` through ROM open/read/close, bounded-parses JSON, writes compact 16-byte SET-row records and names, sorts directory mode, publishes list/count/status, and leaves 54 built-ins if no card recipes are found; cap is 64. This is catalog population only.
2. **Runtime I.Q. apply:** synthetic LOAD RECIPE dispatch sequentially calls stock UI `SET(prop,row)` for film/DR/WB/Kelvin/shift/highlight/shadow/color/sharpness/NR/grain/chrome/FX/skin fields present in the record. It is sequential and non-atomic.
3. **Save/refresh tail:** recipe and `NONE` both call `SAVE_PROPERTY(synthetic_prop, caller_value, 0)` then tail-branch `SET_REFRESH`. `SAVE_PROPERTY` persistence semantics are unresolved; author “C1–C7 not touched” does not prove no NVRAM.
4. **NONE:** skips field SET calls and clears the v2.08 Cn rename flag, but does not restore prior settings. It is not cancel/rollback.
5. **Cn save:** separate explicit persistence. Picking in EDIT/SAVE Cn changes working copy; stock save COPY plus `copy_and_name` writes name and calls `PERSIST`. Excluded from FujiOS temporary apply.

## One-field exact X100F evidence: FILM_SIM

Proven components from existing exact X100F 2.12 evidence:

- Identity: `UI_SETP_FILM_SIM = 470 (0x1d6)` in exact catalog.
- Conversion: 20-row exact table audited (475 cases; 63 unsupported flags), but active color encoding/native enum semantics remain unqualified.
- Raw storage dispatch: setter branch `0xbc5014`, getter branch `0xbe5450`; helper `0xbb6ffc(prop,value,bank,slot)` and getter `0xbe2500(prop,bank,source,slot)`; active slot7 storage `0x1122f4e`, previous mirror `0xfad1c2`, C1 storage `0x1123d99`. Active and C1 storage are distinct in synthetic exact slices.
- Lower software shadow: setter `0xbf4b48(value)` writes `0x112f5b7`, separate from settings storage and not proven to be an ISP register.
- Persistence risk: UI wrapper `0xb51098(prop,value,bank,0)` reached storage-read/write backend calls on bank0 fixtures; backend was stubbed. This blocks treating the wrapper as temporary-safe.

Missing links:

- No exact normal I.Q. FILM_SIM menu row/value → legitimate UI SET/policy dispatch edge with arguments, bank/slot/context, and ownership/locking.
- No exact refresh/recalc consumer for that normal selection. FJ-030 generic dirty/recalc machinery and FJ-038 APPLY reapplying current state do not close the film trigger or preview/JPEG publication.
- No cancel/rollback transaction; previous-value mirror alone is not a restore contract.
- No preview vs still/JPEG consumer evidence.

Contrast: STILLCOLOR `0x1ed` has policy route → lower shadow proven but downstream ISP/JPEG unknown; AFALL_FLG `0x210` proves generic dispatch machinery is not recipe-safe by itself.

## Boot-catalog transfer boundary

Only the principle is retained: bounded validation before catalog publication, boot/runtime separation, fallback, fail-closed malformed entries. X-T30 ROM APIs, addresses, SD/JSN format, cap/record/name layout, enums, values, and loader do not transfer to XPP X100F. This does not reopen RAM/L2, fail-stop, backup, or FJ-045/FJ-046. Existing 107 pack remains 10,288 bytes and preserved; native recipes remain distinct from XPan ISP/LUT looks. Fn3 product goal unchanged.

## Smallest missing artifact

One exact X100F 2.12 normal-I.Q. FILM_SIM dispatch record binding menu value/encoding, UI SET/policy arguments and context, setter/conversion/shadow, refresh/recalc consumer, persistence side effects/C1–C7 exclusion, and a contrast operation. Until then, park this track; no adapter, synthetic/emission, port, build, SD, payload, native execution, device, camera, flash, or NVRAM work.

## Deliverables

- `pinned-source-manifest.tsv`
- `source-method-matrix.tsv`
- `one-field-exact-x100f-evidence-matrix.tsv`
- `save-persistence-separation.md`
- `next-decision.md`
- `reference-xt30-v3/PROVENANCE.json` plus selected public text/license files
- `verify-manifest.tsv`
