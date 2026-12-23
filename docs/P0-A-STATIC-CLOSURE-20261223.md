# P0-A Static Closure Report — X100F 2.12 Owner Full (`bfbdda4c…4358`) — 2026-12-23

Phân tích tĩnh chỉ đọc trên bản `ffboot.bin` Owner Full do chủ dự án cung cấp qua kênh riêng tư (`44.969.984 B`, SHA-256 `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358`, lưu tạm ngoài Git mode `0600`). Không thực thi firmware, không tạo binary SD, không ghi vào máy ảnh hay Git.

---

## Phán quyết tổng hợp

**`P0A_STATIC_CLOSED / L2_EXCLUSION_MECHANISM_PROVEN / CACHE_BUG_PROVEN / ENTRY_ABI_4_HOOKS_PROVEN / HARDWARE_NOT_RUN`**

Ba ẩn số tĩnh lớn nhất của P0 (bộ cấp phát L2 `Z01/Z02`, bảng bảo trì cache `0x00058F84..0x000590B8`, và hợp đồng entry-point cho 3 điểm giữa hàm bị R15 bác) đều đã được đóng bằng bằng chứng từng lệnh ARM32 trên đúng `ffboot.bin` Owner Full.

---

## 1. Đóng Z01 / Z02 — Bộ cấp phát pool L2 (`0x00088000..0x00108000`) & cơ chế Exclusion 1 lệnh

### 1.1. Bằng chứng toàn ảnh (44,97 MB)
Quét toàn bộ 44.969.984 B cho cả cặp `MOVW/MOVT` lẫn aligned 32-bit literal words đối với 3 địa chỉ quản lý L2:

| Biến / hằng | Vai trò | Số `MOVW/MOVT` toàn ảnh | Số literal word 32-bit toàn ảnh | Vị trí duy nhất |
|---|---|---:|---:|---|
| `0x0007F4F0` | Con trỏ đầu free-list L2 (khởi tạo `0` tại `0x588BC`) | **5** | **0** | Chỉ trong `0x5822C..0x588C0` (module MMU) |
| `0x0007F4F4` | Bộ đếm bump high-water-mark L2 (khởi tạo `0` tại `0x588AC`) | **4** | **0** | Chỉ trong `0x58258..0x588B0` (module MMU) |
| `0x00088000` | Nền pool L2 (`512 × 1 KiB`) | **2** | **0** | Chỉ tại `0x5827C` (cấp phát) & `0x5882C` (D-cache clean) |

**Kết luận cứng**: Không có bất kỳ hàm nào khác ngoài module MMU `0x000581EC..0x000588C4` truy cập trực tiếp vào pool L2 hay 2 biến trạng thái của nó.

### 1.2. Cơ chế cấp phát tại `0x000581EC` (`split_section_to_l2`)
- `0x0005822C..0x00058254`: ưu tiên pop từ free-list `[0x0007F4F0]` (các bảng L2 cũ được giải phóng chỉ bởi `0x58448` / `0x5855C` từ các entry L1 đã cấp phát trước đó).
- `0x00058258..0x0005828C`: bump allocator tăng tuyến tính từ đáy lên đỉnh:
  - `0x00058260`: `ldr r3, [0x0007F4F4]`
  - **`0x00058264`**: **`0xE3530C02` — `cmp r3, #512` (`0x200`)**
  - `0x00058268`: `bcs 0x5828C` → trả về `1` (OOM sạch, không ghi đè; `mmu_map` trả `1`, `0x00CCD904` trả `-17`).
  - `0x00058274..0x00058284`: tăng `[0x0007F4F4]` và trả `r7 = 0x00088000 + (r3 << 10)`.
- `0x00058818..0x00058838` (trong `mmu_map`): chỉ clean D-cache trên `[0x00088000, 0x00088000 + ([0x0007F4F4] << 10))` — **không chạm tới các slot phía trên bộ đếm**.
- 7 direct BL callers của `mmu_map` (`0x00058748`):
  - 5 lời gọi lúc boot (`0x588E4..0x58958`): toàn bộ là section 1 MB (`r1 & 0xFFFFF == 0`) → **0 slot L2 lúc boot**.
  - 1 lời gọi guard page 4 KiB tại `0x00CBBCDC` (trong `0x00CBBC7C`, chỉ 1 caller `0x00CD3BCC`).
  - 1 lời gọi wrapper tại `0x00CCD998` (trong `0x00CCD904`, 26 direct BL callers).

### 1.3. Cơ chế Allocator Exclusion cấu trúc (1 word, 4 byte)
Đổi duy nhất lệnh tại **`0x00058264`** (`cmp r3, #512` = `0xE3530C02`) thành:
- **`0xE3530F7B` (`cmp r3, #492`)**: khóa cứng trần L2 tại `0x00103000` → loại trừ tuyệt đối **`[0x00103000, 0x00108000)`** (`20.480 B`, slots 492–511), vẫn chừa **492 bảng L2 (492 MiB)** cho firmware stock.
- Hoặc **`0xE3530F78` (`cmp r3, #480`)**: khóa cứng trần L2 tại `0x00100000` → loại trừ tuyệt đối **`[0x00100000, 0x00108000)`** (`32.768 B`, slots 480–511), chừa **480 bảng L2** cho firmware stock.

*(Kiểm chứng chéo cave `0x001031D8..0x00108000`: 0 layer-C hit; 2 layer-B candidate thô được disassemble loại trừ là hằng số học `0x00104410` cho `udiv` tại `0x0172BCA4` và cặp giả cách nhau 9.224 B tại `0x0163380C`/`0x01635C14`. Đối chứng âm tính `0x00F5A000..0x00F5F000` bắt chính xác 28 hit `0x00F598FC + offset` tới `0x00F5D940`.)*

