# Hồ sơ bản dựng ứng viên P1 — Active-50 Native Recipe Library (X100F 2.12) — 2026-12-23

Trạng thái: **P1_CANDIDATE_READY_FOR_OWNER_APPROVAL — ĐÃ PASS 100% HOST + LINK ARM32 + OBJDUMP, CHƯA CHẠY PHẦN CỨNG (`1/10` checklist, `0/50` recipe nghiệm thu thật).**
Nền tảng phần cứng đã chốt: **P0-C PASS** (`docs/P0-C-HARDWARE-RECEIPT-20261223.md`: `E1=0x00114C06`, `E4=18/480` slot L2, `E5=0x55555555`, OK=`0x25`/`0x23`, BACK=`0x22`/`0x24`).

---

## 1. Kiến trúc tích hợp native (7 Function-Entry Hooks + 1 L2 Cap)

Toàn bộ mã nguồn sạch (C99 freestanding + ARM32 thuần, `0` libc, `0` heap, `0` VFP/NEON) được đóng gói vào cửa sổ **32 KiB đã chứng minh trên phần cứng thật** `[0x00100000, 0x00108000)` nhờ lệnh loại trừ L2 đơn lẻ `0x00058264: cmp r3, #480` (`0xE3530F78`):

| Vùng nhớ | Địa chỉ | Kích thước dùng | Dự phòng trống | Nội dung |
| --- | --- | ---: | ---: | --- |
| **Region A** (`ZQP1_DATA`) | `0x00100000 .. 0x00102750` | `10.064 B` | `2.224 B` | Gói 50 recipe `host-extended-50.zqf` (`4.816 B`), descriptor 40 B (`page_size=11`), bảng 50 dòng + terminator (`408 B`), bảng hiển thị `50×48 B` (`2.400 B`), pool tên UTF-16LE `01 Sakura Pink Pastel`..`50 Velvet Mauve Portrait` + 50 con trỏ |
| **Preload gốc** | `0x00103000 .. 0x00103200` | `512 B` | — | **GIỮ NGUYÊN TỪNG BYTE** (`0x103000..0x1030EF` & `0x103198..0x1031D7` của Owner Full) |
| **Region B** (`ZQP1_CODE`) | `0x00103200 .. 0x00106B58` | `14.680 B` | — | 7 trampoline ARM32 căn lề 8-byte AAPCS + 3.627 lệnh ARM32 thuần (`--gc-sections`) |
| **Region B** (`.bss`) | `0x00106B58 .. 0x001072A0` | `1.864 B` | `3.424 B` | `zqp1_runtime` (`zqr_resident` + bộ đếm trạng thái) |
| **Tổng cộng** | `[0x00100000, 0x00108000)` | **`26.608 B`** | **`5.648 B`** | **100% nằm gọn trong cửa sổ đã loại trừ L2** |

### Bảng 7 Function-Entry Hooks (đã kiểm toán `arm-none-eabi-objdump`)

| # | Địa chỉ gốc | Trampoline | Điều kiện kích hoạt chặt | Vai trò |
| --- | --- | --- | --- | --- |
| 1 | `0x00BEDC2C` | `0x00103224` | `r0 == 2 && LR == 0x01477D4C` | Phím **Fn3** (bỏ qua vòng polling UI `0x014A1A68`) → trả `9` đi qua guard chế độ chụp gốc `0x0147515C` |
| 2 | `0x014AD610` | `0x0010325C` | `LR == 0x01478B1C && [0x011A8E84] == 2` | Chạy sau khi guard gốc cho phép: khởi tạo lazy + chụp baseline + mở phiên riêng + nhảy `0x014AD754` (không đụng `FUNC3_SET`/NVRAM) |
| 3 | `0x00BEC034` | `0x001032A0` | `ZQR_OPEN && r0 == 0x0D && LR == 0x01366430` | Trả descriptor 50 recipe riêng (`Q-Menu`/`Main Menu` vẫn dùng menu gốc 100%) |
| 4 | `0x014CA15C` | `0x001032E0` | `ZQR_OPEN && r0 == 0x1D6 && LR == 0x01366A9C` | Cấp trạng thái khả dụng cho 50 token `0x100..0x131` |
| 5 | `0x014C8348` | `0x00103328` | `ZQR_OPEN && r3 == 0x1D6 && LR == 0x01366BA8` | Trả token đang focus `0x100 + focused_index` (giữ đúng vị trí khi mở lại) |
| 6 | `0x014C9248` | `0x00103380` | `ZQR_OPEN && r3 == 0x1D6` | `OPEN (0x013664FC)`: bỏ qua snapshot NVRAM gốc; `NAV (0x013661F0)`: ghi Bank0/slot 7 qua `0x00BB6FFC` + gọi `0x014B8AC0()` preview màu Live View tức thời; `CLOSE (0x01366568)`: **OK (`0x25`/`0x23`)** chốt màu chụp JPEG (0 ghi C1–C7/NVRAM), **BACK (`0x22`/`0x24`)** khôi phục từng byte baseline kể cả mọi cặp WB shift & Kelvin + làm mới Live View |
| 7 | `0x025DAB10` | `0x001033C4` | `0x7000 <= r0 < 0x7032` | Trả tên UTF-16LE `01 Sakura Pink Pastel`..`50 Velvet Mauve Portrait`; mọi chuỗi gốc `1..2808` đi thẳng về `0x025DAB18` |

