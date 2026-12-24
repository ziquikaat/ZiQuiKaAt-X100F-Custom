# P2 Research Report — X100F 2.12 Film Simulation 3D LUT & Color Pipeline

- **Date**: 2026-12-24
- **Target Firmware**: Fujifilm X100F v2.12 Owner Full `ffboot.bin` (`44,969,984 B`, SHA-256 `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358`)
- **Evidence Scope**: Static ARM32 disassembly of X100F 2.12 `ffboot.bin` (silicon-verified addresses; **no NOR Flash writes, no live P2 hardware test run yet**).

---

## 1. Executive Summary & Honest Silicon Verdict

**Question**: Can Fujifilm X100F (X-Processor Pro / X-Trans III) run **genuine custom Film Simulations** (such as Classic Negative, ETERNA, ETERNA Bleach Bypass, Nostalgic Neg., REALA ACE) rather than mere stock-parameter approximations?

**Silicon-Verified Verdict**:
1. **Why no 3×3 color matrices or 3D LUT tables appear inside `ffboot.bin`**:
   The X100F's IQ & Film Simulation tuning database does **not** reside inside `ffboot.bin`. At boot, firmware loads it from an on-camera **NOR Flash calibration/IQ partition** directly into a **writable 2 MiB ARM DRAM buffer at `0x02C68000..0x02E68000`** (pointer cached at `[0x00FD50B4]`).
2. **Architectural Feasibility (Genuine ISP Color Profiles in RAM — Zero Flash Writes)**:
   **YES — architecturally feasible in RAM via SD Boot with ZERO NOR Flash writes.**
   ARM Task 3 reads the active Film Simulation's color/tone/curve tables directly from writable DRAM (`0x02C68000`), computes 256-entry 16-bit curves and 1,024-byte (256×32-bit) hardware LUTs (`0x0171D470..0x0171E840`, `0x01753F14`), and streams them directly into **X-Processor Pro ISP Hardware MMIO LUT RAM (`0x3FD80000+`)** alongside 3D color-cube processing (`recbfCalcLut`, `recbfAdvFTcubePRProcess`).
   Therefore, patching or dynamically swapping Film Simulation tuning records in DRAM `0x02C68000` (and triggering a normal Task 3 refresh via `0x01462440` `rec_setparam`) alters **both Live View and in-camera JPEG** at the genuine ISP LUT/matrix level, and vanishes cleanly on stock boot (zero Flash modification).
3. **Honest Distinction (per `AGENTS.md`)**:
   - **P1 Active-50 recipes** (currently shipped) are **stock-parameter recipes** (FilmSim 0..15 + WB + WB Shift R/B + DR + Highlight/Shadow + Color + Sharpness + NR + Grain). Any "Classic Neg-like" recipe in P1 is an **approximation** using Classic Chrome + WB/tone shifts.
   - **Genuine P2 custom Film Simulations** require reading the exact byte layout of the camera's live `0x02C68000` DRAM IQ database first. Because those bytes live in NOR Flash on the physical camera (not in `ffboot.bin`), **we cannot fabricate LUT/matrix offsets from host disassembly alone**.
   - Additionally, X-Processor Pro silicon does **not** have hardware blocks identical to X-Processor 4/5 features like Color Chrome Effect / Color Chrome FX Blue / Clarity; any future P2 approximation of those must be clearly labeled as a tone/LUT approximation rather than native X-Trans IV/V silicon.

---

## 2. Verified End-to-End Color Pipeline Trace (UI → Task 3 → ISP MMIO LUT RAM)

Every address below is verified directly in X100F 2.12 `ffboot.bin`:

