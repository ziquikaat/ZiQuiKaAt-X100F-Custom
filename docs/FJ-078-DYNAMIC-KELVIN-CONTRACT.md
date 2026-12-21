# FJ-078 — Dynamic native Kelvin contract

Issue #40. Architecture/host-only; no artifact/build/SD/camera/self-merge.
FJ-077 is frozen: owner/lead-reported Live View + JPEG crossover and normal
stock return. This does not qualify 107 recipes or general persistence.

## Evidence boundary

- Recipe projection/pack preserves discrete Kelvin values; extended pack has
  107 records, capacity contract 255, unchanged identity.
- Native WB_KELVIN property `0x1af`, conversion table `0x00e511a0`, 31 rows.
- FJ-077 proves changing internal conversion data changes Live View/JPEG.
- Existing scene host logic models Fn3 preview/confirm/cancel and no C1–C7
  writes in mocks.
- Not closed: normal UI Kelvin selection → active-setting setter → refresh/
  recalculation → Live View/JPEG, readback, persistence/C1–C7 side effects,
  failure/rollback semantics, Fn3 exclusive claim and runtime placement.

Smallest missing native edge: one exact normal-selection dispatch record for
WB_KELVIN showing setter, refresh publication, persistence policy and
readback, without blind invocation or guessed address.

## One-field contract

Original active Kelvin is snapshotted. Select A (5000) previews through the
same native route as ordinary Kelvin selection; cancel reapplies original
and verifies readback. Select B (2500), confirm retains B for capture, then
explicit restore reapplies original. Other recipe fields, C1–C7 and flash/
NVRAM must remain untouched. Invalid Kelvin rejects before mutation. Apply,
refresh, readback or restore failure leaves session in explicit error state,
attempts original restore once, and blocks further selection pending review;
success is never inferred from setter return alone.

## Host mock

`research/fj078-dynamic-kelvin/test_dynamic_kelvin_contract.py`: 11/11 PASS
(cancel, confirm+restore, rejection, refresh/readback failure with error state and restore attempt,
restore; persistent-write mock list remains empty). Mock proof only.

## Readiness

`HOST_CONTRACT_READY / NATIVE_DYNAMIC_EDGE_MISSING / FN3_PLACEMENT_BLOCKED /
NO_DEVICE_ARTIFACT`. Next bounded action: trace only normal WB_KELVIN UI
dispatch to setter/refresh/persistence/readback in exact owner Full; propose
experiment only if that edge closes.
