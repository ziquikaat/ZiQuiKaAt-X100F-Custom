# Đo kích thước ARMv7-A Cortex-A7 cho lõi Active-50 Recipe Library — 2026-12-23

Biên dịch trực tiếp mã nguồn freestanding C99 hiện có của ZiQuiKaAt-FujiOS bằng `Ubuntu clang 18.1.3` (`--target=armv7a-none-eabi -mcpu=cortex-a7 -Os -ffreestanding -fno-builtin -fno-unwind-tables -fno-asynchronous-unwind-tables -ffunction-sections -fdata-sections -Wall -Wextra -Werror`) với cờ:
`-DZQ_EXTENDED_FORMAT=1 -DZQP_COMPACT_DIRECT=1 -DZQ_X100F_212_READ_ONLY_NATIVE=1 -DZQ_X100F_212_NATIVE_TRANSACTION=1`.

> Đây là số đo **compile-only ET_REL** (chưa link cố định, chưa `--gc-sections`, chưa thực thi trên máy thật). Không chứng minh quyền sở hữu vùng RAM hay an toàn phần cứng.

---

## 1. Số đo từng module (`.text` / `.rodata`, `.data = 0`, `.bss = 0`)

| Module | ARM32 (`-marm`) | Thumb-2 (`-mthumb`) | Vai trò trong kiến trúc Native Controller |
|---|---:|---:|---|
| `recipe_arm_memory.o` | 240 B | 126 B | Freestanding `memcpy`/`memset`/`memcmp` |
| `recipe_core.o` | 2.867 B | 1.875 B | Xác thực định dạng ZQF2, CRC32, kiểm tra trường |
| `recipe_compact.o` | 2.253 B | 1.555 B | Đọc bản ghi compact không cấp phát heap |
| `recipe_apply.o` | 1.104 B | 670 B | Hợp đồng áp dụng & rollback fail-closed |
| `x100f_recipe_projection.o` | 1.974 B | 1.372 B | Ánh xạ trường logic sang mã native X100F 2.12 |
| `x100f_recipe_ram.o` | 1.028 B | 668 B | Trình đọc read-only trên khối ZQF2 trong RAM |
| `x100f_native_color_read.o` | 1.160 B | 688 B | Đọc 2 lượt slot 7 qua stock getter `0x00BE2500` |
| *`recipe_picker.o`* | *3.036 B* | *1.998 B* | *Không cần nếu dùng stock controller `0x1363AE4`* |
| *`recipe_scene.o`* | *4.508 B* | *2.836 B* | *Không cần nếu dùng stock controller `0x1363AE4`* |
| *`x100f_native_recipe_scene.o`* | *4.084 B* | *2.482 B* | *Thay bằng adapter gọn nối trực tiếp 4 entry hook* |

---

## 2. So sánh ngân sách bộ nhớ với cửa sổ ứng viên `20.008 B` (`0x001031D8..0x00107FFF`)

| Phương án kiến trúc | Mã + `.rodata` (pre-GC) | + Gói `host-extended-50.zqf` (4.816 B) | + Dữ liệu menu/state ước tính (~1.8 KiB) | Dư địa so với `20.008 B` |
|---|---:|---:|---:|---|
| **Full 10 modules — ARM32** | 22.254 B | 27.070 B | ~28.9 KiB | **VƯỢT TRẦN (`-8.9 KiB`)** |
| **Full 10 modules — Thumb-2** | 14.270 B | 19.086 B | ~20.9 KiB | **VƯỢT TRẦN (`-0.9 KiB`)** + rủi ro interworking ARM/Thumb |
| **Lean 7 modules (Stock Controller) — ARM32 thuần** | **10.626 B** | **15.442 B** | **~17.3 KiB** | **VỪA KHÍT, DƯ ~2.7 KiB** (chưa kể `--gc-sections` giảm thêm) |
| **Lean 7 modules — Thumb-2** | 6.954 B | 11.770 B | ~13.6 KiB | Dư ~6.4 KiB *(cần xác minh interworking)* |

---

## 3. Quyết định kiến trúc (Tech Lead)

1. **Chốt hướng `Lean 7 modules — ARM32 thuần`**:
   - Dùng trực tiếp stock menu controller (`0x1363AE4` + 4 entry hook sạch `0x00BEC034`, `0x014CA15C`, `0x014C8348`, `0x014C9248`) thay vì nhân đôi `recipe_picker.c` / `recipe_scene.c`.
   - Tiết kiệm **11.628 B** ở chế độ ARM32 thuần, loại bỏ hoàn toàn rủi ro ARM/Thumb interworking với firmware stock X100F 2.12 (toàn bộ ARM32).
   - Tổng ngân sách kèm sẵn toàn bộ 50 recipe (`host-extended-50.zqf`, 4.816 B) chỉ khoảng **~17.3 KiB** (trước `--gc-sections`), gọn dưới trần `20.008 B`.
2. **Ràng buộc P0-A vẫn giữ nguyên (fail-closed)**:
   - Vừa khít `20.008 B` **KHÔNG** thay thế chứng minh L2 allocator exclusion cho `0x001031D8..0x00107FFF` (xem `tools/x100f_p0b_resident_contract.py` và `docs/P0-NEXT-JOBS-POST-4578292C.md`).
   - Không tạo binary SD hay chạy trên máy ảnh thật trước khi P0-A (L2 + cache table `0x00058F84..0x00058FB0`) và P0-C (xác nhận thực đo `[0x00108004]` + Fn3 vật lý) được khép.