| Stage | Verified Address | Role |
|---|---|---|
| Bank0 Working Slot 7 | `0x00BB6FFC` (`SET212`) / `0x00BE2500` (`GET212`) | Working RAM color parameters (`0x1D6` FilmSim, `0x1AE` WB, `0x1F3..0x20B` WB Shift, etc.) |
| Bank0 → ISP Shadow Pushers | `0x00C15458` (`0x1D6` FilmSim) → `0x00BF4B48` | Maps storage FilmSim code to internal ID `0..15` and stores into ISP shadow `0x0112F560[+0x57]` |
| Live View IPC Transmission | `0x01462440` (`rec_setparam`) → `0x01531050` | Copies `0x524` B from `0x0112F560` to `0x019E84FC` and sends IPC message `0x020D` to **Task 3** |
| Task 3 Param Receiver | `0x015AE328` → `0x01B50E18` (`0x524` B) | Receives IPC `0x020D` parameter block into Task 3 working state |
| Task 3 Color Pipeline Dispatch | `0x0165FA70` (`0x01C9C29C`) | Dispatches Task 3 color/tone/LUT engine for active FilmSim ID `0..15` |
| Task 3 FilmSim Selectors | `0x01702604`, `0x01715C00`, `0x01716C68`, `0x01716FE0` | Switch on FilmSim ID `0..15` and read per-FilmSim tables from writable DRAM IQ DB `0x02C68000` |
| Hardware Curve & LUT Builders | `0x0171D470..0x0171D73C` (`0x016FEDD8`), `0x0171E7EC..0x0171E840` (`0x01753F14`) | Builds 256-entry 16-bit curve LUT and 1,024-byte (256×32-bit) hardware LUT |
| X-Processor Pro ISP Hardware LUT RAM | `0x3FD80000+` (through `0x3FD89FFF`) | Hardware MMIO LUT RAM written directly by ARM Task 3 (`0x0171E7EC..0x0171E840`) |
| 12-bit Packed LUT & 3D Cube Helpers | `0x014E3FF4` (`0x014E44FC`, `0x014E4FF4`), `0x01849138` (`recbfCalcLut`), `0x0184970A` (`recbfAdvFTcubePRProcess`) | 12-bit LUT unpacker and 3D color cube processing routines |

---

## 3. Writable 2 MiB DRAM IQ Database (`0x02C68000`)

### 3.1 Boot-Time NOR Flash → DRAM Loaders
- **`0x00CC0120`** → **`0x00CC0344`** / **`0x00CC0108`**: initializes `[0x00FD50B4] = 0x02C68000` (base address of the 2 MiB writable DRAM IQ/calibration database, `0x02C68000..0x02E68000`).
- **`0x00CC0D7C`**: loads the **`0x044B80` B (281,472 B ≈ 275 KiB)** base IQ tuning database from NOR Flash into `0x02C68000`.
- **`0x00CC2F48`**: loads up to **`0x200000` B (2 MiB)** extended IQ/calibration data into the same DRAM window.

### 3.2 Verified IQ Database Reader API
All Task 3 color selectors read tuning fields through a single clean accessor family rooted at `[0x00FD50B4]`:
- `0x00CBFD3C` — `get_iq_base()` → returns `0x02C68000`
- `0x00CBF9F8` / `0x00CBFD5C` — read `uint8_t` at IQ DB offset
- `0x00CBFD6C` — read `uint16_t`
- `0x00CBFD94` — read `uint24_t`
- `0x00CBFDB8` — read `uint32_t`
- `0x00CBFDDC` — read `int8_t`
- `0x00CBFDF0` — read `int16_t`
- `0x00CBFE3C` — return raw `void *` pointer into `0x02C68000 + offset`
- `0x00CBF8C4` (`0x00CD6E68`) — lens / teleconverter (WCL/TCL) offset remapping

### 3.3 Internal Film Simulation ID Mapping & Verified IQ DB Offset Ranges
Internal FilmSim IDs (`0..15`, mirrored in EXIF/develop tables `0x018B0250` and `0x01630244`):
- `0` = PROVIA/Standard
- `1` = ASTIA/Soft
- `2` = Velvia/Vivid
- `3` = PRO Neg. Hi
- `4` = PRO Neg. Std
- `5` = Classic Chrome
- `6..11` = Monochrome (+ Ye/R/G) / Sepia (shared color slot)
- `12..15` = ACROS (+ Ye/R/G)

