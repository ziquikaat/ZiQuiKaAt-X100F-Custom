# Biên bản nghiệm thu phần cứng P0-C (X100F 2.12 thật) — 2026-12-23

Trạng thái: **P0-C HARDWARE PASS (100%)** · Mở cổng chính thức sang **P1 (Build Active-50 Native Recipe Library)**.
Tiến độ nghiệm thu sản phẩm cuối (Checklist 10 tiêu chí trên X100F thật): **1/10** (`[x] SD Boot hoạt động trên X100F thật`; 9 tiêu chí Recipe Library / Fn3 / Preview / OK / JPEG / BACK / C1–C7 / hồi quy chờ nghiệm thu P1–P2).

---

## 1. Danh tính bản build và bằng chứng thu thập (đã ẩn dữ liệu riêng tư)

| Hạng mục | Giá trị xác minh |
| --- | --- |
| Thân máy & Firmware | Fujifilm X100F firmware `2.12` (Owner Full SD Boot carrier) |
| Nguồn `ffboot.bin` gốc (Owner Full) | `44,969,984 B` · SHA-256 `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358` |
| Bản dựng P0-C (`tools/build_p0c_probe.py`) | `44,969,984 B` · SHA-256 `db831e76c3e62698e07beba244bbd90556aa965d5fb9d5d229906798b4ac4129` |
| File kết quả ghi từ máy ảnh thật | `A:\ZQP0C.BIN` (`512 B`) · SHA-256 `1c857540a5a14b43e96b63d62205eed37fb216423b03921f66869bc29c4f487b` |
| Trạng thái máy sau khi rút thẻ test | **Xác nhận bởi Chủ dự án**: bật lại về stock 100%, **C1–C7 nguyên vẹn**, không có lỗi/treo/cập nhật firmware ngoài ý muốn. |

---

## 2. Kết quả giải mã trực tiếp `ZQP0C.BIN` (`python3 -B tools/build_p0c_probe.py parse`)

| Chỉ số | Giá trị đo trên phần cứng thật | Kỳ vọng P0-A | Kết luận |
| --- | --- | --- | --- |
| `magic` / `end_marker_ok` | `"ZQP0C1"` / `true` | `"ZQP0C1"` / `true` | **PASS** — toàn vẹn 512/512 byte |
| `once_flag` / `close_count` / `ring_count` | `1` / `2` / `83` | `1` / `2` / `> 0` | **PASS** — kích hoạt đúng 1 lần duy nhất ở UI task context sau khi mount FS |
| `path_in_ram` | `"A:\\ZQP0C.BIN"` | `"A:\\ZQP0C.BIN"` | **PASS** — `0x014D5D18` xuất SD thành công không deadlock (đóng **Z03/Z05**) |
| `E1` (`[0x00108004]`) | **`0x00114c06`** (`l2=0x00000000`) | `0x00114c06` | **PASS** — `[0x00100000, 0x001FFFFF]` giữ nguyên 1 MiB Section **RW + Exec + Cacheable** |
| `E2` (`SCTLR`) | **`0x00c5187d`** | MMU+D+I+Z bật | **PASS** — chuẩn Cortex-A7 ARMv7-A |
| `E3` (`[0x0005BACC]`, `[0x0005BAC8]`) | **`0x00108000`**, **`2`** | `0x00108000`, `2` | **PASS** — khớp tuyệt đối L1 TTBR0 và core gate |
| `E4` (`[0x0007F4F4]` đỉnh L2, `[0x0007F4F0]`) | **`18` slot**, freelist `0x00000000` | `< 400` slot | **PASS VƯỢT TRỘI** — chỉ dùng `18 / 480` slot (**dư 462 slot an toàn**). Khóa trần `0x00058264: cmp r3, #480` (`0xE3530F78`) chứng minh quyền sở hữu độc quyền cửa sổ 32 KiB `[0x00100000, 0x00108000)` (đóng **Z01 + Z02**) |
| `E5` (`DACR`) | **`0x55555555`** | `0x55555555` | **PASS** — 16 domain ở Client mode |

---

## 3. Hai phát hiện sống còn từ Ring Log (cập nhật trực tiếp vào kiến trúc P1)

1. **Cực trị OK vs BACK tại `0x014C9248(r0=2)` (sửa lại giả thuyết tĩnh cũ):**
   - Ring thực tế ghi nhận:
     - Slot 3 (NAV): `lr=0x013661f0`, `r0=4`, `r1=0x0d`, `r2=0x25`, `r3=0x01d6` (`PROP_FILM_SIM`).
     - Slot 2 (CLOSE #2 — nhấn OK): `lr=0x01366568`, `r0=2`, `r1=0x0d`, **`r2=0x25`**, `r3=0x01d6`.
   - Đối chiếu disassembly `0x014C92D4` → `0x00C036C0` → `0x00BB65C0` (`5.928 B` Bank0 `0x01122E2C` ↔ shadow `0x01124554`) & `0x00BECFF8` (`28 B` `0x01125C7C` ↔ shadow `0x01125C98`):
     - `0x00BB65C0(0)` = **SAVE/COMMIT** (`memcpy(shadow, live, 0x1728)`).
     - `0x00BB65C0(1)` = **ROLLBACK/RESTORE** (`memcpy(live, shadow, 0x1728)` + gọi `0x00BB639C(0x01122E3C)` đồng bộ lại ISP).
     - Kết luận chính xác 100% tại `0x014C92D4`:
       - **`r2 ∈ {0x22, 0x24}` = CANCEL / BACK** (`0x00C036C0(1)` khôi phục trạng thái gốc).
       - **`r2 ∈ {0x23, 0x25}` = CONFIRM / OK** (`0x00C036C0(0)` chốt trạng thái đang chọn).
2. **Xác nhận bắt buộc phải khóa `LR == 0x01477D4C` cho hook Fn3 tại `0x00BEDC2C`:**
   - 14/16 ô cuối của ring là `tag=2`, `lr=0x014a1a68`, `r0=0..6` lặp lại (vòng quét vẽ icon trạng thái 7 nút Fn của UI stock).
   - Vì vậy hook tại `0x00BEDC2C` **chỉ được phép kích hoạt khi `LR == 0x01477D4C && r0 == 2`**; mọi caller khác (kể cả `0x014A1A68`) đi thẳng vào mã gốc stock.

---

## 4. Quyết định cổng P0 → P1

- **Đóng hoàn toàn các điểm nghẽn P0**: `Z01` (code cave ownership), `Z02` (L2 allocator conflict), `Z03` (native SD dump trigger/context), `Z05` (native read-only evidence).
- **Mở cổng P1** theo phê duyệt của Chủ dự án: triển khai, biên dịch ARM32, liên kết vào cửa sổ `[0x00100000, 0x00108000)`, và kiểm chứng host + disassembly + giả lập cho gói tích hợp **Active-50 Recipe Library** trước khi trình duyệt bản test P1 trên máy thật.
