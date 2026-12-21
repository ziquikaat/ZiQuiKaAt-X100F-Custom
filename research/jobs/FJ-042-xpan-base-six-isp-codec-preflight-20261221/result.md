# FJ-042 result - XPan BASE-only six-ISP codec preflight

Verdict: synthetic emission `PARTIAL / NOT_PROVEN`.
`SYNTHETIC_SIX_ISP_EMISSION_QUALIFIED` was not earned in this job. Overall
`NO_NVRAM: NOT_PROVEN`. Hardware `NOT_RUN`; SD `NOT_READY`; deployment
`BLOCKED`; `0/107` recipes hardware-qualified. Awaiting ChatGPT lead review;
not self-approved.

## Scope and only change

- Immutable FJ-041 derivative `source-base-only/xpan_base_six_isp.py`
  (15,608 bytes, SHA256
  `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc`) and exact
  XPan commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02` unchanged. FJ-041
  original one-shot guard FAIL_STOP retained permanently; not rerun.
- Job-local copy of the FJ-041 verifier with minimal diff (`harness.diff`,
  +76/-15 lines): FJ-042 job path/marker/report metadata, derivative/LICENSE
  pinned to FJ-041, FJ-041 preservation-metadata reads, and predeclared
  trusted stdlib UTF-16LE preparation. Guard deny rules, AST/decoder/negative
  criteria, candidate, inputs and synthetic coordinates unchanged. No
  candidate edits, no guard weakening, no arbitrary module prewarm.
- Codec preparation: `codecs.lookup("utf-16-le")` and a harmless ASCII
  fixture encode outside the restricted phase, byte equality against
  independently calculated code-unit bytes, stdlib provenance verified for
  `codecs` and `encodings.utf_16_le`, then the exact same encode with the
  guard active: equal bytes, zero blocked-event attempts, no derived entry,
  no candidate call before the marker.

## Rehearsal

- `REHEARSE PASS checks=111 original_checks=104 codec_checks=3
  preservation_metadata_checks=3 derivative_engine_calls=0
  derivative_pack_calls=0 plan_calls=0 marker_consumed=0` (Python `-B`, not
  optimized). The original 104-check count was asserted in-harness.

## One-shot outcome

- FJ-042's own marker was consumed exactly once. The codec preparation
  worked: entry pack, engine assembly and six-hook plan generation all
  completed inside the restricted host-memory phase with no guard violation
  (`one_shot_generation_in_memory` and `guard_no_violations_one_shot`
  passed). Generated data was not written, logged, dumped or distributed;
  no raw entry/engine/plan bytes were retained.
- Entry checks `entry_size_256`, `entry_header`, `entry_matrix_identity`,
  `entry_chroma_identity` and `entry_bounds` passed. The next check,
  `entry_bands`, failed and stopped the job per the predeclared rule: no
  second generation, no criteria change.
- Root cause is a defect in the inherited harness check itself, proven
  statically without any candidate call: it unpacks
  `struct.unpack_from("<5hH", entry, 0x22)`, which yields 6 values
  (calcsize 12) and compares against the 10-tuple `(0, 1023) * 5`; the band
  region before the reserved field is 20 bytes (five slope/gain pairs). The
  comparison cannot pass for any entry. This check was never reached in
  FJ-041, so the defect was latent. It is not evidence about the derivative
  entry bands themselves, which remain unverified by this job.
- Checks passed before the failure: 126 (derived from the source sequence:
  110 pre-marker + 9 preservation-before + 7 post-generation). Selector
  tests against the packed entry, independent fragment decoding/closure and
  six-only plan validation after `entry_bands` were not run, so code size,
  label/branch/literal closure and plan qualification are not established
  here despite generation having occurred in memory.
- Smallest missing dependency: a future lead-authorized job with the
  corrected band check and a new one-shot; not authorized or attempted here.

## Preservation and limits

FJ-041 derivative/marker/verifier/result, 107 pack, production compact
source/STATUS, FJ-035 quarantined artifacts and FujiMod/FujiHack HEAD were
hash-verified unchanged. No binary/object/payload/SD boot/firmware
copy/code-byte file, native execution, VM/emulator, SD/camera/USB/flash/
NVRAM, install, fetch/posting, or production/upstream modification occurred.
Job folder contains text files only.

This does not prove whole-firmware NO_NVRAM, stock persistence exclusion,
loader fail-stop, RAM ownership/lifetime, backup/recovery, native recipe
application, Fn3, ISP publication to real preview/JPEG, bootability, or
hardware safety. FJ-008/019/020/038 remain independent gates; preview/JPEG
actual `NOT_RUN`. No 107 LUT packing or dynamic selection was opened.
