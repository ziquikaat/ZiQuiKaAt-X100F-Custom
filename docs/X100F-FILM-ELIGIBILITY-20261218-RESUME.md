# X100F 2.12 — Film eligibility continuation (2026-12-18)

## Scope and checkpoint
Resume from X100F-FILM-POLICY-20261218-RESUME.md, preserving its 174 exact-stock nested-gate cases. Work on MSI only, offline Unicorn, synthetic BSS/stack, pinned immutable RX image, exclusive aggregate JSON output. No stock image, disassembly, or pseudocode is included here. No camera, SD, USB, flash, boot, payload, real setting mutation, or C-slot writes.

Pre-edit backup: C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\film-eligibility-pre-edit-20261218-122643 (336 verified files).
Tool: tools/x100f_film_eligibility_audit.py (SHA256 d261de09f5707b7603a846ba8eaef6cbf81ebbfbb11b91ddefa4d55dab16f0f3).
New boundary tests: tests/test_x100f_film_eligibility_audit.py (SHA256 127188ab0cd688ff166ab9d49b87a93b7d3760c0f1cb231b18fe561afc399a40).
Aggregate: docs/evidence/film-eligibility-20261218-resume/result.json (SHA256 8d6b1324224bddedd6f44b08259c8524fcf06eab8f77ecc7cf931894efce7333).
Private result: film-eligibility-20261218-07.json in the already authorized private analysis directory.

## Actual results
- Reuse the preceding audit's 324-case mode/context/row input grid and its proven prefix, tail, and two nested entries. The same 174 accepted-prefix cases reach the Film inner gate.
- Each of those 174 executes the real gate, including its bounded stock helper, and returns 1 to the actual caller, with balanced stack. No callbacks stubbed. Maximum 13,070 executed instructions for the inner section, 174 real packed-producer entries, 444 matrix-wrapper entries.
- Each of those 174 then executes the stock caller continuation and reaches the shared status dispatch with status 0. All stop before the first unqualified callback at 0xb52064; maximum 401 additional instructions. This is not a completed outer policy return.
- All non-stack writes in the inner gate are bounded by the prior static packed-buffer footprint and synthetic flag; packed-page canary and active Film/shadow checks passed. The continuation permits only synthetic stack writes and checks packed scratch unchanged. Stock RX pages remain read-only.
- Stack is explicitly cleared between synthetic cases, and the inner-return end address is stopped before execution to handle cached Unicorn translation blocks. No test outcome is fabricated from a callback substitution.
- 264 project tests and 3 standalone recipe-pack tests pass, including six new boundary tests. Final aggregate audit exits 0.
- Previous recipe pack SHA256 3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028 and packer SHA256 5375b9e1d0602113f70dc3810855a93d7b0c213abb09095d8ee70d766edff4d6 remain unchanged.
- All 336 original checkpoint files were byte-identical before adding this documentation; STATUS is append-only.

## Explicit limits and next blocker
Status 0 at the internal shared dispatch is not the return from the full native policy. The next callback at 0xb52064 and its state-dependent downstream path remain unqualified and unexecuted. Establish a bounded ownership/read/write contract before deciding whether it may be exercised offline. No native menu renderer, real Fn3, real live view, physical settings apply, or genuine JPEG has been proven. Do not create deployment artifacts, touch the camera, or infer flash/boot permission. Preserve all previously completed 107 recipes and do not rebuild them.
