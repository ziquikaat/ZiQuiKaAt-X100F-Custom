#!/usr/bin/env python3
"""ZiQuiKaAt X100F Custom (X100F Ver. 2.12) — Zero-Firmware SD Card Builder.

Tạo hai file khởi động thẻ SD `ffsys.bin` (2.048 byte) và `ffboot.bin`
(44.969.984 byte) ngay trên máy của bạn từ file firmware chính thức
`FPUPDATE.DAT` (X100F Ver. 2.12) do bạn tự tải từ Fujifilm, kết hợp với gói
bản vá mã nguồn mở `builder/ziquikaat-x100f-212-v5.zqpatch` (KHÔNG chứa bất kỳ
byte firmware gốc nào của Fujifilm).

Builds `ffsys.bin` (2,048 B) and `ffboot.bin` (44,969,984 B) locally on your
computer from your official Fujifilm X100F Ver. 2.12 `FPUPDATE.DAT` and the
open-source patch bundle `builder/ziquikaat-x100f-212-v5.zqpatch` (ZERO
proprietary Fujifilm bytes). Standard library Python 3.8+ only.

Usage / Cách dùng:
  python3 builder/build_card.py PATH/TO/FPUPDATE.DAT -o out/card [--agree]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

MAGIC = b"ZQPATCH1"
INVERT_TABLE = bytes(255 - i for i in range(256))
DEFAULT_PATCH = Path(__file__).resolve().parent / "ziquikaat-x100f-212-v2.zqpatch"
OFFICIAL_PAGE = "https://www.fujifilm-x.com/global/support/download/firmware/cameras/x100f/"

NOTICE = """======================================================================
  ZiQuiKaAt X100F Custom — X100F Ver. 2.12 SD Card Builder (GPL-2.0)
======================================================================
FILE SD CÓ SẴN / PREBUILT SD FILES
  VI: Hai file ffsys.bin và ffboot.bin có sẵn tại Release v2.2.
      Tự build là tùy chọn; FPUPDATE.DAT chỉ được đọc cục bộ trên máy bạn.
      Không phân phối lại FPUPDATE.DAT. Dữ liệu có nguồn gốc firmware
      phải tuân thủ quyền và điều khoản của chủ sở hữu.
  EN: Prebuilt ffsys.bin and ffboot.bin are available in Release v2.2.
      Local building is optional; FPUPDATE.DAT is read on your device only.
      Do not redistribute FPUPDATE.DAT. Firmware-derived data remains
      subject to the relevant owners' rights and terms.

MIỄN TRỪ TRÁCH NHIỆM / DISCLAIMER (BETA / COMMUNITY PREVIEW)
  VI: Bản mod thử nghiệm, miễn phí, KHÔNG có bảo hành. Không phải sản
      phẩm của Fujifilm. Bạn tự chịu mọi rủi ro (xem TERMS.txt, CREDITS.md).
  EN: Experimental community preview, free, NO warranty. Not affiliated
      with Fujifilm. Use at your own risk (see TERMS.txt, CREDITS.md).

CHỈ KHỞI ĐỘNG TỪ THẺ SD VÀO RAM — KHÔNG GHI FLASH / SD RAM BOOT ONLY
  * Giữ đồng thời NÚT BÁNH XE SAU (Rear Command Dial) + NÚT Fn rồi gạt nguồn ON.
    Hold REAR COMMAND DIAL (press inward) + TOP Fn BUTTON, then switch ON.
  * Bật máy bình thường hoặc rút thẻ SD = 100% firmware gốc Fujifilm.
    Normal power-on or removing the SD card = 100% stock Fujifilm firmware.
  * KHÔNG cập nhật firmware và KHÔNG vào service mode khi thẻ còn trong máy.
    NEVER run a firmware update or enter service mode with this card inserted.
