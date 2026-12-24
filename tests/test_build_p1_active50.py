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
        pack, names, descs = p1.load_active50_inputs()
        self.assertEqual(len(pack), p1.EXPECTED_PACK_SIZE)
        self.assertEqual(p1.sha256_bytes(pack), p1.EXPECTED_PACK_SHA256)
        self.assertEqual(len(names), 50)
        self.assertEqual(len(descs), 50)
        self.assertEqual(names[0], "01 Sakura Pink Pastel")
        self.assertEqual(names[-1], "50 Velvet Mauve Portrait")
        self.assertTrue(all(d.isascii() and 1 <= len(d) <= 19 for d in descs))

    def test_compile_and_link_fits_32k_window_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            r1 = p1.compile_and_link(Path(d1))
            r2 = p1.compile_and_link(Path(d2))

            self.assertEqual(r1["data_bytes"], r2["data_bytes"])
            self.assertEqual(r1["code_bytes"], r2["code_bytes"])
            self.assertEqual(r1["tramp_addrs"], r2["tramp_addrs"])

            lay = r1["layout"]
            self.assertGreaterEqual(lay["region_a_free_bytes"], 64)
            self.assertGreaterEqual(lay["region_b_free_bytes"], 1024)
            self.assertGreaterEqual(lay["total_free_bytes"], 1024)

            # Verify Fn3 dispatch hooks stay gone; 12 hooks total (incl. Still ISP, prop check, Task 3 diff, LV upload)
            self.assertEqual(len(p1.HOOK_SITES), 12)
            self.assertIn("tramp_isp_post", r1["tramp_addrs"])
            self.assertIn("tramp_prop_check", r1["tramp_addrs"])
            self.assertIn("tramp_t3_fs_diff", r1["tramp_addrs"])
            self.assertIn("tramp_lv_upload", r1["tramp_addrs"])
            for fn3_sym in ("tramp_fn_slot", "tramp_fn_launch", "tramp_lookup_desc"):
                self.assertNotIn(fn3_sym, r1["tramp_addrs"])

            # Verify menu descriptor inside Region A points to valid Region A tables
            syms = r1["symbols"]
            desc_off = syms["g_zqp1_menu_desc"] - p1.REGION_A_BASE
            desc = struct.unpack_from("<10I", r1["data_bytes"], desc_off)
            self.assertEqual(desc[0], 0x07FE0332)  # private prop 0x07FE, style 0x03, req 0x32
            self.assertEqual(desc[1], 8)           # page_size = 8 (stock I.Q. submenu)
            self.assertEqual(desc[3], p1.ADDR_IQ_DESC)
            self.assertGreaterEqual(desc[4], p1.REGION_A_BASE)
            self.assertLess(desc[4], p1.PRELOAD_GAP_LO)
            self.assertGreaterEqual(desc[5], p1.REGION_A_BASE)
            self.assertLess(desc[5], p1.PRELOAD_GAP_LO)
            self.assertEqual(desc[6], 0x32)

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

            # Verify display table has 50 rows with stock-valid str_ids 0x0475..0x04D8
            disp_off = desc[5] - p1.REGION_A_BASE
            for i in range(50):
                words = struct.unpack_from("<12I", r1["data_bytes"], disp_off + i * 48)
                self.assertEqual(words[0], 0x044A)
                self.assertEqual(words[2], 0x0475 + i)
                self.assertEqual(words[3], 0x0475 + 50 + i)
                self.assertEqual(words[4], 0xFF000475)

            # Verify extended I.Q. row table & display table in Region B (.rodata.zqp1_iq)
            iq_rows_off = syms["g_zqp1_iq_rows"] - p1.REGION_B_BASE
            for idx, (exp_tok, exp_child) in enumerate(p1.STOCK_IQ_ROWS):
                tok, child = struct.unpack_from(
                    "<2I", r1["code_bytes"], iq_rows_off + idx * 8
                )
                self.assertEqual((tok, child), (exp_tok, exp_child))
            lib_tok, lib_child = struct.unpack_from(
                "<2I", r1["code_bytes"], iq_rows_off + 17 * 8
            )
            self.assertEqual(lib_tok, p1.IQ_RECIPE_LIB_TOKEN)
            self.assertEqual(lib_child, syms["g_zqp1_menu_desc"])
            end_tok, end_child = struct.unpack_from(
                "<2I", r1["code_bytes"], iq_rows_off + 18 * 8
            )
            self.assertEqual((end_tok, end_child), (0x7FFFFFFE, 0))

            iq_disp_off = syms["g_zqp1_iq_disp"] - p1.REGION_B_BASE
            row17_disp = struct.unpack_from("<12I", r1["code_bytes"], iq_disp_off + 17 * 48)
            self.assertEqual(row17_disp[0], p1.STOCK_IQ_DISP_ICON)
            self.assertEqual(row17_disp[1], p1.IQ_RECIPE_LIB_STR_ID)
            self.assertEqual(sum(row17_disp[2:]), 0)

            # Verify UTF-16LE "RECIPE LIBRARY" in Region B
            lbl_off = syms["g_zqp1_iq_label_utf16"] - p1.REGION_B_BASE
            lbl_chars = []
            while True:
                cu = struct.unpack_from("<H", r1["code_bytes"], lbl_off)[0]
                if cu == 0:
                    break
                lbl_chars.append(chr(cu))
                lbl_off += 2
            self.assertEqual("".join(lbl_chars), "RECIPE LIBRARY")

            # Verify P2-B extended Fn3 & I.Q. native FilmSim tables (9 stock + 5 hardware ISP + sentinel)
            for row_sym, disp_sym, exp_stock, is_iq in (
                ("g_zqp2_fn3_fs_rows", "g_zqp2_fn3_fs_disp", p1.STOCK_FN3_FS_ROWS, False),
                ("g_zqp2_iq_fs_rows",  "g_zqp2_iq_fs_disp",  p1.STOCK_IQ_FS_ROWS,  True),
            ):
                r_off = syms[row_sym] - p1.REGION_B_BASE
                for idx, (exp_tok, exp_child) in enumerate(exp_stock):
                    tok, child = struct.unpack_from("<2I", r1["code_bytes"], r_off + idx * 8)
                    self.assertEqual((tok, child), (exp_tok, exp_child))
                for k, (ctok, _, _, iq_thumb, bar_icon) in enumerate(p1.P2B_CUSTOM_FILMSIMS):
                    tok, child = struct.unpack_from("<2I", r1["code_bytes"], r_off + (9 + k) * 8)
                    self.assertEqual((tok, child), (ctok, 0))
                    d_off = syms[disp_sym] - p1.REGION_B_BASE + (9 + k) * 48
                    dw = struct.unpack_from("<12I", r1["code_bytes"], d_off)
                    self.assertEqual(dw[0], 0x044A)
                    self.assertEqual(dw[1], iq_thumb if is_iq else 0)
                    self.assertEqual(dw[2], p1.P2B_FS_STR_NAME_BASE + k)
                    self.assertEqual(dw[3], p1.P2B_FS_STR_DESC_BASE + k)
                    self.assertEqual(dw[4], bar_icon)
                    self.assertEqual(sum(dw[5:]), 0)
                t_tok, t_sub = struct.unpack_from("<2I", r1["code_bytes"], r_off + 14 * 8)
                self.assertEqual((t_tok, t_sub), (0x7FFFFFFE, 0))

            # Verify all 10 P2-B FilmSim UTF-16LE strings (0x0504..0x050D) in Region B
            fs_ptrs_off = syms["g_zqp2_fs_utf16_ptrs"] - p1.REGION_B_BASE
            exp_fs_strs = [x[1] for x in p1.P2B_CUSTOM_FILMSIMS] + [x[2] for x in p1.P2B_CUSTOM_FILMSIMS]
            for i, exp_s in enumerate(exp_fs_strs):
                ptr = struct.unpack_from("<I", r1["code_bytes"], fs_ptrs_off + i * 4)[0]
                self.assertGreaterEqual(ptr, p1.REGION_B_BASE)
                self.assertLess(ptr, p1.REGION_B_BASE + p1.REGION_B_SIZE)
                s_off = ptr - p1.REGION_B_BASE
                chars = []
                while True:
                    cu = struct.unpack_from("<H", r1["code_bytes"], s_off)[0]
                    if cu == 0:
                        break
                    chars.append(chr(cu))
                    s_off += 2
                self.assertEqual("".join(chars), exp_s)

            # Verify all 100 UTF-16LE pointers (50 names + 50 descs) resolve inside Region A
            ptrs_off = syms["g_zqp1_utf16_ptrs"] - p1.REGION_A_BASE
            for i in range(100):
                ptr = struct.unpack_from("<I", r1["data_bytes"], ptrs_off + i * 4)[0]
                self.assertGreaterEqual(ptr, p1.REGION_A_BASE)
                self.assertLess(ptr, p1.PRELOAD_GAP_LO)
                s_off = ptr - p1.REGION_A_BASE
                chars = []
                while True:
                    cu = struct.unpack_from("<H", r1["data_bytes"], s_off)[0]
                    if cu == 0:
                        break
                    chars.append(chr(cu))
                    s_off += 2
                s = "".join(chars)
                if i < 50:
                    self.assertTrue(s.startswith(f"{i + 1:02d} "), f"bad label {s!r}")
                else:
                    self.assertTrue(1 <= len(s) <= 19, f"bad desc {s!r}")

    def test_encode_b_and_fail_closed_wrong_input(self) -> None:
        w = p1.encode_b(0x014CA15C, 0x00103228)
        self.assertEqual((w >> 24) & 0xFF, 0xEA)
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "fake.bin"
            fake.write_bytes(b"\x00" * 1024)
            with self.assertRaises(RuntimeError):
                p1.patch_firmware(fake, Path(td) / "out.bin", None, None)


if __name__ == "__main__":
    unittest.main()
