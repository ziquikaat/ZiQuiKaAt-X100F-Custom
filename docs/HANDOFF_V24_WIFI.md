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
| Wi-Fi "Could not find Fujifilm app" timeout removal | **PARTIAL / OPEN** | Patching `0x029F63B8` (`109,999 ms` network timer) alone did **not** stop the UI-layer timeout; camera still times out after waiting for Fujifilm app |
| LCD QR Code + `Playback -> MENU/OK -> SEND VIA WI-FI` UX | **NEXT** | Pure-C ISO/IEC 18004 QR Version 3-L (`29x29`) encoder `zqv24_qr_encode_v3()` is already implemented & ASan/UBSan-verified in `standalone/x100f_v24_webshare.c` |

---

## 2. Architecture & Key Files

- `web/x100f_share_index.html` -> compiled by `tools/gen_v24_web_assets.py` into `standalone/x100f_v24_web_html_gz.h` (`1,978 B`).
- `standalone/x100f_v24_webshare.h` / `standalone/x100f_v24_webshare.c`: Freestanding C99 HTTP/1.1 router (`/`, `/list.json`, `/thumb/<name>`, `/img/<name>`, `/dl/<name>`, `/all.zip[?f=...]`), EXIF thumbnail extractor, streaming ZIP STORE + CRC-32, DNS reply builder, and ISO/IEC 18004 QR Version 3-L (`29x29`) encoder.
- `standalone/x100f_v24_rtos.c`: X100F 2.12 Treck TCP/IP + Task `0x66` IPC + guarded async FAT32 (`0x00CC901C`/`0x00CC9118`/`0x00CC9178` with `A:\` prefix & `fd` range `1..0x0FFFFFFD` checks and `1500 ms` finite event timeout).
- `standalone/x100f_v24_tramp.S`: 3 pure ARM32 hooks in Region C:
  - Hook 14 (`0x029F0260`): `ServerStart` epilogue -> `zqv24_rtos_on_ap_start()`
  - Hook 15 (`0x029F0268`): `ServerStop` entry -> `zqv24_rtos_on_ap_stop()`
  - Hook 16 (`0x029EB64C`): Task `0x66` message dispatch -> `zqv24_rtos_handle_msg()` (`0x17FE` HTTP, `0x17FF` DNS)
- `tools/build_v2_sd_recipes.py`, `tools/build_v21_fastboot.py`, `tools/export_public_builder.py`, `builder/build_card.py`, `tools/html_builder_template.html`: Full Region C + zero-firmware public builder pipeline (`tests/test_public_builder.py` 9/9 PASS).

### Important Hardware Lessons Learned (Do NOT Repeat!)
1. **Never call `FS_FindFirst` (`0x00CC9484`/`0x00CC952C`) from Task `0x66` during Wi-Fi**: deadlocks with X100F's own Wi-Fi media scanner.
2. **Never call `0x014D5D18` from Task `0x66`**: uses UI-task global event/tid slots (`0x01CFB2C0`). Use `rtos_fs_open_rb`/`rtos_fs_read`/`rtos_fs_close` on Task `0x66`.
3. **Always validate `A:\` path prefix and `1 <= fd < 0x0FFFFFFE`**: ROM `FS_Open` (`0x00CC9044`) and `FS_Read` (`0x00CC9144`) contain `b .` infinite loops on invalid paths/fds.
4. **Never dereference `0x395BD5C0` before PTP initializes**: causes Data Abort freeze.
5. **UDP DNS (`g_dns_udp_fd` on port 53)** is currently paused in `zqv24_rtos_on_ap_start()` (isolated while debugging). Owner explicitly prefers **LCD QR code + manual `http://192.168.0.1` instruction below QR** over flaky Captive Portal auto-popups.

---

## 3. Next Tasks for Next Session

1. **Truly disable the Wi-Fi app-wait timeout** (without breaking the **BACK** button):
   - `0x029F63B8` (`109,999 ms`) was only one timer; locate the UI-layer timer that pops up *"Could not find Fujifilm Camera Remote app"* and triggers `0x029EC240` (`ServerStop`), and suppress/extend it while keeping user **BACK** exit instant and clean.
2. **Render Wi-Fi QR Code + instructions directly on X100F LCD**:
   - Locate X100F SoftAP SSID RAM string (`FUJIFILM-X100F-xxxx`, passed via `r0` to `0x029EC0A8` / `0x029EBFB8`) and LCD OSD framebuffer address + pixel format (check `0x025Dxxxx` OpenVG/OSD layer).
   - Call existing `zqv24_qr_encode_v3("WIFI:T:nopass;S:<SSID>;;", qr_bits)` and draw crisp black/white QR + clear text underneath:
     - *"Quét QR kết nối Wi-Fi, sau đó mở trình duyệt vào `http://192.168.0.1` để tải ảnh"* (or concise English/ASCII bitmap font: `CONNECT WI-FI -> OPEN 192.168.0.1`).
3. **Add `SEND VIA WI-FI` item directly into `Playback -> MENU/OK`**:
   - Locate the Playback Menu descriptor (same structure as `I.Q.` menu descriptor `0x00E6751C`), prepend `SEND VIA WI-FI` at row 0.
   - Flow requested by owner: `Playback -> MENU/OK -> SEND VIA WI-FI` -> select photos with **D-pad Up (▲)** (reuse native DPOF picker that writes `A:\MISC\AUTPRINT.MRK`) -> press **MENU/OK** to confirm -> auto-start Wi-Fi AP + render QR code + `192.168.0.1` guide immediately.
4. **Release Prep (only after hardware PASS)**:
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
