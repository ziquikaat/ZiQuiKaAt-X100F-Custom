# Đề bài kỹ thuật đường găng P0 (tiếp nối sau `4578292c`) — 2026-12-23

Mục tiêu: Đóng 3 nút thắt P0 còn lại trên đường **SD Boot → Fn3 → 50 Recipe Library → Live View → OK/BACK → JPEG** cho **Fujifilm X100F firmware 2.12**, tuyệt đối **không làm lại** các phần đã hoàn thành.

### Đầu vào cố định (bắt buộc kiểm hash trước khi chạy)
- Owner Full `ffboot.bin`: `44.969.984 B`, SHA-256 `bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358`
- Official `FPUPDATE.DAT`: `53.544.672 B`, SHA-256 `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89`
- Active 50-recipe ZQF2 (`PR #57`): `4.816 B`, SHA-256 `9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269`
- Trạng thái đã đóng (KHÔNG lặp lại):
  - M01 lỗi assert `0x13664E0` đã sửa và PASS trên Unicorn (`9dcb8344`).
  - Cave `0x00F5A000..0x00F5F000` đã bị bác bỏ dứt điểm (R15 `22d32d09`, nằm trong object `0x00F598FC`).
  - `0x41000000` đã bị bác bỏ dứt điểm (Round 2 `2aada526`, MMU ánh xạ RO + XN + non-cacheable).
  - `TTBR0 = 0x00108000` (trần cứng), `0x00000000..0x3FFFFFFF` là RW/Exec/Cacheable, `DACR = 0x55555555` (FACT, `2aada526`).
  - `0x014D5D18` bị chặn tuyệt đối ở early-boot/preload (`DEEP-AUDIT.md`, `4578292c`).

---

## JOB P0-A (Giao: Zaka) — Khóa tĩnh L2 Allocator, sửa lỗi cache publish `0x00058F84`, và phân loại delta Owner Full

**Chế độ**: Chỉ đọc / phân tích tĩnh trên Owner Full `bfbdda4c…4358` (và đối chiếu bản phân tích `adf69277…dbec`). **Không build SD, không chạy máy thật.**

### Nhiệm vụ bắt buộc (4 đầu việc hẹp, không quét rộng)
1. **Đóng bài toán quản lý pool L2 `0x00088000..0x00108000` (Z01/Z02)**:
   - Disassemble trọn vẹn hàm tạo L2 coarse table `0x000580D0`, `0x00058748` (`mmu_map`), cùng mọi hàm cấp phát/thu hồi slot trong dải `0x00088000..0x00108000` (từ 7 direct BL callers của `0x00058748` và 2 runtime callers đã biết `0x00CBBCCC`, `0x00CCD998`).
   - Trả lời định lượng:
     - L2 allocator cấp phát theo chỉ số tăng dần từ `0x00088000`, free-list hay bitmap? Địa chỉ biến trạng thái (counter / bitmap / head) ở đâu?
     - Có cơ chế giới hạn số slot hoặc bảo lưu (reservation) hợp lệ trước khi tải vào `0x001031D8..0x00107FFF` (20.008 B) hoặc dải trên `0x000E4000..0x000F9000` (dải mà XPan v2.2 giả định không dùng tới) hay không?
     - Liệt kê tối đa số trang L2 có thể được cấp phát tại boot và tại runtime (`0x00CBBCCC`, `0x00CCD998` và các caller khác của `0x00058748`).
2. **Kiểm chứng & sửa gấp hợp đồng gọi cache maintenance `0x00058F84..0x00058FB0`**:
   - Đối chiếu phát hiện từ `docs/XPAN-V22-SCHEME-E-AUDIT-20261223.md`: `0x00058F84` bắt đầu bằng `0xE3A02001` (`mov r2, #1`), nên gọi `0x58F84(lo, len, 4)` như ghi trong `RESIDENT-DESIGN.md` / `APPLIED.md` có nguy cơ **bị ghi đè `r2=1` và không bao giờ invalidate I-cache**.
   - Xuất bảng chính xác: địa chỉ entry cho từng thao tác (`clean+inv D`, `clean D`, `inv D`, `inv I by MVA`, `ICIALLU`), yêu cầu tham số `(r0, r1[, r2])`, và thanh ghi bị clobber.
