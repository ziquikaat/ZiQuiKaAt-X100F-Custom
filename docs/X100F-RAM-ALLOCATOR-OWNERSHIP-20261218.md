# X100F 2.12 RAM allocator ownership — 2026-12-18 (MSI)

Decision: **three discovered stock allocation routes rejected for the boot-loaded 107-recipe catalog; native integration remains blocked.** This is static evidence, not a camera result.

## Starting point
Owner approved boot-loaded immutable catalog; previous source implementation and 29 host-test groups per profile (full/compact-direct) remain unchanged. The exact pack is 10,288 B / 107 records. Prior C-only ARM/Thumb code+catalog+workspace lower bounds: 25,939 / 21,321 B, excluding native adapters and stack. Upstream XPan 19,456 B candidate gap is not owner-qualified. Exact X100F 2.12 catalog has no generated memory-reservations result or concrete body DRAM capacity from which to authorize an expansion. No other-model layout is substituted.

## Exact stock findings

1. **Dedicated stock pool**. Two malloc-string anchors lead to 0x298d2e0 and 0x296960c, which calls allocation wrapper 0xccce98 with handle at 0x2abf9fc, the requested size, an output pointer and timeout -1. The root is created at 0x2966fc4 via 0xcccd98(0,1,0x100000,0x216ee4c), with backing within stock BSS. 0x29677b0 calls destruction; 0x29677b8 invalidates root to -34. This is module-owned, with teardown and unbounded wait, not a boot-pinned owner. Do not borrow the 1 MiB range.
2. **Second stock pool**. 0x2a385d8 passes caller backing to 0xcccd98. The proven 0x29ebd14 call passes 0x600000 size and 0x38782000 base; a further stock call forwards caller arguments. This demonstrates stock ownership, not a free or safely mapped 6 MiB range. Exclude candidate 0x29eb370: body/CFG agrees locally but an unresolved computed transfer does not reach proposed call 0x29eb50c. No owner-qualified placement.
3. **Null-backing kernel route**. 0x4b89c stores caller size and base; at 0x4b8f0 compares base with zero, nonzero skips backing allocation, zero reaches call 0x4b900 -> 0x558bc. The latter calls 0x40d50 with descriptor 0x5cdb4, stack out-pointer, requested size and zero. The kernel initialization 0x5593c stores caller base at 0x5cdb0; 0x5596c calls allocator initializer 0x40f20(0x5cdb4,0x5b9ec,base,0x1000). Its stores at 0x40f4c/0x40f50/0x40f60 record base, aligned size, and size minus 8. Therefore the total backing of this kernel heap is **4,096 B**, before stock consumption/allocator overhead. The pack alone is 6,192 B larger. Reject this route without any call on target. All ten hash-validated initialized intervals were scanned for unconditional ARM BL: one caller to 0x5593c (0x58bd0), five to 0x558bc, six to 0x55918 and four to 0x40d50; this is not an exhaustive indirect or Thumb reference search.

Seven read-only Ghidra jobs yielded 23 focused CFG observations with body/reachability counts matching; only 22 are usable for the specific local claims above (one unresolved transfer excluded). Private normalized dataflow, script and log hashes are recorded in result.json; no proprietary bytes or backup is distributed. 27 prior tracked files copied and verified in checkpoint; no changes to standalone code, pack, upstream or stock artifacts.

## Next

Do not spend more time on the three rejected allocators, or reopen the unqualified runtime SD APIs. Resolve the exact X100F boot-loader ownership contract and a separate reserved span covering catalog/code/workspace, with lower-bound budget and additional native stack/adapters; require bounds, initialization/retention, exclusion from stock ownership and fail-closed unpublished state. Then native Fn3 preview/color/readback and true captured JPEG acceptance. No boot publisher, actual owner-pinned RAM, native hooks, camera run, SD/USB action, flash, VM, C-bank write, payload or other-model package in this step.

Evidence: docs/evidence/ram-allocator-ownership-20261218/result.json.