======================================================================
"""

USAGE_AFTER = """
CÁCH DÙNG TRÊN MÁY X100F (FIRMWARE 2.12) / HOW TO USE ON X100F (FW 2.12):
  1. Dùng thẻ SD định dạng FAT32 (thẻ <= 32 GB có thể format trong máy ảnh).
     Chép ĐÚNG 2 file `ffsys.bin` và `ffboot.bin` vào thư mục gốc của thẻ SD.
     Use a FAT32 SD card (<= 32 GB can be formatted in-camera).
     Copy ONLY `ffsys.bin` and `ffboot.bin` to the root directory of the SD card.
  2. Tắt máy -> giữ đồng thời NÚT BÁNH XE SAU (Rear Command Dial) + NÚT Fn -> gạt nguồn ON.
     Gạt ON xong nhả tay ngay và đợi ~8 giây (đèn LED nháy xanh rồi máy tự lên).
     Camera OFF -> hold REAR COMMAND DIAL (press inward) + TOP Fn BUTTON -> switch ON.
     Release right after switching ON and wait ~8 s (green LED flashes, then camera boots).
  3. Tính năng mới / What's new:
     - Nhấn Fn3 hoặc I.Q. -> FILM SIMULATION: thêm 5 hồ sơ màu ISP phần cứng
       (CLASSIC Neg., ETERNA/CINEMA, ETERNA BLEACH, NOSTALGIC Neg., REALA ACE).
     - Nhấn MENU/OK -> I.Q. -> Trang 3 -> [17] RECIPE LIBRARY: 50 công thức màu
       (Live View + JPEG trực tiếp, bấm BACK để hoàn tác sạch).
  4. Muốn về 100% firmware gốc: tắt máy, bật lại bình thường (không giữ phím)
     hoặc xóa `ffsys.bin` và `ffboot.bin` khỏi thẻ SD.
     To return to 100% stock: power on normally (no buttons held) or delete
     `ffsys.bin` and `ffboot.bin` from the SD card.
