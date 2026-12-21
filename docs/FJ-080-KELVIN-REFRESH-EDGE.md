# FJ-080 — Running Kelvin refresh publication edge

Issue #44. Read-only, one bounded edge; no invocation/artifact/SD/camera.

## Identity/correspondence

Owner Full `bfbdda4c…4358`; FJ-056 baseline `d3fd3cf9…20b5`; historical
audit stock-analysis image `0c7cd905…ae5` is distinct. Relevant owner/baseline
slices byte-identical: setter dispatch SHA `2a2c64a5…12b5`, getter
`8c6d4d42…4600`, wrapper `7037a724…5440`, route `87132806…4d3f`, table
`adf44b2a…dade`. Synthetic audit provenance remains synthetic/stubbed.

## Direct-caller bound

Aligned ARM BL scan of owner Full (indirect/Thumb/table calls not closed):
- route `0x00c0bbbc`: exactly 2 direct callers, `0x00c182a4`, `0x014b8af0`.
- setter `0x00bb6ffc`: 16 direct callers incl wrapper `0x00b510b0`.
- getter `0x00be2500`: 18 direct callers incl wrapper `0x00b510e0`.
- wrapper `0x00b51098`: 1346 direct callers (generic property route).
Second route caller lies inside/near previously identified
`APPLY_CUSTOM_ISP 0x014b8ac0` region, which reapplies current native property
state and takes no recipe argument. This is a concrete consumer candidate,
not proof ordinary Kelvin selection invokes it, nor Live View vs JPEG split,
synchronous/deferred timing, persistence, readback or failure semantics.
First caller context/producer and event ordering remain UNKNOWN within the
one-edge bound; do not chase unrelated references.

## Decision

(B) `REFRESH_PUBLICATION_NOT_CLOSED / NO_DEVICE_ARTIFACT`.
Smallest missing artifact/edge: exact ordinary valid Kelvin selection event
record tying wrapper/active update to one route/APPLY consumer and refresh
publication, with persistence/C1–C7 and error/restore semantics. Alternative
evidence source: primary exact-model UI dispatch record or qualified
read-only runtime observation; neither currently available. Stop tracing.
