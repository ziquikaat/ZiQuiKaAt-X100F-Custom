# FJ-029 — mask reset and whole-output export consumer gate

## Verdict

**Meaningful further static edge found; not PARKED. Incremental publication has
a concrete deferred downstream-commit/reset lifecycle. Still capture/JPEG
consumption and the film/BASE-change trigger remain UNKNOWN.**

Static: **PASS (bounded)**. Host tests: **NOT_RUN**. Hardware: **NOT_RUN**.
Deployment: **BLOCKED**. No self-approval; await lead review.

Exact private X100F 2.12 image rehashed in probes:
`0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
(44,969,984 B). Method was bounded anchor tracing with exact-target aligned
unconditional BL candidates and concrete materializations. Candidate counts
are not CFG-exhaustive; indirect/table/task paths are not excluded. Private
disassembly stayed on MSI in job-local probe text files.

## Corrected FJ-028 semantics

FJ-028 original `result.md` and `evidence.tsv` are preserved byte-for-byte
(hash-verified in probe5). The lead closure supersedes its “no mask clear”,
“mask only ORR-set”, and “full-build memset is the only observed
invalidation” statements, and its UBFX misdecode.

Refinement from FJ-029: full and incremental recalculation are separate
adjacent entries, not two paths inside one proven function:

- Full entry `0x1658110`, sole aligned BL candidate in gated wrapper
  `0x1662ed0`.
- Incremental entry `0x1658640`, sole aligned BL candidate in gated wrapper
  `0x1662f58`.

Both wrappers require dirty bit `0x10` in flag byte
`0x1b81c12` and active bit `0x80` in `0x1b81c1d`; both clear the dirty bit
afterward, including when the active bit is clear and recalculation is
skipped. Helper `0x1662e2c` sets the active bit if clear. No concrete
data-flow edge from a film/BASE change to either flag was established.

## Reset lifecycle

### Publish is shadow-descriptor population

Publish entry `0x14d859c` forwards `(mask, out+0x1338)` to sink
`0x152fba8`. At `0x152fbb8`, raw word `e7f03050` decodes by fields as
**UBFX r3, r0, #0, #17**: width field 16 means width 17, lsb 0, Rd r3,
Rn r0. If any low-17 mask bit is set, the aggregate stage runs; then each
individual bit `0x1..0x10000` is tested. Curve bit `0x10` calls
`0xc40b10(live_section, 0x19e803c)`, whose internal routine clamps/packs
live curve halfwords into descriptor `0x19e803c` (curve fields begin at
descriptor `+0x6c`). This is parameter-shadow population, not by itself a
hardware commit.

### Downstream is mask-selected MMIO commit

Reset helper `0x1657f00` materializes `0x1b58500`, executes pre-index
`LDR r0,[r4,#0x90]!`, so `r4` becomes `0x1b58590 = ctx+0x6c`, loads the
mask into `r0`, calls downstream wrapper `0x14d85bc`, then calls clear
`0x14d8580` with `r0=r4`; clear stores zero to the mask.

Downstream sink `0x152fd70` repeats the same raw UBFX at `0x152fd7c`
(`e7f03050`, low 17 bits), then aggregate/per-bit calls with descriptor
`0x19e803c`, a table pointer, and entry count. The common callee
`0xc3e19c` walks 12-byte table entries `{destination, descriptor_offset,
word_count}` and calls word-store helper `0x5ab4c(destination_cursor,
descriptor_word)`. Sampled tables prove the destination class:

- Aggregate table `0x00f55ebc`: descriptor offsets `0x0..0xc` written to
  `0xfff47000..0xfff4700c`.
- Curve table `0x00f56108`: descriptor offsets `0x6c..0x11c` written to
  `0xfff47400..0xfff474b0` in six ranges.

Thus downstream is a concrete mask-selected shadow-to-MMIO commit for the
sampled aggregate/curve stages. It is not merely a dirty-bit
acknowledgement. Frame timing and named ISP semantics remain unproven.

Mask clear happens unconditionally after downstream returns normally. It
acknowledges dirty stages after MMIO commit; it does **not** rebuild stock
parameters, disable a stage, or restore neutral/stock color. If the shadow
contains custom values, downstream commits those custom values and then the
mask is cleared. Stock restoration requires a stock rebuild, publish, and
downstream commit.

### Full path: immediate commit/reset

Full recalculation rebuilds still+shared+live, calls publish at
`0x1658624`, then reset helper at `0x1658628`, then returns. On normal
return this is:

`stock/custom rebuild -> shadow publish -> MMIO downstream -> mask=0`.

### Incremental path: deferred commit/reset

Incremental recalculation rebuilds enabled live stages and calls publish at
`0x1658bd0`, then returns without downstream or mask clear. Its gated
wrapper then sets pending byte `0x1bd9dce = 1` and clears the dirty
notification bit.

Deferred wrapper `0x1663004` checks pending `==1`, calls the same reset
helper, then sets pending `=0`. Reset helper has exactly two aligned BL
candidates: full path `0x1658628` and deferred wrapper `0x1663020`.
Clear and downstream wrappers each have their sole aligned BL candidate
inside reset helper. Publish entry has exactly two candidates: full and
incremental.

The deferred wrapper's sole aligned BL candidate is in the same enclosing
function `0x1661088` as the three incremental-wrapper candidates, later in
the call sequence. However, two preceding checks can branch to the function
exit before deferred reset, leaving pending set for a later invocation.
Therefore incremental lifecycle is:

`live rebuild -> shadow publish -> pending=1 -> [later] MMIO downstream ->
mask=0 -> pending=0`.

This is a concrete normal-path edge to the same reset, but same-invocation
timing is conditional, not guaranteed.

## Whole-output export

Export entry is `0x165971c` itself. It preserves caller destination `r0`,
loads source `r1=out global 0x1b58668`, sets `r2=0x1674`, and calls
`0xcf25ec`. That wrapper saves destination, calls inner copy `0xcce3c0`
with unchanged `(destination, source, length)`, and returns destination.
The inner routine is a forward memcpy-style byte/halfword/word copy. Exact
copied range is therefore:

- Source: `out[0x0000..0x1674)`
- Destination: `caller_destination[0x0000..0x1674)`
- Still section: `out+0x0f2`, span to shared section `0x1c4`
- Shared section: `out+0x2b6`, span to live section `0x1082`
- Live section: `out+0x1338`, span to end `0x33c`

The sole aligned BL candidate to export is `0x17ba8a4`, with destination
global `0x1c0fca8`. That destination has one exact MOVW/MOVT
materialization and no literal-word reference in the bounded exact search.
Its enclosing function `0x17ba75c` has three aligned BL candidates in a
state-machine-like caller; state value 12 reaches the export-enclosing
function in the observed contexts.

Concrete consumption inside the enclosing function is narrow: after export,
it samples only live-section halfwords from the destination copy at
`dest+0x1392..0x13a2` step 2 (live `+0x5a..+0x6a`) into local metadata,
and conditionally `dest+0x145c..0x1462` (live `+0x124..+0x12a`). Register
`r5` is then reassigned to another global. No still-section or
shared-section offset read, destination-pointer store, or onward pass of
the destination pointer was observed in that enclosing function. A separate
descriptor buffer at `0x1c11dd4` is built and later copied into an object;
it is not the export destination.

Conclusion: still bytes are copied, but **capture/JPEG consumption of the
still section remains UNKNOWN**. The export is not proof of a still/JPEG
path. Derived-pointer or indirect consumers outside the exact
materialization search are not excluded.

## Trigger status

Full gated wrapper has four aligned BL candidates; observed sequences call
the active-bit helper immediately before it. Incremental and deferred
wrappers have the concrete caller relationship above. None of these bounded
contexts establishes that a film/BASE change sets the dirty/active flags or
invokes either wrapper. **Film/BASE-change trigger: UNKNOWN.** No blind
producer sweep was performed.

## Updated one-color acceptance design (paper only)

Preconditions remain unmet: qualified RAM reservation/owner,
backup/recovery, loader fail-stop, lead and owner approval. This is not a
build or hardware authorization. Keep 107 native recipes unchanged; this
ISP path still cannot encode native recipe fields, and C1–C7 must remain
untouched with no persistence.

1. **Stock baseline:** BASE stock; preview/JPEG match stock reference;
   C1–C7 readback recorded; mask/pending state recorded if observable.
2. **Full-path preview:** enable one BASE-only stage and force full
   recalculation. Pass requires expected preview change after
   publish+downstream+mask clear. Mask `0` alone is not a pass.
3. **Full-path cancel:** restore stock selection and force full stock
   rebuild. Pass requires stock preview after stock shadow publish and
   downstream commit. Residual tint is FAIL; mask acknowledgement without
   neutral publication is FAIL.
4. **Incremental preview:** enable the stage through incremental path.
   After publish, pending must be `1` and mask bits retained; preview is
   not finally judged until deferred downstream runs. After deferred
   reset, pending/mask must be `0` and preview must match the full-path
   expected change.
5. **Incremental cancel:** stock incremental rebuild, then deferred reset.
   Pass requires pending/mask `0` **and** stock preview. If deferred reset
   is skipped and pending remains `1`, the experiment is incomplete and
   fail-closed, not a pass.
6. **Confirm/capture:** re-enable, complete full or incremental+deferred
   lifecycle, then capture. JPEG must show the same change as preview.
   Preview-only success with unchanged JPEG means still path FAIL/UNKNOWN;
   do not claim recipe success from the whole-output copy.
7. **Stock checks:** return to BASE stock and a C bank; preview/JPEG stock;
   C1–C7 readback byte-identical to baseline; power-cycle with no persisted
   custom color or pending state.

Any C-bank change, stale color after completed cancel lifecycle, pending
state that cannot be drained, or preview/JPEG mismatch stops the experiment
and returns to static analysis.

## Missing dependency / next concrete action

Remaining evidence is specific, not another broad scan:

1. Producer/data-flow edge from film/BASE change to dirty/active flags and
   full/incremental wrapper invocation.
2. Still-section consumer tied to capture/JPEG, or a concrete object/state
   identity for the export-enclosing metadata builder.
3. Hardware frame/JPEG timing after shadow publish versus MMIO downstream.
4. Independent RAM reservation, backup/recovery, and loader fail-stop
   qualification.

No automatic follow-up job is created. Lead should decide whether the next
bounded gate is flag-producer provenance or export state-machine identity;
hardware remains blocked either way.

## Preservation

FJ-028 originals, protected scene/compact/STATUS hashes, and 107 pack match;
pinned FujiMod `d2310b0f505337023f3e41883c2ecd9c15c56337` is clean. Only
job-local probes/result/evidence were written. An exploratory probe1 exact
copy-target scan was stopped because the memcpy wrapper is ubiquitous; it
was not relied on for conclusions. No production edit, payload, builder,
SD/USB/camera, flash, VM/emulator, install, or external contact. Hardware
NOT_RUN, deployment BLOCKED.
