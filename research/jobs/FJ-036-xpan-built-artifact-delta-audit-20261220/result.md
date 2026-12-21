# FJ-036 — post-build byte-delta and loader contract audit (read-only)

Verdict: **BUILD_DELTA_MATCH** (delta classification only). Loader safety: **UNKNOWN/BLOCKED**.
Label: **THIRD-PARTY XPAN BASELINE REPRODUCTION** — NOT a FujiOS recipe build, NOT_FOR_SD, not safe, not qualified.
Hardware NOT_RUN; SD NOT_READY; deployment BLOCKED. Awaiting ChatGPT lead review; not self-approved.
FJ-035 original guard-acceptance FAIL retained; no rebuild/retry was performed.

## Method / bounds

- Entire built RAM image compared byte-by-byte (streaming/mmap, no binary copy) against exact private stock analysis image, both 44,969,984 bytes.
- Expected windows independently constructed from pinned recipe (5 plan edits), public 80-byte helper + layout + relocated config, two BL encodings, and inverted-DAT padding slices. Loader contract addresses re-derived from stock signature contracts in pinned builder/xpp.rs, then cross-checked against manifest (manifest was not the source of expected values).
- Header actual bytes compared against recipe hash/words and inverted DAT header slice.
- No broad scan beyond the pinned signature contracts, no native execution, no proprietary payload bytes in this report (counts/addresses/hashes/status only).

## Delta classification

- Full-image diff: **89 changed bytes**; see `diff-matrix.tsv` for per-window counts, run spans, unchanged-in-window bytes and window hashes, and `verify.log` for run list and every check.
- `plan-edit-1` addr=`0x000005a8` size=4 changed=1 runs=1 unchanged_in_window=3 expected-vs-observed=**MATCH** — select preloaded data while retaining cold reset mode
- `plan-edit-2` addr=`0x000005f4` size=4 changed=1 runs=1 unchanged_in_window=3 expected-vs-observed=**MATCH** — select preloaded data while retaining cold reset mode
- `plan-edit-3` addr=`0x00000678` size=4 changed=1 runs=1 unchanged_in_window=3 expected-vs-observed=**MATCH** — select preloaded data while retaining cold reset mode
- `plan-edit-4` addr=`0x000004b0` size=4 changed=4 runs=1 unchanged_in_window=0 expected-vs-observed=**MATCH** — skip installed-flash signature probe for preloaded startup
- `plan-edit-5` addr=`0x00950008` size=4 changed=1 runs=1 unchanged_in_window=3 expected-vs-observed=**MATCH** — preloaded section table
- `helper-install` addr=`0x00cc17a8` size=80 changed=76 runs=4 unchanged_in_window=4 expected-vs-observed=**MATCH** — 80B public helper+relocated config overwrites raw-section-1 loader body slot
- `bl-redirect-main` addr=`0x00cc0b0c` size=4 changed=3 runs=1 unchanged_in_window=1 expected-vs-observed=**MATCH** — BL target progress 0x00cc0604 -> helper entry 0x00cc17a8
- `bl-redirect-raw-section-2` addr=`0x00cc1904` size=4 changed=2 runs=1 unchanged_in_window=2 expected-vs-observed=**MATCH** — BL target progress 0x00cc0604 -> helper entry 0x00cc17a8
- `padding-section-1` addr=`0x00613c90` size=50032 changed=0 runs=0 unchanged_in_window=50032 expected-vs-observed=**MATCH** — allocation padding fill from inverted DAT slice (metadata; actual delta counted separately)
- `padding-section-2` addr=`0x00780330` size=64720 changed=0 runs=0 unchanged_in_window=64720 expected-vs-observed=**MATCH** — allocation padding fill from inverted DAT slice (metadata; actual delta counted separately)
- Padding rows distinguish metadata size from actual changed bytes: a padding window whose expected bytes already equal stock contributes zero changed bytes and is not a distinct delta.

## Loader contract review (narrow, static)

- Verified: helper window equals public helper code with only config words relocated (cache-maintenance address, enabled byte, preloaded byte, config reference); both redirected BL sites decode stock->progress wrapper and built->helper entry; helper decode and return instruction are in `verify.log`.
- Helper decode (public code, narrow static): push {R3,LR}; load config pointer; load enabled/preloaded byte addresses and byte values; combine as enabled|(preloaded<<8) and compare against 0x0101 (both bytes == 1); on the equal/fallthrough path call cache-maintenance via config[0], return 0; on the branch path return 0xFFFFFF01 (MVN R0,#0xfe); return via pop {R3,PC}. It does not call the progress wrapper, translator or descriptor reader: the two redirected preload calls become a gate/cache-maintenance stub relying on already-preloaded RAM data. Exact runtime byte producers and hardware cache effect are not proven here.
- The helper overwrites the raw-section-1 loader body slot in the RAM image; its internal stock BL to progress is inside the overwritten window and is not separately redirected. Whether that slot is dead/owned at every hardware execution point is not proven by this delta audit.
- FJ-008 fail-stop: **still unresolved / not remediated by this artifact.** The enumerated delta adds preloaded-startup selection, a helper gate/cache config and two call redirects; it contains no terminal/abort sink, no loader-status handling and no change that makes stock demand-load completion fail-closed. Continuation-despite-error and loaded-flag poisoning findings stand as bounded static evidence.
- FJ-020: the host transaction/reservation model is **not implemented** in this artifact; no lease, receipt, reservation or publication transaction exists in the delta. Model PASS remains host-only.
- FJ-019 recovery: **unchanged.** No backup, restore route or placement authority is created by this delta; stock-only backup remains parked and qualified recovery remains a release blocker.
- An allowlisted/matching diff does not prove stock-equivalent behavior, bootability, RAM ownership/reservation, cache/TLB correctness on hardware, helper regeneration-from-source, or safety.

## Preservation / gates

- Artifact, stock image, DAT, reference 12/12, protected 107 pack/compact/STATUS, scratch files and FujiMod/FujiHack pins/clean verified before/after; see `verify.log`.
- Negative fixtures (synthetic, in-memory): unexpected diff, wrong expected byte, missing expected change and padding-window change are rejected; padding metadata with zero changed bytes passes.
- No rebuild, copy/distribution of artifact, SD preparation, camera/USB/flash/NVRAM/VM/emulator, install or production modification.
- Unresolved: loader fail-stop, qualified backup/recovery, RAM reservation/owner/placement, helper regeneration-from-source, hardware evidence.

