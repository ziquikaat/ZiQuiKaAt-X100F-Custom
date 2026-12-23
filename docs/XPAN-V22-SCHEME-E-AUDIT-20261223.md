# Audit đối chiếu `x100f-xpan-mod` v2.2 (Scheme E) — 2026-12-23

Phạm vi: phân tích tĩnh, chỉ đọc mã nguồn công khai của `LUJUNRU123456/x100f-xpan-mod` tại commit `05f36ecba833` (phát hành ngày 2026-12-22, `GPL-2.0-only`), đối chiếu với các bằng chứng đã xác minh của ZiQuiKaAt-FujiOS cho đúng **Fujifilm X100F firmware 2.12** (tính đến `PR #50` commit `4578292c`).

- Tệp nguồn đã đọc (ngoài repo, chỉ đọc):
  - `scripts/build_scheme_e.py` (1.607 dòng, SHA-256 `4cb7d7d3d26ba2c62a6775457d0dd3ebe33bf6c876df732c13e45c7a2fb57de4`)
  - `build.py` (214 dòng, SHA-256 `bea60856eab0a36eb6ca53bd5e701fbc0b103f1ac7cdf5413ab2f3e2dc8f030c`)
- Không chạy script XPan, không tạo binary SD, không sao chép mã GPL-2.0-only vào cây nguồn chính, không khẳng định an toàn phần cứng từ báo cáo bên thứ ba.

---

## 1. Tóm tắt phán quyết

**`REFERENCE_INSIGHTS_EXTRACTED / DO_NOT_REUSE_DIRECTLY / L2_AND_NVRAM_GATES_STILL_BLOCKED`**

`build_scheme_e.py` mang lại **3 xác nhận chéo kỹ thuật rất giá trị** cho hướng đi của FujiOS (đặc biệt là mẫu gọi `0x014D5D18` trong task context và phát hiện nguy cơ bug tham số `r2` tại `0x00058F84`), nhưng **vi phạm trực tiếp ít nhất 4 điều kiện cứng** của ZiQuiKaAt-FujiOS (xung đột L2 pool chưa chứng minh exclusion, ép bật QoL ghi C1–C7/NVRAM, buộc theo slot C1–C7 thay vì menu Fn3 độc lập 50 recipe, và dùng chuỗi Micro Hook1/2/3 thiếu fail-stop/rollback).

---

## 2. Những điểm khớp chéo độc lập với bằng chứng X100F 2.12 của FujiOS

| Thành phần | Trong `build_scheme_e.py` (`05f36ecba833`) | Đối chiếu với bằng chứng FujiOS (`4578292c`) | Giá trị kỹ thuật |
|---|---|---|---|
| **SD File I/O wrapper `0x014D5D18`** | `SD_RW_FILE_ADDR = 0x014D5D18`, gọi `(r0=path_in_RAM, r1=0 [read], r2=dst, r3=23328) -> r0==0`. Dùng buffer ghi được `STATE+0x10 = "A:\LUTS\L00.BIN\0"`. | **KHỚP HOÀN TOÀN** với `DEEP-AUDIT.md` (`4578292c`) & `RAM-DUMP-EXPORT-REPORT.md` (`edba06d5`): `0x14D5D40` ép ghi `'A'` vào `[path]`, nên path bắt buộc nằm ở RAM ghi được; `mode=0` đọc, `mode=1/2` ghi/nối. | Xác nhận chéo độc lập: `0x014D5D18` thực sự được dùng ở **task context sau khi FS mount** (không bao giờ gọi ở preload/early-boot). |
| **Gọi `0x014D5D18` kèm cache DMA** | Trước khi gọi `0x014D5D18`, gọi `0x00058F84(dst, size)`; sau khi đọc OK (`r0==0`), gọi `0x00058F94(dst, size)` để invalidate D-cache trước khi CPU đọc dữ liệu DMA. | Khớp với tính chất vùng `0x00000000..0x3FFFFFFF` cacheable (Zaka Round 2 V9/V14). | Quan trọng nếu FujiOS dùng `0x014D5D18` để đọc `host-extended-50.zqf` (4.816 B) hoặc ghi file RAM dump (phải clean D-cache trước DMA ghi, inv sau DMA đọc). |
| **Phát hiện nguy cơ BUG gọi `0x00058F84` trong `APPLIED.md` / `RESIDENT-DESIGN.md`** | `build_scheme_e.py` khai báo 3 entry 2-tham-số riêng biệt: `0x00058F84` (clean+inv D), `0x00058F8C` (clean D), `0x00058F94` (inv D) — chỉ truyền `(r0, r1)`, KHÔNG truyền `r2`. | Zaka Round 2 §1 (`2aada526`) ghi nhận đúng opcode tại `0x00058F84` là **`0xE3A02001` (`mov r2, #1`)**. | **CẢNH BÁO ĐỎ**: `RESIDENT-DESIGN.md` (`1a3a6a3a`) và `APPLIED.md` (`f1fda744`) ghi gọi `0x58F84(lo, len, 1)` rồi `0x58F84(lo, len, 4)`. Nếu `0x00058F84` mở đầu bằng `mov r2, #1`, lệnh gọi thứ hai sẽ **bị ghi đè `r2=4 -> 1` và KHÔNG BAO GIỜ invalidate I-cache**! Zaka cần kiểm tra ngay disassembly `0x00058F84..0x00058FB0` để xác định đúng entry cho `op=4` (I-cache inv). |
| **uITRON/ThreadX `0x00057E20`** | `OS_GET_TID_ADDR = 0x00057E20`, kèm `0x0004E9D4` (`get_pri`), `0x0004A620` (`chg_pri`), `0x0004DE9C` (`sleep`). | `0x00057E20` khớp trực tiếp với `DEEP-AUDIT.md` (`0x14D5D48 bl CCA5A8 -> bl 57E20`). Ba hàm còn lại chưa được FujiOS xác minh độc lập trên `ffboot.bin`. | Ứng viên API kernel cần giữ dạng *chưa xác minh* cho đến khi Zaka kiểm disassembly trên Owner Full. |

