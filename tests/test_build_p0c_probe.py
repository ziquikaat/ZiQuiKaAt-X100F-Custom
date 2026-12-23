import tempfile
import unittest
from pathlib import Path

from tools.build_p0c_probe import (
    CODE_BASE_ADDR,
    DUMP_BUF_SIZE,
    assemble_p0c_code,
    build_initial_dump_buf,
    build_p0c_image,
    parse_zqp0c_bin,
    self_test_arm32_probe,
)


class TestBuildP0CProbe(unittest.TestCase):
    def test_arm32_probe_selftest_passes(self) -> None:
        code, labels = assemble_p0c_code(CODE_BASE_ADDR)
        self.assertLessEqual(len(code), 1024)
        parsed = self_test_arm32_probe(code, labels)
        self.assertEqual(parsed["magic"], "ZQP0C1")
        self.assertEqual(parsed["E1_l1_sec1_0x108004"], "0x00114c06")
        self.assertEqual(parsed["E4_l2_peak_count_0x7f4f4"], 17)
        self.assertEqual(parsed["E5_dacr"], "0x55555555")
        self.assertEqual(parsed["close_count"], 2)
        self.assertEqual(parsed["once_flag"], 1)
        self.assertEqual(parsed["ring_count"], 6)
        self.assertTrue(parsed["end_marker_ok"])

    def test_parse_rejects_wrong_size_or_magic(self) -> None:
        with self.assertRaises(ValueError):
            parse_zqp0c_bin(b"short")
        bad = bytearray(build_initial_dump_buf())
        bad[0] = ord("X")
        with self.assertRaises(ValueError):
            parse_zqp0c_bin(bytes(bad))
        ok = parse_zqp0c_bin(build_initial_dump_buf())
        self.assertEqual(ok["ring_count"], 0)
        self.assertEqual(ok["path_in_ram"], "A:\\ZQP0C.BIN")
        self.assertEqual(len(build_initial_dump_buf()), DUMP_BUF_SIZE)

    def test_build_refuses_wrong_source_identity_and_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            src = p / "wrong.bin"
            src.write_bytes(b"\x00" * 1024)
            with self.assertRaises(ValueError):
                build_p0c_image(src, p / "out.bin", p / "m.json")
            out = p / "exists.bin"
            out.write_bytes(b"1")
            with self.assertRaises(FileExistsError):
                build_p0c_image(src, out, p / "m.json")


if __name__ == "__main__":
    unittest.main()