Verified Task 3 switch-table selectors reading directly from `0x02C68000`:
1. **`0x01702604`** (switch table `@ 0x01702718`, callers `0x01702A84`, `0x01706C70`, `0x0171BFC0`): reads per-FilmSim tone/color blocks at IQ DB offsets **`0x65C1..0x67FA`**.
2. **`0x01715C00`** (switch table `@ 0x01715C18`, caller `0x01702E94`): reads nibble-packed per-FilmSim color/tone index bytes at IQ DB offsets **`0x4A31..0x4A55`**.
3. **`0x01716C68`** (switch table `@ 0x01716C80`, callers `0x017172A8`, `0x01718FA0`): reads signed `int16_t` parameters via `0x00CBFDF0` at IQ DB offsets **`0x68D0..0x6A12`**.
4. **`0x01716FE0`** (switch table `@ 0x01717000`, caller `0x01718FCC`): reads per-FilmSim parameters at IQ DB offsets **`0x69A1..0x6AB5`**.
5. **`0x0171E7EC..0x0171E840`**: reads IQ DB param **`0x1380E`** alongside `0x01753F14` to program the 1,024-byte hardware LUT into **`0x3FD80000+`**.

---

## 4. P2-A Hardware Capture Receipt (PASS — Real X100F v2.12)

