import struct
import tempfile
import unittest
from pathlib import Path

from tools.x100f_p0a_l2_cache_audit import (
    audit_cache_table,
    audit_hook_candidates,
    cave_audit_window,
    decode_branch_target,
    decode_cp15_c7,
    inspect_function_refs,
    run_full_audit,
    scan_bl_callers,
)


def enc_movw(rd: int, imm16: int) -> int:
    return 0xE3000000 | (((imm16 >> 12) & 0xF) << 16) | (rd << 12) | (imm16 & 0xFFF)


def enc_movt(rd: int, imm16: int) -> int:
    return 0xE3400000 | (((imm16 >> 12) & 0xF) << 16) | (rd << 12) | (imm16 & 0xFFF)


def enc_bl(pc: int, target: int) -> int:
    off = ((target - (pc + 8)) >> 2) & 0xFFFFFF
    return 0xEB000000 | off


def put_u32(buf: bytearray, off: int, val: int) -> None:
    struct.pack_into("<I", buf, off, val & 0xFFFFFFFF)


class TestP0AL2CacheAudit(unittest.TestCase):
    def test_detects_0x58f84_mov_r2_1_clobber_and_wrappers(self) -> None:
        buf = bytearray(0x60000)
        # 0x58F84: mov r2, #1; b 0x58FA4
        put_u32(buf, 0x58F84, 0xE3A02001)
        put_u32(buf, 0x58F88, 0xEA000005)
        # 0x58F8C: mov r2, #2; b 0x58FA4
        put_u32(buf, 0x58F8C, 0xE3A02002)
        put_u32(buf, 0x58F90, 0xEA000003)
        # 0x58F94: mov r2, #3; b 0x58FA4
        put_u32(buf, 0x58F94, 0xE3A02003)
        put_u32(buf, 0x58F98, 0xEA000001)
        # 0x58F9C: mov r2, #4; b 0x58FA4
        put_u32(buf, 0x58F9C, 0xE3A02004)
        put_u32(buf, 0x58FA0, 0xEAFFFFFF)
        # CP15 ops at 0x58FA4..0x58FB0
        put_u32(buf, 0x58FA4, 0xEE070F3E)  # DCCIMVAC (c7, c14, 1)
        put_u32(buf, 0x58FA8, 0xEE070F35)  # ICIMVAU  (c7, c5, 1)
        put_u32(buf, 0x58FAC, 0xF57FF04F)  # DSB SY
        put_u32(buf, 0x58FB0, 0xF57FF06F)  # ISB SY

        res = audit_cache_table(bytes(buf), 0x58F84, 0x59000)
        self.assertTrue(res["clobbers_r2_to_1"])
        self.assertIsNotNone(res["bug_warning"])
        ops = [e["sets_r2_op"] for e in res["r2_wrapper_entries"]]
        self.assertEqual(ops, [1, 2, 3, 4])
        mnemonics = [c["mnemonic"] for c in res["cp15_ops"]]
        self.assertEqual(mnemonics, ["DCCIMVAC", "ICIMVAU", "DSB SY", "ISB SY"])

    def test_exact_pr50_bl_opcodes_resolve_to_0x014c9248(self) -> None:
        # Exact opcodes from PR #50 lead_private50_native_controller_session.py line 52
        self.assertEqual(
            decode_branch_target(0x013661EC, 0xEB058C15),
            ("BL", 0x014C9248),
        )
        self.assertEqual(
            decode_branch_target(0x01366564, 0xEB058B37),
            ("BL", 0x014C9248),
        )

    def test_r15_three_layer_cave_catches_base_plus_reg_offset(self) -> None:
        buf = bytearray(0x20000)
        # Simulate R15 pattern: base 0x00F598FC (below 0x00F5A000) + r3=0x2030 -> str r4,[r2,r3]
        pc = 0x1000
        put_u32(buf, pc + 0, enc_movw(2, 0x98FC))
        put_u32(buf, pc + 4, enc_movt(2, 0x00F5))
        put_u32(buf, pc + 8, enc_movw(3, 0x2030))
        # str r4, [r2, r3] => 0xE7824003
        put_u32(buf, pc + 12, 0xE7824003)

        res = cave_audit_window(
            bytes(buf), 0x00F5A000, 0x00F5F000, scan_lo=0x1000, scan_hi=0x1100
        )
        self.assertEqual(res["verdict"], "FAIL_OWNED_BY_FIRMWARE")
        self.assertEqual(res["layer_b_total"], 0)
        self.assertEqual(res["layer_c_total"], 1)
        hit = res["layer_c_base_plus_offset_hits"][0]
        self.assertEqual(hit["base"], "0x00f598fc")
        self.assertEqual(hit["effective"], "0x00f5b92c")
        self.assertTrue(hit["is_write"])

    def test_l2_arena_zero_window_never_claims_safe(self) -> None:
        buf = bytearray(0x110000)
        res = cave_audit_window(bytes(buf), 0x001031D8, 0x00108000, scan_lo=0, scan_hi=0x4000)
        self.assertTrue(res["all_zero_in_image"])
        self.assertTrue(res["overlaps_l2_arena"])
        self.assertEqual(res["verdict"], "NEEDS_L2_EXCLUSION_PROOF")

    def test_hook_prologue_vs_mid_function_classification(self) -> None:
        buf = bytearray(0x2000)
        put_u32(buf, 0x100, 0xE52DB004)  # str fp, [sp, #-4]! (0xBEC034 style)
        put_u32(buf, 0x104, 0xE92D4DF0)  # push {r4-r8, sl, fp, lr}
        put_u32(buf, 0x108, 0xE3044EC0)  # movw r4, #0x4ec0 (0x13664E0 mid-function)
        put_u32(buf, 0x10C, 0xE1A00006)  # mov r0, r6 (0x13661DC mid-function)
        put_u32(buf, 0x110, 0xEB058B37)  # bl ... (0x1366564 mid-function)

        res = audit_hook_candidates(
            bytes(buf),
            {
                "leaf_entry": 0x100,
                "full_entry": 0x104,
                "mid_movw": 0x108,
                "mid_mov": 0x10C,
                "mid_bl": 0x110,
            },
        )
        self.assertTrue(res["leaf_entry"]["is_function_entry"])
        self.assertTrue(res["full_entry"]["is_function_entry"])
        self.assertFalse(res["mid_movw"]["is_function_entry"])
        self.assertFalse(res["mid_mov"]["is_function_entry"])
        self.assertFalse(res["mid_bl"]["is_function_entry"])

    def test_function_refs_and_bl_caller_scan(self) -> None:
        buf = bytearray(0x2000)
        put_u32(buf, 0x200, 0xE92D4010)  # push {r4, lr}
        put_u32(buf, 0x204, enc_movw(4, 0x8000))
        put_u32(buf, 0x208, enc_movt(4, 0x0008))  # 0x00088000
        put_u32(buf, 0x20C, enc_bl(0x20C, 0x300))
        put_u32(buf, 0x210, 0xE8BD8010)  # pop {r4, pc}

        refs = inspect_function_refs(bytes(buf), 0x200)
        self.assertTrue(refs["is_function_prologue"])
        self.assertEqual(refs["stopped_on"], "return")
        self.assertEqual(refs["movw_movt_pairs"][0]["value"], "0x00088000")
        self.assertEqual(refs["bl_calls"][0]["target"], "0x00000300")
        callers = scan_bl_callers(bytes(buf), {0x300})
        self.assertEqual(callers["0x00000300"], ["0x0000020c"])

    def test_identity_guard_rejects_wrong_image_without_synthetic_flag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wrong.bin"
            p.write_bytes(b"\x00" * 1024)
            with self.assertRaises(ValueError):
                run_full_audit(p)

    def test_cp15_ttbr0_and_dacr_decode(self) -> None:
        self.assertEqual(decode_cp15_c7(0xEE020F10)["mnemonic"], "TTBR0_WRITE")
        self.assertEqual(decode_cp15_c7(0xEE030F10)["mnemonic"], "DACR_WRITE")


if __name__ == "__main__":
    unittest.main()
