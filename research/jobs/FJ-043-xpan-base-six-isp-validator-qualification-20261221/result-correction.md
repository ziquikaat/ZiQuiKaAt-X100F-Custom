# FJ-043 result correction (sibling; original preserved)

Supersedes only the return-count phrase in `result.md` one-shot summary
("returns bx_lr 3 / pop_pc 5 / tail 7"), which hardcoded the inherited
expected counts. Actual classified returns in the single FJ-043 generation
were bx_lr 4 / pop_pc 5 / tail_branch_retained_external 7
(`emitted-analysis.tsv` return_class rows; `test.log`
`FAIL fragment_returns {'bx_lr': 4, 'pop_pc': 5,
'tail_branch_retained_external': 7}`), against the inherited expected
bx_lr 3 / pop_pc 5 / tail 7. That single mismatch is the sole qualification
failure: 286/287 checks PASS, entry_bands and every other entry/selector/
engine/fragment/plan/guard/preservation check PASS.

Static source count (read-only text count in immutable FJ-041 derivative,
no candidate call): emit constant occurrences {'0xE12FFF1E': 3, '0x012FFF1E': 1, '0x112FFF1E': 0, 'E12FFF1E': 3}. Whether the expected
bx_lr count of 3 was a harness miscount or the derivative emits an extra
return is for lead adjudication; this job does not change the criterion,
retry generation, or relabel the verdict. Verdict remains synthetic
emission `PARTIAL / NOT_PROVEN`; `SYNTHETIC_SIX_ISP_EMISSION_QUALIFIED`
not earned. Overall `NO_NVRAM: NOT_PROVEN`; hardware `NOT_RUN`; SD
`NOT_READY`; deployment `BLOCKED`; `0/107` qualified.