---

## 3. Các điểm XPan v2.2 CHƯA CHỨNG MINH hoặc VI PHẠM yêu cầu FujiOS (KHÔNG ĐƯỢC BÊ NGUYÊN)

### 3.1. Xung đột L2 Allocator Pool (`0x00088000..0x00108000`) — CHƯA ĐƯỢC GIẢI QUYẾT
`build_scheme_e.py` đặt đồng thời 2 cụm payload nằm trọn trong pool bảng trang L2 512 KiB:
- Cụm Scheme E: `0x000E4000..0x000F9000` (84 KiB: bảng filter 48 KiB + state 64 B + LUT 23.328 B + chunk 256 B + ARM32 code 4 KiB).
- Cụm v2.1 giữ lại: `0x00103000..0x00106000` (tables, Hook1/2/3, engine, string/menu blobs).

Bình luận trong mã nguồn XPan chỉ khẳng định *"Kernel L2 page table pool starts at 0x00088000 (uses <16 KB of 512 KB)"* mà **không có**:
- Chứng minh tĩnh về cấu trúc/đỉnh cấp phát thực tế của hàm cấp phát L2 (`0x000580D0` / `0x00058748`),
- Chứng minh loại trừ allocator (`allocator exclusion`) trong suốt phiên hoạt động (Live View, quay phim, phát lại, menu, `mmu_map` runtime tại `0xCBBCCC` / `0xCCD998`),
- Kiểm chứng `[0x00108004] == 0x00114C06` (Zaka V10).

→ Theo tiêu chuẩn `AGENTS.md`, `FJ-060`, `FJ-064` và `R15`, đây vẫn là **giả thuyết chưa được chứng minh**, KHÔNG phải quyền sở hữu vùng nhớ. Tuy nhiên, nó **chỉ ra đúng hướng kiểm chứng định lượng (P0-A)**: nếu chứng minh được tĩnh + thực đo rằng L2 allocator chỉ dùng một dải thấp cố định/có chặn trên rõ ràng (ví dụ dưới `0x00090000` hoặc có thể giới hạn sạch), thì bài toán chỗ đặt 20 KiB cho FujiOS sẽ mở khóa hoàn toàn.

### 3.2. Ép bật QoL tự ghi NVRAM / C1–C7 và ép patch Crop 4:3/XPan
- Trong `build.py` (dòng 142–152) và `build_scheme_e.py` (dòng 1460–1524), chế độ `--true-3dlut` **không nhận cờ `--no-qol` hay `--no-43`**.
- `build_scheme_e.py` **vô điều kiện** gắn:
  - `CUSTOM_AUTO_SAVE_ADDR` (tự động ghi ngược vào C1–C7/NVRAM),
  - `CUSTOM_KELVIN_GUARD_ADDR`, `CUSTOM_WBSHIFT_COPY_ADDR`, `WB_KELVIN_SHIFT_KEEP_ADDR`, `BASE_WBSHIFT_RESTORE_ADDR`,
  - Toàn bộ patch mở khóa 4:3, XPan 65:24, 2.35:1 và `GetString` hook.