3. **Phân loại 3 delta trong module persistence (`0xCC0B0C`, `0xCC17A8`, `0xCC1904`) — ĐÃ ĐƯỢC CHỦ DỰ ÁN XÁC NHẬN (E6 CLOSED)**:
   - Chủ dự án xác nhận Owner Full (`bfbdda4c`) là bản đã boot ổn định với preload `0x103000`/`0x103198` và hai BL retarget `0xCC0B0C`/`0xCC1904 -> 0xCC17A8` (stock + marker/preload carrier có chủ đích, không phải dư lượng V4 picker). Chỉ cần giữ đối chiếu hash trong báo cáo P0-A, không sửa đổi.
4. **Đánh giá phương án giảm footprint (nếu không khóa được khối 20 KiB liên tục)**:
   - Xác định kích thước resident tối thiểu nếu **không** nhúng `host-extended-50.zqf` (4.816 B) + bảng tên (~1 KiB) cố định trong RAM boot, mà nạp động bằng `0x014D5D18` sau khi FS sẵn sàng (trong task context).

### Tiêu chí nghiệm thu P0-A
- Một báo cáo duy nhất nêu rõ: (a) cấu trúc + biến quản lý L2 allocator và phán quyết `L2_BOUND_PROVEN` hay `L2_BOUND_NEEDS_RUNTIME_READ` (nêu đúng 1–4 địa chỉ word cần đọc thực tế), (b) bảng gọi cache chính xác ở `0x00058F84..0x00058FB0`, (c) phân loại `0xCC0B0C`/`0xCC17A8`/`0xCC1904`.
- Không chế tạo địa chỉ, không kết luận "vô chủ" chỉ từ byte 0.

---

## JOB P0-B (Giao: Muse + Zaka phối hợp) — Thiết kế lại Hook ABI sạch (thay 3 anchor giữa hàm) & giải mã nguyên nhân treo V4

**Chế độ**: Phân tích tĩnh + kiểm chứng Unicorn trên host. **Không tạo SD artifact, không thử máy thật.**

### Bối cảnh cần sửa ngay
1. R15 §5 (`22d32d09`) chỉ rõ trong 6 anchor của `HOOK-ABI.md`:
   - 3 entry thật: `0x00BEC034`, `0x014CA15C`, `0x014C8348`.
   - **3 điểm KHÔNG phải function entry**: `0x013664E0` (giữa hàm, đọc `r5` đang sống), `0x013661DC` (giữa hàm, đọc `[fp,#-0x2c]`), `0x01366564` (nửa sau của `bl 0x14C9248`).
2. Script controller host (`lead_private50_native_controller_session.py`, `9dcb8344`) vẫn đang đặt cấu trúc private ở `0x41000000` (đã chứng minh RO/XN trên máy thật).
3. Bản thử V4 resident trước đó (`2b6f2665`) boot treo trên máy thật ngay khi bật hook (trong khi E5 V3 không hook vẫn boot bình thường).

### Nhiệm vụ bắt buộc
1. **Thay 3 điểm giữa hàm bằng entry-point / callee-wrapper ABI chuẩn**:
   - Kiểm tra đầy đủ hàm `0x014C9248` (mà cả `0x13664E0`, `0x13661DC`, `0x1366564` đều liên quan trực tiếp) và hàm bao quanh `0x1366418` / `0x1366574` / `0x1365E2C`.
   - Đề xuất bộ hook **chỉ đặt tại function prologue chuẩn** (hoặc chứng minh toán học 100% tập live-registers + stack alignment 8-byte + mọi predecessor CFG nếu bắt buộc dùng trampoline tại một lệnh `bl` duy nhất).
2. **Loại bỏ địa chỉ giả `0x41000000` khỏi phiên Unicorn controller**:
   - Ánh xạ vùng private trong Unicorn tại một địa chỉ **thuộc dải `0x00000000..0x3FFFFFFF` (RW/Exec)** theo cấu hình tham số hóa (`--resident-base`), đồng thời áp kiểm tra quyền MMU giống V9 (`0x40000000..0x7FFFFFFF` là RO/XN) để Unicorn **tự fail** nếu bất kỳ đoạn mã nào vô tình ghi/nhảy vào vùng cấm.
   - Chạy lại phiên 50/50 controller + engine (xác nhận giữ nguyên 53/53 full refresh, OK ID50, BACK restore, isolation 3/3).
