# FJ-040 result — memory-only synthetic engine analysis

## Verdict

`OPTIONAL_QOL_PERSISTENCE_EMISSION_EXCLUDED` for this specific isolated fragment and synthetic test only.

Overall `NO_NVRAM: NOT_PROVEN`. Hardware `NOT_RUN`; SD `NOT_READY`; deployment `BLOCKED`; `0/107` recipes hardware-qualified. Await ChatGPT lead review; no self-approval and no follow-on job created.

## Scope and guard

- Exact FJ-039 candidate and pinned XPan originals were hash/blob verified before and after.
- Candidate and pure encoder functions were AST-audited before execution. Only extracted candidate assignments/function definitions and the three pinned pure encoders ran in a restricted host namespace.
- No upstream builder/main, filesystem/image/DAT/firmware path, dynamic retrieval, native code, device I/O, VM/emulator, SD/camera/USB/flash/NVRAM, install or production modification occurred.
- Rehearsal checked AST, encoder known answers/bounds, independent decoder families and negative fixtures without calling candidate engine/install functions.
- One-shot marker was consumed immediately before the single in-memory candidate generation. Generated instruction/plan data stayed in host memory and was not written, logged or distributed; reports retain only counts, lengths, hashes, names and classifications.
- Synthetic layout coordinates are non-deployable test inputs only. They do not qualify RAM placement, reservation, ownership, lifetime or boot behavior. Candidate on-disk encoder assignments remain unresolved.

## Emission evidence

- Engine total length: 864 bytes; SHA256 `62ebfdccad86e0d6a6b096914029db7ba85822479986a2931e7d1387f7f7e691`.
- Code/inline range: 209 words (836 bytes), SHA256 `87c38679a14dc2fb491d9fbb2c5b34073b3a908b65ae1e2d202851fb81526251`.
- Literal pool: 7 words (28 bytes), SHA256 `e3ac56667fab35e4c66b335bc3ab942c9ecb7324a45037a6b4c1c0d844552ebc`; seven unique categorized literals, no persistence literal.
- Inline data: 1 word, classified as the retained GetString return, SHA256 `187740f088fafaef83d26b2eb3ce5869ff39baf32a34ba25c1142876e0318ff1`.
- Emitted labels: 32, matching the candidate AST label set; label-map SHA256 `be574d0d244c65eb2629c0ccf4108caf4bc357c8700a33a744df50a0662e04d8`.
- Independent decoder classified every code word; unknown instruction families: 0. Branch targets closed to emitted labels or retained external resume/identity targets; BL targets were internal. Literal references closed to the categorized pool. Indirect transfers were limited to BX LR returns, pop-PC return and the inline-data LDR-PC retained return; no unknown indirect target was found in this fragment.
- Retained install plan was generated in memory with the real emitted label map for the synthetic layout and a synthetic stock-sentinel callback: 83 u32 entries, 35 u16 entries, duplicates 0, plan SHA256 `bd83bdf9bf4f9c72f4904dc9934e2987c3759b799262afa7625551a2558e1fa8`. Site/value/target classifications are in `emitted-analysis.tsv`; no QoL entry/install site or persistence target was present.
- Negative in-memory fixtures through the same validators rejected direct persistence branch, alias persistence literal, QoL label, QoL install site, invalid internal-nonlabel branch and unknown-external branch. A literal-pool word resembling a persistence branch was correctly treated as data, while the same encoding in code range was rejected.
- Host checks: 105/105 PASS in `test.log`.

## Preservation

Candidate, original pins, 107 pack, production compact source/STATUS, FJ-035 quarantined artifacts and FujiMod/FujiHack HEADs were unchanged by hash/HEAD checks. Writes were confined to FJ-040 job-local text scripts/reports and the one-shot marker.

## Limitations and remaining gates

This crosses only the source-to-emission boundary for the isolated optional-QoL-excluded fragment under synthetic coordinates. It does not prove whole-firmware `NO_NVRAM`, stock persistence exclusion, indirect callbacks, loader fail-stop, RAM ownership/lifetime, backup/recovery, native recipe apply/cancel/restore, Fn3 claim, APPLY consumer, ISP publication to real preview/JPEG, bootability or hardware safety. FJ-008/019/020/038 gates remain independent; Fn3/APPLY/preview/JPEG remain `UNKNOWN/PARK`.

## Deliverables

- `guard-plan.md`
- `memory_only_verify.py`
- `one-shot-consumed.txt`
- `source-pins.tsv`
- `emitted-analysis.tsv`
- `test.log`
- `result.md`
- `verify-manifest.tsv`
