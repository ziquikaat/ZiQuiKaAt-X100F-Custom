# FJ-041 result — minimal BASE-only six-ISP derivative

Verdict: `MINIMAL_BASE_SIX_ISP_SOURCE_READY` for the source derivative only.
Synthetic emission: `PARTIAL / NOT_PROVEN` because the one-shot guard stopped
generation before the engine was generated. Overall `NO_NVRAM: NOT_PROVEN`.
Hardware `NOT_RUN`; SD `NOT_READY`; deployment `BLOCKED`; `0/107` recipes
hardware-qualified. Awaiting ChatGPT lead review; not self-approved.

## Derivative

- `source-base-only/xpan_base_six_isp.py`: 15,608 bytes, SHA256
  `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc`.
- Exact XPan commit `c2c7eccc37d99e5ae51885f0a03499eb556bff02`; FJ-039
  candidate and pinned source hashes verified. GPL-2.0-only LICENSE and
  provenance retained; unified diff is `source.diff`.
- Retained exact curve helper and six ISP hooks. Removed string/menu builders,
  GetString, 4:3 JPEG/OVF, aspect/menu installs, Micro tail-hook installs,
  configurable feature/install inputs, and all QoL/persistence edges already
  absent from FJ-039. No complete builder/CLI; encoders remain `None` on disk.
- Micro Stage-1 is only the previously studied eventual carrier; no carrier,
  boot image, or install was created.

## Static entry and selector

- Contract is one 256-byte entry / 260-byte table footprint: BASE selector 7,
  PROVIA film id 0, flags `0x001f`, identity matrix/chroma, bounds
  64/128/192/230, five slope-0/gain-1023 bands, reserved zero, three identity
  28-point curves, name `BASE TEST`. See `base-entry-contract.tsv`.
- Geometry follows pinned `pack_entry_256`; derivative validates shape/range
  instead of masking/truncating. Entry validation negatives passed in host
  rehearsal.
- Selector source checks context film, active BASE slot, and count exactly 1
  before reading any entry byte; then checks entry slot/film/flags/reserved
  before returning the entry. Every mismatch returns zero to the original
  hook stock miss/resume path. Host selector-model tests cover C1-C7, invalid
  slots, count 0/>1, wrong film, and malformed entry header. This is
  host/static evidence, not address ownership or hardware behavior.

## Guard outcome

- Rehearsal PASS: 104 checks, derivative engine calls 0, derivative pack
  calls 0, marker absent. This included exact pins, source AST/forbidden
  surface, pure encoders, encoder known answers/bounds, independent decoder
  known answers, entry validation, selector host model, and negative
  fragment/plan/source fixtures through the same validators.
- The one-shot marker was then consumed. During the first restricted
  in-memory pack call, Python attempted a lazy `encodings` import for the
  UTF-16LE name encoding; the predeclared restricted guard denied the import.
  Generation stopped before engine or install-plan generation. No entry,
  engine, or plan bytes were retained.
- Per the predeclared rule, there was no guard weakening and no second
  generation attempt. Therefore code size, label/branch/literal closure, and
  six-only emitted plan are not qualified by this job, despite source-level
  emit-word counts (selector 29, copy helper 14, six hooks 114).

## Preservation and limits

Candidate, pinned XPan, 107 pack, production compact source/STATUS, FJ-035
quarantined artifacts, and FujiMod/FujiHack HEAD were unchanged in final
checks. No binary/object/payload/SD boot/firmware copy/code-byte file, native
execution, VM/emulator, SD/camera/USB/flash/NVRAM, install, fetch/posting, or
production/upstream modification occurred.

This does not prove whole-firmware NO_NVRAM, stock persistence exclusion,
loader fail-stop, RAM ownership/lifetime, backup/recovery, native recipe
application, Fn3, ISP publication to real preview/JPEG, bootability, or
hardware safety. FJ-008/019/020/038 remain independent gates; preview/JPEG
actual `NOT_RUN`. No 107 LUT packing or dynamic selection was opened.
