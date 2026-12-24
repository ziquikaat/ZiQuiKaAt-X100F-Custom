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

## 4. Proposed Next Step — P2-A Read-Only IQ Database RAM Dump Probe (Awaiting Owner Approval)

Before designing any P2 custom Film Simulation profile (Classic Negative / ETERNA / Nostalgic Neg. / REALA ACE), we need to inspect the actual calibration bytes loaded into `0x02C68000` on the owner's X100F 2.12:

- **Scope**: 100% **read-only** one-shot SD-boot probe (`P2-A`), zero writes to NOR Flash, EEPROM/NVRAM, C1–C7, or ISP registers.
- **Action**: After boot completes and `[0x00FD50B4] == 0x02C68000` is verified, copy the base `0x044B80` B (281,472 B) DRAM IQ database (`0x02C68000..0x02CACB80`) to SD card as `ZQP2IQ.BIN` (using the hardware-proven `0x014D5D18` SD writer from P0-C/P1 debug, with a 64-byte header recording `[0x00FD50B4]` and SHA/CRC).
- **Privacy & Compliance (`AGENTS.md`)**: `ZQP2IQ.BIN` is proprietary camera calibration data; it MUST remain strictly private outside the Git repository (never committed or redistributed).
- **Offline Analysis Goal**:
  1. Diff the exact byte blocks for `0=Provia`, `1=Astia`, `2=Velvia`, `3=ProNegHi`, `4=ProNegStd`, `5=ClassicChrome` across `0x4A31..0x4A55`, `0x65C1..0x6AB5`, and `0x1380E+`.
  2. Identify exact field semantics: 3×3 color matrix coefficients, 12-axis/multi-hue HSL/chroma tables, 3D LUT cube pointers/strides, and S-curve / shoulder / toe tone-curve control points.
  3. Design **P2-B (RAM-Only Custom Film Simulation Overlay)**: when a Recipe Library entry specifies a custom P2 FilmSim profile (e.g., Classic Negative or ETERNA), temporarily patch the target FilmSim's DRAM entry in `0x02C68000` (with an exact backup of the stock DRAM bytes for instant bit-exact restore on stock selection or DISP/BACK) and refresh Task 3 via `0x01462440`.

---

## 5. Status & Acceptance Ledger

- Static X100F 2.12 color pipeline & DRAM IQ DB trace: **PASS (host disassembly)**.
- P2-A read-only `0x02C68000` RAM dump probe: **NOT RUN (awaiting explicit owner approval)**.
- P2-B genuine custom FilmSim RAM overlay (Classic Negative / ETERNA): **DESIGN READY PENDING P2-A DUMP — NOT RUN**.
