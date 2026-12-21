# FJ-082 — Tracer bootstrap feasibility

Issue #47. Paper/read-only; no hook/artifact/SD/camera/emulator/self-merge.
Owner Full identity `bfbdda4c…4358`. Zaka/lead static call-site matches are
accepted as leads, not runtime event proof.

## New allocation anchors

Aligned ARM BL scan: `0x015d1c48` and `0x0160874c` each have **0 direct BL
callers** in owner Full. Bounded 256-byte slice hashes:
`6136ff1c…bb16`, `7f733c06…cd47`. Without immediate producer/consumer,
calling context, allocator identity, returned-object ownership, capacity,
lifetime, permissions, locking or failure semantics, neither anchor is a
qualified allocation lease. Indirect/table/Thumb reachability remains
UNKNOWN; do not infer allocator semantics from address alone.
`0x0010e000` has no ownership evidence; zero/mapping/census is not a lease.
Reject canary/hash writes and static fallback blocks.

## Bootstrap dependency matrix

| Requirement | Status |
|---|---|
| Owned executable/data RAM | MISSING |
| Non-circular bootstrap entry | MISSING |
| Stack headroom/context/reentry | UNKNOWN |
| Mapping/cache publication | UNKNOWN |
| One-site displaced semantics | NOT DESIGNED (placement first) |
| Bounded nonblocking log storage | MISSING |
| Independent output channel | MISSING; LED aggregate only, runtime call unqualified |
| Failure/rollback/recovery | UNKNOWN |
| Ordinary Kelvin event proof | FJ-081 dependency remains open |

First hook cannot install itself. No already-established positively owned
observation facility is available in current evidence; FJ-046 read-only
runtime path remains unqualified and emulator is owner-excluded.

## Decision

`TRACER_BOOTSTRAP_NOT_FEASIBLE_YET / ALLOCATION_OWNER_MISSING /
OUTPUT_CHANNEL_MISSING / NO_DEVICE_ARTIFACT`.
Exact dependency: primary exact-model allocation/bootstrap record proving an
owned executable/data lease plus safe entry and independent log export, or a
maintainer-supplied qualified observation facility. Stop; no generic repeat.
Preserve FJ-077, owner Full, 107/255.

## Lead correction — nearby candidates

Initial anchor-caller scan was the wrong focus: anchors are sites inside a
buffer-processing region, not necessarily function entries. Nearby direct BLs:
`0x015d1c20→0x00cca5a8`, `0x015d1c28→0x0161f8d4`,
`0x015d1c3c→0x00cca458`, `0x015d1c64→0x00cdee84`,
`0x015d1c7c/98→0x00cdef34`.

| Candidate | Direct BL callers | Bounded fan-out / prior evidence | Classification |
|---|---:|---|---|
| `0x00cca5a8` | 1045 | low helpers + `0x00cc9fc8`; prior FS audit: shared queue helper | queue/sync helper, not allocator proven |
| `0x0161f8d4` | 43 | one fan-out `0x00ccd8a8` in first 0x400 | wrapper, semantics UNKNOWN |
| `0x00cca458` | 149 | same low-helper family as cca5a8 | queue/sync helper candidate |
| `0x00cdee84` | 57 | paired wrapper to `0x00cdb528` | buffer/mapping wrapper candidate |
| `0x00cdef34` | 55 | paired wrapper to `0x00cdb528` | buffer/mapping wrapper candidate |

No candidate yet shows allocation size input → owned pointer output, free/
release pairing, capacity, lifetime, permissions or failure contract.
Therefore allocator remains UNKNOWN; tracer placement/bootstrap/output remain
blocked. Next evidence must be data-flow at these call sites (arguments,
return use, release pairing), not another caller census.

## FJ-083 — native event recorder candidate

Lead identified `0x00056fb0` as possible native event recorder: enable gate,
16-byte records, atomic index update and ring wrap (lead decompilation).
Muse bounded check on owner Full: 110 aligned ARM BL callers, concentrated
in `0x00cca1bc..` queue/helper family; 256-byte slice SHA-256
`f2f1129ad71e97c656a0d771a1fcd36a5d76a77a5113a7ae20034cbbaa1bac08`.
This supports a shared low-level event/log helper, but does not yet prove:
record schema/event IDs, whether Kelvin/colour events are recorded, enable
state in normal shooting, ring location/capacity/lifetime, reader/export
path, or safe observation without mutation. No device artifact.
Verdict: NATIVE_EVENT_RECORDER_CANDIDATE / EXPORT_PATH_UNKNOWN.
Next: one-hop data-flow from recorder globals to reader/export consumer and
event-ID producers near Kelvin route; stop if only crash/debug dump path.

### FJ-083 export-path bounded check

Lead components: init `0x56880`, record `0x56fb0`, copy `0x578fc`,
callback `0xc1d14c`, second buffer `0x04c85000` / 512000 B.
Muse direct-BL census: init 2 callers (`0x58bdc/e4`), record 110,
copy 0, callback 0 — copy/callback are indirect/table-registered candidates,
not dead code. Aligned literal `0x04c85000`: 0 hits (computed/registered
address likely); capacity literal 512000 has 2 aligned hits
(`0xf3ec60`, `0x18b355c`) without proven binding.
External export, enable condition, Kelvin producer and safe readback remain
UNKNOWN. Verdict: NATIVE_RECORDER_COMPONENTS_IDENTIFIED /
EXTERNAL_EXPORT_UNKNOWN / NO_DEVICE_ARTIFACT.

### Lead update — native log reader / command handler