"""


class BuildError(Exception):
    """Raised on any integrity, format, or precondition mismatch."""


def sha256_hex(data: bytes | bytearray | memoryview) -> str:
    return hashlib.sha256(data).hexdigest()


def decompress_method4(source: bytes | memoryview) -> bytes:
    """Decompress a Fujifilm X-Processor Pro method-4 LZ stream.

    Header (20 bytes, 5 x little-endian uint32):
      [0] unpacked_size
      [1] packed_size (includes the 20-byte header)
      [2] page_count  (ceil(packed_size / 0x4000))
      [3] page_size   (0x4000)
      [4] method      (4)
    """
    if len(source) < 20:
        raise BuildError(f"method4 buffer too short ({len(source)} B)")
    unpacked, packed, pages, page_size, method = struct.unpack_from("<5I", source, 0)
    if page_size != 0x4000 or method != 4:
        raise BuildError(
            f"unexpected method4 header: page_size=0x{page_size:x}, method={method}"
        )
    if packed < 20 or packed > len(source):
        raise BuildError(f"invalid method4 packed size {packed} (buf {len(source)})")
    expected_pages = (packed + 0x3FFF) // 0x4000
    if pages != expected_pages:
        raise BuildError(f"method4 page count mismatch: {pages} != {expected_pages}")

    body = memoryview(source)[20:packed]
    if unpacked > len(body) * 15:
        raise BuildError("method4 unpacked size exceeds theoretical bound")

    out = bytearray(unpacked)
    pos = 0
    i = 0
    n = len(body)
    while i < n:
        cmd = body[i]
        i += 1
        if cmd < 0x80:
            if cmd == 0 or i + cmd > n or pos + cmd > unpacked:
                raise BuildError(f"invalid method4 literal at offset {i - 1}")
            out[pos : pos + cmd] = body[i : i + cmd]
            pos += cmd
            i += cmd
        else:
            if i >= n:
                raise BuildError(f"truncated method4 match at offset {i - 1}")
            b2 = body[i]
            i += 1
            distance = ((cmd & 0x7F) << 4) | (b2 >> 4)
            length = b2 & 0x0F
            if distance == 0 or distance > pos or length == 0 or pos + length > unpacked:
                raise BuildError(
                    f"invalid method4 match at offset {i - 2}: "
                    f"dist={distance}, len={length}, pos={pos}"
                )
            if distance >= length:
                src_start = pos - distance
                out[pos : pos + length] = out[src_start : src_start + length]
                pos += length
            else:
                for _ in range(length):
                    out[pos] = out[pos - distance]
                    pos += 1
    if pos != unpacked:
        raise BuildError(f"method4 decoded {pos} bytes, expected {unpacked}")
    return bytes(out)


def load_patch(patch_path: Path) -> tuple[dict, dict[str, bytes]]:
    raw = patch_path.read_bytes()
    if len(raw) < len(MAGIC) + 4 or not raw.startswith(MAGIC):
        raise BuildError(
            f"không phải gói bản vá ZiQuiKaAt hợp lệ / invalid .zqpatch: {patch_path.name}"
        )
    header_len = struct.unpack_from("<I", raw, len(MAGIC))[0]
    at = len(MAGIC) + 4
    if at + header_len > len(raw):
        raise BuildError("header .zqpatch bị cắt cụt / truncated .zqpatch header")
    header = json.loads(raw[at : at + header_len].decode("utf-8"))
    at += header_len

    blobs: dict[str, bytes] = {}
    for key in ("xpp_preloaded", "early_led", "region_a", "region_b"):
        meta = header["blobs"][key]
        packed_len = meta["packed"]
        chunk = raw[at : at + packed_len]
        if len(chunk) != packed_len:
            raise BuildError(f"blob '{key}' bị thiếu byte / truncated blob '{key}'")
        at += packed_len
        data = zlib.decompress(chunk)
        if len(data) != meta["size"] or sha256_hex(data) != meta["sha256"]:
            raise BuildError(f"blob '{key}' sai kích thước hoặc SHA-256 / corrupt blob '{key}'")
        blobs[key] = data
    if at != len(raw):
        raise BuildError("dư byte cuối file .zqpatch / trailing bytes in .zqpatch")
    return header, blobs


def apply_word_edits(buf: bytearray, edits: list[list], label: str) -> None:
    """Validate EVERY old word before mutating a single byte (fail-closed)."""
    for entry in edits:
        addr, old_val, _new_val = int(entry[0]), int(entry[1]), int(entry[2])
        if addr % 4 != 0 or addr < 0 or addr + 4 > len(buf):
            raise BuildError(f"{label}: invalid word address 0x{addr:08x}")
        got = struct.unpack_from("<I", buf, addr)[0]
        if got != old_val:
            raise BuildError(
                f"{label}: old word mismatch at 0x{addr:08x}: "
                f"expected 0x{old_val:08x}, got 0x{got:08x}"
            )
    for entry in edits:
        addr, _old_val, new_val = int(entry[0]), int(entry[1]), int(entry[2])
        struct.pack_into("<I", buf, addr, new_val)


def apply_mod_layer(baseline_ram: bytes, header: dict, blobs: dict[str, bytes]) -> bytes:
    """Apply the open-source ZiQuiKaAt X100F Custom v5 layer onto the verified baseline RAM image."""
    if len(baseline_ram) != header["ram_size"]:
        raise BuildError(
            f"baseline RAM size mismatch: {len(baseline_ram)} != {header['ram_size']}"
        )
    got_base_sha = sha256_hex(baseline_ram)
    if got_base_sha != header["baseline_sha256"]:
        raise BuildError(
            f"baseline SD-boot SHA-256 mismatch: expected {header['baseline_sha256']}, "
            f"got {got_base_sha}"
        )

    ram = bytearray(baseline_ram)

    # 1. Place Region A and Region B into hardware-proven L2-excluded [0x100000..0x108000)
    #    keeping the early-led preload gap [0x103000..0x103200) untouched.
    for key in ("region_a", "region_b"):
        meta = header["blobs"][key]
        addr = int(meta["address"])
        data = blobs[key]
        if any(ram[addr : addr + len(data)]):
            raise BuildError(f"{key} destination 0x{addr:08x} is not empty in baseline RAM")
        ram[addr : addr + len(data)] = data

    # 2. Dynamically copy the 6 stock menu table prefixes straight from the user's own
    #    unpacked firmware image (zero Fujifilm table bytes are carried in the patch).
    for dst_addr, src_addr, length in header["copy_runs"]:
        if any(ram[dst_addr : dst_addr + length]):
            raise BuildError(f"copy_run destination 0x{dst_addr:08x} is not zero-cleared")
        ram[dst_addr : dst_addr + length] = baseline_ram[src_addr : src_addr + length]

    # 3. Apply the exact ZiQuiKaAt X100F Custom word patches with strict old-word checks.
    apply_word_edits(ram, header["mod_word_edits"], "mod_word_edits")

    # 4. Optional v2.1 Fast-Boot micro-stage truncation (zeroes NOR-loaded gap & slices to 1.03 MB).
    for z_start, z_end in header.get("zero_ranges", []):
        ram[z_start:z_end] = b"\x00" * (z_end - z_start)
    out_size = int(header.get("output_size", len(ram)))
    final_bytes = bytes(ram[:out_size])

    got_final_sha = sha256_hex(final_bytes)
    if got_final_sha != header["final_ffboot_sha256"]:
        raise BuildError(
            f"ffboot.bin final SHA-256 mismatch: expected {header['final_ffboot_sha256']}, "
            f"got {got_final_sha}"
        )
    return final_bytes


def build_from_dat(
    dat_bytes: bytes, header: dict, blobs: dict[str, bytes], verbose: bool = True
) -> tuple[bytes, bytes]:
    """Unpack official X100F 2.12 FPUPDATE.DAT and build verified (ffsys.bin, ffboot.bin)."""
    src = header["source"]
    if len(dat_bytes) != src["size"] or sha256_hex(dat_bytes) != src["sha256"]:
        raise BuildError(
            f"File không khớp firmware chính thức X100F Ver. 2.12 ({src['filename']}: "
            f"{src['size']:,} byte, SHA-256 {src['sha256']}).\n"
            f"File does not match official X100F Ver. 2.12 ({src['filename']}).\n"
            f"Tải từ trang chính thức / Download from: {OFFICIAL_PAGE}"
        )

    if verbose:
        print("[2/5] Giải mã bit-invert và trích ffsys.bin / Inverting bytes & extracting ffsys.bin ...")
    plain = dat_bytes.translate(INVERT_TABLE)

    # 1. Extract and verify ffsys.bin (2,048 B Agate DDR header)
    fmeta = header["ffsys"]
    ffsys = plain[fmeta["dat_offset"] : fmeta["dat_offset"] + fmeta["size"]]
    if len(ffsys) != fmeta["size"] or sha256_hex(ffsys) != fmeta["sha256"]:
        raise BuildError("ffsys.bin có SHA-256 không mong đợi / unexpected ffsys.bin SHA-256")
    for off, expected_word in fmeta["words"]:
        if struct.unpack_from("<I", ffsys, off)[0] != expected_word:
            raise BuildError(f"ffsys.bin header word mismatch at offset {off}")

    # 2. Unpack all 10 stock X100F 2.12 regions into flat 44,969,984 B RAM image
    if verbose:
        print("[3/5] Giải nén 10 phân vùng ảnh RAM gốc / Unpacking 10 stock RAM regions ...")
    ram = bytearray(header["ram_size"])
    for reg in header["regions"]:
        raw_slice = plain[reg["dat_offset"] : reg["dat_offset"] + reg["size"]]
        if reg["compression"] == "raw":
            decoded = raw_slice
        elif reg["compression"] == "method4":
            decoded = decompress_method4(raw_slice)
        else:
            raise BuildError(f"unsupported compression: {reg['compression']}")
        if len(decoded) != reg["decoded_size"]:
            raise BuildError(f"region {reg['name']} length mismatch")
        if sha256_hex(decoded) != reg["sha256"]:
            raise BuildError(f"region {reg['name']} SHA-256 mismatch")
        addr = reg["address"]
        ram[addr : addr + len(decoded)] = decoded

    # Verify all 5 stock BSS zero ranges
    for bss in header["bss"]:
        a, sz = bss["address"], bss["size"]
        if any(ram[a : a + sz]):
            raise BuildError(f"BSS range {bss['name']} is not zero")

    stock_sha = sha256_hex(ram)
    if stock_sha != header["stock_ram_sha256"]:
        raise BuildError(
            f"stock RAM SHA-256 mismatch: expected {header['stock_ram_sha256']}, got {stock_sha}"
        )

    # 3. Apply open-source GPL-2.0 X-Processor Pro SD-Boot layer (openfugaku)
    if verbose:
        print("[4/5] Ghép tầng khởi động thẻ SD + ZiQuiKaAt X100F Custom v5 / Applying SD-boot + ZiQuiKaAt v5 ...")
    apply_word_edits(ram, header["sd_boot_edits"], "sd_boot_edits")

    # Install 80 B xpp-preloaded stub at 0x00CC17A8 (into raw-section-1 loader slot)
    xpp_meta = header["blobs"]["xpp_preloaded"]
    xpp_addr = int(xpp_meta["address"])
    ram[xpp_addr : xpp_addr + len(blobs["xpp_preloaded"])] = blobs["xpp_preloaded"]

    # Install 472 B early-led-arm stub at 0x00103000 (rear green LED feedback at SD boot)
    led_meta = header["blobs"]["early_led"]
    led_addr = int(led_meta["address"])
    if any(ram[led_addr : led_addr + len(blobs["early_led"])]):
        raise BuildError("early_led destination 0x00103000 is not zero in stock RAM")
    ram[led_addr : led_addr + len(blobs["early_led"])] = blobs["early_led"]

    baseline_ram = bytes(ram)
    ffboot = apply_mod_layer(baseline_ram, header, blobs)
    return ffsys, ffboot


def fail(message: str) -> None:
    print(f"\nLỖI / ERROR: {message}", file=sys.stderr)
    print("Không có file nào được ghi. / Nothing was written.", file=sys.stderr)
    raise SystemExit(1)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    parser = argparse.ArgumentParser(
        description="Build ZiQuiKaAt X100F Custom X100F 2.12 SD card files (ffsys.bin + ffboot.bin) from official FPUPDATE.DAT."
    )
    parser.add_argument("firmware", type=Path, help="Path to official X100F Ver. 2.12 FPUPDATE.DAT")
    parser.add_argument(
        "-o", "--output", type=Path, default=Path("out/card"), help="Output folder (default: out/card)"
    )
    parser.add_argument(
        "--patch", type=Path, default=DEFAULT_PATCH, help="Path to .zqpatch bundle"
    )
    parser.add_argument(
        "--agree", "--dong-y", action="store_true", dest="agree",
        help="Confirm you have read and accepted TERMS.txt",
    )
    args = parser.parse_args(argv)

    print(NOTICE)
    if not args.agree:
        try:
            ans = input("Gõ yes rồi Enter để đồng ý / Type yes and Enter to accept: ")
        except EOFError:
            ans = ""
        if ans.strip().lower() not in ("yes", "y", "dong y", "đồng ý"):
            fail("bạn chưa đồng ý điều khoản / you did not accept the terms.")

    if not args.firmware.is_file():
        fail(
            f"không thấy file firmware / firmware not found: {args.firmware}\n"
            f"Tải FPUPDATE.DAT (X100F Ver. 2.12) tại / Download from: {OFFICIAL_PAGE}"
        )
    if not args.patch.is_file():
        fail(f"không thấy gói bản vá / patch bundle not found: {args.patch}")

    try:
        print(f"[1/5] Kiểm tra firmware và bản vá {args.patch.name} / Verifying firmware & patch ...")
        header, blobs = load_patch(args.patch)
        dat_bytes = args.firmware.read_bytes()
        ffsys, ffboot = build_from_dat(dat_bytes, header, blobs, verbose=True)

        print("[5/5] Ghi file ffsys.bin và ffboot.bin / Writing ffsys.bin and ffboot.bin ...")
        args.output.mkdir(parents=True, exist_ok=True)
        out_sys = args.output / "ffsys.bin"
        out_boot = args.output / "ffboot.bin"
        out_sys.write_bytes(ffsys)
        out_boot.write_bytes(ffboot)
    except (OSError, ValueError, KeyError, struct.error, zlib.error, BuildError) as exc:
        fail(str(exc))

    print(f"\nTHÀNH CÔNG / DONE: {header['name']}")
    print(f"  ffsys.bin   {len(ffsys):>10,} byte  SHA-256 {sha256_hex(ffsys)}")
    print(f"  ffboot.bin  {len(ffboot):>10,} byte  SHA-256 {sha256_hex(ffboot)}")
    print(f"Đã ghi vào / Written to: {args.output.resolve()}")
    print(USAGE_AFTER)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
