# Kiến trúc tĩnh khép kín: Fn3 → Menu 50 Recipe → Live View → OK/BACK → JPEG (X100F 2.12) — 2026-12-23

Phân tích tĩnh chỉ đọc trên Owner Full `ffboot.bin` (`44.969.984 B`, SHA-256 `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358`). Tiếp nối trực tiếp sau `docs/P0-A-STATIC-CLOSURE-20261223.md` và `PR #59` (`standalone/x100f_active50_resident_core.c`).

> **Trạng thái**: 100% đường gọi tĩnh đã khép và **P0-C đã PASS trên X100F 2.12 thật** (`docs/P0-C-HARDWARE-RECEIPT-20261223.md`: `E1=0x00114c06`, `E4=18/480`, `ZQP0C.BIN` 512 B sạch, về stock + C1–C7 nguyên vẹn). Đã mở cổng **P1**.

---

## 1. Đường kích hoạt phím Fn3 (không đụng NVRAM / `FUNC3_SET`)

Disassembly thực tế `0x01477D28`, `0x00BEDBB0..0x00BEDC44` và `0x01478AD8..0x01478B30`:

1. Khi nhấn bất kỳ phím Fn nào, firmware gọi **`0x01477D28`** (`push {r4, r5, fp, lr}`):
   - Đọc `slot = *(uint8_t *)(0x0119D998 + 0xB4EC)` = `[0x011A8E84]`.
   - Gọi **`0x00BEDC2C(slot)`** (`push {fp, lr}`):
     - Gọi `0x00BEDBB0(slot)` ánh xạ slot → property ID:
       - `slot 0 → 0x1CE` (`FUNC1_SET`), `slot 1 → 0x1CF` (`FUNC2_SET`), **`slot 2 → 0x1D0` (`FUNC3_SET`)**, `slot 3..7 → 0x1D1..0x1D5`.
     - Đọc giá trị gán phím qua `0x00B510B8(prop, 0)`.
   - Nhảy bảng `0x01477D5C[assign_id]`. Với shortcut mở menu (như Film Simulation `assign_id = 9`), nhảy vào nhánh chung **`0x01478AD8`**:
     - Kiểm tra điều kiện hợp lệ của chế độ chụp `0x0147515C(r5)`.
     - Gọi **`0x014AD934(r4)`** → mở menu tương ứng qua controller `0x01363AE4(1, 0x0D, ...)`.

### Cách tích hợp Fn3 sạch 100%
- Hook entry-point chuẩn **`0x00BEDC2C`** (chỉ kích hoạt khi `LR == 0x01477D4C` và `r0 == 2` tức **Fn3** — đã chứng minh thực tế trên P0-C rằng `0x014A1A68` polling `0x00BEDC2C(0..6)` liên tục nên khóa `LR` là bắt buộc):
  - Nếu `r0 != 2` hoặc `LR != 0x01477D4C`: chạy nguyên bản stock → **không ảnh hưởng Fn1, Fn2, Fn4..Fn8 và vòng vẽ icon UI**.
  - Nếu `r0 == 2` và `LR == 0x01477D4C`: gọi `zqr_fn3_open()` (chụp baseline Bank0 + bật cờ `private_session = 1`) và trả về `r0 = 9` (Film Simulation shortcut) mà **không sửa `FUNC3_SET` hay NVRAM**.
  - Mọi guard gốc của Fujifilm (`0x0147515C`) và đường mở menu gốc (`0x014AD934(9)` → `0x01363AE4(1, 0x0D)`) hoạt động tự nhiên như tính năng chính hãng.
  - Khi người dùng mở Film Simulation bằng Q-Menu hoặc Main Menu (`private_session == 0`), toàn bộ menu Film Simulation gốc chạy 100% nguyên bản.

---

## 2. Phân biệt OK vs BACK trực tiếp tại entry `0x014C9248` (ĐÃ CHỨNG MINH TRÊN PHẦN CỨNG P0-C)

Disassembly `0x0136653C..0x0136657C`, `0x014C92D4..0x014C92E8`, `0x00BB65C0` và `ZQP0C.BIN` thật:
- Khi đóng menu (command `r0 == 2` trong `0x01366298`), controller gọi **`0x014C9248(r0=2, r1=req, r2=reason, r3=prop)`** với `reason ∈ {0x22, 0x23, 0x24, 0x25}` (`34..37`):
  - `0x014C92D4`: `cmp r2, #0x22; cmpne r2, #0x24; moveq r0, #1; movne r0, #0` → gọi `0x00C036C0` → `0x00BB65C0(r0)`:
    - `0x00BB65C0(1)` khôi phục bản shadow `0x01124554 → 0x01122E2C` (`0x1728 B`) + gọi `0x00BB639C` đồng bộ ISP.
    - `0x00BB65C0(0)` chốt bản live `0x01122E2C → 0x01124554` (`0x1728 B`).
  - **ĐÃ CHỨNG MINH TRÊN MÁY THẬT (`ZQP0C.BIN` slot 2 = `r2=0x25` khi nhấn OK)**:
    - **`r2 ∈ {0x23, 0x25}`** = nhánh xác nhận/commit (**OK**).
    - **`r2 ∈ {0x22, 0x24}`** = nhánh hủy/khôi phục (**BACK**).
