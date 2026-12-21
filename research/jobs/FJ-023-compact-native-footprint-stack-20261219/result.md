# FJ-023 result — compact native candidate footprint / stack budget

Compile-only original C, ephemeral scratch objects removed. No project/upstream
edit, firmware/native link for execution, entry/load address, payload, SD/USB/
device/flash/hardware/VM/install/contact. Hardware NOT_RUN; deployment BLOCKED;
awaiting lead review (not self-approved).

## Method / reproduction

- `run_fj023.py` (job-local) reproduces the FJ-005 ten-module candidate exactly:
  units `recipe_core, recipe_apply, recipe_compact, recipe_picker,
  recipe_arm_memory, recipe_scene, x100f_recipe_ram, x100f_recipe_projection,
  x100f_native_color_read, x100f_native_recipe_scene`; same 13 gc roots;
  Zig 0.15.2; flags `-target {arm,thumb}-freestanding-eabi -mcpu=cortex_a7
  [-marm] -mfloat-abi=soft -std=c11 -Oz -Wall -Wextra -Werror -ffreestanding
  -fno-builtin -ffunction-sections -fdata-sections -fstack-size-section
  -DZQP_COMPACT_DIRECT -DZQ_EXTENDED_FORMAT=1
  -DZQ_X100F_212_READ_ONLY_NATIVE=1 -DZQ_X100F_212_NATIVE_TRANSACTION=1
  -fno-unwind-tables -fno-asynchronous-unwind-tables`; `ld.lld -r -m armelf
  --gc-sections` with roots forced. ET_REL, entry 0, no program headers,
  pure ISA mapping ($a=83/$t=0 ARM, $a=0/$t=83 Thumb), root low bits pure.
- Variants differ only in `recipe_compact`: old = FJ-022 checkpoint original
  (`77569689...`), current = live fixed source (`e94bed97...`). The other nine
  unit objects are byte-identical between variants in both ISAs, so every delta
  below is attributable to the FJ-022 change alone.
- Old variant reproduces FJ-005 exactly (ARM text 18,820 / alloc 821 / reloc
  429; Thumb 11,580 / 821 / 416), validating flags/units/roots.
- Full per-unit/frame/edge data: `evidence.json`. Object container bytes are
  ELF metadata-inclusive and are **not** mapped bytes; text/alloc are section
  sums. Final mapped size additionally depends on alignment, section placement,
  veneers/interworking, relocation runtime and linker script — all UNKNOWN.

## Aggregate delta (current − old)

| Profile | Text old → current | Alloc non-exec | Relocations | Unresolved | Container |
|---|---|---|---|---|---|
| ARM | 18,820 → **18,876 (+56)** | 821 → 821 (0) | 429 → 429 | 0 | 60,312 → 60,368 (+56) |
| Thumb | 11,580 → **11,610 (+30)** | 821 → 821 (0) | 416 → 416 | 0 | 52,992 → 53,020 (+28) |

Alloc 821 B = 648 B `.ARM.exidx` cantunwind entries (81×8, despite
`-fno-unwind-tables`) + 173 B rodata tables; no BSS/data globals. Whether a
final stock-compatible link keeps or discards exidx is UNKNOWN; it is counted
here, not assumed away. Per-unit text sums before gc: ARM 20,460, Thumb 12,578
(gc removes 1,584 / 968). Current per-unit text (ARM/Thumb): core 2396/1458,
apply 1020/598, compact 1772/1128, picker 2944/1884, arm_memory 240/126,
scene 4240/2628, ram 948/606, projection 1844/1218, native_color_read
1132/634, native_recipe_scene 3924/2298. Per-unit undefined symbols all
resolve inside the bundle (0 unresolved); no runtime helper library beyond
the included `recipe_arm_memory` aeabi memcpy/memset/memclr unit.

Thumb saves 7,266 B text (−38.5%) vs ARM at identical alloc and near-identical
stack. ISA choice is **not** decidable from size: stock entry-point ISA,
interworking veneers, callback ABI, alignment and performance on the exact
X100F owner path are all UNKNOWN. Budget both until primary evidence exists.

## Stack (compiler `.stack_sizes` metadata, `-fstack-size-section`)

Frame = static per-function allocation (saved regs + locals + alignment) at
`-Oz`; inlined callees are folded into the caller frame. Call chains are
relocation-resolved internal edges only. Indirect provider/stock callbacks,
IRQ/scheduler frames, interworking veneers and stack mapping/alignment are
**excluded and UNKNOWN** — these sums are internal lower bounds for the named
paths, never worst-case stack. Max single frame ≠ worst-case stack. No cycles
in the resolved graph; every bundle function has a frame entry.

FJ-022 cost, isolated: `zq_compact_record` frame **32 → 136 B in both ISAs
(+104 = 96 B staged record + 8 B overhead/alignment)**. Its internal chain
(record → record_valid → fields_valid) grows 80 → 184 ARM, 72 → 176 Thumb.
The provider `read`/`check` callback frames beneath `read_exact` (32/24) are
dynamic and unmeasured. Preview chain bound grows 368 → 416 ARM, 376 → 416
Thumb (path composition changed with inlining; `refetch`+record now resolved).