**Điểm còn lại cho P0-C (trên máy thật)**: đọc đúng 1 word **`[0x0007F4F4]`** sau khi vào Live View + mở menu + chụp ảnh để xác nhận đỉnh sử dụng L2 thực tế thấp xa ngưỡng `480`/`492`, kèm `[0x00108004] == 0x00114C06` (`V10`).

---

## 2. Xác nhận 100% Bug Cache `0x00058F84` & Chuỗi Publish chuẩn

Disassembly chính xác vùng `0x00058F84..0x00059080`:

| Địa chỉ | Lệnh ARM32 | Hợp đồng gọi chính xác |
|---|---|---|
| `0x00058F84` | `mov r2, #1; b 0x00058FA8` | **2 tham số** `(addr r0, len r1)` — Clean+Inv D-cache by MVA (`DCCIMVAC`, bước 64 B) |
| `0x00058F8C` | `mov r2, #2; b 0x00058FA8` | **2 tham số** `(addr r0, len r1)` — Clean D-cache by MVA (`DCCMVAC`) |
| `0x00058F94` | `mov r2, #3; b 0x00058FA8` | **2 tham số** `(addr r0, len r1)` — Inv D-cache by MVA (`DCIMVAC`) |
| `0x00058F9C` | `mov r0, #0; mcr p15,0,r0,c7,c1,0; bx lr` | **0 tham số** — `ICIALLUIS` (broadcast I-cache invalidate toàn bộ inner-shareable cores!) |
| `0x00058FA8` | `cmp r0, #0 ... cmp r2, #1..4` | **3 tham số** `(addr r0, len r1, op r2)`: `op=4` chạy `ICIMVAU` (`0x5903C`) hoặc `ICIALLU` (`0x59078`) |

- **Xác nhận lỗi thật trong tài liệu cũ (`RESIDENT-DESIGN.md` / `APPLIED.md`)**: gọi `0x00058F84(lo, len, 4)` bị ghi đè `r2=1` ở ngay lệnh đầu tiên, **không bao giờ invalidate I-cache**.
- **Chuỗi publish mã chuẩn (khớp nguyên bản với `mmu_map` `0x00058808..0x0005884C`)**:
  ```arm
  dsb sy
  bl  0x00058F84   @ (r0 = lo, r1 = len) Clean + Invalidate D-cache by MVA
  dsb sy
  bl  0x00058F9C   @ ICIALLUIS (broadcast I-cache invalidate)
  dsb sy
  isb sy
  ```

---

## 3. Đóng Hook ABI sạch — Thay hoàn toàn 3 anchor giữa hàm bị R15 bác

Toàn bộ 3 anchor giữa hàm bị R15 §5 bác bỏ (`0x013664E0`, `0x013661DC`, `0x01366564`) đều gọi trực tiếp cùng một function entry chuẩn **`0x014C9248`** (`0xE92D4818`: `push {r3, r4, fp, lr}`, trả về `void`):

- Quét toàn ảnh 44,97 MB: `0x014C9248` chỉ có **đúng 4 direct BL callers**:
  1. `0x013664F8` (`LR=0x013664FC`) — **OPEN** (ngay sau đó `0x0136651C: BL 0x01366F10` phát lệnh mode-3).
  2. `0x013661EC` (`LR=0x013661F0`) — **NAV** (ngay sau đó `0x013661F0..0x01366214` gọi `0x00B520FC`, `0x00B52148`, `0x00B51998` cập nhật bản ghi menu 40 B lên màn hình!).
  3. `0x01366564` (`LR=0x01366568`) — **CLOSE** (ngay sau đó `0x0136656C: BL 0x013657EC` và xóa `active=0` tại `0x01366574`).
  4. `0x01366EE4` (`LR=0x01366EE8`) — Re-entry/refresh (`BL 0x013669DC` + `BL 0x00B51998`).
- Bốn function entry prologue sạch được xác nhận trên binary thật:
  - `0x00BEC034`: `0xE52DB004` (`str fp, [sp, #-4]!`)
  - `0x014CA15C`: `0xE92D4FF0` (`push {r4-r11, lr}`)
  - `0x014C8348`: `0xE92D4870` (`push {r4-r6, fp, lr}`)
  - `0x014C9248`: `0xE92D4818` (`push {r3, r4, fp, lr}`)

---

## 4. Bước tiếp theo sau đóng P0-A

1. **P0-C (chỉ thiết kế — chờ duyệt chủ dự án trước khi xuất thẻ test)**: 1 lần quan sát task-context duy nhất sau FS mount (không chạy ở preload, không ghi NVRAM/C1–C7, có `once_flag`) đọc đồng thời:
   - `[0x0007F4F4]` (đỉnh L2 allocator thực tế), `[0x0007F4F0]` (free-list head), `[0x00108004]` (`V10`), `SCTLR`, `DACR`, và
   - Ring 3 điểm khi bấm Fn3 vật lý trong Live View (`0x01477D28`, `0x00BEDC2C`, `0x00BED8E4`).
2. **P1 (sau khi P0-C xác nhận `[0x0007F4F4] << 480` và Fn3 `slot==2`)**: nối trực tiếp lõi Lean Active-50 (`PR #59`, ARM32 thuần `19.730 B` pre-GC) vào vùng đã loại trừ khỏi L2 bằng lệnh `0x00058264` (`cmp r3, #480` → 32 KiB sạch ở `0x00100000..0x00108000`, hoặc `cmp r3, #492` → 20 KiB ở `0x001031D8..0x00108000`) với 4 entry trampoline chuẩn và chuỗi publish cache `0x00058F84` + `0x00058F9C`.
