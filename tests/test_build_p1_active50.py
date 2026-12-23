import struct
import tempfile
import unittest
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import build_p1_active50 as p1  # noqa: E402


class TestBuildP1Active50(unittest.TestCase):
    def test_load_active50_inputs_exact(self) -> None:
        pack, names = p1.load_active50_inputs()
        self.assertEqual(len(pack), p1.EXPECTED_PACK_SIZE)
        self.assertEqual(p1.sha256_bytes(pack), p1.EXPECTED_PACK_SHA256)
        self.assertEqual(len(names), 50)
        self.assertEqual(names[0], "01 Sakura Pink Pastel")
        self.assertEqual(names[-1], "50 Velvet Mauve Portrait")

    def test_compile_and_link_fits_32k_window_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            r1 = p1.compile_and_link(Path(d1))
            r2 = p1.compile_and_link(Path(d2))

            self.assertEqual(r1["data_bytes"], r2["data_bytes"])
            self.assertEqual(r1["code_bytes"], r2["code_bytes"])
            self.assertEqual(r1["tramp_addrs"], r2["tramp_addrs"])

            lay = r1["layout"]
            self.assertGreater(lay["region_a_free_bytes"], 1024)
            self.assertGreater(lay["region_b_free_bytes"], 1024)
            self.assertGreater(lay["total_free_bytes"], 4096)

            # Verify menu descriptor inside Region A points to valid Region A tables
            syms = r1["symbols"]
            desc_off = syms["g_zqp1_menu_desc"] - p1.REGION_A_BASE
            desc = struct.unpack_from("<10I", r1["data_bytes"], desc_off)
            self.assertEqual(desc[0], 0x01D6030D)
            self.assertEqual(desc[1], 11)  # page_size = 11 -> 5 pages for 50 items
            self.assertGreaterEqual(desc[4], p1.REGION_A_BASE)
            self.assertLess(desc[4], p1.PRELOAD_GAP_LO)
            self.assertGreaterEqual(desc[5], p1.REGION_A_BASE)
            self.assertLess(desc[5], p1.PRELOAD_GAP_LO)

            # Verify row table has 50 tokens 0x100..0x131 followed by 0x7FFFFFFE
            row_off = desc[4] - p1.REGION_A_BASE
            for i in range(50):
                tok, sub = struct.unpack_from("<2I", r1["data_bytes"], row_off + i * 8)
                self.assertEqual(tok, 0x100 + i)
                self.assertEqual(sub, 0)
            term_tok, term_sub = struct.unpack_from(
                "<2I", r1["data_bytes"], row_off + 50 * 8
            )
            self.assertEqual(term_tok, 0x7FFFFFFE)
            self.assertEqual(term_sub, 0)

            # Verify display table has 50 rows with str_id 0x7000..0x7031
            disp_off = desc[5] - p1.REGION_A_BASE
            for i in range(50):
                words = struct.unpack_from("<12I", r1["data_bytes"], disp_off + i * 48)
                self.assertEqual(words[0], 0x044A)
                self.assertEqual(words[2], 0x7000 + i)
                self.assertEqual(words[4], 0xFF007000 + i)

            # Verify all 50 UTF-16LE pointers resolve inside Region A
            ptrs_off = syms["g_zqp1_utf16_ptrs"] - p1.REGION_A_BASE
            for i in range(50):
                ptr = struct.unpack_from("<I", r1["data_bytes"], ptrs_off + i * 4)[0]
                self.assertGreaterEqual(ptr, p1.REGION_A_BASE)
                self.assertLess(ptr, p1.PRELOAD_GAP_LO)
                s_off = ptr - p1.REGION_A_BASE
                # Decode UTF-16LE NUL-terminated string
                chars = []
                while True:
                    cu = struct.unpack_from("<H", r1["data_bytes"], s_off)[0]
                    if cu == 0:
                        break
                    chars.append(chr(cu))
                    s_off += 2
                s = "".join(chars)
                self.assertTrue(s.startswith(f"{i + 1:02d} "), f"bad label {s!r}")

    def test_encode_b_and_fail_closed_wrong_input(self) -> None:
        w = p1.encode_b(0x00BEDC2C, 0x00103224)
        self.assertEqual((w >> 24) & 0xFF, 0xEA)
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "fake.bin"
            fake.write_bytes(b"\x00" * 1024)
            with self.assertRaises(RuntimeError):
                p1.patch_firmware(fake, Path(td) / "out.bin", None, None)


if __name__ == "__main__":
    unittest.main()