---

## 2. Kết quả kiểm chứng trên host (tất cả PASS 100%)

- **Tái tạo nhị phân nội bộ** (`tools/build_p1_active50.py build` trên Owner Full `bfbdda4c…4358`):
  - Output private (chỉ giữ trong `scratch/` cục bộ, **KHÔNG commit lên Git**): `44.969.984 B`, SHA-256 **`45bc11de0fee6f4eb3980f62216a1093edb64f36e768b8a8f56d3fb2ee51de2c`**.
  - `region_a_sha256`: `c860914476fcbb1245477672ee7ff04fec49f042916398d2cf7e7f1f62f80e5c`
  - `region_b_code_sha256`: `7639883d71b635470eb0618d52fc4d6e2652a09dd6d5f93ae5d03bc721e218fd`
- **Host ASan + UBSan**:
  - `standalone/test_x100f_active50_resident_core.c`: **PASS** (`50/50` preview, `OPEN` skip, `OK 0x25` commit, `Fn3 -> OK` tức thời, `BACK 0x22/0x24` khôi phục chính xác, `RO/XN`, fail-closed).
  - `standalone/test_x100f_p1_active50_native.c`: **PASS** (mô phỏng đầy đủ Bank0 slot 7, C1–C7 slots 0..6, Custom WB sources 1..3, `0x014B8AC0` ISP refresh: `50/50` preview, `OK 0x25` chốt đúng #50 Classic Chrome/DR200/Kelvin/R+5/B+3, `BACK 0x22/0x24` khôi phục bit-exact toàn bộ 9 cặp WB shift & Kelvin, `0` ghi C1–C7/Custom WB, ngắt fail-closed khi biến bất biến MMU/L2 sai).
- **Unit tests Python (`22/22 PASS`)**: `test_build_p1_active50.py`, `test_build_p0c_probe.py`, `test_x100f_p0a_l2_cache_audit.py`, `test_x100f_p0b_resident_contract.py`.
- **Kiểm toán nhị phân độc lập (`arm-none-eabi-objdump 2.42`)**:
  - Khớp chính xác 100% 8 vùng diff (L2 cap + 7 entry hooks + Region A + Region B), `0` byte sửa ngoài danh sách, preload gốc `0x103000..0x103200` giữ nguyên từng byte.
  - `0` literal trỏ tới hàm ghi NVRAM (`0x00BB639C`, `0x00CD431C`, `0x00BE2490`, `0x00B51098`, `0x00BB65C0`).
  - `0` lệnh VFP/NEON trong toàn bộ `3.627` lệnh ARM32.

---

## 3. Quy trình nghiệm thu P1 trên X100F thật (chờ Chủ dự án phê duyệt)

1. Dùng thẻ SD test riêng (chỉ chạy sau khi anh duyệt upload `ffboot_p1_active50.bin` lên Drive riêng hoặc tự build trên MSI, kiểm tra khớp SHA-256 `45bc11de0fee6f4eb3980f62216a1093edb64f36e768b8a8f56d3fb2ee51de2c`).
2. **Test 1 — Fn3 & 50 tên Recipe**: Bật máy SD Boot → nhấn **Fn3** → xác nhận mở danh sách 50 Recipe (`01 Sakura Pink Pastel`..`50 Velvet Mauve Portrait`, 5 trang).
3. **Test 2 — Live View Preview & BACK**: Cuộn qua vài Recipe (ví dụ `#01 Sakura Pink Pastel`, `#08 Cotton Candy Sky`, `#50 Velvet Mauve Portrait`) → quan sát màu Live View đổi ngay theo từng công thức → nhấn **BACK** → xác nhận màu Live View & mọi thông số (Film Sim, WB, WB Shift, Tone, Color, Grain, DR) trở về đúng nguyên trạng ban đầu.
4. **Test 3 — OK & JPEG thực tế**: Nhấn **Fn3** → chọn 1 công thức đặc trưng (ví dụ `#01` hoặc `#50`) → nhấn **OK** → chụp 1 tấm **JPEG** → kiểm tra ảnh JPEG (và EXIF/màu sắc) khớp đúng công thức đã chọn.
5. **Test 4 — An toàn C1–C7 & Stock**: Kiểm tra mở Q-Menu/Film Simulation gốc vẫn hoạt động bình thường; kiểm tra C1–C7 không đổi; tắt máy rút thẻ test bật lại về stock 100%.

> **Điều kiện dừng cứng:** Mọi dấu hiệu treo > 10 giây, tự khởi động lại, lỗi hiển thị, hoặc thay đổi bất thường ở C1–C7 → tắt máy ngay, rút thẻ test, bật stock và báo lại để phân tích trước khi chạy tiếp.

---

## 4. Nhật ký phần cứng & bản sửa P1-v3 (Live View realtime)

| Bản | SHA-256 image | Kết quả trên X100F thật (Chủ dự án) |
| --- | --- | --- |
| P1-v1 | `45bc11de…51de2c` | Fn3 mở danh sách 50 ✅; tên trống ❌; Live View không đổi ❌ |
| P1-v2 (`dd5326c`) | `33dca558…4900` | Tên hiển thị ✅; **thông số ảnh sau chụp đổi đúng** ✅; Live View không đổi ❌ |
| P1-v3 (`6bdd621`) | `b7e719e2…108be6` | Đã xác minh SHA-256 trên thẻ SD; Fn3 mở 50 dòng ✅; **tên vẫn trống ❌**; **Live View vẫn không đổi ❌**; JPEG sau chụp có đổi ✅ |
| P1-v4 | `995dc61a…e697a8` | **CHƯA CHẠY PHẦN CỨNG** |

### Nguyên nhân P1-v2 Live View không đổi (dịch ngược Owner Full `bfbdda4c…4358`)

- `0x014B8AC0` + `0x00C161D8(0x42)` chỉ cập nhật bộ tham số shadow RAM `0x0112F560` (đường chụp đọc trực tiếp vùng này → JPEG đổi đúng).
- Live View chạy ở task khác; nó chỉ nhận tham số mới khi stock gọi **`0x01462440`** (`rec_setparam`, chuỗi log `">> rec_setparam(0x%04X)"` tại `0x0183D5A0`):
  `memcpy(0x019E84FC, 0x0112F560, 0x524)` → IPC msg `0x020D` qua `0x00CCB12C`.
- Mọi đường stock đổi màu đều gọi theo đúng cặp `bl 0x00C161D8` → `bl 0x01462440` (ví dụ `0x014625E0/E4`, `0x014B2230/223C`, `0x01475124/28`, `0x01478D80/84`).
- Kiểm toán cây gọi `0x01462440` (độ sâu ≤4, 53 hàm): **0** lời gọi `0x00BB639C` / `0x00BE2490` / `0x00B51098` / `0x00CD431C` / `0x00BB65C0` → không ghi NVRAM/C1–C7/Flash.

### Thay đổi P1-v3

- `zqp1_refresh_live_view()` = `0x014B8AC0()` → `0x00C161D8(0x42)` → **`0x01462440()`** (áp dụng cho NAV, OK-không-cuộn và BACK khôi phục).
- Disassembly ELF xác nhận đúng 3 `blx` theo thứ tự trên; `0` VFP/NEON; preload `0x103000..0x103200` giữ nguyên; `0` literal NVRAM.
- Layout: `26.880 B / 32.256 B` (dư `5.376 B`).

---

## 5. Phân tích lỗi P1-v3 & bản sửa P1-v4 (Sửa hiển thị tên + chẩn đoán Live View)

### Nguyên nhân gốc khiến danh sách 50 dòng vẫn trống tên (100% xác minh bằng disassembly)

- **Hook 3 (`0x00BEC034`)** trước đây chỉ chặn duy nhất `LR == 0x01366430` (bước mở menu, đọc `row_tbl` nên dựng đủ 50 dòng).
- Khi trình vẽ UI đọc tên & icon của từng dòng, nó gọi `0x00BEC034(0x0D)` từ các địa chỉ khác — đặc biệt là **`0x013636BC`** (`LR == 0x013636C0`, copy 48 byte `disp_tbl[row_idx]` chứa `str_id = 0x7000..0x7031`), cùng `0x01363378`, `0x01363714`, `0x013637B8`, `0x01363DEC`, `0x01364104`. Do bị lọc LR, toàn bộ các lệnh gọi vẽ hàng rơi về descriptor stock `0x00E85E94` (chỉ có 9 dòng, không có token `0x100..0x131`) nên Hook 7 (`0x025D5F94`) chưa từng nhận được `str_id = 0x7000..0x7031`!
- Tương tự, **Hook 4 (`0x014CA15C`)** bị lọc `LR == 0x01366A9C` nên bỏ sót các caller vẽ menu (`0x01362F9C`, `0x013633F8`, `0x013634C8`, `0x0136356C`), và **Hook 5 (`0x014C8348`)** bỏ sót `0x01362FC4`.

### Thay đổi P1-v4 (`995dc61a…e697a8`)

1. **Mở rộng bộ lọc LR cho UI renderer** khi `state == ZQR_OPEN`:
   - Hook 3 (`0x00BEC034`): trả `g_zqp1_menu_desc` cho mọi caller đọc menu (`0x01362F00..0x01366500` trừ bộ ghi động `0x01363CD0`, và `0x00B51200..0x00B52000`).
   - Hook 4 (`0x014CA15C`): lọc theo dải token riêng `0x100 <= r1 < 0x132` (token stock `0..15` đi thẳng stock).
   - Hook 5 (`0x014C8348`): hỗ trợ cả `0x01366BA8` và `0x01362FC8`.
2. **Đồng bộ OSD RAM read-only**: gọi thêm `0x014B8B3C(1, 0)` (chỉ đọc `GET212` và cập nhật RAM `0x019D26xx`, 0 ghi NVRAM/Flash) trước `0x01462440()`.
3. **Nhật ký chẩn đoán một lần `A:\ZQP1DBG.BIN` (512 B)**: ghi đúng 1 lần khi đóng menu lần đầu qua hàm SD đã PASS ở P0-C (`0x014D5D18`), lưu đầy đủ bộ đếm hook, mã trả về của `0x01462440`, `[0x0119D998+0xF488]`, `task_id` (`0x00CCA5A8`) ở Hook 6 vs Hook 8, byte màu `0x0112F560` trước/sau refresh, và ring 22 sự kiện gần nhất. Nếu Live View vẫn chưa đổi, chỉ cần đọc `ZQP1DBG.BIN` là thấy ngay nguyên nhân thật trên máy.
4. **Kiểm chứng build & host**:
   - `check-link`: `LINK_OK`, dùng `28.548 / 32.256 B` (dư `3.708 B`).
   - `test_x100f_active50_resident_core` + `test_x100f_p1_active50_native` (ASan/UBSan, `-Werror`): **PASS**.
   - ELF audit: `0` lệnh VFP/NEON, `0` literal NVRAM (`0x00BB639C`/`0x00CD431C`/`0x00BE2490`/`0x00B51098`/`0x00BB65C0`), preload gap `0x103000..0x103200` giữ nguyên.

> Host test không phải nghiệm thu phần cứng.

## Kết quả test phần cứng P1-v4 & P1-v5 và bản ứng viên P1-v6

- **P1-v4 (`823bb66`, `ffboot_p1_active50_v4.bin`, SHA-256 `995dc61a...e697a8`)**:
  - Kết quả phần cứng: khung tooltip + mô tả + vùng tiêu đề đã hiện trên LCD, nhưng tiêu đề bị lỗi font (`æ â0 ã`); Live View chưa đổi.
  - Log `ZQP1DBG.BIN` (`ZQP1D4`, SHA-256 `c37b20e6...3766e`): `open=1, nav=3, ok=1, err=0, lookup_hit=671, avail_hit=650, hook8_hit=3, last_rec_ret=0, last_f488=0`, `wbR=0, wbB=0` trong `0x0112F560+0x74/0x75`.
- **P1-v5 (`56b6e29`, `ffboot_p1_active50_v5.bin`, SHA-256 `201c8c87...31ad1`)**:
  - Bổ sung đẩy `0x00BF2E44(sr)` + `0x00BF2ED8(sb)` vào `0x0112F560+0x74/0x75` và nâng log `ZQP1D5` chụp `bank0_snap[4]` + `stock_str[24]` + `our_str[24]`.
  - Kết quả phần cứng (video + `ZQP1DBG-new.BIN`, SHA-256 `ff73ffa4...4b28`):
    - **Chốt 100% nguyên nhân lỗi font**: cả `stock_str` (`0x0064C7F0`, UTF-16LE `[PROVIA]/STANDARD`) và `our_str` (`0x001012D0`, UTF-16LE `"01 Sakura Pi"`) đều nguyên vẹn trong RAM. Nguyên nhân là renderer `0x025D62B4` kiểm tra `cmp str_id, #0xAF7` tại `0x025D64B0` nên `STR_ID_BASE = 0x7000 > 0xAF7` bị rẽ nhánh sang đường fallback/icon thay vì text, và `0xFF00xxxx` (`0x025DAD9C`, bảng `0x00341648`) là bảng bitmap icon chứ không phải chuỗi ký tự.
    - **Phát hiện điểm nghẽn Live View**: `wbR/wbB` trong `0x0112F560` đã cập nhật đúng (`+4, +2`), nhưng `s[0x57]` (FilmSim) vẫn `0`, `osd_fs` vẫn `0`, và `bank0_snap` lúc đóng menu cho `0x1D6=0, 0x1AE=0, 0x1F8=9, 0x205=9`.
- **Bản ứng viên P1-v6 (`ffboot_p1_active50_v6.bin`, SHA-256 `0d427321d1a7d4d046cfb91af21565a156a74c49370ce4783cf692d3eae72abf`)**:
  1. **Sửa triệt để lỗi font**: chuyển `STR_ID_BASE` từ `0x7000` sang dải stock hợp lệ `0x0475..0x04A6` (`<= 0xAF3`), đặt icon thanh bar `disp_tbl[+0x10] = 0xFF000475` (bitmap stock hợp lệ), và khóa `tramp_get_string` bằng cờ `g_zqp1_ui_open != 0` (chỉ bật khi mở thư viện 50 recipe, tắt ngay khi đóng menu để không ảnh hưởng bất kỳ chuỗi stock nào; cache chuỗi `0x025D5A20` so khớp cả `str_id` lẫn `str_ptr` nên không xung đột).
  2. **Chẩn đoán 4 mốc Bank0 trong `ZQP1DBG.BIN` (`ZQP1D6`)**: ghi `(raw[0x01122F4E] << 24) | (GET212(0x1AE) << 16) | GET212(0x1D6)` tại 4 mốc (`[0]` ngay trước `hw_isp_refresh`, `[1]` sau `hw_isp_refresh`, `[2]` sau `hw_rec_setparam`, `[3]` lúc đóng menu `CLOSE_NOTIFY`) để khoanh chính xác điểm ghi đè Bank0/Live View.
  3. **Kiểm chứng build & host**:
     - `check-link`: `LINK_OK`, dùng `29.200 / 32.256 B` (Region A dư `2.224 B`, Region B dư `832 B`).
     - `test_x100f_active50_resident_core` + `test_x100f_p1_active50_native` (ASan/UBSan, `-Werror`): **PASS**.
     - ELF audit: `0` lệnh VFP/NEON, `0` literal NVRAM (`0x00BB639C`/`0x00CD431C`/`0x00BE2490`/`0x00B51098`/`0x00BB65C0`), preload gap `0x103000..0x103200` giữ nguyên.

> Checklist phần cứng sau P1-v6: SD Boot ✅, Fn3 mở 50 dòng ✅, **tên 50 recipe hiển thị sắc nét ✅**, điều hướng ✅, Live View & thông số ảnh chụp ❌→đã tìm ra 100% nguyên nhân gốc và sửa ở P1-v7.

## Kết quả test phần cứng P1-v6 và bản ứng viên P1-v7

- **P1-v6 (`610c25c`, `ffboot_p1_active50_v6.bin`, SHA-256 `0d427321...72abf`)**:
  - **Tên 50 recipe**: hiển thị sắc nét, hết sạch lỗi font trên LCD thật (**PASS**).
  - **Chốt 100% nguyên nhân gốc Live View + thông số ảnh không đổi** từ `ZQP1DBG_v6.BIN` (`ZQP1D6`, SHA-256 `c84e2f00...75b0d`):
    - `bank0_snap[0]` (ngay trước `0x014B8AC0`): `0x01010001` (`raw[0x01122F4E]=1 (Astia)`, `GET212(0x1AE)=1 (Daylight)`, `GET212(0x1D6)=1`) — `zqp1_color_write` ghi đúng 100% vào Bank0!
    - `bank0_snap[1]` (ngay sau `0x014B8AC0`): **`0x00000000`** (`raw=0, wb=0, fs=0`) — bị xóa sạch ngay bên trong `0x014B8AC0`!
    - Quét BFS toàn đồ thị gọi của `0x014B8AC0` (546 hàm): 11 hàm đẩy thông số màu đầu tiên (`0x00C15538..0x00C1599C`) hoàn toàn sạch (`0` nhánh tới NVRAM/reload), nhưng hàm cuối **`0x00C161D8`** có nhánh ẩn `0x00C0B718 -> 0x00C1B6C0 -> 0x00B51098 -> 0x00BE2490 -> 0x00BB650C` **tải lại toàn bộ Bank0 từ NVRAM**, lập tức ghi đè mất toàn bộ 13 thông số RAM của recipe (tương tự `0x014B8B3C` cũng có 11 nhánh gọi `0x00B51098`).
- **Bản ứng viên P1-v7 (`ffboot_p1_active50_v7.bin`, SHA-256 `d47de811e395bf7bf3c304301d9b028f0c9db91b9ff4a3daab805c04f2b120f9`)**:
  1. **Loại bỏ hoàn toàn `0x014B8AC0`, `0x00C161D8` và `0x014B8B3C`**.
  2. Gọi trực tiếp **11 hàm đẩy Bank0 → ISP shadow `0x0112F560` thuần RAM** (`0x00C15538` DR, `0x00C15458` FilmSim, `0x00C150E0` WB, `0x00C0BBBC` Kelvin, `0x00C151C0` WB Fine, `0x00C15608` Color, `0x00C0C2C8` Grain, `0x00C153C0` Sharpness, `0x00C15A34` Highlight, `0x00C15ACC` Shadow, `0x00C1599C` NR) + `0x00BF2E44(sr)` + `0x00BF2ED8(sb)` + `0x01462440()` (`rec_setparam` IPC `0x020D` tới Task 3 Live View). Cả 14 hàm đều đạt `forbidden_hits = 0` qua BFS toàn bộ firmware (`0` đường tới NVRAM/Bank0 reload/C1–C7).
  3. **Dòng mô tả riêng (`style_vi`) dưới tên mỗi preset**: thay `disp_tbl[+0x0C]` (trước là chuỗi stock `0x0162` `"Ideal for a wide range of subjects"`) sang dải `0x04A7..0x04D8` (`<= 0xAF3`, khóa bởi `g_zqp1_ui_open`), hiển thị mô tả ASCII không dấu (do font X100F 2.12 không có glyph tiếng Việt có dấu, ví dụ `"Sakura / Trong treo"`, `"Sakura / Nhat Ban"`, `"Pastel / Mong mo"`).
  4. **Kiểm chứng build & host**:
     - `check-link`: `LINK_OK`, dùng `31.468 / 32.256 B` (Region A dư `92 B`, Region B dư `696 B`).
     - `test_x100f_active50_resident_core` + `test_x100f_p1_active50_native` (ASan/UBSan, `-Werror`, cấm tuyệt đối gọi `isp_commit`/`osd_sync`): **PASS**.
     - ELF audit: `0` VFP/NEON, `0` literal NVRAM/reload (`0x00BB639C`/`0x00CD431C`/`0x00BE2490`/`0x00B51098`/`0x00BB65C0`/`0x00BB650C`/`0x00C161D8`/`0x014B8B3C`/`0x014B8AC0`), preload gap `0x103000..0x103200` nguyên vẹn.

## Kết quả test phần cứng P1-v7 và bản ứng viên P1-v8

- **P1-v7 (`165dd29`, `ffboot_p1_active50_v7.bin`, SHA-256 `d47de811...120f9`)**:
  - **Live View đổi màu trực tiếp đúng theo từng preset**: **PASS trên máy thật!**
  - **Tên 50 preset + dòng mô tả `style_vi` bên dưới**: **PASS trên máy thật!**
  - **Nguyên nhân JPEG xuất ra bị mất thông số** — bắt gọn từ `ZQP1DBG_v7.BIN` (`ZQP1D7`, SHA-256 `dc91d9d0...344fbe`):
    - `bank0_snap[0..2]` đều giữ nguyên `0x0b08000b` (`raw=11 (PRO Neg Hi)`, `wb=8 (Kelvin)`, `fs=11`) xuyên suốt cuộn & refresh Live View.
    - Chỉ tới `bank0_snap[3]` (lúc bấm OK → `CLOSE_NOTIFY`) mới về `0x00000000`: do chuỗi đóng menu OK (`0x013A4FDC → 0x014BBC30` và `0x013657EC` lưu vị trí con trỏ `prop 0x3C5`) gọi `0x00B51098 → 0x00BE2490 → 0x00BB650C`, **tải lại toàn bộ Bank0 từ NVRAM** mỗi khi bất kỳ thông số hệ thống nào không liên quan lưu xuống NVRAM!
- **Bản ứng viên P1-v8 (`ffboot_p1_active50_v8.bin`, SHA-256 `a06e65b33cb03b6ee6dacce6711a5f8071e40c321195193975551e9057c34937`)**:
  1. **Hook 9 (`tramp_nvram_set` tại `0x00B51098`, 1 lệnh `b`)**: khi đang có recipe đang bật (`g_zqp1_overlay_active == 1`) và stock gọi `0x00B51098(prop, val, bank=0)`, cho stock lưu xuống NVRAM **nguyên vẹn 100% (0 ghi recipe vào NVRAM)**, rồi ngay sau khi `0x00B51098` trả về sẽ đóng dấu lại đúng 13 byte màu của recipe vào Bank0 slot 7 (`0x00BB6FFC`) + 11 hàm đẩy ISP thuần RAM. Nếu người dùng tự chỉnh FilmSim/WB/Color bằng Q-menu / I.Q. stock (khi menu 50 recipe đang đóng), tự động nhả `g_zqp1_overlay_active = 0` để menu stock hoạt động bình thường.
  2. **Đóng dấu lại ngay tại `CLOSE_NOTIFY` (OK)** và khôi phục sạch trên **BACK**.
  3. **Kiểm chứng build & host**:
     - `check-link`: `LINK_OK`, dùng `31.740 / 32.256 B` (Region A dư `92 B`, Region B dư `424 B`).
     - Cả 2 suite ASan/UBSan `-Werror` (gồm cả test mô phỏng NVRAM reload `0x3C5` + tự nhả khi chỉnh Q-menu `0x1D6`): **PASS**.
     - ELF audit: `0` VFP/NEON, `0` literal NVRAM/reload, preload gap `0x103000..0x103200` nguyên vẹn.
  - **Kết quả phần cứng P1-v8**: **FAIL** — boot lên nhưng treo toàn bộ nút bấm (kể cả công tắc nguồn, phải tháo pin; không sinh `ZQP1DBG.BIN`). Nguyên nhân: móc toàn cục vào `0x00B51098` (được gọi trong chuỗi khởi động hệ thống).
- **Bản ứng viên P1-v9 (`ffboot_p1_active50_v9.bin`, SHA-256 `0ea89544c3aeeaa1e3b59ce29b4e2fc5374b52acf9797e4ef96b9f811d3dff1a`)**:
  1. **Trả `0x00B51098` về 100% stock nguyên bản** (0 đụng chuỗi khởi động giống hệt V7).
  2. **Chuyển Hook 9 sang đúng điểm đóng menu `0x013657EC`** (chỉ chạy ngay sau `CLOSE_NOTIFY` tại `0x0136656C`, **không bao giờ chạy lúc boot**), khóa chặt theo `r0 == 0x0D` (`ZQR_REQ_FILM_MENU`) **và** `g_zqp1_overlay_active != 0`. Cho `0x013657EC` lưu con trỏ xong rồi đóng dấu lại đúng 13 byte màu vào Bank0 slot 7 + 11 hàm đẩy ISP thuần RAM.
  3. **Kiểm chứng build & host**: `LINK_OK` (`31.740 / 32.256 B`, Region A dư `92 B`, Region B dư `424 B`), 2 suite ASan/UBSan `-Werror` PASS, ELF audit `0` VFP/NEON, `0` literal NVRAM/reload, `0x00B51098` nguyên bản 100%, preload gap nguyên vẹn.
  - **Kết quả phần cứng P1-v9**: boot thành công, Fn3 mở list + Live View hoạt động, `ZQP1DBG_v9.BIN` (`ZQP1D9`, SHA-256 `a86eb2fe...1f22f0d`) chứng minh **`bank0_snap[0..3]` đều giữ nguyên `0x01010001` (Astia + Daylight) kể cả tại `CLOSE_NOTIFY`** — nhưng ngay sau `CLOSE_NOTIFY` thì Hook 9 tại `0x013657EC` (kèm gọi IPC `hw_rec_setparam()` khi đang đóng menu) làm treo UI. Kiểm tra disassembly `0x01365878` (`cmp r0, #3; popne {fp, pc}`) xác nhận `0x013657EC` với `r0 == 0x0D` **không bao giờ gọi `0x00B51098`**, nên Hook 9 hoàn toàn thừa.
- **Bản ứng viên P1-v10 (`ffboot_p1_active50_v10.bin`, SHA-256 `030b26b1dab4f2019514ce3389866f5c5d023ec6c256917f872ae8837b737149`)**:
  1. **Gỡ bỏ hoàn toàn Hook 9** — quay về đúng **8 hook ổn định tuyệt đối của V7** (cả `0x00B51098` lẫn `0x013657EC` nguyên bản stock 100%).
  2. **Giữ duy nhất bước đóng dấu lại thuần RAM** (`restamp_active_intent_locked`: `hw_set212` + 11 hàm đẩy ISP + WB shift, **0 gọi IPC `hw_rec_setparam()` lúc đóng menu**) ngay trong `CLOSE_NOTIFY` (OK) — bước đã được `ZQP1DBG_v9.BIN` chứng minh giữ nguyên `bank0_snap[3] = 0x01010001`.
  3. **Kiểm chứng build & host**: `LINK_OK` (`31.316 / 32.256 B`, Region A dư `92 B`, Region B dư `848 B`), 2 suite ASan/UBSan `-Werror` PASS, ELF audit `0` VFP/NEON, `0` literal NVRAM/reload, preload gap + `0x00B51098` + `0x013657EC` nguyên bản 100%.
  - **Kết quả phần cứng P1-v10**: boot mượt, Fn3 mở 50 preset + mô tả + Live View đúng màu, bấm OK đóng menu mượt không treo, `ZQP1DBG_v10.BIN` (`ZQP1DA`, SHA-256 `192b8794...50ee62`) xác nhận **`bank0_snap[0..3] = 0x01010001`** nguyên vẹn tới hết `CLOSE_NOTIFY` — nhưng ngay khoảnh khắc thoát menu về màn Live View, hàm thoát menu `0x01478D80` gọi `0x00C161D8(0) → 0x00C0B718 → 0x00C1B6C0 → 0x00B51098 → 0x00BB650C` (đọc lại 3.700 B EEPROM đè sạch Bank0), rồi `0x01478D84` gọi `0x01462440` đẩy lại mặc định EEPROM ra cả Live View lẫn JPEG!
- **Bản ứng viên P1-v11 (`ffboot_p1_active50_v11.bin`, SHA-256 `2fbba36ec735f066cd8b8525b342a359190cbb8dd517f5f5209a816d20450fbc`)**:
  1. **Chốt chặn lá 6 lệnh (`tramp_skip_c1b6c0` tại `0x00C1B6C0`, 0 stack, 0 IPC)**: khi đang có recipe đã bấm OK (`g_zqp1_overlay_active != 0`), trả về `bx lr` bỏ qua duy nhất lệnh lưu `0x2DE` gây reload EEPROM bên trong `0x00C161D8`. Nhờ vậy cả `0x01478D80` (thoát menu về Live View) lẫn `0x014625E0..0x01463144` (chụp JPEG) đều chạy đủ `0x00C161D8` trên Bank0 **giữ nguyên 13 thông số recipe** mà không bao giờ tải lại EEPROM! Khi chưa chọn recipe (`g_zqp1_overlay_active == 0`, gồm cả lúc boot) đi thẳng `0x00C1B6C4` stock 100%.
  2. **Kiểm chứng build & host**: `LINK_OK` (`31.400 / 32.256 B`, Region A dư `92 B`, Region B dư `764 B`), 2 suite ASan/UBSan `-Werror` PASS, ELF audit `0` VFP/NEON, `0` literal NVRAM/reload, preload gap + `0x00B51098` + `0x013657EC` nguyên bản 100%.
  - **Kết quả phần cứng P1-v11**: boot & đóng menu mượt, nhưng thoát về Live View vẫn bị mất màu — chứng tỏ còn caller khác ngoài `0x00C1B6C0` gọi `0x00B51098` / `0x00B51060` → `0x00BB650C` tải lại Bank0 từ EEPROM.
- **Bản ứng viên P1-v12 (`ffboot_p1_active50_v12.bin`, SHA-256 `e614bf048df251d7506876ef6f2aa47e75a6d3bc0ebe01ac95acf5f989ca2ba4`)**:
  1. **Chốt chặn lá 7 lệnh ngay tại 2 cổ chai duy nhất của Bank0↔EEPROM trong toàn bộ 44 MB firmware** (`tramp_guard_bb650c` tại `0x00BB650C` đọc EEPROM → Bank0 và `tramp_guard_bb639c` tại `0x00BB639C` ghi Bank0 → EEPROM; 0 stack, 0 IPC):
     - Lúc boot & khi chưa bật recipe (`g_zqp1_overlay_active == 0`): đi thẳng `0x00BB6510`/`0x00BB63A0` stock 100%.
     - Khi đang áp recipe (`g_zqp1_overlay_active == 1`): cả 2 trả ngay `r0 = 0` (`bx lr`), khóa cứng **0 tải lại EEPROM đè Bank0** (từ mọi caller `0x00B51098`/`0x00B51060` trong toàn bộ firmware) **và 0 ghi recipe xuống EEPROM**.
     - Mọi tùy chỉnh Q-menu/I.Q. stock (ISO/WB/FilmSim/AF...) vẫn ghi vào Bank0 RAM (`0x00BB6FFC`) hoạt động bình thường; tháo pin/SD vẫn về stock nguyên vẹn 100%.
  2. **Kiểm chứng build & host**: `LINK_OK` (`31.456 / 32.256 B`, Region A dư `92 B`, Region B dư `708 B`), 2 suite ASan/UBSan `-Werror` PASS, ELF audit `0` VFP/NEON, `0` literal NVRAM/reload, preload gap + `0x00B51098` + `0x013657EC` + `0x00C1B6C0` nguyên bản 100%.
  - **Kết quả phần cứng P1-v12 (ĐỘT PHÁ LỚN)**: **SD Boot PASS, Fn3 50 recipe + tên + mô tả `style_vi` PASS, Live View xem trước PASS, bấm OK giữ nguyên màu Live View PASS, chụp JPEG ra đúng chuẩn màu & thông số preset PASS!** (`ZQP1DBG_v12.BIN`, SHA-256 `c2f25cc2...a50a4d`, `bank0_snap[0..3] = 0x01010001`, `err = 0`).
  - **Lỗi duy nhất còn lại trên P1-v12**: mở Fn3 → cuộn sang preset khác → bấm **DISP/BACK** không khôi phục màu trước đó mà giữ luôn preset vừa cuộn sang. Nguyên nhân gốc (xác minh từ disassembly `0x013F78F4..0x013F7A48`): hàm xử lý phím **DISP/BACK** `0x013F78F4` có nhánh ngoại lệ riêng tại `0x013F79F8` cho `prop_id == 0x1D6` (Film Simulation) nhảy tới `0x013F7A2C`, cố tình gửi `close_reason = 0x25` thay vì `0x22` (khác với mọi thuộc tính khác rơi xuống `0x013F7A40` gửi `0x22`).
- **Bản ứng viên P1-v13 (`ffboot_p1_active50_v13.bin`, SHA-256 `821ad913b73e1e49d5ce35b6aa7a17e116ad9d762e8db450bd7e75e60fb2fc0b`)**:
  1. **Hook 11 (`tramp_back_key` tại `0x013F78F4`, hàm xử lý phím DISP/BACK; displaced `0xE92D4818 push {r3,r4,fp,lr}`)**:
     - Khi menu Recipe Library đang đóng (`g_zqp1_ui_open == 0`, gồm boot, Q-menu, I.Q. stock): passthrough 4 lệnh không dùng stack, 100% stock.
     - Khi menu Recipe Library đang mở (`g_zqp1_ui_open != 0`): chốt cờ `g_zqp1_back_pressed = 1` rồi trả về `0x013F78F8` stock.
  2. **Tại `CLOSE_NOTIFY` (`zqp1_hook_notify`)**: nếu `g_zqp1_back_pressed != 0`, ép `eff_reason = ZQR_CLOSE_BACK_A (0x22)` và xóa cờ, buộc `restore_baseline()` khôi phục bit-exact trạng thái màu trước khi mở Fn3 (cả 11 thông số + Kelvin + đủ 9 cặp WB shift) + đẩy lại Live View, đồng thời giữ `g_zqp1_overlay_active = g_rt.res.has_committed` (`1` nếu khôi phục về recipe đã bấm OK trước đó để `0x01478D80` không xóa bằng EEPROM, hoặc `0` nếu khôi phục về stock gốc).
  3. **Kiểm chứng build & host**: `LINK_OK` (`31.580 / 32.256 B`, Region A dư `92 B`, Region B dư `584 B`), 2 suite ASan/UBSan `-Werror` PASS (bổ sung test `g_zqp1_back_pressed=1` + `reason=0x25` cho cả BACK lần đầu về stock lẫn BACK sau OK về recipe cũ), ELF audit `0` VFP/NEON, `0` literal NVRAM/reload, preload gap `0x00103000..0x00103200` nguyên vẹn.
  - **Kết quả phần cứng P1-v13 (PASS TOÀN BỘ LUỒNG TÍNH NĂNG P1)**:
    - SD Boot & safe stock boot (tháo thẻ/pin): **PASS**.
    - Fn3 mở danh sách 50 recipe (`01 Sakura Pink Pastel`..`50 Velvet Mauve Portrait`) với tên UTF-16LE sắc nét + mô tả `style_vi`: **PASS**.
    - Live View xem trước đổi màu tức thì khi cuộn: **PASS**.
    - Bấm **OK** giữ nguyên màu Live View & chụp **JPEG** xuất đúng chuẩn màu và thông số preset: **PASS**.
    - Bấm **DISP/BACK** (cả lần đầu về stock lẫn lần sau về recipe đã OK trước đó) khôi phục chính xác màu trước đó: **PASS**.
    - Menu Q-menu / I.Q. stock không bị ảnh hưởng: **PASS**.
    - **Chưa đánh dấu production theo `AGENTS.md`**: còn cần gỡ `ZQP1DBG.BIN` tạm và chạy nghiệm thu dài hạn trên máy thật (50× thay pin, 24h tháo pin chính, readback WB đầy đủ, interrupted save recovery).
- **Bản sạch P1 không log (`ffboot.bin`, SHA-256 `449d5a6553cbc0b7476e8b910320525558381249a92562b78970275e4a4e7b4d`)**:
  1. Gỡ bỏ hoàn toàn mã chẩn đoán tạm `ZQP1DBG.BIN` (`zqp1_dbg_log`, `dbg_push`, `hw_dump_dbg`, `hw_snap_lv`, `hw_snap_bank0`, địa chỉ ghi SD `0x014D5D18`), giữ nguyên 100% 11 hook và hành vi runtime đã PASS trên P1-v13.
  2. **Kiểm chứng build & host**: `LINK_OK` (`29.608 / 32.256 B`, tiết kiệm `1.972 B`, Region A dư `92 B`, Region B dư `2.556 B`), 2 suite ASan/UBSan `-Werror` PASS, ELF audit `0` VFP/NEON, `0` chuỗi `ZQP1DBG`, `0` literal `0x014D5D18` (SD write) & `0` literal NVRAM/reload, preload gap `0x00103000..0x00103200` nguyên vẹn. **Hardware acceptance trên bản sạch này: NOT RUN (chờ test thực tế & nghiệm thu dài hạn theo `AGENTS.md`).**


