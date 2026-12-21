# FJ-012 result — Fn3 event receive / phase (read-only)

Input image: size 44,969,984, SHA-256 `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`, rehashed on every probe run. Evidence: `phase-receive-evidence.tsv` in this job. Hardware NOT_RUN, deployment BLOCKED. No self-approval; awaiting lead review.

## Verdict summary

Generic phase mapping and receive provenance: **PROVEN** (bounded static). Specific Fn3 producer/consumer edge to A/B event-4 handlers: **UNKNOWN**. Queue-to-fixed-source causal link: **UNKNOWN**.

## 1. Receive path / descriptor 0x11a — PROVEN, queue-to-source UNKNOWN

- UI loop `0x13944f8` passes shared context `0x119d998` to receive `0x145754c` at `0x1394558` and `0x13946b0`; bounded BL scan finds exactly these 2 callers.
- Descriptor built at `0x145757c..0x1457594`: `[0]=0x11a, [1]=ctx, [2]=ctx+4, [3]=ctx+12`; `BL 0x1532550` at `0x145759c` (sole BL caller of wrapper).
- Wrapper `0x1532550`: id `0x119` -> `0xccb2c4(1, local)`; otherwise incl. `0x11a` -> queue-like `0xccb37c(1, local, -1)` at `0x153259c`. Then **regardless of queue status** it copies from fixed source `0x1c0da5c` (materialized `0x1532560`): `*desc[1]=src[0]` (ctx word), `*desc[2]=src[4]` (ctx+4), `memcpy(desc[3], src+8, 68)` (ctx+12..). Queue output local is never read after the call; only status is returned. So context data provenance in this wrapper is the fixed source, not the queue output buffer.
- Queue `0xccb37c`: delegates to primitive `0x53ea8(chan, slot, timeout)` (chan range/count/context checks, then `0x53bbc`); `-50` passthrough; other error -> diagnostic + status; success copies message fields/payload to caller output and releases via `0x50ba8(chan, msg)` (node unlink via table `0x5d77c`), returns 0.
- **UNKNOWN**: causal relationship between queue message/producer and fixed source `0x1c0da5c`. Exact MOVW/MOVT materialization of `0x1c0da5c`: 1 hit (wrapper); aligned literal: 0. Base+offset, arithmetic, DMA/hardware, or producer side-effect writes are not excluded. Proximity is not asserted as producer proof.

## 2. Phase split + decoder — PROVEN (generic)

- Success path `0x14575e8..0x1457608`: `normalized = code & ~0xc00`; if `normalized < 0x6000`: `ctx+8 = code & 0xc00` (strh), ctx word = normalized, `BL 0x14558f0`. If `normalized >= 0x6000`, phase at ctx+8 is **not** updated in this block (stale-phase limitation).
- Decoder `0xbb5784` (called `0x14577c8` in diagnostic path): `0 -> _KEY_ON` (`0xe34a94`), `0x800 -> _KEY_BREAK` (`0xe34a9c`), `0x400 -> _KEY_REPEAT` (`0xe34aa8`), other -> NULL. Strings read independently. Generic mapping only; not proof Fn3 generates phases or A/B consume them.
- DSC name chain segment independently decoded: `32 = KEY_FUNCTION`, `50 = KEY_FUNCTION3`; 51-59 `KEY_8DIR_*` per FJ-011. Logical Fn selector 4 remains distinct from DSC event 4 `KEY_LEFT` and from DSC 50 until a bridge is proven.

## 3. Phase into actual handling — generic PROVEN, Fn3 UNKNOWN

- New edge: receive-success helper `0x14558f0` (sole caller `0x1457608`) searches ctx code in forwarding table `0xea3940` (stride 8, code at entry+2); on match, if phase ctx+8 == 0 it sets bit7 of entry id (entry+0) and sends id via `0x1532918 -> 0xcd03bc`. Code 32 `KEY_FUNCTION` is present (id `0x13c`, entry `0xea3ad0`). Code 50 `KEY_FUNCTION3` is **absent in 192 entries scanned** `0xea3940..0xea3f40` (terminator not reached, so absence is bounded, not exhaustive).
- Generic phase consumers proven: post-receive handler `0x1457f2c` phase!=0 skips codes 2-5 table (`0x1458040..60`); `0x14d73a8` requires code 6 + phase `0x800`; `0x14d720c` code 7 + phase 0; `0x1455a20` codes 1/7/12 phase gates. None is Fn3-specific.
- A/B event-4 handlers: A dispatcher site `0x13d5630`, B entry `0x13d6c84`, B site `0x13d6e7c`; both `mov r0,#4; BL 0x1477d28` after helper `0x145ddf8`. B entry gate: ctx code 51-59 suppresses dispatch; classifier `0x147547c(ctx halfword)==21` selects alternate path. No `ldrh ctx+8` and no `cmp #32/#50` in scanned A `0x13d5000..5800` / B `0x13d6c84..6f40` ranges. Direct base->load ctx->`cmp #50` within 80B: 0 hits (sub/register/classifier/table/indirect not excluded). Earlier cmp-32 hits were a byte at `0x112f560`, false positives, discarded.

## 4. Missing edge + strongest alternative

Missing: one specific producer/invocation edge from DSC `KEY_FUNCTION3=50` (or its phase at ctx+8) into A/B event-4 handlers, with phase (ON/BREAK/REPEAT) and execution/claim context. Claim/owner, press/release/repeat for Fn3, and stock-action suppression remain UNKNOWN.

Strongest contrasting alternative: Fn3 is normalized/translated elsewhere to logical selector 4 before A/B; A/B consume logical selector + current-event gate (51-59) + classifier, not raw DSC code or phase directly. The forwarding table carrying code 32 but not 50 (bounded scan) is consistent with Fn3 taking a different normalization path than generic function key handling.

## Limitations / baselines

- Bounded aligned ARM BL/literal/pattern scans only; conditional/Thumb/BLX/tail/indirect/table/task/interrupt paths not excluded. Diagnostic labels are not functional semantics. No guessed identities/RAM.
- Unchanged baselines verified: scene.c `b99c69b7...`, scene.h `6d5aff40...`, lease helper `13bc03b4...`, 107 pack `3a6fba4b...`, STATUS.md `41346751...` (full hashes in evidence run); pinned upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, status clean.
- Only job-local `probe.py`, `probe2.py`, evidence TSV, and this result were written. No project/upstream edits, installs, VM/device/SD/flash/boot files/hardware/payload/external contact.
- Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes. Awaiting lead review; no self-approval.
