# FJ-044 — XPan Micro Stage-1 + BASE six-ISP integration contract

Lead review: PENDING — await ChatGPT lead review; no self-approval.
Hardware NOT_RUN; SD NOT_READY; deployment BLOCKED; 0/107 qualified.
Overall NO_NVRAM NOT_PROVEN.

## Verdict

`INTEGRATION_CONTRACT_MAPPED_PUBLICATION_BLOCKED`

The accepted six-hook derivative maps concretely onto the existing XPan Micro
carrier interfaces, but the carrier has no qualified pre-publication
transaction or reserved-RAM ownership. This is a source-level design result,
not a binary, deployable patch, card image, boot qualification, or hardware
permission.

## What was mapped

- Static table: derivative `pack_static_base_entry()` returns the 256-byte
  BASE/PROVIA identity-like entry; a future host adapter prepends u32 count 1
  for the existing 260-byte filter-table footprint at `0x00105400`.
- Engine: derivative `assemble_base_six_isp_engine(base_addr, table_addr)`
  replaces upstream `assemble_unified_engine(...)` with its string/menu map
  arguments. FJ-043 accepted synthetic engine size is 636 bytes; existing
  engine slot arithmetic is 1536 bytes before the filter table.
- Install plan: derivative `six_isp_install_plan(labels)` returns exactly six
  section-6 u32 branch edits for the existing Hook2-applied patch table.
- Carrier: Hook1 installs Hook2/Hook3 through the section-5 table; Hook2
  sentinel-gates and applies the section-6 table; Hook3 applies section-7.
  `apply_patch_table` writes sequentially, cleans each destination D-cache
  line, then DSB/ICIALLU/DSB/ISB, with no status/readback/rollback.
- Unrelated upstream features are isolated for removal: crop patch, 4:3 /
  aspect/menu/string tables, unconditional GetString, QoL/C1-C7 persistence,
  and early LED. The derivative, not `--no-qol`, is the persistence-isolation
  mechanism because upstream unified engine retains dormant QoL code.

## Safety determination

No existing pinned Micro boundary rejects sentinel, loader, cache, integrity,
ownership, and partial-write failures before publication dominates consumers.
Hook1/Hook2 sentinel skips and selector stock-miss are bounded functional
paths, not a transaction, rollback, or qualified stock fallback. Source layout
arithmetic is not reserved RAM. FJ-038 fail-stop/reservation findings and
FJ-020 transaction findings remain controlling.

A dormant table-count commit gate is recorded in `integration-design.md` only
as a future contract hypothesis. It is not existing behavior and is not
qualified.

## Evidence and limits

FJ-043 original 286/287 run remains unchanged; lead adjudication accepts the
specific synthetic evidence with documented harness erratum. Future return
criterion is 4/5/7. FJ-044 performed no standalone engine generation or rerun,
no builder/import of candidate/upstream code, and no raw-byte retention.
Reports are job-local text only: `source-pins.tsv`, `wiring-matrix.tsv`,
`lifecycle-gate-matrix.tsv`, `integration-design.md`, this result, inspect
scripts, and `verify-manifest.tsv`.

Preservation hashes for pinned source/evidence, derivative, 107 pack,
production files, FJ-035 quarantine, and FujiMod/FujiHack HEAD/status are in
`source-pins.tsv` and were rechecked after report generation.

## Shortest next action

Create one lead-reviewed host/source-only pre-publication transaction and
reservation evidence contract for the exact Micro interval/Hook2 commit point,
with negative fixtures rejecting every missing owner, lifetime, integrity,
loader-status, cache-readback, quiescence, rollback, and recovery field. Do
not implement an adapter or build an image until a real native boundary and
reservation artifact satisfy it; otherwise park publication.
