# FJ-031 — Native STILLCOLOR shadow-to-ISP edge

## Verdict

**UNKNOWN / PARK** for a downstream ISP or still/JPEG data edge.

One bounded read-only/static pass proved the exact STILLCOLOR setter destination, all exact direct reads of shadow byte `0x112f5b9` found by the bounded materialization/alias scan, their immediate consumers, and a whole-bank copy that includes the byte. It did **not** prove that the value, a transformed value, or the copied bank reaches the known FJ-029 ISP builder/shadow/downstream chain or a distinct still/JPEG route.

No self-approval. Hardware **NOT_RUN**. Deployment **BLOCKED**. Await ChatGPT lead review.

## Exact image identity

- Private exact X100F 2.12 analysis image on MSI: 44,969,984 bytes.
- SHA256: `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`.
- Private stock bytes were not copied into this result or distributed.

## Proven identity and setter destination

- Catalog property `0x1ed` is `STILLCOLOR` / `UI_SETP_STILLCOLOR` in the existing exact-model artifacts.
- Policy route `0xc15608` materializes `0x1ed` at `0xc15614` and calls lower setter `0xbf1e34` at `0xc15698`.
- Lower setter `0xbf1e34`:
  - `0xbf1e60`: `ldrb r0, [0x112f560, #0x59]`, byte width 1; compares the current shadow byte with the input.
  - On change and diagnostic gates, it calls conversion helper `0xb5a270` for old/new values and a logging path. `0xb5a270` is not a getter and does not write the shadow byte.
  - `0xbf1ecc`: `strb input, [0x112f560, #0x59]`, byte width 1.
- Therefore the exact software-shadow destination is `0x112f560 + 0x59 = 0x112f5b9`.

## Exact direct read side

The consolidated probe scanned exact MOVW/MOVT materializations of `0x112f560` with bounded register-alias tracking. It found exactly six exact overlapping accesses: the setter read/write above and four downstream reads. No exact halfword overlap was found in that bounded scan.

### 1. Serializer / indexed byte append — proven, not ISP

- Function `0x1479bc4` reads `+0x59` at `0x1479bdc` and again at `0x1479c10`, both `ldrb`, width 1.
- First read: `0xb524e8(0x1ed, shadow_byte, 3, 4)`. This wrapper calls conversion `0xbebe64` and returns a flag-like result.
- If nonzero, second read: `0xb524d8(0x1ed, shadow_byte, 3, 4)`, then the converted byte is passed to `0x147915c(caller_object, converted_byte)`.
- `0x147915c` appends the byte into an indexed buffer and increments the caller object's counter.
- Callers of `0x1479bc4` are `0x1487c80` and `0x1489614`, in settings-serialization-like contexts.
- Classification: **software serialization/settings snapshot**, not proven ISP input, MMIO, Live View, capture, or JPEG consumption.

### 2. Native property storage — proven, not ISP

- At `0x14c1e44`: `ldrb r1, [0x112f560, #0x59]`.
- Converted by `0xb524d8(0x1ed, shadow_byte, 3, 1)` at `0x14c1e50`.
- Stored through `0xb51098(0x1ed, converted_value, 0)` at `0x14c1e60`; wrapper target `0xbe2490` forwards to native property storage helper `0xbb6ffc`.
- Classification: **native settings/property storage**, not proven ISP input or still/JPEG consumption.

### 3. Getter return used as predicate — proven boundary, downstream unknown

- At `0x14c6abc`: `ldrb r1, [0x112f560, #0x59]`.
- Converted by `0xb524d8(0x1ed, shadow_byte, 3, 0)` at `0x14c6ac8`.
- Result is stored to local `[r11, #-40]` at `0x14c6acc`, reloaded at `0x14c830c`, and returned by getter switch `0x14c448c`.
- The getter has 30 direct BL callers. At every direct caller, the next instruction is `cmp r0, #0` (`0xe3500000`); no direct caller in this bounded pass consumes the returned STILLCOLOR value as data into the known ISP chain.
- Classification: **converted value returned to a predicate/validity boundary**. Any later data use beyond that predicate is **UNKNOWN**.

### 4. Whole-bank copy — proven copy, destination consumption unknown

- Bank-copy switch `0xc03650`:
  - Mode 0: copies `0x112f560 -> 0x112fa84` at `0xc03678`.
  - Mode 1: copies `0x112fa84 -> 0x112f560` at `0xc036a0`.
- Helper `0xbecfe4` sets length `0x524` at `0xbecfec` and calls memcpy-like `0xcce3c0`; therefore the copy includes offset `+0x59`.
- The only literal materializations of destination base `0x112fa84` found are the two bank-copy arguments at `0xc0366c` and `0xc0369c`.
- No exact read of `0x112fa84 + 0x59` was found in the bounded destination-alias scan.
- Classification: **copied software-shadow bank**, not proven ISP input. Destination consumption remains **UNKNOWN**.

## ISP / MMIO / still-JPEG classification

- Native settings storage: **PROVEN** via `0xb51098` path.
- Software shadow: **PROVEN** at `0x112f5b9`, plus copied bank byte at `0x112fa84 + 0x59`.
- ISP input: **UNKNOWN**. No direct BL from the exact-consumer regions to known FJ-029 entries (`0x1658110`, `0x1658640`, `0x14d7860`, `0x14deaf0`, `0x14e1388`, `0x14d859c`, `0x152fba8`, `0x14d85bc`, `0x152fd70`, `0x165971c`) was found.
- MMIO attempt: **UNKNOWN / not observed** in the bounded exact-consumer pass.
- Live View vs capture: **UNKNOWN**; no downstream image route was proven, so no distinction can be made.
- Still/JPEG consumption: **UNKNOWN**.

## Missing boundary

The single missing boundary is a concrete data-flow edge from one of these proven endpoints into an image consumer:

1. getter return from `0x14c448c` beyond the direct `cmp r0,#0` predicate use;
2. copied bank byte `0x112fa84 + 0x59` through a non-literal alias/pointer; or
3. native property storage written by `0xb51098(0x1ed, ...)` into the known ISP builder/shadow/downstream chain or a distinct still/JPEG route.

Without a new concrete edge/artifact, stop and park this branch. Do not infer reachability from matching numeric values, labels, or the existence of the bank copy.

## Scope and preservation

- Job-local analysis only. No production/source/upstream/pack changes.
- No VM/emulator, payload, SD, USB, camera, firmware, flash, NVRAM, C1–C7, installation, or external contact.
- Protected hashes verified by `probe.py`:
  - `local-vault/host-extended-107.zqf`: `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`
  - `standalone/recipe_compact.c`: `be3e7444484fbe2e7a74e528d1dc089f86cf0c2a751eb1ce6771d85bbda4bd6a`
  - `standalone/recipe_compact.h`: `83d96428a062f545fda9020998bf49aa5db57b04de878134fef7b91a8e54b7a4`
  - `docs/STATUS.md`: `25498fc67e755cb21599289f82a5b44a7304e20113380b92c92b9109f4fc54b8`
- Upstream FujiMod HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, status clean.
- 0/107 recipes physically qualified. Hardware **NOT_RUN**. Deployment **BLOCKED**.

## Deliverables

- `result.md` — this report.
- `evidence.tsv` — concise evidence table generated by `probe.py`.
- `probe.py` — reproducible bounded read-only probe; writes `evidence.tsv` and `probe-output.txt`.
- `probe-output.txt` — probe output with anchors, exact accesses, caller classification, protected hashes, upstream state.
- `verify.py` / `verify.txt` — verification manifest.
- Exploratory bounded probes retained in job folder: `probe1.py`–`probe5.py` and outputs.