Current internal chain bounds (ARM/Thumb frame sums):

| Path | ARM | Thumb | Dominant frames |
|---|---:|---:|---|
| fn3_request → zqs_fn3 → open_compact → compact_open → equal_files → read_exact | **1,752** | **1,736** | compact_open 1328/1320, equal_files 232, picker 112 |
| compact_open alone (→ equal_files → read_exact) | 1,592 | 1,576 | local second catalog |
| bind_scene → write_color → rollback → verify → snapshot → read_raw → sweep → get_byte | 1,136 | 1,096 | write_color 440/432 |
| zqs_ok → shooting → event → apply_record → valid | 680 | 656 | apply 264/256, ok 216 |
| zqs_move → event → apply | 560 | 536 | |
| zqs_quick / preview_current → stage → refetch → compact_record | 424 / 416 | 424 / 416 | stage 216, record 136 |
| zqram_init → validate → shape → valid | 384 | 368 | shape 288/280 |
| compact_record → valid | 184 | 176 | record 136 |

Worst resolved internal chain is unchanged by FJ-022 (1,752/1,736): it is
dominated by `zq_compact_open`'s local second catalog `zq_compact other`
(sizeof 1,300; frame 1,328/1,320), then `equal_files` two 96 B buffers (232)
and `scan` header+record buffers (176). FJ-022's +104 B sits on the
record/preview paths, well below the open path.

## Budget ledger (distinct allocations, no double count)

Sizes from compile probe (both ISAs): `zq_compact` 1,300, `zqp_picker` 712,
`zqs_scene` 2,220 (already contains picker + catalog + baseline + candidate;
do not add those again), `zqp_screen` 660, `zqx100f_native_recipe_session` 88
(contains port), `zqram_view` 56, pack file 10,288 B exactly (107 records;
ZQ_RECORD 96, header 16, limit 255, cap 24,496).

| Item | ARM | Thumb | Notes |
|---|---:|---:|---|
| Text + alloc mapped (ET_REL sections) | 19,697 | 12,431 | alignment/veneers/reloc runtime UNKNOWN |
| 107 pack (distinct, boot-pinned) | 10,288 | 10,288 | not in object; owner pinning unproven |
| Scene context (incl. catalog/picker) | 2,220 | 2,220 | caller-owned |
| Native session + RAM view | 144 | 144 | caller-owned |
| **Subtotal** | **32,349** | **25,083** | lower bound only |
| + screen buffer if owner allocates | 33,009 | 25,743 | renderer ownership UNKNOWN |
| + internal stack bound (open path) | 34,761 | 27,479 | excl. callbacks/IRQ/stock |
| Legacy `zq_workspace` 49,004 | not counted | not counted | full-format path only; compact-direct does not need it — allocating both would dwarf the candidate |

UNKNOWN and unbudgeted: reserved-region owner/lifetime/permissions (FJ-002),
DDR capacity (FJ-003), loader/guard/fail-stop (FJ-008/FJ-020), backup/restore
(FJ-009/FJ-019), callback/stock/IRQ frames, framebuffer/UI rendering, MMU
page/alignment rounding, cache maintenance. XPan L2 gap and font/language
stock spans are exclusions, not free RAM (FJ-001/FJ-021). Nothing here is a
placement claim.

## One high-impact opportunity (numbers-justified, not done here)

`zq_compact_open`'s second catalog is 76% of the worst internal stack bound.
Two host-testable restructures, neither weakening validation/lease/rollback:
(a) caller-owned scratch catalog — stack bound drops ~1,300 B (→ ~452 ARM)
for an explicit +1,300 B distinct workspace (total RAM ~unchanged, ownership
explicit); or (b) two-pass open — validate both slots' header/CRC/generation
without storing the second index, then rescan only the chosen slot into the
caller's catalog under the same lease checks — eliminating the second catalog
entirely at the cost of one extra bounded read/CRC pass over ≤10,288 B and
more intricate failure semantics. Either needs its own approved job with
before/after fixtures (107/255, conflict/generation/lease-loss cases) and
re-measurement by this script. FJ-022's +104 B record frame needs no
optimization; it is the price of fail-closed publication and is not on the
worst path.

If the lead prefers to stop the compile/static loop instead: the blocking
primary evidence remains an exact `x100f-212` reservation/owner/stack-mapping
artifact (address/size/lifetime/permissions/callback ABI) plus qualified
backup/restore and loader fail-stop. No further size audit will substitute.

## Preservation

Protected hashes unchanged before/after (compact C/H, STATUS `a90e5bca...`,
107 pack `3a6fba4b...` 10,288 B, native scene C/H, lease lifecycle, projection
C/H; full values in `evidence.json`). Upstream `d2310b0f...` clean. Only
`result.md`, `run_fj023.py`, `evidence.json` written in this job; all objects
were in a temporary directory and removed. No deployable file produced.

Hardware NOT_RUN; deployment BLOCKED. Awaiting lead review.