- Nhờ hook entry `0x014C9248` (`push {r3, r4, fp, lr}`, trả `void`):
  - `LR == 0x013664FC` (OPEN): bỏ qua ghi stock notify, để `0x0136651C (BL 0x01366F10)` mở UI bình thường.
  - `LR == 0x013661F0` (NAV): áp dụng temporary preview Bank0/ISP cho `index` (`0..49`), bỏ qua ghi stock, rồi trả về `0x013661F0` để `0x00B51998` cập nhật ngay màn hình LCD/EVF!
  - `LR == 0x01366568` (CLOSE): nếu `r2 ∈ {0x23, 0x25}` (OK) → chốt màu đang preview (và cập nhật shadow `0x00C036C0(0)` để đồng bộ phiên kế tiếp, **0 ghi C1–C7/NVRAM**); nếu `r2 ∈ {0x22, 0x24}` (BACK) → khôi phục từng byte `baseline` + làm mới Live View; rồi trả về `0x01366568` để `0x01366574` xóa `active = 0` bình thường!

---

## 3. Hiển thị tên 50 Recipe gốc lên màn hình LCD/EVF (`0x00B51848` & `GetString 0x025DAB10`)

Disassembly thực tế descriptor `FILM_SIM` (`0x00E85E94`), trình tạo bản ghi 40 B (`0x00B51848..0x00B51990`) và `GetString` (`0x025DAB10..0x025DAB8C`):

1. **Cấu trúc descriptor menu 40 byte** (`0x00E85E94`):
   - `+0x00`: `0x01D6030D` (`req_id=0x0D`, `style=0x03`, `prop=0x01D6`)
   - `+0x04`: `11` (số dòng mỗi trang — `0x00B51970` tính tự động số trang `(count + 11) / 11` = 5 trang cho 50 recipe!)
   - `+0x10`: con trỏ tới **bảng dòng** (`8 B/dòng`: `{ uint32_t token; uint32_t sub_ptr_or_0; }`, kết thúc bằng `0x7FFFFFFE`). Với 50 recipe: `token = 0x100..0x131`, kích thước `(50 + 1) × 8 = 408 B`.
   - `+0x14`: con trỏ tới **bảng hiển thị** (`48 B/dòng` = 6 cặp 8 B; ở `FILM_SIM`, mỗi dòng mang `icon=0x044A`, `str_id` chính tại `+0x08`, `0xFF000000 | str_id` tại `+0x10`). Với 50 recipe: `50 × 48 = 2.400 B`.
2. **Cách render tên không xung đột chuỗi gốc qua `GetString(str_id r0, line_idx r1)` tại `0x025DAB10`**:
   - Disassembly `0x025DAB1C..0x025DAB28` chứng minh toàn bộ `str_id` stock nằm trong dải **`1..2808` (`0x0001..0x0AF8`)**; mọi `str_id > 2808` đều trả về `NULL`.
   - `GetString` trả về con trỏ chuỗi **UTF-16LE** kết thúc bằng `0x0000`.
   - Gán cho 50 Recipe các **`str_id` riêng `0x7000..0x7031` (`28672..28721`)** (nằm ngoài hoàn toàn `1..2808`), và đặt 1 entry-point hook nhỏ tại `0x025DAB10` (`push {r3, r4, fp, lr}; add fp, sp, #12`):
     - Nếu `0x7000 <= r0 < 0x7032`: trả thẳng con trỏ chuỗi UTF-16LE `01 Sakura Pink Pastel`..`50 Velvet Mauve Portrait` từ pool riêng!
     - Mọi `r0` khác: chạy thẳng `0x025DAB18` gốc → **0% ảnh hưởng mọi chuỗi và ngôn ngữ gốc của máy ảnh**.

---

## 4. Tổng ngân sách RAM trong cửa sổ 32 KiB đã loại trừ khỏi L2 (`0x00100000..0x00108000`)

Với lệnh loại trừ L2 đơn lẻ tại `0x00058264`: `0xE3530C02` (`cmp r3, #512`) → **`0xE3530F78` (`cmp r3, #480`)**, toàn bộ 32.768 B `[0x00100000, 0x00108000)` bị loại trừ cấu trúc khỏi bộ cấp phát L2 (trừ `304 B` preload gốc ở `0x103000..0x1030EF` & `0x103198..0x1031D7` → còn **`32.464 B` khả dụng**, chia thành 2 khối liên tục `12.288 B` tại `0x100000..0x103000` và `20.008 B` tại `0x1031D8..0x108000`):

| Thành phần | Kích thước đo thực tế (Cortex-A7 ARM32 thuần) | Vị trí dự kiến |
|---|---:|---|
| Lean ARM32 code + `.rodata` (8 unit, **chưa `--gc-sections`**) | 13.074 B | Khối 2 (`0x1031D8..`) |
| Gói 50 recipe `host-extended-50.zqf` (SHA `9b5617e4…`) | 4.816 B | Khối 1 (`0x100000..`) |
| Bảng hiển thị 50 dòng (`50 × 48 B`) | 2.400 B | Khối 1 |
| Pool tên UTF-16LE 50 recipe (`01 `..`50 `) | 2.200 B | Khối 1 |
| Bảng dòng 50 recipe + terminator (`51 × 8 B`) + descriptor 40 B | 448 B | Khối 1 |
| Runtime `sizeof(zqr_resident)` trên ARM32 | 1.840 B | Khối 1 |
| **TỔNG CỘNG (trước `--gc-sections`)** | **24.778 B** | **Dư `7.686 B` (~7,5 KiB)** cho trampolines & stack guard! |
