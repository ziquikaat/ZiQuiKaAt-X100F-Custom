# Đặc tả gói quan sát P0-C (chỉ đọc, 1 lần duy nhất) — Trình chủ dự án duyệt trước khi chạm thẻ SD

Ngày: 2026-12-23 · Mục tiêu: **Fujifilm X100F firmware 2.12** (Owner Full `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358`).
Trạng thái: **DESIGN_ONLY_AWAITING_OWNER_APPROVAL — CHƯA BUILD BINARY, CHƯA GHI THẺ SD.**

---

## 1. Mục đích (đóng toàn bộ 3 ẩn số phần cứng cuối của P0 trong đúng 1 lần chạy)

Sau khi P0-A tĩnh đã khép (`docs/P0-A-STATIC-CLOSURE-20261223.md`), chỉ còn **đúng 2 nhóm sự thật phần cứng** cần đo trực tiếp trên X100F thật trước khi cho phép build bản thử nghiệm Recipe Library P1:

1. **Nhóm MMU & L2 (`E1..E5`)**:
   - Đọc đỉnh thực tế của bộ đếm cấp phát L2 **`[0x0007F4F4]`** và free-list head **`[0x0007F4F0]`** sau khi vào Live View + mở menu + chụp thử → xác nhận thực tế số slot L2 dùng thấp xa ngưỡng `480` (để khẳng định `0x00058264: cmp r3, #480` hoàn toàn an toàn).
   - Xác nhận **`[0x00108004] == 0x00114C06`** (`V10`: dải `0x100000..0x1FFFFF` vẫn là section RW+Exec+Cacheable sau boot), `[0x0005BACC] == 0x00108000`, `[0x0005BAC8] == 2`, `SCTLR` (`c1,c0,0`), và `DACR` (`c3,c0,0`, kỳ vọng `0x55555555`).
2. **Nhóm Fn3 vật lý & mã lý do OK/BACK (`B-B/B-C`)**:
   - Xác nhận 100% khi bấm nút **Fn3 vật lý** trong Live View: `0x01477D28` nhận `slot == 2` tại `[0x011A8E84]`, `0x00BEDC2C` nhận `r0 == 2` và trả mã assignment hiện tại.
   - Xác nhận giá trị `r2` thực tế truyền vào `0x014C9248(r0=2, ...)` khi nhấn **OK** so với khi nhấn **BACK** trong menu Film Simulation stock (đối chiếu với nhánh `0x22`/`0x24` vs `0x23`/`0x25` tại `0x014C92D4`).

---

## 2. Thiết kế an toàn tuyệt đối (Read-Only Probe, 0 ghi NVRAM/C1–C7/Flash)

### Ràng buộc cứng
- **Nền tảng**: Owner Full SD Boot đã chạy ổn định (`ffsys.bin` `b1e52216…9351` + `FPUPDATE.DAT` `c0d4c319…3f89` + `ffboot_p0c.bin` dẫn xuất tối giản từ `bfbdda4c…4358`).
- **Tuyệt đối KHÔNG ghi NVRAM, KHÔNG ghi C1–C7, KHÔNG ghi NOR Flash, KHÔNG sửa màu/ISP/crop/QoL**.
- **Tuyệt đối KHÔNG gọi `0x014D5D18` ở preload / early-boot** (đã chứng minh rủi ro deadlock ở `4578292c`).
- **Bộ đệm ghi RAM cố định 512 B** (đặt trong vùng đã khóa `0x00100000..0x00100200`, áp dụng 1 lệnh exclusion `0x00058264: cmp r3, #480` = `0xE3530F78`):
  - Header 64 B (`magic = "ZQP0C1\0\0"`, `E1=[0x108004]`, `E2=SCTLR`, `E3_ttbr0=[0x5BACC]`, `E3_gate=[0x5BAC8]`, `E4_l2_count=[0x7F4F4]`, `E4_l2_freelist=[0x7F4F0]`, `E5=DACR`, `ring_count`, `dump_rc`).
  - Ring log 16 mục × 24 B (`384 B`): ghi `{tag, lr, r0, r1, r2, r3}` từ **đúng 3 function-entry hook chỉ đọc** (ghi vào ring rồi nhảy thẳng tiếp sang mã gốc, không đổi bất kỳ thanh ghi/hành vi nào!):
    1. `0x01477D28` (`tag = 1`, kèm đọc byte `[0x011A8E84]` vào trường `r1`).
    2. `0x00BEDC2C` (`tag = 2`, ghi `r0 = slot`, `LR`).
    3. `0x014C9248` (`tag = 3`, ghi `r0 = cmd`, `r1 = req`, `r2 = reason`, `r3 = prop`, `LR`).
  - Path buffer RAM ghi được 32 B: `"A:\\UILOG\\ZQP0C.BIN\0"` (thư mục `UILOG` tạo sẵn trên thẻ test trước khi chạy).
