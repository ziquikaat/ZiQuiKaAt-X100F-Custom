# Ghi công / Credits

## ZiQuiKaAt X100F Custom

- **Tác giả / Author**: **tkimjunsu288** (ZiQuiKaAt X100F Custom — X100F v2.12 Resident Recipe Library & Native Hardware ISP Film Simulations).
- **Yêu cầu ghi công khi nghiên cứu tiếp / Attribution requirement for further research & forks**:
  - VI: Dự án phát hành theo **GNU GPL v2**. Nếu bạn sử dụng mã nguồn, báo cáo nghiên cứu, địa chỉ/hook phần cứng hoặc fork kho mã nguồn này để nghiên cứu tiếp hay tạo bản dựng mới, **bắt buộc phải ghi công rõ ràng tác giả `tkimjunsu288` (`ZiQuiKaAt X100F Custom`) kèm liên kết về kho mã nguồn gốc** và giữ nguyên giấy phép GPL-2.0.
  - EN: Released under **GNU GPL v2**. If you use this repository's source code, research documentation, hardware hook findings, or fork it for further research or derivative releases, you **must clearly credit `tkimjunsu288` (`ZiQuiKaAt X100F Custom`) with a link back to the original repository** and retain the GPL-2.0 license.
- **Thành phần tự phát triển / Original work**:
  - Nhân lưu trữ & chiếu công thức ARM32/Thumb-2 chạy trong RAM (`standalone/x100f_p1_active50_native.c`, `standalone/x100f_active50_resident_core.c`, `standalone/x100f_p1_trampolines.S`, `standalone/recipe_*.c`) — 50 công thức trong menu `I.Q. → Trang 3 → [17] RECIPE LIBRARY` với Live View + JPEG đồng bộ và hoàn tác khi bấm `BACK`.
  - Mô-đun 5 hồ sơ màu ISP phần cứng X-Processor Pro tích hợp trực tiếp vào menu gốc `Fn3` và `I.Q. → FILM SIMULATION` (`standalone/x100f_p2_filmsim.c`): `CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE` (3×3 RGB CCM, đường cong gamma 28 điểm độc lập R/G/B, đường cong tone 22 điểm, ma trận sắc độ 2×2 và chroma-by-luma 5 dải trên cả Live View lẫn ảnh JPEG).
  - Bộ dựng thẻ không chứa firmware gốc (`ZiQuiKaAt-FujiOS-Builder.html`, `builder/build_card.py`, `TaoThe-CreateCard.bat`, `tools/export_public_builder.py`).

## Dự án nguồn mở thượng nguồn / Upstream Open-Source Projects

Tầng khởi động RAM từ thẻ SD của X100F (không ghi flash) sử dụng siêu dữ liệu bố cục và hai đoạn mã ARM32 nguồn mở từ dự án **FujiMod / OpenFugaku** (giấy phép **GNU GPL v2**):

- **OpenFugaku / FujiMod** (`github.com/openfugaku/openfugaku-tools`, trước đây `justjake/fujimod`, dẫn dắt bởi **Jake Teton-Landis** và cộng đồng đóng góp), phát hành theo **GPL-2.0**:
  - Bố cục giải nén `x100f-212` (10 vùng nhớ, 5 vùng BSS, 5 từ khởi động preloaded, vị trí 2.048 byte DDR header `ffsys.bin`, và kiểm tra SHA-256) từ `catalog/recovery/recipes.generated.json`.
  - `xpp-preloaded.generated.bin` (80 byte ARM32 position-independent stub) từ `crates/recovery/assets/` — cho phép X-Processor Pro (Agate) khởi động từ ảnh RAM tải sẵn trên thẻ SD.
  - `early-led-arm.generated.bin` (472 byte ARM32 GPIO stub) từ `crates/recovery/assets/` — nháy đèn LED xanh lá phía sau ngay khi khởi động từ thẻ SD thành công.
- **FujiHack** (`fujihack.org`) — nghiên cứu nền tảng về định dạng file cập nhật firmware và kiến trúc máy ảnh Fujifilm.
- **haibangdang/xt20-sd-card-builder** — cảm hứng cho cách trình bày tài liệu song ngữ Việt–Anh rõ ràng, quy trình xác thực SHA-256 nghiêm ngặt, kiểm tra chống rò rỉ byte firmware 16-byte và trải nghiệm trình cài đặt Windows `.bat` + PowerShell an toàn.

## Lưu ý về mô phỏng màu / Honest Silicon Note

- VI: 5 hồ sơ `CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE` chạy trực tiếp trên phần cứng **X-Processor Pro ISP** của X100F (cả Live View và JPEG gốc), được hiệu chỉnh lấy cảm hứng từ các Film Simulation trên thế hệ X-Trans IV/V. Chúng **không** phải bản sao 3D LUT từng bit của cảm biến/chip X-Processor 4/5.
- EN: The 5 profiles (`CLASSIC Neg.`, `ETERNA/CINEMA`, `ETERNA BLEACH`, `NOSTALGIC Neg.`, `REALA ACE`) execute directly on the X100F's **X-Processor Pro hardware ISP** (both Live View and SOOC JPEG) and are ISP color/tone profiles inspired by X-Trans IV/V Film Simulations — they are **not** bit-identical copies of X-Processor 4/5 3D LUTs.

## Nhãn hiệu / Trademarks

- VI: "Fujifilm", "X100F", "X-Processor Pro", "PROVIA", "Velvia", "ASTIA", "CLASSIC CHROME", "ACROS" là nhãn hiệu của FUJIFILM Corporation. Firmware thuộc về Fujifilm, không nằm trong kho mã nguồn này; người dùng tự tải từ trang chính thức của Fujifilm. Dự án không liên quan và không được Fujifilm chấp thuận.
- EN: "Fujifilm", "X100F", "X-Processor Pro", "PROVIA", "Velvia", "ASTIA", "CLASSIC CHROME", and "ACROS" are trademarks of FUJIFILM Corporation. Firmware belongs to Fujifilm, is not included in this repository, and users download it directly from Fujifilm's official website. This project is independent and not affiliated with or endorsed by Fujifilm.
