# Xác minh độc lập trên Host cho PR #57 & PR #56 (+ PR #51) — 2026-12-23

Môi trường kiểm thử độc lập: Linux Ubuntu 24.04 (`x86_64`), `Python 3.12.16`, `GCC 13.3.0`.
Mọi phép thử chạy trên bản trích xuất cách ly (`git archive`), **không** sửa nhánh `main`, **không** tự merge, **không** đụng phần cứng/SD/firmware.

- `main`: `59af6e071681bd9cde275eb5d45eb8500761fba7`
- **PR #57** (`lead/active-pink50`): `55b77c92e65a6ee2bef53aca8863ce126e8f5038`
- **PR #51** (`FJ-089`): `78fee5c5d960b095a97df7a7e29618d8d37e395b`
- **PR #56** (`lead/fj095-selection-boundary`, stacked trên PR #51): `4ecb2c46dd841d7be02f2db6eef41471f978f5de`

> **Lưu ý ranh giới nghiệm thu**: Đây là kết quả kiểm thử **Host-only**. Theo `AGENTS.md`, kết quả này **không** chứng minh hành vi trên máy ảnh X100F thật (`0/50` và `0/107` camera-qualified).

---

## 1. PR #57 — Active 50 Pink & Pastel Portrait Recipes (`55b77c92…`)

### Kết quả kiểm chứng

| Hạng mục | Lệnh / Phạm vi | Kết quả | Chi tiết xác minh |
|---|---|---|---|
| Checksum bộ active-50 | `sha256sum -c recipe-library/active-50/SHA256SUMS.txt` | **PASS (5/5)** | `host-extended-50.zqf` = 4.816 B, SHA-256 `9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269`; `vault-snapshot-50.json` = `79746bdc5d65a329b60ca5e99ff42731860a57e4f6df012f395b5a889cce6edf` |
| Bảo toàn bộ lịch sử 107 | `sha256sum -c recipe-library/SHA256SUMS.txt` | **PASS (5/5)** | Bộ 107 recipe gốc nguyên vẹn từng byte |
| Tái lập deterministic | `python3 -B tools/import_pink_portrait_50.py ... --nearest-kelvin` + `cmp` | **PASS** | `host-extended-50.zqf`, `vault-snapshot-50.json`, `conversion-report.json` trùng khớp từng byte (`cmp` exit 0); 15 điều chỉnh Kelvin theo chính sách nearest/ties-lower; 46 khuyến nghị EV giữ ở metadata |
| Kiểm thử lỗi CSV sai số lượng | Chạy `import_pink_portrait_50.py` với CSV cắt còn 5 dòng | **PASS (từ chối đúng)** | Exit code `1`, `ValueError: expected exactly 50 recipes` |
| Materializer & Vault | `materialize_active_recipe_library.py --out <fresh>` + `preset_vault.py status` & `list` | **PASS** | Tạo vault redundant (`presets.a.json` & `presets.b.json` gen 1, valid); `list` trả đủ 50/50 IDs `1..50`, `model=X100F`, `camera_apply_authorized=false` |
| C Host Test — `FULL` | `gcc -std=c11 -Wall -Wextra -Werror -DZQ_EXTENDED_FORMAT=1 ... test_pink_portrait_50.c` | **PASS (exit 0)** | 50/50 direct OK + complete mock readback (`mock writes=50`), Back without writes, rollback, invalid retained Kelvin refusal, corrupted catalog refusal |
| C Host Test — `ZQP_COMPACT_DIRECT` | Như trên + `-DZQP_COMPACT_DIRECT` | **PASS (exit 0)** | Toàn bộ nhóm test PASS tương đương |
| C Host Test — ASan + UBSan | `-fsanitize=address,undefined` (`ASAN_OPTIONS=detect_leaks=0`, `UBSAN_OPTIONS=halt_on_error=1`) cho cả `FULL` và `DIRECT` | **PASS (exit 0)** | 0 lỗi bộ nhớ / UB trên cả hai profile *(LSan tắt do hạn chế ptrace của môi trường)* |

**Đánh giá merge PR #57**: **SẴN SÀNG MERGE VÀO `main`** (host-verified). Dry-run `git merge-tree` sạch 0 xung đột (tree `d0ac8e6318c548d66d2c3b44eac144a9d0cd0f86`).

---

## 2. PR #56 — FJ-095 Host Selection Boundary (`4ecb2c46…`, gồm PR #51 `78fee5c5…`)

### Kết quả kiểm chứng

| Hạng mục | Lệnh / Phạm vi | Kết quả | Chi tiết xác minh |
|---|---|---|---|
| Checksum gói 107 | `sha256sum -c recipe-library/SHA256SUMS.txt` | **PASS (5/5)** | `host-extended-107.zqf` = `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028` |
| C Selection Boundary — `FULL` | `gcc -std=c99 -Wall -Wextra -Werror -DZQ_EXTENDED_FORMAT=1 ... test_recipe_selection_boundary.c` | **PASS (exit 0)** | Pack negatives, 3 real recipe projections, OK/Back/repeat/stale revision/session/revoke, snapshot negatives, DR400 ISO guard PASS |
| C Selection Boundary — `DIRECT` | Như trên + `-DZQP_COMPACT_DIRECT=1` | **PASS (exit 0)** | Toàn bộ nhóm test PASS |
| Gói giả ngoài (`b'X' + 10287*b'\0'`) | `./selection-test fake.zqf` | **PASS (từ chối đúng)** | In `REJECT invalid pack`, exit code chính xác = `3` |
| ASan + UBSan (`DIRECT`) | `-fsanitize=address,undefined` (`detect_leaks=0`, `halt_on_error=1`) | **PASS (exit 0)** | 0 lỗi bộ nhớ / UB |
| Hồi quy PR #51 Overlay Session | `test_recipe_overlay_session.c` với `host-extended-107.zqf` | **PASS (exit 0)** | Catalog 107 & synthetic 255 browse/project/accept/back/repeat/disable/revocation, DR400 guard, changed-record rejection PASS |

**Đánh giá merge PR #56 (+ PR #51)**: **SẴN SÀNG MERGE VÀO `main`** (host-verified). Dry-run `git merge-tree` sạch 0 xung đột cả riêng lẻ (`9900ec61c61d823600c0319c2a73ddf73c650b16`) lẫn kết hợp với PR #57 (`82c7d251fbf9b89012a8efe2795682f2d69b6172`).

---

## 3. Khuyến nghị thứ tự dọn hàng đợi PR cho Tech Lead & Chủ dự án

1. **Merge PR #57** vào `main` trước để chuẩn hóa bộ **50 Pink & Pastel recipes** thành bộ active chính thức (vẫn giữ nguyên bộ 107 lịch sử nên không phá test cũ).
2. **Merge PR #51 → PR #56** (hoặc merge PR #56 bao gồm PR #51) vào `main` — xác nhận 0 xung đột với PR #57.
3. **Giữ PR #50 (`muse/fj084-film-sim-swap`) ở trạng thái nhánh nghiên cứu / tách từng phần sạch** (không merge ồ ạt hàng trăm file trace/evidence trung gian vào `main` trước khi P0-A/B/C chốt xong).
