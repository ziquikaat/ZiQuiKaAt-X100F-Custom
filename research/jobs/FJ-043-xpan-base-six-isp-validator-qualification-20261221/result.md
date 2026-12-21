# FJ-043 result - XPan BASE-only six-ISP validator qualification

Verdict: synthetic emission `PARTIAL / NOT_PROVEN`; `SYNTHETIC_SIX_ISP_EMISSION_QUALIFIED` was not earned.
Overall `NO_NVRAM: NOT_PROVEN`. Hardware `NOT_RUN`; SD `NOT_READY`;
deployment `BLOCKED`; `0/107` recipes hardware-qualified. Awaiting
ChatGPT lead review; not self-approved.

## Scope and only changes

- Immutable FJ-041 derivative `source-base-only/xpan_base_six_isp.py`
  (15,608 bytes, SHA256
  `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc`)
  and exact XPan commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`
  unchanged. FJ-041 guard FAIL_STOP and FJ-042 PARTIAL (impossible
  `<5hH` band format) retained intact; neither rerun, markers not reused.
- Job-local verifier derived from pinned FJ-042 verifier
  (`78ba5b29e28a8e5222022d773690f8febb09141cb6c9e51f02daa845f107db95`):
  `entry_bands` corrected to `"<"+"hH"*5` (five interleaved signed
  slope / unsigned gain pairs, offset 0x22, calcsize 20, end 0x36,
  expected `(0,1023)*5`); entry/selector/engine/fragment/plan checks
  factored into pure row evaluators with identical criteria;
  downstream reporting collects every safely evaluable result
  (dependent checks NOT_RUN) instead of concealing later failures;
  FJ-043 path/marker and FJ-040/042 preservation pins. Codec
  preparation, guard deny rules, AST/decoder/negative criteria,
  candidate, inputs and synthetic coordinates unchanged. No candidate
  edits, no guard weakening, no acceptance weakening.

## Preflight before marker

- Original 104 rehearsal checks plus codec 3 and preservation-metadata
  checks retained; then 109 FJ-043 validator-preflight checks exercised
  the actual entry/selector/fragment/plan/report paths with an
  independent hand-constructed benign entry fixture and negative
  mutations for each of the five slopes/gains, ordering, signedness,
  length/header/matrix/chroma/bounds/reserved/curves/name, selector
  contract, engine-shape/fragment-counter mocked summaries, plan
  negatives and report builders. Candidate pack/engine/plan calls
  were zero and no candidate data was generated before the marker.
  Per-check coverage is in `coverage.tsv`.

## One-shot outcome

- FJ-043's own marker was consumed exactly once; one restricted
  host-memory pack/engine/plan generation at synthetic
  non-deployable coordinates. Generated data was not written,
  logged, dumped or distributed; only counts/hashes/classifications
  are retained.
- Entry 256 bytes (table footprint 260), SHA256 `db1bf0bb1ad140af7e34c0555007baac02499028149b47496b6ae0bd72e4e402`;
  BASE selector 7, PROVIA film id 0, flags `0x001f`, identity-like
  matrix/chroma/bands/curves, name `BASE TEST`. Identity-like entry
  is not a validated color or native-recipe equivalence.
- Engine 636 bytes / 159 words, SHA256 `cab997a9f2ddd85bfdf04a4a04b6773901345efa403fc428b5ab9ac3314a165e`;
  code 157 words, literal pool 2 words, labels 21, branch closure
  40 (25 internal B, 8 internal BL, 7 retained external B),
  literal references 2/2, returns bx_lr 3 / pop_pc 5 / tail 7,
  no unknown instruction family or indirect target in fragment.
- Six-only install plan: 6 section-6 entries, plan SHA256
  `86baff89de005ab9c5e2ce8b7ce2ddb959ca3088030050f2c15965133247ffbf`; targets exactly mat3x3, lv_curve, st_curve,
  chroma2, luma5, hue_off. No unrelated hook, QoL label/site, or
  known persistence target/literal in fragment/plan.
- Failed/NOT_RUN qualification checks: fragment_returns.
- Host checks: 286/287 PASS (pre-marker checks plus post-generation
  rows). Guard is a same-process host test boundary, not an OS sandbox.

## Preservation and limits

FJ-040/041/042 markers/results/verifiers, derivative, pinned XPan,
107 pack, production compact source/STATUS, FJ-035 quarantined
artifacts and FujiMod/FujiHack HEAD were hash-verified unchanged.
No binary/object/payload/SD boot/firmware copy/code-byte file, native
execution, VM/emulator, SD/camera/USB/flash/NVRAM, install,
fetch/posting, or production/upstream modification occurred. Job
folder contains text files only.

This does not prove whole-firmware NO_NVRAM, stock persistence
exclusion, loader fail-stop, RAM ownership/lifetime, backup/recovery,
native recipe application, Fn3, ISP publication to real preview/JPEG,
bootability, or hardware safety. FJ-008/019/020/038 remain independent
gates; preview/JPEG actual `NOT_RUN`. No 107 LUT packing or dynamic
selection was opened.
