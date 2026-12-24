import struct
import tempfile
import unittest
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import build_p2a_probe as p2a  # noqa: E402


class TestBuildP2AProbe(unittest.TestCase):
    def test_compile_and_link_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            r1 = p2a.compile_and_link(Path(d1))
            r2 = p2a.compile_and_link(Path(d2))
            self.assertEqual(r1["payload"], r2["payload"])
            self.assertEqual(r1["tramp_addr"], r2["tramp_addr"])
            self.assertLessEqual(r1["layout"]["total_used_bytes"], p2a.PROBE_SIZE)

    def test_decode_header_roundtrip(self) -> None:
        buf = bytearray(512)
        buf[0:8] = b"ZQP2A1\x00\x00"
        struct.pack_into(
            "<14I",
            buf,
            8,
            0x02C68000,
            0x00200000,
            0,
            0xFFFFFFFF,
            0x00108000,
            18,
            0x00114C06,
            0x02C14C06,
            0x02D14C06,
            0x02E14C06,
            5,
            0x01366568,
            2,
            0x22,
        )
        buf[0x1F0:0x1FA] = b"ZQP2A_END\x00"
        dec = p2a.decode_header(bytes(buf))
        self.assertEqual(dec["iq_base"], "0x02c68000")
        self.assertEqual(dec["iq_len"], 0x00200000)
        self.assertEqual(dec["iq_dump_rc"], 0)
        self.assertEqual(dec["l1_02c"], "0x02c14c06")
        self.assertEqual(dec["isp_filmsim"], 5)
        self.assertEqual(dec["end_marker"], "ZQP2A_END")

    def test_fail_closed_wrong_input(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "fake.bin"
            fake.write_bytes(b"\x00" * 1024)
            with self.assertRaises(RuntimeError):
                p2a.patch_firmware(fake, Path(td) / "out.bin", None, None)


if __name__ == "__main__":
    unittest.main()
