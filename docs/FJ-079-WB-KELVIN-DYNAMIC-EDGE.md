# FJ-079 — Normal WB_KELVIN dynamic edge

Issue #42. Read-only existing-evidence analysis; no invocation/artifact/SD/
camera/self-merge. PR #41 mock correction submitted separately (8/8).

## Concrete existing route components

- Property `UI_SETP_WB_KELVIN = 0x1af`; conversion table `0x00e511a0`.
- Isolated stock setter dispatcher `0x00bb6ffc(prop,value,bank,slot)` and
  getter `0x00be2500` were bounded-audited in synthetic RAM. For bank0/slot7
  it updates active storage and previous-value mirror; getter readback matches.
- Colour route `0x00c0bbbc(mode)` converts active storage value to internal
  code and writes software shadow offset `0x3f`; synthetic audit found no
  external callback in that isolated route.
- UI wrapper `0x00b51098` is different: bank0 path calls backend read/write
  descriptors (`0x00cd42f0`/`0x00cd431c`) around active update. Therefore the
  ordinary UI wrapper cannot be assumed nonpersistent and is rejected as a
  temporary-preview route until its storage policy is proven harmless.
- FJ-077 proves downstream internal Kelvin semantics affect Live View/JPEG,
  not that isolated setter+route refreshes a running camera.

## Matrix

| Edge | Evidence | Status |
|---|---|---|
| Menu value/conversion | 31-row table, FJ-074/077 | PASS |
| Active storage setter/getter | synthetic exact slices | HOST PASS |
| Storage→shadow route | synthetic exact slice | HOST PASS |
| Ordinary UI wrapper persistence | backend read/write calls | REJECT/UNKNOWN |
| Running refresh/recalc trigger | no exact edge | UNKNOWN |
| Live View/JPEG after dynamic set | static swap only | UNKNOWN |
| C1–C7/NVRAM with isolated setter | no backend in isolated slice, runtime context unknown | UNKNOWN |
| Error/restore in native context | mock only | UNKNOWN |
| Fn3 claim/placement | unresolved | BLOCKED |

## Verdict

`COMPONENTS_IDENTIFIED / DYNAMIC_ROUTE_NOT_CLOSED / UI_WRAPPER_NOT_QUALIFIED`.
Smallest missing edge: exact running-context refresh/publication call that
normal Kelvin selection performs after active/shadow update, including its
persistence policy and readback/error semantics. Do not blind-invoke isolated
setter/route or propose hardware trial until that edge and runtime placement
are qualified.

## Provenance correction

Historical audit source `tools/x100f_property_dispatch_audit.py` pins stock
analysis image `0c7cd905…`, distinct from tested owner Full `bfbdda4c…`, and
uses synthetic Unicorn RAM with storage/diagnostic callbacks stubbed. Wrapper
test input `0x42` is outside valid Kelvin storage 0..30; backend descriptor
inspection does not prove actual flash/NVRAM writes. Read-only slice equality
owner Full vs FJ-056 baseline: setter dispatch, getter, wrapper, route and
Kelvin table ranges are byte-identical (hashes recorded in FJ-080 report).
That correspondence does not convert synthetic audit into runtime proof.
FJ-077 Live View/stock return are owner-reported; captured crossover was
lead-inspected from owner-labelled WebP; no EXIF/dynamic refresh proof.