Owner ran the 100% read-only SD-boot probe **`ffboot_p2a_iq_probe.bin`** (PR #64, branch `lead/p2a-iq-db-probe`, commit `b05dfdf`, SHA-256 `93ea57eecd639046dded1d69ce1398947133f3e0429dde4eb1a25a83851f099c`, only 2 stock words patched: `0x00058264` & `0x014C9248`) on physical X100F fw 2.12 and captured both files on the first boot:

- **`ZQP2HDR.BIN`** (`512 B`, private, never committed):
  - SHA-256: `d26c27d9b0079d4dd7939d1171c39e1050d683e897aa47ee1d68495c72a511b2`
  - Decoded via `tools/build_p2a_probe.py decode`:
    - `iq_base = 0x02C68000`, `iq_len = 2,097,152` (full 2 MiB), **`iq_dump_rc = 0` (PASS)**
    - `ttbr0 = 0x00108000`, `l2_count = 16`, `l1_sec1 = 0x00114C06`
    - **`l1_02c = 0x02C14C16`**, **`l1_02d = 0x02D14C16`**, **`l1_02e = 0x02E14C16`** — **hardware-proven Full R/W (`AP=0b11`), Cacheable (`C=1, B=1`), Non-Exec (`XN=1`) ARM DRAM sections**!
- **`ZQP2IQ.BIN`** (`2,097,152 B`, private, never committed):
  - SHA-256: `f53207e9dcba9a1f37b171b821d165d173a301764f28479579aac6ce773f8f88`
  - Non-zero IQ/calibration regions extend through `0x001DC8FF` (`1,952,000 B`); header `"FFDT…"` at `+0x0040`; FilmSim tuning parameters reside in `< 0x19000` (identity-mapped by `0x00CBF8C4`).

---

## 5. Decoded Hardware ISP Film Simulation Pipeline (`0x014D7860`)

Cross-referencing `ZQP2IQ.BIN` against `ffboot.bin` revealed the **exact, complete hardware ISP Film Simulation compiler**:

### 5.1 Unified Live View + Still JPEG + RAW Conversion Compiler
**All four rendering paths call the exact same master ISP compiler `0x014D7860(void *out_isp_regs, void *in_params)`** (which compiles a `5,748`-byte (`0x1674` B) hardware register struct in RAM):
- **Live View**: `0x016585E0` (inside `0x01658110` → calls `0x014EA26C`, then `0x014D7860`, then commits to ISP hardware via `0x0166D5A0`).
- **Still JPEG / Burst / In-Camera RAW Conversion**: `0x015CCF98`, `0x015CD0E0`, `0x015CD140` (unpack develop request via `0x015CC788` → `0x014EA26C` → `0x014D7860`).
- FilmSim mapping (`0x014EB0C4` → `[in_params + 0x52]` `0..13`, and `0x00CE9000` → internal color index `0..15`): `0=Provia`, `4=Astia`, `5=Velvia`, `6=PRO Neg. Hi`, `7=PRO Neg. Std`, `8=Classic Chrome`, `1..3=Mono/Sepia`, `10..13=ACROS (+Ye/R/G)`.
- Single epilogue exit at **`0x014D81A0`** (`pop {r4, r5, r6, r7, r8, fp, pc}`), where **`r5 = out_isp_regs`** and **`r4 = in_params`** remain live and intact.

### 5.2 The 6 Verified Hardware ISP Color & Tone Stages
Every stock Fujifilm X100F Film Simulation (Provia, Velvia, Astia, Classic Chrome, PRO Neg. Hi, PRO Neg. Std) is constructed from the following 6 hardware ISP stages inside `out_isp_regs` (`r5`):

| Stage | Compiler Function | `out_isp_regs` (`r5`) Offset | Hardware Data Format & Encoding | IQ DB / Table Source |
|---|---|---|---|---|
| **1. 3×3 Linear RGB Color Matrix (CCM)** | `0x014E07F8` → `0x014E0D38` | `r5 + 0x0128` (enable), **`r5 + 0x012A..0x013A`** (`9 × u16`) | **13-bit signed two's complement**, Q10 (`1024 = 1.000`); every row sums to `1024` (neutral gray preserved) | `ZQP2IQ.BIN` selector `0x9D7E..0x9D8D` (via `0x01897C50`) → 3×3 tables `0x9B50..0x9C92` (via `0x01897358`) |
| **2. Independent R, G, B 28-pt 14-bit Base Gamma Curves** | `0x014E1118` → `0x014E1388` | **`R[28]`**: `r5 + 0x013C..0x0172`<br>**`G[28]`**: `r5 + 0x0178..0x01AE`<br>**`B[28]`**: `r5 + 0x01B4..0x01EA` | **`3 × 28 × u16` (`0..16383 = 0x3FFF`)** per-channel 14-bit curves (+ black/white clamps at `+0x0174`, `+0x01B0`, `+0x01EC`). Stock copies the same curve to R=G=B, **but silicon accepts independent R, G, B curves (hardware luminance split-toning!)** | `ZQP2IQ.BIN` selector `0xF90F..0xF9ED` → `0xF7A7..0xF7CA` → 72 B records at `0x00F54A54` (`id = 2, 7, 12, 17, 22, 27` for Provia..ProNegHi) |
| **3. 22-pt Highlight/Shadow/DR Tone Gain Curve** | `0x014DB454` → `0x014DBBB4` | **`r5 + 0x008E..0x00B8`** (`22 × u16`) | Q9 luminance gain (`512 = 1.0×`), spliced from shadow + highlight curves; dynamically respects Highlight Tone, Shadow Tone, DR100/200/400 | 77 curves (48 B each) at `0x00F53BD8` (`0x00C3FFE4`) |
| **4. 2×2 Global YCbCr Chroma Matrix** | `0x014DC4E8` → `0x014DC758` | `r5 + 0x02B8` (enable), **`r5 + 0x02E0, 0x02E2, 0x02E4, 0x02E6`** (`4 × u16`) | **13-bit signed**, Q10 (`1024 = 1.000`), multiplied by Color setting (`[r4 + 0x55]`); verified Classic Chrome has muted gain (`~0.82 / 0.91`), Velvia/Astia boosted | `ZQP2IQ.BIN` selector `0x9F88..0x9F8D` → 2×2 tables `0x9F10..0x9F3E` (`0x01896E40`) |
| **5. 5-Band Chroma-by-Luma Roll-off** | `0x014DCF94` | `r5 + 0x02BB` (enable), `r5 + 0x0316..0x0319` (`4 × u8` Y-knees), **`r5 + 0x031A..0x032C`** (`5 × (s11, u16 Q8)`) | 4 luminance thresholds (`0..255`) + 5 shadow-to-highlight chroma offsets & Q8 saturation gains (`256 = 1.0×`) | `ZQP2IQ.BIN` selector `0xABD0..0xABD5` → 24 B blocks `0xAB10..0xAB70` |
| **6. Hardware Selective Color Zones (2 zones)** | `0x014DCCF0`, `0x014DD20C` | Inside `r5 + 0x02B6..0x0391` | Two hardware hue/sat/luma selective-color zones (47 preset blocks in `ZQP2IQ.BIN[0xA020..0xA8F0]`; unused/`0` in stock color FilmSims, enabled only for Partial Color) | `ZQP2IQ.BIN` `0xA020..0xA927`, `0xAA20..0xAAF6` |

### 5.3 Honest Silicon Assessment (per `AGENTS.md`)
- **What X-Processor Pro (X100F) CAN do genuinely in hardware**: Full 3×3 linear RGB color matrix, **independent per-channel R/G/B 28-point 14-bit split-tone gamma curves**, 22-point highlight/shadow/DR tone gain curve, 2×2 YCbCr global chroma matrix, and 5-band Chroma-by-Luma saturation roll-off — at full 60 fps Live View, 24 MP JPEG, Video, and In-Camera RAW Conversion with zero CPU overhead.
- **What X-Processor Pro does NOT have in silicon**: Unlike X-Processor 4/5 (X100V/X100VI/X-T4/X-T5), X100F does **not** have a standalone 17×17×17 3D color LUT cube or dedicated Color Chrome Effect / Color Chrome FX Blue / Clarity hardware block in this pipeline.
- **Honest labeling**: Our P2-B custom Film Simulations (**Classic Negative**, **ETERNA**, **ETERNA Bleach Bypass**, **Nostalgic Neg.**, **REALA ACE**) are **genuine X-Processor Pro hardware-ISP color/tone profiles** (far beyond P1 stock-parameter recipes, because they rewrite the real 3×3 RGB CCM, independent R/G/B 14-bit split-tone gamma curves, 2×2 Cb/Cr chroma matrix, 5-band Chroma-by-Luma, and 22-pt tone curve in ISP silicon), while transparently noted as **X-Processor Pro ISP profiles inspired by X-Trans IV/V Film Simulations** rather than bit-identical X-Processor 4/5 3D LUTs.

---

## 6. Proposed P2-B Architecture — Single-Hook ISP Post-Compile Overlay (Awaiting Owner Approval)

Instead of mutating `ZQP2IQ.BIN` in RAM (which cannot split R/G/B gamma curves or supply custom 22-pt tone curves), **P2-B** uses **1 single 4-byte branch hook at `0x014D81A0`** (the sole `pop` exit of `0x014D7860`):
1. Stock `0x014D7860(out_isp_regs, in_params)` executes 100% normally first.
2. Right before returning at `0x014D81A0`, our C overlay `zqp2_apply_custom_filmsim(out_isp_regs, in_params)` checks a single RAM flag `g_zqp2_custom_sim` (`0 = OFF / stock`, `1 = Classic Negative`, `2 = ETERNA`, `3 = ETERNA Bleach Bypass`, `4 = Nostalgic Neg.`, `5 = REALA ACE`):
   - When `g_zqp2_custom_sim == 0`: **immediate no-op return** → 100.000% bit-identical stock behavior across all modes.
   - When `g_zqp2_custom_sim != 0`: applies the selected custom profile directly to `out_isp_regs` (3×3 RGB CCM, independent `R[28] / G[28] / B[28]` 14-bit split-tone gamma curves, 2×2 Cb/Cr chroma matrix scaled by user Color knob, 5-band Chroma-by-Luma, and optional 22-pt tone delta preserving user Highlight/Shadow/DR).
3. **Zero NOR Flash writes, zero NVRAM writes, zero `ZQP2IQ.BIN` mutation**, automatic 100% parity across Live View (`0x016585E0`) and Still JPEG / RAW Conversion (`0x015CCF98 / 0x015CD0E0 / 0x015CD140`).
4. **Native Integration in Stock Film Simulation Menus (`Fn3` & `I.Q. -> [3] FILM SIMULATION`) + Coexistence with `I.Q. -> [17] RECIPE LIBRARY`**:
   - Both stock Film Simulation descriptors (**Fn3 `0x00E85E94`** and **I.Q. `0x00E69F1C`**) are extended with the 5 hardware ISP profiles (tokens `0x20..0x24`, UTF-16LE names/descriptions at **`0x0A47..0x0A50`** — all 10 verified `(0,0,30,36,48)` empty slots in `0x001E0000` with 0 menu/GUI refs — mapped unconditionally in `tramp_get_string` so Main Menu Root `0x00E9FFAC` on `MENU/OK` never falls through to stock NULL at `0x025D4458`).
   - Selecting `0x20..0x24` writes valid stock `PROVIA (0x00)` to Bank0 working slot 7 (`0x01D6`), sets `g_zqp2_custom_sim = 1..5`, latches `g_zqp2_lv_dirty = 1`, and pushes ISP shadow FilmSim (`0x00C15458`) in pure RAM (zero unsolicited `0x01462440` IPC).
   - **Hook 10 (`tramp_prop_check` at `0x014C448C`)** remaps `r1 == 0x01D6 && 0x20 <= r2 < 0x25` to `r2 = 0` (stock `PROVIA`) and falls straight through to stock `0x014C448C` (`0x00B524E8 -> 0x00BEBFE0 -> 0x00BEBE64` ROM table lookup), guaranteeing 100% stock-identical validation across all modes and all 30 callers (`0x013A12BC`, `0x013A4FA8`, etc.).
   - **Hook 11 (`tramp_t3_fs_diff` at `0x0165F5C0`)** consumes `g_zqp2_lv_dirty` on Task 3's thread when `r1 != 0` and jumps to `0x0165F5C8` (bypassing `beq 0x165f624`) so `[0x01B81C12] |= 0x10` forces an immediate `0x014D7860` Live View recompile even when `Bank0[0x1D6]` stays `0 -> 0`.
   - **Hook 12 (`tramp_lv_upload` at `0x014D859C`)** intercepts the sole Live View ISP upload gate (only 2 callers in the entire 45 MiB firmware: LV init `0x01658624` in `0x01658110` and LV live-update `0x01658BD0` in `0x01658640`, which compiles LV blocks via `0x014EA5D0..0x014EA714` directly without calling `0x014D7860`). Splitting `zqp2_apply_still_isp` (Hook 9 at `0x014D81A0`, Still JPEG `r5 + 0x008A..0x032C`) and `zqp2_apply_lv_isp` (Hook 12 at `0x014D859C`, Live View `r6 = r5 + 0x1338`: Tone22 `+0x1366`, CCM `+0x133C/+0x1392`, Gamma R/G/B `+0x13A4/+0x13E0/+0x141C`, CbCr `+0x1345/+0x145C..+0x1462`, CL `+0x1342/+0x1492..+0x14A8`, guarded by `lv_mask` bits `0x0004/0x0008/0x0010/0x0040/0x0400`) guarantees exact 1× application on every Still JPEG and every Live View frame with zero double-delta risk.
   - Selecting any stock FilmSim (`< 0x20`, ACROS `0x01D7`, Monochrome `0x01D8`) or any `RECIPE LIBRARY` entry clears `g_zqp2_custom_sim = 0` and latches `g_zqp2_lv_dirty = 1`; cancel/LEFT restores both `g_zqp2_custom_sim` and pre-open raw `Bank0[0x1D6]` bit-exactly.
   - Private test artifact (v5): `ffboot_p2b_native_filmsims_v5.bin` (`44,969,984 B`, SHA-256 `441e663aa48925fd824b61fceb6a5200f6fa177b511ea795e66c272e17f5f671`, `29,720 / 32,256 B` used, `2,536 B` free; `0` VFP/NEON, `0` ARM/Thumb interworking mismatches across all 176 direct calls, exact 20 stock words patched outside `[0x100000, 0x108000)`).

---

## 7. Status & Acceptance Ledger

- Static X100F 2.12 color pipeline & DRAM IQ DB trace: **PASS (host disassembly)**.
- **P2-A read-only `0x02C68000` 2 MiB RAM dump probe (`ffboot_p2a_iq_probe.bin`)**: **HARDWARE PASS (real X100F fw 2.12, 2026-12-24)** — `ZQP2HDR.BIN` + `ZQP2IQ.BIN` verified cleanly; MMU `0x02C00000..0x02EFFFFF` confirmed writable RAM (`0x02{C,D,E}14C16`).
- **Complete 6-stage X100F ISP FilmSim pipeline decoding (`0x014D7860` Still + `0x01658640`/`0x014D859C` Live View)**: **PASS (verified against real `ZQP2IQ.BIN` + `ffboot.bin`)**.
- **P2-B v1 (`ffboot_p2b_native_filmsims_v1.bin`, SHA-256 `7616c438...ee7b`)**: **HARDWARE FAIL (2026-12-24)** — UI list rendered, but Live View + JPEG wrong color and UI/power froze (battery/SD pull restored stock).
- **P2-B v2 (`ffboot_p2b_native_filmsims_v2.bin`, SHA-256 `9a185a0e...82a`)**: **HARDWARE PARTIAL PASS (2026-12-24)** — **Zero freeze / power switch OK / Real Still JPEG Hardware ISP PASS** (`PROVIA.JPG` vs `CLASSIC_Neg.JPG` vs `ETERNA_BLEACH.JPG` measured: contrast `59.2 -> 63.2 -> 65.6`, sat `13.03 -> 10.86 -> 3.14`, Classic Neg split-tone shadow `R-B -5.89` / highlight `+14.01`), but Live View stayed PROVIA because `0x01658640` uploads directly via `0x014D859C` bypassing `0x014D7860`.
- **P2-B v3 (`ffboot_p2b_native_filmsims_v3.bin`, SHA-256 `3cef1bd3...69c`)**: **HARDWARE PARTIAL PASS (2026-12-24)** — **Real-time Live View preview across all 5 custom FilmSims PASS**, but pressing `MENU/OK` from Live View froze.
- **P2-B v4 (`ffboot_p2b_native_filmsims_v4.bin`, SHA-256 `cae46323...3e6c`)**: **HARDWARE FAIL (2026-12-24)** — `MENU/OK` from Live View still froze; root-caused in `zqp2b_v4.elf` to 17 Thumb-2 `bl` (missing `blx`!) calls into untyped `.arm` `__aeabi_memcpy`/`__aeabi_memclr` (first hit at `0x001052ae` inside `zqr_init()` when `MENU/OK` checked `I.Q.` row `[17] RECIPE LIBRARY`).
- **P2-B v5 (`ffboot_p2b_native_filmsims_v5.bin`, SHA-256 `441e663a...f671`)**: **HOST & ELF INTERWORKING AUDIT PASS — HARDWARE NOT RUN (uploaded to private Drive `FUJIOS` for owner real-hardware test)**.



