# FJ-024 result: compact open stack reduction (host + ET_REL only)

## Strategy
Slot 0 is scanned into the single caller catalog. Slot 1 is fully validated
into a bounded summary (generation/count/desired/size/CRC; duplicate detection
via a 256-bit seen set, full record/CRC/desired validation retained). Only if
slot 1 is chosen (slot 0 not OK, or slot 1 generation greater) is it rescanned
into the caller catalog, requiring exact size/count/desired/generation/CRC
identity with the summary. Changed identity, disappearance, version change or
lease loss rejects the open with the catalog cleared and no fallback to the
other snapshot. No global/heap/new caller catalog/ABI change; FJ-022 staged
record publication and final lease check unchanged. Stable serialized provider
contract still required; no native race/authentication claim (CRC/fingerprint
are consistency, not authenticity).

Decision precedence preserved exactly: IO > incompatible > both absent EMPTY >
no valid INVALID > one valid > greater generation > equal generation/same
count byte compare > divergent CONFLICT. Non-OK clears the catalog.

Extra IO is at most one complete chosen pack (255 records, 24,496 B) and only
on the slot-1-chosen path. Measured (2-record packs): single slot0 3 reads/208 B
(no re-read when slot 1 absent); single slot1 6 reads/416 B; dual slot1 greater
9 reads/624 B; dual slot0 greater 6 reads/416 B; equal identical 12 reads/832 B
(includes equal_files compare, as before).

## Tests (MSI, existing Zig 0.15.2, host only)
- Differential old-vs-new (`test_compact_open_differential.c`, old checkpoint
  compiled with renamed symbols): 201 cases, 0 failures. 12x12 slot-kind cross
  product (absent/valid gen 1/2/UINT32_MAX/equal-divergent/equal-diff-count/
  CRC/incompatible/duplicate/invalid-ID/desired-missing/invalid-record, both
  orders) with identical status and, on OK, identical slot/count/generation/
  index/fingerprints; non-OK catalog cleared. IO-dominates-incompatible both
  orders. Mutation on chosen rescan (absent/CRC/version/lease/generation/
  count/desired identity) rejected cleared. Lease loss at every one of 25
  check phases and read error at every read rejected cleared. FJ-022 six
  record sentinel cases PASS.
- Extended runner exit 0: V2 full/direct real 107/107 + synthetic 255/255,
  V1 cross PASS.
- Scene runner exit 0: full/direct 29 groups each PASS (incl. RAM 107/107).

## ET_REL footprint/stack (FJ-023 flags/roots, ephemeral objects removed)
- ARM text 18,876 -> 19,164 (+288); Thumb 11,610 -> 11,818 (+208).
  Alloc non-exec 821 B both, BSS 0 both (nothing moved to static/caller).
  Other nine units object-identical.
- `zq_compact_open` frame ARM 1,328 -> 56 B (-1,272), Thumb 1,320 -> 56 B
  (-1,264). `scan` 176 -> 208 B (+32 seen set); `equal_files` 232 B,
  `zq_compact_record` 136 B unchanged. Largest single frame now
  write_color 440/432 B.
- Relocation edges classified by type (CALL 28 ARM/10 Thumb; JUMP/tail
  29/30; MOVW/MOVT address materialization 43/44 ARM, 47/48 Thumb; address-
  taken callbacks are not direct calls). CALL-only syntactic frame sum for
  zq_compact_open: ARM 1,592 -> 320, Thumb 1,576 -> 312 (open+equal_files+
  read_exact). These sums are syntactic metadata only, NOT proven worst-case
  or lower bound; callback/IRQ/stock stack remains unknown.
- Net tradeoff: peak open stack down ~1.27 KB for +288/+208 B text; aggregate
  distinct RAM at open peak improves by roughly 984 B ARM / 1,056 B Thumb
  before alignment/reservation unknowns.

## Files / hashes
- checkpoint/ verified pre-edit copies: compact.c E94BED97..., compact.h
  48136FF2..., STATUS A90E5BCA... (full hashes in evidence.json).
- Current compact.c sha256 be3e7444484fbe2e7a74e528d1dc089f86cf0c2a751eb1ce6771d85bbda4bd6a
- Current compact.h sha256 83d96428a062f545fda9020998bf49aa5db57b04de878134fef7b91a8e54b7a4
- STATUS.md appended (FJ-024 note); sha256 25498fc67e755cb21599289f82a5b44a7304e20113380b92c92b9109f4fc54b8
- evidence.json sha256 fb4ef055c1241c256d6441aaccee57dc0f7b959cfb4249822d70400fc7da8025; diff.patch, differential
  test and runners in this job folder.
- Protected pack/scene/lease/projection unchanged; upstream
  d2310b0f505337023f3e41883c2ecd9c15c56337 clean.

Hardware NOT_RUN, both SD tiers NOT_READY, deployment BLOCKED. No self-approval;
await lead review.