- **Kích hoạt xuất file duy nhất 1 lần (`once_flag`) ở task context sau khi FS đã mount**:
  - Khi người dùng thực hiện **lần đóng menu thứ 2** tại `0x014C9248` (`r0 == 2`, chắc chắn đang chạy trong UI task context sau khi máy đã boot xong, vào Live View, bấm Fn3, mở menu và bấm OK/BACK!) và `once_flag == 0`:
    1. Đặt `once_flag = 1` ngay lập tức (chặn tái nhập).
    2. Chụp tức thời `E1..E5` vào header 64 B.
    3. Gọi `0x00058F84(buf, 512)` (clean+inv D-cache) → `DSB SY`.
    4. Kiểm tra `[0x01C638A4] == 0`, gọi **`0x014D5D18(ram_path, mode=1, buf, 512)`** ghi đúng 512 byte ra `A:\UILOG\ZQP0C.BIN`.
    5. Khôi phục toàn bộ thanh ghi và chạy tiếp `0x014C9248` gốc bình thường.
- **Publish code đúng chuỗi chuẩn P0-A**: `DSB` → `0x00058F84(lo, len)` → `DSB` → `0x00058F9C()` (`ICIALLUIS`) → `DSB; ISB`.

---

## 3. Quy trình kiểm thử trên máy thật (chỉ chạy SAU KHI anh duyệt bản build)

### Chuẩn bị trước khi thử
1. Dùng **thẻ SD test riêng** (đã backup ảnh, có sẵn thư mục rỗng `UILOG/` ở gốc thẻ).
2. Ghi lại trạng thái **C1–C7** và cấu hình **Fn3** hiện tại trước khi thử (đảm bảo đã có bản backup X Acquire gốc để phòng ngừa).
3. Kiểm tra SHA-256 trên thẻ SD cho `ffsys.bin`, `FPUPDATE.DAT`, và `ffboot.bin` (bản `P0-C`) khớp 100% manifest trước khi cắm vào máy.

### Các bước thao tác đúng 30 giây trên X100F
1. Bật máy bằng tổ hợp SD Boot quen thuộc (giữ Rear Command Dial + nút Metering, gạt ON).
2. Đợi vào Live View bình thường.
3. Nhấn **Fn3** mở menu, di chuyển 1 dòng rồi nhấn **BACK** (lần đóng #1 — ghi vào ring).
4. Nhấn **Fn3** mở lại menu, chọn 1 dòng rồi nhấn **OK** (lần đóng #2 — kích hoạt `once_flag` xuất `UILOG/ZQP0C.BIN` 512 byte).
5. Tắt máy bình thường, rút thẻ test, kiểm tra bật máy **không có thẻ test** về stock 100% và kiểm tra C1–C7 không đổi.
6. Gửi đúng file **`UILOG/ZQP0C.BIN` (512 byte)** cho Lead phân tích.

### Điều kiện dừng cứng (Stop Conditions)
- Bất kỳ dấu hiệu nào sau đây → **DỪNG NGAY**, tắt máy, rút thẻ test, bật stock kiểm tra:
  - Hiện màn hình firmware update thay vì SD Boot.
  - Treo màn hình đen > 10 giây, tự khởi động lại, hoặc phím không phản hồi.
  - Bất kỳ thay đổi bất thường nào ở C1–C7 hoặc menu stock.

---

## 4. Điều kiện qua cổng để mở P1 (Build Recipe Library 50 Recipe thật)

P0-C chỉ được công nhận **PASS** khi file `ZQP0C.BIN` (512 B) xác nhận đồng thời:
1. `magic == "ZQP0C1\0\0"`, `dump_rc == 0` (hoặc toàn vẹn 512 B đọc ra từ SD).
2. `E1 ([0x00108004]) == 0x00114C06`, `E3 == (0x00108000, 2)`, `E5 (DACR) == 0x55555555`.
3. `E4 ([0x0007F4F4]) < 400` (xác nhận dư an toàn xa ngưỡng `480`).
4. Ring ghi nhận rõ ràng `tag=1`/`tag=2` với `slot == 2` khi bấm Fn3 và `tag=3` phân tách chính xác `r2` giữa lần bấm **BACK** và lần bấm **OK**.
5. Máy về stock sạch khi rút thẻ, C1–C7 nguyên vẹn 100%.
