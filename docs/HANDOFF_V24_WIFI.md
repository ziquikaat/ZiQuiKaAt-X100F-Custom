# Handoff — ZiQuiKaAt X100F Custom v2.4 (Wi-Fi Web Photo Share)

**Branch:** `v2.4-wifi-web-share` (based on hardware-tested `v2.3-isp-lab-and-pro-tools`)
**Target:** Fujifilm X100F firmware 2.12 (`FPUPDATE.DAT` 53,544,672 B, SHA-256 `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89`)
**Latest Hardware-Tested Build:** `v2.4-b7` (`1,081,344 B` fast-boot, SHA-256 `7f036f04828b39ac9a49fd86ade75fc4b5edfbcd06b1cee6f0a9f17c1ae98918`, commit `d577da2`)

---

## 1. Hardware-Verified Status (Real X100F 2.12)

| Feature | Status on Real X100F | Notes |
|---------|----------------------|-------|
| Boot speed & size (~1.03 MB, RAM-only, 0 Flash/NVRAM writes) | **PASS** | Region C (`0x000F0000..0x00100000`, L2 cap lowered `480 -> 416` at `0x00058264`) completely isolated from v2.3 Region A/B |
| Embedded gzipped Web UI (`GET /`, `1,978 B` gzip -9, zero SD `/WEB/` folder) | **PASS** | Clean dark UI (`web/x100f_share_index.html` -> `standalone/x100f_v24_web_html_gz.h`) |
| DPOF Photo List (`A:\MISC\AUTPRINT.MRK` via Playback -> PRINT ORDER (DPOF)) | **PASS** | Parses `<IMG SRC = "../DCIM/100_FUJI/DSCFxxxx.JPG">`, plus `AUTXFER.MRK` and `SHARE.TXT` fallback |
| Instant EXIF Thumbnails (`GET /thumb/<name>`) | **PASS** | Extracts ~10–15 KB embedded EXIF JPEG from first 32 KB in 1 `FS_Read` call |
| Full-Res Individual JPEG Download (`GET /dl/<name>`) | **PASS** | Fast after `SO_SNDBUF=64KB` + `TCP_NODELAY=1` + `1ms` poll + `32KB` chunk reads; all 4/4 photos downloaded cleanly |
| Streaming ZIP STORE (`GET /all.zip[?f=...]`, zero SD temp files) | **PASS** | All 4 photos downloaded & unzipped cleanly on phone |
| Wi-Fi "Could not find Fujifilm app" timeout removal | **IMPLEMENTED (HW NOT RUN)** | Added UI-layer NOPs for `UI_TIMER_WLAN_SEARCH` (`0x01499854`), `UI_TIMER_WLAN_RETRY` (`0x01499878`), and `UI_TIMER_WLAN_NO_OPE` (`0x0149989C`) alongside network timer `0x029F63B8`; **BACK** exit (`UI_EXE_PLAY_WLAN_SEARCH_CANCEL`) remains instant |
| LCD QR Code + `Playback -> MENU/OK -> SEND VIA WI-FI` UX | **IMPLEMENTED (HW NOT RUN)** | Hook 17 (`0x00CAA900` before `vgFinish`) draws centered `320x264` RGB565 QR + `http://192.168.0.1` card via `vgWritePixels`; Playback Menu `0x00E6AB68` row `[0]` (`SEND VIA WI-FI`, token `0x00FD`) launches D-pad Up DPOF picker and auto-starts Wi-Fi on `MENU/OK` confirm |

---

## 2. Architecture & Key Files

- `web/x100f_share_index.html` -> compiled by `tools/gen_v24_web_assets.py` into `standalone/x100f_v24_web_html_gz.h` (`1,978 B`).
- `standalone/x100f_v24_webshare.h` / `standalone/x100f_v24_webshare.c`: Freestanding C99 HTTP/1.1 router (`/`, `/list.json`, `/thumb/<name>`, `/img/<name>`, `/dl/<name>`, `/all.zip[?f=...]`), EXIF thumbnail extractor, streaming ZIP STORE + CRC-32, DNS reply builder, ISO/IEC 18004 QR Version 3-L (`29x29`) encoder, and 5x7 bitmap font + RGB565 QR card band renderer (`zqv24_qr_render_band_rgb565`).
- `standalone/x100f_v24_rtos.c`: X100F 2.12 Treck TCP/IP + Task `0x66` IPC + guarded async FAT32 (`0x00CC901C`/`0x00CC9118`/`0x00CC9178`), SoftAP SSID capture (`0x0216E618` / `0x0227ADEC`), OpenVG QR overlay (`0x00D2EE58`/`0x00D2ECF8`/`0x00D30B54`), and Playback `SEND VIA WI-FI` -> DPOF -> Auto Wi-Fi (`0x014A2E2C(9)` + `0x0149DB30(8)`).
- `standalone/x100f_v24_tramp.S`: Pure ARM32 hooks in Region C:
  - Hook 14 (`0x029F0260`): `ServerStart` epilogue -> `zqv24_rtos_on_ap_start()` (HTTP :80 + SSID capture + QR encode)
  - Hook 15 (`0x029F0268`): `ServerStop` entry -> `zqv24_rtos_on_ap_stop()` (close sockets + clear QR overlay)
  - Hook 16 (`0x029EB64C`): Task `0x66` message dispatch -> `zqv24_rtos_handle_msg()` (`0x17FE` HTTP, `0x17FF` DNS)
  - Hook 17 (`0x00CAA900`): OpenVG OSD frame renderer before `vgFinish` -> `zqv24_osd_draw_qr(r9, r7)`
  - Hooks 18/18b (`0x013AB5FC` / `0x013B3518`): Playback Menu OK -> arm DPOF->Wi-Fi for `SEND VIA WI-FI` (`0x00FD`)
  - Hook 19 (`0x0141AD58`): DPOF `SET_START` token check -> accept `0x00FD` as `WITHOUT DATE` (`1`)
  - Hook 20 (`0x013B92E4`): DPOF save complete (`ev=23, st=6`) -> mark `g_v24_dpof_saved = 1`
  - Hook 21 (`0x013AAEE4`): Playback State 14 DPOF exit epilogue -> auto-launch Wi-Fi AP on confirmed save