- Điều này **trái hoàn toàn** yêu cầu kỹ thuật của ZiQuiKaAt-FujiOS: không ghi NVRAM, không ghi đè C1–C7, không sửa chức năng gốc (tỉ lệ khung hình/menu khác).

### 3.3. Kiến trúc màu vẫn trói vào C1–C7, chưa phải Recipe Library Fn3 độc lập
- `find_filter_index` đọc `ACTIVE_CUSTOM_SLOT_ADDR` và khớp theo cặp `(active_slot C1..C7, ctx[0x52] film_sim)` — không giải quyết bài toán chọn 50 Recipe độc lập bằng nút **Fn3** với Live View preview tức thời và nút **BACK** khôi phục trạng thái gốc.
- Ngoài ra, `hook_still_isp` (`0x014D7860`) chỉ chạy khi chụp still (buộc Still ISP về PROVIA rồi áp 3D LUT lên buffer YCbCr 4:2:2 tại `0x015C571C` / `0x015C1D38` trước JPEG encoder); còn Live View vẫn dựa vào 6 hook ISP phần cứng cũ của v2.1.

### 3.4. Chuỗi Micro Stage-1 & rủi ro đồng thời (Concurrency)
- Chỉ chạy trên Micro Stage-1 `ffboot.bin` (~1,03 MB, Hook1/Hook2/Hook3), vẫn còn nguyên các rủi ro chưa đóng của `FJ-059` / `S01–S02` (không có transaction trước khi publish, không có fail-stop/rollback khi loader lỗi).
- `SCHEME_E_STATE_ADDR` và `SCHEME_E_LUT_ADDR` là buffer toàn cục không có khóa; trong `grade_ycbcr_buffer`, bình luận ghi hạ ưu tiên xuống `240` nhưng hằng số thực tế trong mã là `SCHEME_E_LOW_PRI = 14`, và việc gọi `0x014D5D18` chia sẻ handle toàn cục `[0x1C638A4]` chưa có chứng minh loại trừ tái nhập (reentrancy) khi chụp liên thanh.

---

## 4. Giá trị rút ra để áp dụng an toàn cho đường găng P0 của FujiOS

1. **Kiểm tra ngay bảng hàm cache `0x00058F84..0x00058FB0`** (xem §2) — sửa lỗi tiềm ẩn trong `RESIDENT-DESIGN.md` / `APPLIED.md` trước khi viết bất kỳ mã publish resident nào.
2. **Tái xác nhận hướng đọc/ghi SD qua `0x014D5D18` ở task context sau FS mount**:
   - Phục vụ **P0-C** (xuất dữ liệu quan sát/RAM dump có giới hạn sau khi vào Live View/menu, KHÔNG gọi ở preload).
   - Phục vụ **P0-A (phương án giảm footprint)**: về lâu dài, gói `host-extended-50.zqf` (4.816 B) có thể đọc theo nhu cầu từ thẻ SD ở task context bằng `0x014D5D18` (kèm cache clean/inv đúng quy trình), giảm áp lực tìm một dải RAM liên tục quá lớn.
3. **Chỉ định rõ bài toán P0-A cho Zaka**: thay vì tìm zero cave ngoài L2 (đã hết chỗ sau R15), hãy kiểm chứng tĩnh cơ chế cấp phát của pool L2 `0x00088000..0x00108000` (cả phần thấp lẫn tuyên bố `<16 KB` của XPan v2.2 quanh `0x000E4000..0x000F9000` và `0x001031D8..0x00107FFF`), rồi khóa bằng đọc thực tế `[0x00108004]` + metadata allocator L2.
4. **Dữ liệu tham khảo cho P2 (không đưa vào P0)**: `0x014D7860` / `0x015C571C` / `0x015C1D38` là điểm tham chiếu có giá trị cho mục tiêu P2 (3D LUT / mô phỏng màu nâng cao sau này), nhưng hiện tại **giữ ngoài phạm vi P0** theo đúng chỉ đạo của Tech Lead.
