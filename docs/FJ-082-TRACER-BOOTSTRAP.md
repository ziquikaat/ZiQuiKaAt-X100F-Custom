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
