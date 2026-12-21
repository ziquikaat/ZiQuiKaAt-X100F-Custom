# FJ-069 — chroma2 source and consumer trace

Issue #25. Text-only; no firmware build, SD/camera test, binary/raw upload,
C1–C7 write, new engine, or RAM allocation. Owner files and 107 recipes
preserved.

## Verdict

`CHROMA2_SOURCE_TRACED / DIRECT_VALUE_NOT_IN_FULL / BOUNDED_BRANCH_CANDIDATE / LEAD_APPROVAL_REQUIRED`

## Source of the four chroma values

Stock builder `0x014dc758` reads film ID `ctx+0x52`.

- Film IDs 2, 3, and 10–13 take helper `0x014dc6b4`, which derives one
  resource byte, scales/clamps it, and writes a diagonal chroma result.
- Other films call selector helper `0x014dc46c`. It selects a resource ID
  from section-6 tables `0x01896b74` or `0x01896cd4`, indexed by film ID and
  `ctx+0x54`, then reads one selector byte through resource reader
  `0x00cbf9f8`.
- If selector is outside 1..15, builder writes identity chroma
  `[1024,0,0,1024]` in its local 32-byte work area.
- Otherwise record loader `0x014dc4e8` indexes section-6 ID table
  `0x01896e40` by `(selector-1)*8`. Each record contains four u16 resource
  IDs; each ID is read as signed 16-bit through resource reader
  `0x00cbfdf0`. Thus the four actual chroma values are resource-backed, not
  literal values stored in owner Full at that table.
- Builder then reads five property bytes through helpers
  `0x014dc570/59c/5c8/648/674`, multiplies/scales/clamps the four values,
  and publishes signed halfwords to destination offsets
  `+0x2a,+0x2c,+0x30,+0x2e`, plus enable byte `dst+2`.

Therefore editing a guessed literal in Full is not justified. Editing an ID
record could redirect to another existing resource record, but the exact
PROVIA selector/index is resource-dependent and not yet closed.

## Consumers

Two direct builder callers were found:

1. `0x014d7a54`: gated by context byte `+0x1d`, writes into a larger ISP
   parameter structure at `base+0x2b6`; sibling builders for other stages
   use the same destination.
2. `0x014dec38`: wrapper `0x014dec24` copies enable/chroma halfwords to a
   compact structure; wrapper `0x014decb8` then copies them to destination
   offsets `+0xd,+0x124,+0x126,+0x128,+0x12a`.

These are two distinct publication paths consistent with preview/still
consumers, but static evidence alone does not label which is Live View and
which is JPEG. Hardware observation must establish that mapping.

## Bounded first-colour candidate

Smallest exact observable candidate is not a new engine: widen the existing
special-film branch so PROVIA film ID 0 uses helper `0x014dc6b4`.

Current logic: special if `(film-2)<=1` or `(film-10)<=3`.
Proposed logic: special if `(film-0)<=3` or `(film-10)<=3`.
This changes two instruction immediates in stock-owned section-6 code:
`0x014dc778` subtract immediate 2→0 and `0x014dc780` compare immediate
1→3. No new code bytes, RAM, table, selector, or C1–C7 path is added.
Side effect: film ID 1 also enters the special path; test must use PROVIA
and record that limitation. Expected result is strong chroma reduction /
mono-like rendering if helper semantics match the special-film path.

This is a code-immediate candidate, not data-only, so it requires explicit
lead/owner approval before any test build. If lead requires strictly
data-only, next step is closing the resource selector/index for PROVIA and
redirecting only its existing ID record to a known strong-desaturation
record; do not guess that index.

## Validation if approved

1. Host: exact owner Full baseline; delta only two immediates; independent
   readback; marker/load proof retained or separately identifiable.
2. Fixed scene/settings, PROVIA: stock Live View photo, test Live View
   photo, stock JPEG, test JPEG.
3. Record C1–C7/settings before/after; make no save action.
4. Normal boot without test card: colour/UI return to stock.
5. Stop on hang/reset/unexpected menu; do not generalize recovery.

Recipe qualification remains 0/107; deployment remains blocked.
