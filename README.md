# ZiQuiKaAt X100F Custom — X100F 2.12 SD Card Builder

[Tiếng Việt](#tiếng-việt) · [English](#english) · [Trình tạo HTML Offline](ZiQuiKaAt-FujiOS-Builder.html) · [Ghi công / Credits](CREDITS.md) · [Điều khoản / Terms](TERMS.txt)

---

## Tiếng Việt

### Đây là gì

Bộ công cụ nguồn mở tạo thẻ SD khởi động vào RAM cho **Fujifilm X100F chạy firmware 2.12**, sinh ra đúng 2 file `ffsys.bin` (2.048 byte) và `ffboot.bin` (**1.081.344 byte ~ 1,03 MB** — kiến trúc **Fast-Boot** siêu gọn) ngay trên máy tính hoặc trình duyệt của bạn từ file firmware chính thức `FPUPDATE.DAT`. Mất khoảng **3–5 giây**.

**Kho mã nguồn này KHÔNG chứa:**
- bất kỳ byte firmware độc quyền nào của Fujifilm (`FPUPDATE.DAT`, `ffsys.bin`, `ffboot.bin`);
- bản sao bảng menu hay dữ liệu trích từ firmware (6 phần tiền tố bảng menu gốc được máy bạn tự sao chép động từ `FPUPDATE.DAT` lúc dựng file);
- bản sao lưu cá nhân của máy ảnh hay file nhị phân chưa qua kiểm duyệt.

**Tính năng trên X100F (bản v2.1 — Chính thức / Official Release):**

| Tính năng | Ở đâu trên máy |
|---|---|
| **Khởi động siêu nhanh Fast-Boot (~1–1,5 giây)** — giảm kích thước `ffboot.bin` từ ~45 MB xuống chỉ còn **1,03 MB** (chỉ nạp phần vá vào RAM và gọi trực tiếp ảnh firmware sẵn trong Flash; nhanh gấp ~6 lần v2.0) | Khởi động từ thẻ SD (rút gọn từ ~8 giây xuống ~1–1,5 giây) |
| **5 Film Simulation ISP phần cứng mới + 5 icon cuộn phim OpenVG chuẩn Fujifilm (`NC`, `E`, `EB`, `NN`, `RA`)**: `CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE` (tự đảo màu trắng/đen khi chọn; Live View + ảnh JPEG gốc đồng bộ) | Nhấn `Fn3` hoặc `MENU/OK → I.Q. → FILM SIMULATION` (nằm ngay dưới `SEPIA`) |
| **Thư viện tối đa 50 công thức động từ thẻ SD (`/RECIPE/`)** — đưa lên **dòng đầu tiên Trang 1 mục `I.Q.`** để bấm 1 chạm; nạp lười (lazy-load) nên bấm `MENU/OK` tức thì không trễ; hỗ trợ chọn cả 5 FilmSim phần cứng mới; xem trước Live View trực tiếp, bấm `OK` áp chuẩn cả Live View & JPEG, bấm `BACK` hoàn tác sạch | `MENU/OK → I.Q. → Trang 1 → Dòng 1 [RECIPE LIBRARY]` |
| **Đèn LED xanh báo boot thẻ SD** (nháy xanh lá ngay khi giữ đúng tổ hợp phím khởi động) | Đèn trạng thái phía sau máy ảnh |
| **0 ghi Flash nội bộ · 0 sửa NVRAM** (chỉ chạy trong RAM; bật máy bình thường hoặc rút thẻ là về 100% firmware gốc) | Khởi động song song an toàn từ thẻ SD |

> **Lưu ý minh bạch phần cứng:** 5 hồ sơ `CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE` chạy trực tiếp trên phần cứng **X-Processor Pro ISP** của X100F (ma trận 3×3 RGB CCM, đường cong gamma 28 điểm độc lập R/G/B, đường cong tone 22 điểm, ma trận sắc độ 2×2 và chroma-by-luma 5 dải). Đây là các hồ sơ ISP phần cứng lấy cảm hứng từ Film Simulation đời X-Trans IV/V — **không** phải bản sao 3D LUT từng bit của chip X-Processor 4/5. 5 biểu tượng vector `NC / E / EB / NN / RA` được vẽ mới 100% bằng mã nguồn mở OpenVG `GVFF` (`tools/gvff_icons.py`).

---

### Cần chuẩn bị

1. **Fujifilm X100F đang chạy đúng firmware `2.12`.**
2. **Thẻ SD định dạng `FAT32`** (thẻ ≤ 32 GB có thể format ngay trong máy ảnh; thẻ > 32 GB cần format FAT32 trên máy tính vì `exFAT` không khởi động bằng tổ hợp phím được).
3. **1 file firmware chính thức** tự tải từ trang Fujifilm (mã kiểm tra trong [`firmware.tsv`](firmware.tsv)):

| Máy | Phiên bản | File | Kích thước | SHA-256 | Trang tải chính thức |
|---|---|---|---:|---|---|
| X100F | 2.12 | `FPUPDATE.DAT` | 53.544.672 B | `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89` | [fujifilm-x.com / X100F](https://www.fujifilm-x.com/global/support/download/firmware/cameras/x100f/) |

---

### Cách tạo file `ffsys.bin` và `ffboot.bin` (chọn 1 trong 2 cách)

#### Cách 1 (Khuyên dùng — 1 file HTML duy nhất, không cần cài Python, chạy mọi hệ điều hành)

1. Tải file [`ZiQuiKaAt-FujiOS-Builder.html`](ZiQuiKaAt-FujiOS-Builder.html) (hoặc tải cả repo bằng *Code → Download ZIP* rồi giải nén).
2. Nhấp đúp mở **`ZiQuiKaAt-FujiOS-Builder.html`** bằng bất kỳ trình duyệt nào (Chrome, Edge, Safari, Firefox — hoạt động **100% offline**, file không bao giờ rời khỏi máy bạn).
3. Đánh dấu đồng ý điều khoản ở **Bước 1**.
4. Kéo thả hoặc chọn file `FPUPDATE.DAT` ở **Bước 2** (file bị trình duyệt đổi tên như `FPUPDATE (1).DAT` vẫn hợp lệ vì kiểm theo SHA-256).
5. Bấm **Tạo `ffsys.bin` & `ffboot.bin`** → chờ ~3 giây để trình duyệt giải nén, kiểm chứng toàn bộ SHA-256 và bấm tải cả 2 file về máy.

#### Cách 2 (Windows 10/11 — Nhấp đúp `.bat`, tự tìm file & chép an toàn vào thẻ SD)

1. Tải repo về máy (giải nén ZIP) và nhấp đúp **`TaoThe-CreateCard.bat`**.
2. Đọc điều khoản, gõ **`yes`** rồi Enter.
3. Công cụ hiện link tải chính thức Fujifilm X100F (gõ `open` để mở trang tải). Tải `FPUPDATE.DAT` vào `Downloads`.
4. Nhấn Enter để tự tìm trong `Downloads`, `Desktop` và thư mục công cụ (hoặc kéo thả thư mục chứa file). Công cụ tự kiểm SHA-256.
5. Nếu chưa có Python 3.8+, file `.bat` sẽ đề nghị cài Python 3.12 qua `winget` (hoặc bạn có thể dùng Cách 1 không cần Python).
6. Gõ **`yes`** để dựng file vào `out\card\`.
7. *(Tuỳ chọn)* Nhập ký tự ổ thẻ SD (ví dụ `E`) để chép an toàn vào thẻ **FAT32** — file cũ (nếu có) được sao lưu trước vào `out\sd-backup-…`, **không định dạng và không xoá ảnh**.

*(Trên macOS / Linux CLI: `python3 builder/build_card.py /duong/dan/FPUPDATE.DAT -o out/card` — chỉ dùng thư viện chuẩn Python 3.8+.)*

**Kết quả SHA-256 bắt buộc phải khớp (xem [`card/SHA256SUMS`](card/SHA256SUMS)):**

| File | Kích thước | SHA-256 |
|---|---:|---|
| `ffsys.bin` | 2.048 B | `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` |
| `ffboot.bin` | 1.081.344 B | `826fc555688381b6d8df7d6d53ed5d6e4464aac0f3a9101ea341aeb1ab540275` |

---

### Cách dùng trên máy ảnh X100F & thêm công thức vào thư mục `RECIPE/` (v2.1)

1. Chép **đúng 2 file** `ffsys.bin` và `ffboot.bin` vào **thư mục gốc** của thẻ SD **FAT32** (cùng cấp thư mục `DCIM`). **KHÔNG** chép `FPUPDATE.DAT` lên thẻ SD.
2. *(Tuỳ chọn — Thư viện công thức riêng)* Chép thư mục [`RECIPE/`](RECIPE/) (sẵn 50 công thức mẫu + thư mục [`RECIPE/pack-107/`](RECIPE/pack-107/) gồm 107 công thức cộng đồng) vào **thư mục gốc** thẻ SD:
   - **Cách A (có `RECIPE/INDEX.TXT`)**: ghi tối đa **50 tên file** (mỗi dòng 1 file `.txt` hoặc `.json`, ví dụ `Kodak_Gold.txt`).
   - **Cách B (không cần `INDEX.TXT`)**: đặt tên `01.TXT`..`50.TXT` (hoặc `.JSON`) trong `RECIPE/`.
   - Nếu thẻ chưa có thư mục `RECIPE/` hoặc trống, máy vẫn chạy bình thường (`No recipes in /RECIPE`) và 5 FilmSim mới vẫn hoạt động đầy đủ.
   - **Mẫu 1 file `.txt` công thức** (hỗ trợ cả 5 FilmSim mới `CLASSIC_NEG`, `ETERNA`, `ETERNA_BLEACH`, `NOSTALGIC_NEG`, `REALA_ACE`):
     ```ini
     name = Kodak Gold 200
     film = CLASSIC_NEG
     wb = 5500K
     wb_r = +3
     wb_b = -5
     highlight = -1
     shadow = +2
     color = +2
     sharpness = -1
     nr = -3
     dr = 200
     grain = WEAK
     ```
3. Lắp thẻ vào máy X100F đang tắt nguồn.
4. Giữ đồng thời **Nút bánh xe sau (Rear Command Dial — nhấn thẳng vào)** + **Nút `Fn` (cạnh nút chụp trên đỉnh máy)** rồi gạt nguồn **ON**.

![Hướng dẫn tổ hợp phím bật thẻ SD trên Fujifilm X100F: (1) Nút Fn + (2) Nhấn bánh xe sau](assets/x100f-boot-combo.png)

5. Gạt **ON** xong có thể **nhả cả hai phím ngay** và đợi khoảng **1–1,5 giây** — đèn LED phía sau nháy **XANH LÁ** rồi máy tự khởi động vào ZiQuiKaAt X100F Custom v2.1.
6. **Mở tính năng mới:**
   - Bấm `Fn3` (hoặc `MENU/OK → I.Q. → FILM SIMULATION`) → cuộn xuống dưới `SEPIA` để chọn 5 FilmSim phần cứng mới với biểu tượng `NC / E / EB / NN / RA`.
   - Bấm `MENU/OK → I.Q. → Trang 1 → Dòng 1 [RECIPE LIBRARY]` → cuộn xem trước 50 công thức từ `/RECIPE/` trực tiếp trên Live View, bấm `MENU/OK` để áp hoặc `BACK` để hoàn tác.
7. **Quy tắc an toàn & về 100% firmware gốc:**
   - **Chỉ dùng cho firmware 2.12.**
   - **KHÔNG** cập nhật firmware và **KHÔNG** vào service mode khi thẻ SD còn `ffboot.bin`.
   - Muốn về **100% firmware gốc**: chỉ cần bật máy bình thường (không giữ tổ hợp phím) hoặc xoá `ffsys.bin` và `ffboot.bin` khỏi thẻ SD. Nếu máy có treo: tắt máy, tháo pin/thẻ SD rồi bật lại bình thường.
   - *(Lưu ý: nếu format thẻ trong máy ảnh thì 2 file trên thẻ sẽ bị xoá theo — chỉ cần chép lại.)*

---

### Bản vá chứa gì & bản quyền

- **Gói bản vá (`builder/ziquikaat-x100f-212-v2.zqpatch` — 13 KB & nhúng trong `ZiQuiKaAt-FujiOS-Builder.html` — 204 KB) chỉ chứa mã nguồn mở:**
  - Mã ARM32/Thumb-2 đã biên dịch của ZiQuiKaAt X100F Custom v2.1 (`standalone/`, `tools/gvff_icons.py`) với toàn bộ 6 tiền tố bảng menu gốc đã được xoá trắng (`0x00`);
  - Bộ vá runtime Fast-Boot (`524 B`), 5 biểu tượng vector OpenVG `GVFF` nguồn mở (`NC`, `E`, `EB`, `NN`, `RA`), danh sách 6 đoạn sao chép động (`copy_runs`) và các điểm vá để máy bạn tự ghép từ `FPUPDATE.DAT`;
  - 2 đoạn mã khởi động SD nguồn mở GPL-2.0 từ **OpenFugaku / FujiMod** (`xpp-preloaded` 80 B & `early-led-arm` 472 B) cùng siêu dữ liệu bố cục giải nén `x100f-212` (chỉ gồm offset/kích thước/SHA-256).
- **Máy của bạn tự tính lại cục bộ:** `ffsys.bin` (2.048 B), tệp Fast-Boot `ffboot.bin` (1.081.344 B), 6 phần tiền tố bảng menu gốc và kiểm chứng SHA-256 từng chặng trước khi cho lưu file.
- **Giấy phép & yêu cầu ghi công:** Phát hành theo **GNU GPL v2** ([`LICENSE`](LICENSE)). Bất kỳ ai sử dụng mã nguồn, tài liệu nghiên cứu hoặc fork kho mã nguồn này để nghiên cứu tiếp / phát triển bản phái sinh **bắt buộc phải ghi công tác giả `ziquikaat` (`ZiQuiKaAt X100F Custom`) kèm link về kho mã nguồn gốc**. Ghi công đầy đủ các dự án thượng nguồn: [`CREDITS.md`](CREDITS.md).

### Tình trạng kiểm thử (v2.1 Official — Hardware Verified)

- **Trên máy thật Fujifilm X100F fw 2.12 (2026-12-25):**
  - **Đạt (PASS):** Fast-Boot từ thẻ SD (~1–1,5 giây, `1,03 MB`) với đèn xanh; bật máy bình thường về 100% stock; đủ 5 FilmSim ISP phần cứng mới + 5 icon cuộn phim `NC / E / EB / NN / RA` hiển thị sắc nét và tự đảo màu trong `Fn3` & `I.Q.`, không tràn màu từ `SEPIA`, đồng bộ Live View + JPEG gốc; `MENU/OK` mở tức thì; `I.Q. → Trang 1 → Dòng 1 [RECIPE LIBRARY]` nạp động `/RECIPE/` từ thẻ SD, xem trước Live View, bấm `OK` áp đúng màu Live View + JPEG, bấm `BACK` hoàn tác sạch.
  - **Chưa hoàn tất kiểm thử dài hạn:** chu kỳ tháo lắp pin 50 lần, rút pin chính 24 giờ, kiểm thử suy giảm thẻ khi mất điện đột ngột giữa chừng.
- **Bộ cài (Python CLI & HTML Offline JS):** kiểm thử tự động trên host (`tests/test_public_builder.py` 7/7 PASS, C99 ASan/UBSan PASS) xác nhận cả Python lẫn JavaScript trong `ZiQuiKaAt-FujiOS-Builder.html` dựng lại **khớp chính xác từng byte** SHA-256 `826fc555…0275`, từ chối fail-closed khi sai file/sai SHA-256, và vượt qua kiểm tra rò rỉ firmware.

---

## English

### What this is

An open-source SD-card RAM-boot builder for the **Fujifilm X100F on firmware 2.12** that generates `ffsys.bin` (2,048 B) and `ffboot.bin` (**1,081,344 B ~ 1.03 MB** — **Fast-Boot** micro-stage) locally on your computer or browser from your own official `FPUPDATE.DAT` in ~3–5 seconds.

**This repository contains ZERO:**
- Fujifilm proprietary firmware bytes (`FPUPDATE.DAT`, `ffsys.bin`, or `ffboot.bin`);
- copied stock menu tables or firmware-derived assets (all 6 stock menu table prefixes are copied dynamically from your unpacked `FPUPDATE.DAT` on your own device);
- private camera backups or unverified binaries.

**Features on X100F (v2.1 — Official Release):**

| Feature | Where on the camera |
|---|---|
| **Fast-Boot (~1–1.5 s)** — shrinks `ffboot.bin` from ~45 MB to **1.03 MB** by loading only the runtime patcher + payload into RAM and jumping directly to stock Flash firmware (~6× faster than v2.0) | SD card boot (~1–1.5 s instead of ~8 s) |
| **5 New Hardware ISP Film Simulations + 5 Open-Source Fujifilm-Style OpenVG Canister Icons (`NC`, `E`, `EB`, `NN`, `RA`)**: `CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE` (auto-inverting highlight icons; synchronized Live View + SOOC JPEG) | Press `Fn3` or `MENU/OK → I.Q. → FILM SIMULATION` (listed below `SEPIA`) |
| **Dynamic SD `/RECIPE/` Library (up to 50 recipes)** — promoted to **Page 1, Top Row (`[0]`) of `I.Q.`** for instant 1-click access; lazy-loaded so `MENU/OK` opens instantaneously; supports all 5 new hardware ISP FilmSims; live preview, exact Live View + SOOC JPEG commit, and clean `BACK` revert | `MENU/OK → I.Q. → Page 1 → Top Row [RECIPE LIBRARY]` |
| **Early Green LED Boot Feedback** (rear status LED flashes green immediately on SD boot entry) | Rear status LED |
| **ZERO Internal Flash / ZERO NVRAM Writes** (runs purely in volatile RAM; normal power-on or card removal restores 100% stock) | Safe dual-path SD RAM boot |

> **Honest Silicon Note:** The 5 new profiles (`CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE`) execute directly on the X100F's **X-Processor Pro hardware ISP** (3×3 RGB CCM, independent R/G/B 28-pt 14-bit gamma curves, 22-pt tone curve, 2×2 chroma matrix, and 5-band chroma-by-luma). They are hardware ISP profiles inspired by X-Trans IV/V Film Simulations — **not** bit-identical copies of X-Processor 4/5 3D LUTs. The 5 vector canister icons (`NC / E / EB / NN / RA`) are 100% original open-source OpenVG `GVFF` vector paths (`tools/gvff_icons.py`).

---

### Requirements

1. **Fujifilm X100F running firmware `2.12`.**
2. **A `FAT32` SD card** (cards ≤ 32 GB can be formatted in-camera; larger cards must be formatted FAT32 on a computer because button SD boot cannot read `exFAT`).
3. **Official X100F Ver. 2.12 `FPUPDATE.DAT`** downloaded directly from Fujifilm ([`firmware.tsv`](firmware.tsv)):

| Camera | Version | File | Size | SHA-256 | Official Download |
|---|---|---|---:|---|---|
| X100F | 2.12 | `FPUPDATE.DAT` | 53,544,672 B | `c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89` | [fujifilm-x.com / X100F](https://www.fujifilm-x.com/global/support/download/firmware/cameras/x100f/) |

---

### How to build `ffsys.bin` & `ffboot.bin` (choose either method)

#### Method 1 (Recommended — Single Offline `.html` File, Zero Installation, Any OS)

1. Download [`ZiQuiKaAt-FujiOS-Builder.html`](ZiQuiKaAt-FujiOS-Builder.html) (or download the repository ZIP and extract it).
2. Double-click **`ZiQuiKaAt-FujiOS-Builder.html`** in any modern browser (Chrome, Edge, Safari, Firefox — runs **100% offline**; your file never leaves your device).
3. Accept the terms in **Step 1**.
4. Drag & drop or pick `FPUPDATE.DAT` in **Step 2** (browser-renamed files like `FPUPDATE (1).DAT` are fine — verified by SHA-256).
5. Click **Build `ffsys.bin` & `ffboot.bin`** → wait ~3 seconds for full SHA-256 verification and download both files.

#### Method 2 (Windows 10/11 `.bat` + Python CLI — Auto-Detect & Safe FAT32 SD Copy)

1. Download and extract the repository, then double-click **`TaoThe-CreateCard.bat`**.
2. Read the terms and type **`yes`**.
3. Follow the official Fujifilm link (type `open` to launch it in your browser) and save `FPUPDATE.DAT` to `Downloads`.
4. Press Enter to auto-search `Downloads`, `Desktop`, and the tool folder (or paste/drag a folder).
5. Type **`yes`** to build `out\card\ffsys.bin` and `out\card\ffboot.bin`.
6. *(Optional)* Enter your FAT32 SD card drive letter (e.g. `E`) to safely back up any old files into `out\sd-backup-…`, copy the new pair, and verify SHA-256 readback.

*(macOS / Linux CLI: `python3 builder/build_card.py /path/to/FPUPDATE.DAT -o out/card` — Python 3.8+ standard library only.)*

**Exact verified output SHA-256 hashes ([`card/SHA256SUMS`](card/SHA256SUMS)):**

| File | Size | SHA-256 |
|---|---:|---|
| `ffsys.bin` | 2,048 B | `b1e52216d083b43b430b2abcb880ebf72ca055c0ff9623d23bc03bddcb539351` |
| `ffboot.bin` | 1,081,344 B | `826fc555688381b6d8df7d6d53ed5d6e4464aac0f3a9101ea341aeb1ab540275` |

---

### On the camera (v2.1 Fast-Boot & Dynamic `/RECIPE/` Folder)

1. Copy **only** `ffsys.bin` and `ffboot.bin` to the **root directory** of a **FAT32** SD card (alongside `DCIM`). Do **NOT** copy `FPUPDATE.DAT` to the card.
2. *(Optional — Custom Recipes)* Copy the [`RECIPE/`](RECIPE/) folder (includes 50 ready-to-use `.txt` recipes + [`RECIPE/pack-107/`](RECIPE/pack-107/) with 107 community recipes) to the **root** of your SD card. List up to **50** `.txt`/`.json` filenames in `RECIPE/INDEX.TXT` (or name them `01.TXT`..`50.TXT` without `INDEX.TXT`). Recipes can use both stock FilmSims and all 5 new hardware ISP FilmSims (`CLASSIC_NEG`, `ETERNA`, `ETERNA_BLEACH`, `NOSTALGIC_NEG`, `REALA_ACE`). If `/RECIPE` is missing or empty, the camera runs normally (`No recipes in /RECIPE`).
3. Camera OFF → hold **Rear Command Dial (press inward)** + **Top `Fn` button** → switch **ON**.

![Fujifilm X100F SD Boot Button Combo: (1) Top Fn Button + (2) Rear Command Dial Press](assets/x100f-boot-combo.png)

4. You can **release both buttons right after switching ON** and wait about **1–1.5 seconds** — the rear LED flashes **GREEN** and the camera boots into ZiQuiKaAt X100F Custom v2.1.
5. **Menu access:**
   - `Fn3` or `I.Q. → FILM SIMULATION` → 5 new hardware ISP FilmSims below `SEPIA` with custom `NC / E / EB / NN / RA` canister icons.
   - `MENU/OK → I.Q. → Page 1 → Top Row [RECIPE LIBRARY]` → dynamic SD `/RECIPE/` library (up to 50 recipes) with Live View preview, exact JPEG commit, and clean `BACK` revert.
6. **Safety & instant stock recovery:**
   - **Firmware 2.12 only.**
   - **NEVER** run a firmware update or enter service mode with `ffboot.bin` on the SD card.
   - Power on normally (no buttons held) or delete `ffsys.bin` & `ffboot.bin` to run **100% stock firmware**. If the camera ever hangs: power off, remove battery/card, power on normally.

---

### License & Attribution

- Released under **GNU GPL v2** ([`LICENSE`](LICENSE)). Anyone using this repository's source code, research notes, or forks for further research or derivative projects **must clearly credit `ziquikaat` (`ZiQuiKaAt X100F Custom`) with a link back to this repository** and preserve GPL-2.0 notices. Full upstream credits: [`CREDITS.md`](CREDITS.md).

### Test Status (v2.1 Official — Hardware Verified)

- **Real X100F fw 2.12 hardware (2026-12-25):**
  - **PASS:** Fast-Boot SD RAM boot (~1–1.5 s, `1.03 MB`) with early green LED; normal stock boot untouched; all 5 new hardware ISP FilmSims + 5 custom `NC / E / EB / NN / RA` OpenVG icons render crisply and auto-invert in `Fn3` & `I.Q.` with zero `SEPIA` bleed and synchronized Live View + SOOC JPEG; `MENU/OK` opens instantaneously; `I.Q. → Page 1 → Top Row [RECIPE LIBRARY]` dynamically loads `/RECIPE/`, previews in Live View, commits accurately to Live View + JPEG on `OK`, and reverts cleanly on `BACK`.
  - **Not yet completed:** 50× battery-swap endurance, 24 h main-battery removal soak, and mid-save power-loss stress matrix.
- **Builder verification (Python CLI & Offline HTML JS):** Automated host tests (`tests/test_public_builder.py` 7/7 PASS, C99 ASan/UBSan PASS) confirm both Python and the embedded JS engine inside `ZiQuiKaAt-FujiOS-Builder.html` reproduce the exact hardware-verified `ffboot.bin` SHA-256 (`826fc555…0275`) bit-for-bit, fail closed on wrong inputs, and carry zero proprietary firmware bytes.

---

## Repository Structure / Cấu trúc kho mã nguồn

```text
ZiQuiKaAt-FujiOS-Builder.html  Trình tạo thẻ offline 1 file duy nhất / Single-file offline HTML builder (VI + EN)
TaoThe-CreateCard.bat          Trình tạo thẻ Windows / Windows interactive wizard (VI + EN)
TERMS.txt, CREDITS.md, LICENSE Điều khoản, ghi công, giấy phép GPL-2.0 / Terms, credits, GPL-2.0 license
firmware.tsv                   Danh mục firmware gốc X100F 2.12 / Official firmware manifest
builder/                       build_card.py, ziquikaat-x100f-212-v2.zqpatch, SOURCE.txt
assets/                        x100f-boot-combo.png (ảnh hướng dẫn tổ hợp phím bật thẻ / boot combo diagram)
scripts/                       check_firmware.ps1, copy_to_sd.ps1
card/SHA256SUMS                Mã băm chuẩn của ffsys.bin & ffboot.bin / Expected output SHA-256 sums
standalone/                    Mã nguồn C99/ARM32 ZiQuiKaAt X100F Custom / Freestanding C99 & ARM32 source
recipe-library/                Thư viện công thức màu / Portable recipe datasets
tools/                         Công cụ biên dịch, vẽ icon GVFF, kiểm chứng & xuất bản / Build, GVFF icon, audit & export tooling
tests/                         Bộ kiểm thử tự động / Automated unit & integration tests
docs/                          Báo cáo nghiên cứu & trạng thái dự án / Research notes & STATUS.md
```

For developer/maintainer documentation, host vault tooling (`tools/preset_vault.py`), and full hardware/research logs, see [`docs/STATUS.md`](docs/STATUS.md) and [`standalone/README.md`](standalone/README.md).