3. **Tìm nguyên nhân treo của bản thử V4 (`2b6f2665`)**:
   - Đối chiếu diff chính xác giữa E5 V3 (boot PASS) và bản V4 có hook (boot HANG) để xác định tối thiểu 1 nguyên nhân gốc (ví dụ: thiếu I-cache invalidation do bug `0x00058F84`, ghi đè object `0x00F598FC`, sai stack alignment/live register ở mid-function hook, hoặc lỗi reentrancy ở preload stub `0x103000`).

### Tiêu chí nghiệm thu P0-B
- Bảng Hook ABI sạch (100% function entry hoặc chứng minh CFG/live-reg khép kín, stack 8-byte aligned).
- Unicorn controller session 50/50 PASS với MMU permission enforcement bật (`0x40000000..0x7FFFFFFF` RO/XN) và không còn bất kỳ tham chiếu nào tới `0x41000000`.
- Báo cáo nguyên nhân gốc (hoặc tập nguyên nhân có thể kiểm chứng) của lỗi treo V4 `2b6f2665`.

---

## JOB P0-C (Giao: Zaka + Tech Lead duyệt — CHƯA CHẠY MÁY THẬT) — Thiết kế một lần quan sát Task-Context duy nhất (đóng đồng thời Z01/Z02 + Z03 + B-B/B-C)

**Điều kiện kích hoạt**: CHỈ thiết kế sau khi **P0-A** (cache ops + L2 metadata) và **P0-B** (nguyên nhân treo V4 + Hook ABI sạch) hoàn tất. **Tuyệt đối không build hay copy thẻ SD khi chưa có duyệt bằng văn bản của Tech Lead và xác nhận rủi ro riêng của Chủ dự án.**

### Nguyên tắc an toàn bắt buộc
1. **Cấm gọi `0x014D5D18` ở preload / early-boot** (tránh deadlock semaphore `0x1011` và self-loop `0xCC9044` đã chứng minh ở `4578292c`).
2. **Chỉ kích hoạt trong task context bình thường sau khi FS đã mount** (ví dụ qua một entry hook sạch trong luồng UI/menu hoặc tác vụ chụp đã chứng minh chạy trên task có FS, kiểm tra `[0x1C638A4] == 0`, dùng buffer path RAM ghi được như `A:\UILOG\ZQLOG.BIN` trong thư mục đã tạo sẵn trên thẻ test, clean D-cache trước ghi, thoát im lặng nếu khác `r0 == 0`).
3. **Chỉ đọc — 100% không ghi NVRAM / C1–C7 / flash**, tự vô hiệu hóa sau **1 lần ghi duy nhất** (`once_flag`) để tránh tái nhập.

### Tập dữ liệu tối thiểu cần thu trong 1 lần quan sát (không dàn trải)
- **Nhóm 1 (Khóa MMU & L2 — đóng Z01/Z02)**:
  - `E1`: `[0x00108004]` (kỳ vọng `0x00114C06` theo V10; nếu 2 bit thấp là `0b01`, đọc thêm entry L2 tương ứng).
  - `E2`: `SCTLR` (`mrc p15,0,r0,c1,c0,0`).
  - `E3`: `[0x0005BACC]` (kỳ vọng `0x00108000`) và `[0x0005BAC8]` (kỳ vọng `2`).
  - `E5`: `DACR` (`mrc p15,0,r0,c3,c0,0`, kỳ vọng `0x55555555`).
  - `E4`: Giá trị thực của biến quản lý L2 allocator (từ P0-A) + digest/bản đọc tóm tắt trạng thái dải ứng viên trước/sau khi vào Live View & mở menu.
- **Nhóm 2 (Khóa Fn3 vật lý — đóng B-B/B-C)**:
  - Ring buffer cố định nhỏ (ví dụ ≤256 B) ghi lại 1 lần bấm Fn3 trong Live View tại 3 điểm entry chuẩn:
    - `0x01477D28` (`{LR, r0, slot}`)
    - `0x00BEDC2C` (`{slot, LR}`)
    - `0x00BED8E4` (`{r0, r1, r2}`)
  - Kèm giá trị đọc của property `0x1D0`, `0x18`, `0x20`.

### Điều kiện dừng cứng (Fail-stop)
- Bất kỳ sai lệch hash file nguồn, xuất hiện màn hình update, treo boot, reset cài đặt, hoặc thay đổi C1–C7 → **DỪNG NGAY**, rút thẻ, kiểm tra boot stock bình thường và báo cáo cho Tech Lead trước khi thử lại.
