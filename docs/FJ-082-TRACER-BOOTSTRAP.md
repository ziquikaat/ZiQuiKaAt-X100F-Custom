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