Lead identified log reader `0x00c1dcdc` and command handler `0x014f3174`.
Reader mutates buffer state; another export path may involve camera storage.
Normal-shooting export remains unverified and may be debug/service only.
Do not use directly; no further address scanning. Remaining question:
normal-shooting usable export vs debug/service-only; if unresolved, close
this branch. No device artifact.


## Final lead adjudication — FJ-082/FJ-083 (supersedes interim classifications)

**Final verdict: NATIVE_RECORDER_AND_CONSUMERS_STATIC_PROVEN /
NORMAL_SHOOTING_READOUT_NOT_QUALIFIED / NO_DEVICE_ARTIFACT.**
Close this research track; reopen only with genuinely new exact-model
primary evidence of an ordinary-shooting observation route, qualified
context and permission, and event identity. No new broad scan.

### Exact image basis and allocation correction

Lead independently read owner Full (44,969,984 B, SHA-256
bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358)
and decoded bounded A32 bodies using LLVM, never executed firmware.
Muse's two anchor hashes cover [anchor, anchor+0x100) and matched.
The original incoming-call census is historical, not allocator evidence.

- 0x015D1C48 is a context-byte comparison inside 0x015D1C08.
  The return from 0x00CCA5A8 is narrowed to u8 and passed to 0x00CCA458
  with constant 12. 0x0161F8D4 supplies zero arguments to 0x00CCD8A8;
  its result is overwritten by the original caller. No allocation lease.
- 0x00CDEE84..0x00CDEECC and 0x00CDEF34..0x00CDEF7C are indexed
  u32 dimension table readers (0x00F3C164 and 0x00F3C86C respectively).
  Their scalar results are divided by four at the original sites.
  Neither exact body calls 0x00CDB528: the earlier fan-out claim crossed
  function boundaries and is withdrawn.
- 0x0160874C is an A32 byte load inside 0x016086B4. The function compares
  context fields and returns an existing table value (table 0x018BFB8C,
  stride 8, field +4), constant or zero. Not evidence of an allocator.
- No justified custom executable/data lease or bootstrap entry.

### Existing native recording and consuming dataflow

- 0x00056880 initializes native trace blocks via 0x000567E8. Third block
  base 0x0014C008; initialization sets capacity 8188, resets index and
  clears 8188 16-byte records at block+52. Native-owned, not free RAM.
- 0x00056FB0 gates and writes records with an atomic wrapping index.
  0x000570BC calls 0x00056988, which passes block/record pointers through
  a callback slot at 0x0007EB70. 0x00056968 registers callback
  0x00C1D14C at two exact direct sites (0x00C1D144 and 0x00C1D7CC).
- 0x00C1D14C copies records to the native 512000-byte secondary ring
  through 0x0119D4E4 and state 0x011BD540; 0x00C1D794 initializes the
  pointer at 0x04C85000 using MOVW/MOVT and clears the region.
  The callback is conditional on 0x00CBF9F8(247)==2 and other state.
  Selector meaning and normal-shooting activation remain unknown.
- 0x000578FC, 0x00057948 and 0x00057964 are native block-copy wrappers.
  Table entries at 0x019BFA34/44/54 use 16-byte stride; consumer loop
  at 0x0164E8F4..0x0164E9C0 dispatches callbacks via BLX and passes
  buffers to 0x00CC27D8. Its downstream storage-like provider chain is
  not established safe or nonpersistent. Excluded, not an export proposal.
- Secondary ring reader 0x00C1DCDC copies available bytes with wrap,
  advances the read offset, and clears state flags. It is a **stateful
  dequeue**, not read-only acquisition. Two direct call sites at
  0x014F3260/0x014F3328 lie inside 0x014F3174, which packages response
  metadata. Wrapper call 0x014F3AF8 connects it to a command path.
  External transport, caller context, ordinary-shooting permissions,
  and Kelvin/colour event identity were not established.
- No evidence supports describing either path as safe normal-shooting
  export. Do not claim service-only is proven either. Do not invoke
  initializers, register callbacks, override mode/selector, enable service
  or debug, call dequeue, or access the storage path.

### Owner-shareable status (Zaka A1–A10)

| Requested item | Boundary |
|---|---|
| A1 function/call disassembly | Exact static call relationships confirmed in owner Full; no ordinary selector-to-publication proof; raw disassembly not shared. |
| A2 patch inventory | Preserve FJ077 and exact owner Full provenance/delta records; no tracer patch exists. |
| A3 live translation registers | Not acquired; FJ046 read-only qualification missing. |
| A4 allocation | Rejected two supplied anchors as allocator evidence; no custom lease. Native recorder blocks are stock-owned. |
| A5 live framebuffer | Base/stride/format/ownership and captured live state not qualified. |
| A6 persistence calls | No qualified exhaustive exclusion or nonpersistent trace export. |
| A7 cores/concurrency | Atomic index is static evidence, not proof of core/context contract. |
| A8 emulator | Owner-excluded; no emulator work. |
| A9 concurrent XPan | Exact Full identity used; do not assume any unverified carrier/layout coexistence. |
| A10 shared artifacts | Owner-shareable high-level findings only; no raw firmware/bytes/live dumps. |

No new normal shooting evidence, no runtime qualification, no binary or SD
artifact. FJ081 remains a separate dependency; FJ046, L2/ownership,
publication/fail-stop, recovery and persistence exclusions unchanged.
FJ077 remains the owner-verified limited Kelvin colour proof. 107/255
host catalogue unchanged; 0/107 complete recipes qualified on camera.
