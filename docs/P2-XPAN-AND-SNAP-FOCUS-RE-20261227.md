# P2 Research Note — XPan 65:24 Framing & Snap Focus Targets (X100F fw 2.12)

Date: 2026-12-27  
Scope: Read-only static string/API discovery on Fujifilm X100F Ver. 2.12 (`FPUPDATE.DAT` SHA-256 `c0d4c319...3f89`). Zero proprietary bytes embedded; numeric addresses only.

---

## 1. XPan (65:24) & 2.39:1 Live View Framing Overlay

X100F fw 2.12 already ships a built-in `16:9` Live View / EVF framing guide (`HD FRAMING`), avoiding the need for risky raw framebuffer writes:

- Aspect ratio mode symbols (`0x00DD5030..0x00DD5080`):
  - `MODE_ASPECT_NORMAL`, `MODE_ASPECT_3_2`, `MODE_ASPECT_WIDE`, `MODE_ASPECT_1_1`
- Live View / EVF framing guide symbols (`0x00DD6D00..0x00DD6D38`):
  - `MODE_DISP_BEST_FRAMING`
  - `MODE_DISP_BEST_FRAMING_16_9`

### Safe v2.4 Implementation Plan
1. Trace callers of `MODE_DISP_BEST_FRAMING_16_9` to locate the exact top/bottom letterbox Y-coordinate table (for both LCD and EVF resolutions).
2. Add a RAM-only framing toggle (`OFF` / `16:9` / `65:24 XPan` / `2.39:1`) that substitutes the top/bottom bar coordinates in RAM while keeping full 3:2 RAW/JPEG capture intact (zero NVRAM writes, zero OSD flicker).

---

## 2. Snap Focus / Zone Focus (Ricoh GR-Style Instant MF Distance)

Instead of poking raw lens-motor hardware registers (which risks `boErrLensFocusErr` at `0x00E4137C`), X100F fw 2.12 already exposes Fujifilm's own high-level focus-positioning API used by PC tether / live control:

- `UI_LIBAPI_REC_PCSH_SETFOCUSPOS` (`0x00DE4DB0`)
- `UI_EVTID_REC_PCSH_SETFOCUSPOS` (`0x00E3411C`)
- `rec_pcsh_setfocuspos` (`0x018A7567`)
- Telemetry keys: `LOG_KEY_FOCUS_DIST` (`0x00DFD530`), `LOG_KEY_FOCUS_RING_POS` (`0x00DFD544`)

### Safe v2.4 Probe Plan
1. Disassemble `rec_pcsh_setfocuspos` handler to confirm its exact parameter type (absolute focus step vs relative step, MF-mode precondition, and return code).
2. Build a read-only probe logging `LOG_KEY_FOCUS_DIST` at `1.0m / 1.5m / 2.5m / 5.0m / inf` on real hardware before enabling any one-tap Snap Focus preset in `I.Q.` or a custom Fn button.
3. Gate Snap Focus strictly behind MF mode (never fight active AF-S / AF-C) and verify stock AF passes 100% untouched.