- `tools/build_v2_sd_recipes.py`, `tools/build_v21_fastboot.py`, `tools/export_public_builder.py`, `builder/build_card.py`, `tools/html_builder_template.html`: Full Region C + zero-firmware public builder pipeline (`tests/test_public_builder.py` 9/9 PASS).

### Important Hardware Lessons Learned (Do NOT Repeat!)
1. **Never call `FS_FindFirst` (`0x00CC9484`/`0x00CC952C`) from Task `0x66` during Wi-Fi**: deadlocks with X100F's own Wi-Fi media scanner.
2. **Never call `0x014D5D18` from Task `0x66`**: uses UI-task global event/tid slots (`0x01CFB2C0`). Use `rtos_fs_open_rb`/`rtos_fs_read`/`rtos_fs_close` on Task `0x66`.
3. **Always validate `A:\` path prefix and `1 <= fd < 0x0FFFFFFE`**: ROM `FS_Open` (`0x00CC9044`) and `FS_Read` (`0x00CC9144`) contain `b .` infinite loops on invalid paths/fds.
4. **Never dereference `0x395BD5C0` before PTP initializes**: causes Data Abort freeze.
5. **UDP DNS (`g_dns_udp_fd` on port 53)** is currently paused in `zqv24_rtos_on_ap_start()` (isolated while debugging). Owner explicitly prefers **LCD QR code + manual `http://192.168.0.1` instruction below QR** over flaky Captive Portal auto-popups.

---

## 3. Next Tasks (Hardware Verification & Release Prep)

1. **Real X100F 2.12 Hardware Verification (NOT RUN)**:
   - Build `ffboot_v24_b8` against Owner Full baseline (`bfbdda4c...`) and test on real X100F 2.12:
     - `Playback -> MENU/OK -> SEND VIA WI-FI` -> mark photos with **D-pad Up** -> confirm with **MENU/OK** -> verify Wi-Fi AP starts automatically and LCD renders crisp scannable QR code + `HTTP://192.168.0.1` guide.
     - Confirm Wi-Fi stays alive past 2+ minutes without "Could not find Fujifilm app" timeout, and pressing **BACK** stops Wi-Fi cleanly and immediately.
     - Verify pressing **BACK** inside the D-pad Up picker cancels cleanly back to Playback without starting Wi-Fi.
2. **Release Prep (only after hardware PASS)**:
   - Update `README.md`, `ZiQuiKaAt-FujiOS-Builder.html`, and merge `v2.4-wifi-web-share` into `main` only after owner confirms real-camera test pass.

---

## 4. Build & Test Commands

```bash
# 1. Host C99 ASan/UBSan tests
TMPD=$(mktemp -d)
gcc -std=c99 -Wall -Wextra -Werror -fsanitize=address,undefined -Istandalone standalone/x100f_v24_webshare.c standalone/test_x100f_v24_webshare.c -o /tmp/test_v24 && /tmp/test_v24 "$TMPD"
rm -rf "$TMPD" /tmp/test_v24

# 2. Build full + ~1.03 MB fast-boot image (requires local private_ffboot.bin baseline outside repo)
python3 tools/build_v2_sd_recipes.py --baseline /path/to/private_ffboot.bin --out /tmp/ffboot_v24_full.bin
python3 tools/build_v21_fastboot.py --baseline /path/to/private_ffboot.bin --v2-full /tmp/ffboot_v24_full.bin --out /tmp/ffboot_v24_fastboot.bin

# 3. Export zero-firmware public builder & run 9/9 tests
python3 tools/export_public_builder.py --baseline /path/to/private_ffboot.bin --v5 /tmp/ffboot_v24_fastboot.bin
python3 -m unittest tests/test_public_builder.py -v
```
