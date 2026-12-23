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
| P1-v3 | `b7e719e2…108be6` | **CHƯA CHẠY PHẦN CỨNG** |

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
- Host: `test_x100f_active50_resident_core` PASS, `test_x100f_p1_active50_native` PASS (kiểm tra thứ tự refresh→commit(0x42)→rec_setparam và số lần gọi khớp 51/51). Python: 350/361 PASS, 11 lỗi có sẵn từ trước ở `test_boot_gate`/`test_xpp_snapshot` (thiếu input ngoài, không liên quan P1).

> Host test không phải nghiệm thu phần cứng. Checklist phần cứng hiện tại: SD Boot ✅, Fn3 ✅, 50 tên ✅, điều hướng ✅, JPEG đổi theo recipe ✅ (chưa đối chiếu màu chi tiết), Live View ❌→chờ P1-v3, BACK/C1–C7/stock regression chưa xác nhận đầy đủ.
