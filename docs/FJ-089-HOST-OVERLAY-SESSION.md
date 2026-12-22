# FJ-089 lead host-only session intent
Separate from Muse firmware analysis. No native adapter, no hardware-ready fields, no firmware changes. This module uses existing compact read-only catalog/picker navigation and native numeric projection, never executes the old picker OK/PIN or generic color write API. Fn3/repeat arguments are logical events only; actual physical Fn3 claim remains unresolved. Selected intent is not an actual active setting or ISP receipt; the caller must retain the serialized media lease until disable/revocation. All state here is host memory, not qualified camera RAM. DR200/400 effective ISO guarded at preview, confirmation and intent retrieval. Disable/back/revocation only affect host intent, not native restore. Native publication, synchronization, UI surface, persistent-settings exclusion and all full recipes on hardware remain unqualified.
## Reproduce (private pack stays local)
From standalone:
```sh
cc -std=c99 -Wall -Wextra -Werror -DZQ_EXTENDED_FORMAT=1 recipe_core.c recipe_compact.c recipe_picker.c recipe_apply.c x100f_recipe_projection.c recipe_overlay_session.c test_recipe_overlay_session.c -o session-test
./session-test ../recipe-library/host-extended-107.zqf
```
Lead tested private source pack SHA256 3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028. Results: all 107 records browsed/projected; synthetic 255 (copies of existing record with unique IDs, not 255 original recipes) browsed/projected; accept/back/repeat/disable/revocation PASS; DR400 guard at preview/confirmation/read PASS; mutated record rejected at confirmation PASS. No camera/SD/flash/merge/deploy. No private recipe contents added.
