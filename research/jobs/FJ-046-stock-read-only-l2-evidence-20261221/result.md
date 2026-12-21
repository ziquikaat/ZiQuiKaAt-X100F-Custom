# FJ-046 — stock read-only L2 evidence assessment

Verdict: **`PARK_EXACT_READ_ONLY_EVIDENCE_REQUIRED`**

- Native read qualification: **NO**
- Normal-shooting observation: **NO**
- Acquisition proposal: **NOT SUPPORTED**
- Overall `NO_NVRAM: NOT_PROVEN`
- Hardware `NOT_RUN`; SD `NOT_READY`; deployment `BLOCKED`; `0/107` qualified
- Awaiting ChatGPT lead review; not self-approved.

## What is proven

Pinned FujiMod host source contains a bounded direct CPU-read mechanism. `operations::memory::read_range` delegates to `read_ranges`, chunks by caller-supplied `DebugMemoryLimits`, advertised packet size and host reply budget, and calls `Session::read_memory_many` (`crates/usb/src/operations/memory.rs:80-130`). Each `ReadMemory` encodes ff80 command `0x200001` function 2 with address/length parameters; `WriteMemory` is the separate function 3 (`crates/usb/src/ff80/commands/memory.rs:29-91`, `crates/usb/PROTOCOL.md:33`). On a non-proxy backend, `read_memory_many` issues those read commands sequentially through `Core::read_memory` (`crates/usb/src/ff80/session.rs:232-260,590-596`). That read subset encodes no write, upload, bulk remap, callback borrow or cache-maintenance command.

The host session lifecycle is also bounded in source: `Connection::open` claims the caller-selected USB interface and may set configuration/alternate setting, while sending no ff80, driver-detach or reset request (`crates/usb/src/connection.rs:224-226,372-386`). `begin_session` sends C0; `Session::close` sends C4 once and consumes the session; failure/cancellation/malformed replies fence the session without retry, reset, cleanup or service-mode transition (`crates/usb/src/ff80/session.rs:41-49,411-434,447-471,516-531`; `crates/usb/PROTOCOL.md:11-22`).

Exact identity facts are present but only partially integrated: `firmware.json` identifies `x100f-212`, version 2.12 and the update hash; `bulk.generated.json` identifies product `X100F` and internal version `1.68`; host selectors can read Product and InternalVersion. Those bulk facts/code checks qualify a diagnostic bulk source, not the direct CPU-read handler, readable map, limits or normal-mode availability.

## Why exact qualification fails

1. **No exact readable map.** The pinned `catalog/firmware/x100f/2.12/` directory contains only `bulk.generated.json`, `firmware.json`, `flash.generated.json`, `ui-scene-names.generated.json` and `ui-setting-names.generated.json`. There is no `state.generated.json`, `service-workflow.generated.json` or `memory-reservations.generated.json`. Catalog state regions are optional safely-readable regions, and camera-mount rejects a selected firmware with no readable memory map. No pinned region admits the L2 telemetry words `0x7f4f0..0x7f4f8`, and no address-view/cache semantics are established.
2. **No exact debug-memory limit.** The API contract says limits come from the selected firmware definition and the caller supplies them. Camera-mount CLI defaults of 256 read/write bytes are generic host defaults, not an `x100f-212` firmware definition.
3. **Debug service is a prerequisite, not created by the read path.** The USB library explicitly does not enable debug access or change service mode. Camera-mount requires the camera to already provide an available ff80 debug service and a selected firmware with readable memory facts.
4. **Generated progress is not backing evidence.** Exact progress marks `service-facts` as pass but `state-regions` as not-run. No exact service/debug backing artifact is present in the pinned catalog, so the generated pass cannot supply gate state, entry prerequisites, handler bounds or normal-mode availability.
5. **Known enablement paths mutate state or leave normal shooting.** `debug_mode::enter/leave` persist a debug byte through a borrowed callback/storage writer; service preparation leaves debug enabled in configuration RAM until restart; service-capture requires operator service-mode entry/reconnect, may enable a read-gate byte and leaves the volatile gate for battery removal. None is a no-write normal-shooting acquisition path, and no exact x100f service workflow artifact is present.
6. **Full camera-mount is excluded.** Its read-only memory abstraction depends on the missing readable map, and other mount paths can allocate/load a helper, borrow callbacks/publication, use bulk/E1 or a flash reader. That abstraction does not prove the complete session is mutation-free.
7. **Native side effects remain unknown.** Exact C0/C4 acknowledgment/side effects, `0x200001` function-2 bounds/fault behavior, address translation, cache coherence, concurrency and allocator perturbation are not pinned for stock X100F 2.12.

## L2 telemetry meaning and limits

Exact static evidence pins free-list root `0x7f4f0`, slot count `0x7f4f4`, allocator entry `0x581ec`, limit 512 and slot base `0x88000 + index*0x400`. The allocator uses the free-list first and increments count on the fresh-slot path when the free-list is empty. Therefore count is not live occupancy; at most, after confirming initialization/semantics, it is a fresh-slot high-water/next-index style value. The pinned evidence does not establish the initial value, release/unmap path, free-list node layout, live-occupancy derivation or atomic snapshot consistency.

Runtime mapping wrapper/dynamic forwarders exist and maximum live demand is unestablished. A future confirmed count above 492 could falsify a claim that slot 492 was never freshly allocated. Low samples cannot qualify exclusion, reservation, lifetime, rollback or recovery, and service/debug-mode samples would not establish normal-shooting demand.

## Decision

No source-only acquisition proposal is supported. Park until exact primary evidence supplies the service/debug artifact, readable map, debug-memory limits, native handler qualification, telemetry semantics and normal-operation receipt listed in `park-dependency.md`. Do not use another model, generated PASS, bulk transfer-buffer facts, mount abstraction, CLI defaults, reported boot or service-mode observation as substitutes.

FJ-045 remains `PARKED_PRIMARY_EVIDENCE_REQUIRED`; the 4 KiB kernel heap is not reopened; no C1-C7/pack alternative is proposed. No upstream import/build/execution, install, fetch, VM, SD/USB/camera contact, flash/NVRAM, payload/binary or publication occurred.
