import unittest

from tools.x100f_p0b_resident_contract import (
    CachePublishSpec,
    HookSpec,
    SdCallSpec,
    validate_cache_publish,
    validate_hooks,
    validate_resident_placement,
    validate_sd_call,
)


class TestP0BResidentContract(unittest.TestCase):
    def test_rejects_0x41000000_ro_xn_lab_address(self) -> None:
        res = validate_resident_placement(0x41000000, 0x3000, needs_exec=False)
        self.assertEqual(res["verdict"], "REJECT_HARD_VIOLATION")
        self.assertEqual(res["mmu_region"], "RO_XN_NONCACHEABLE")
        self.assertTrue(any("MMU_NOT_WRITABLE" in e for e in res["errors"]))

    def test_rejects_r15_owned_0x00f5a000_cave(self) -> None:
        res = validate_resident_placement(0x00F5A000, 20480, needs_exec=True)
        self.assertEqual(res["verdict"], "REJECT_HARD_VIOLATION")
        self.assertTrue(any("R15_PROVEN_STOCK_GLOBAL_OBJECT" in e for e in res["errors"]))

    def test_rejects_ttbr0_l1_overlap_and_preload_overlap(self) -> None:
        r_l1 = validate_resident_placement(0x00107F00, 0x200)
        self.assertEqual(r_l1["verdict"], "REJECT_HARD_VIOLATION")
        self.assertTrue(any("L1_TTBR0_PAGE_TABLE_16K" in e for e in r_l1["errors"]))

        r_pre = validate_resident_placement(0x00103000, 0x400)
        self.assertEqual(r_pre["verdict"], "REJECT_HARD_VIOLATION")
        self.assertTrue(any("OWNER_FULL_PRELOAD_BLOCK_A" in e for e in r_pre["errors"]))

    def test_flags_l2_arena_candidate_as_blocked_until_exclusion_proven(self) -> None:
        res = validate_resident_placement(0x001031D8, 20008, l2_exclusion_proven=False)
        self.assertEqual(res["verdict"], "BLOCKED_PENDING_L2_EXCLUSION")
        self.assertEqual(res["errors"], [])
        self.assertEqual(len(res["blockers"]), 1)

        # Same for XPan v2.2 Scheme E window inside L2 pool
        res_xpan = validate_resident_placement(0x000E4000, 0x15000, l2_exclusion_proven=False)
        self.assertEqual(res_xpan["verdict"], "BLOCKED_PENDING_L2_EXCLUSION")

    def test_rejects_mid_function_hooks_and_accepts_clean_entries(self) -> None:
        bad = validate_hooks(
            [
                HookSpec("open_tail", 0x013664E0, True, True, True),
                HookSpec("nav_tail", 0x013661DC, True, True, True),
                HookSpec("close_tail", 0x01366564, True, True, True),
            ]
        )
        self.assertEqual(bad["verdict"], "REJECT")
        self.assertEqual(len(bad["errors"]), 3)

        good = validate_hooks(
            [
                HookSpec("lookup", 0x00BEC034, True, True, True),
                HookSpec("avail", 0x014CA15C, True, True, True),
                HookSpec("current", 0x014C8348, True, True, True),
                HookSpec(
                    "notify_callee",
                    0x014C9248,
                    True,
                    True,
                    True,
                    scoped_lr_callers=(0x013661F0, 0x01366568),
                ),
            ]
        )
        self.assertEqual(good["verdict"], "PASS")

    def test_rejects_nvram_hook_violation(self) -> None:
        res = validate_hooks(
            [HookSpec("qol_autosave", 0x00CC0000, True, True, True, touches_nvram_or_c_banks=True)]
        )
        self.assertEqual(res["verdict"], "REJECT")
        self.assertTrue(any("NVRAM_OR_CBANK_VIOLATION" in e for e in res["errors"]))

    def test_rejects_0x58f84_icache_clobber_bug(self) -> None:
        bad = validate_cache_publish(
            CachePublishSpec(
                dcache_clean_addr=0x00058F84,
                icache_inv_addr=0x00058F84,
                uses_dsb_before_and_after=True,
                uses_isb_after=True,
            )
        )
        self.assertEqual(bad["verdict"], "REJECT")
        self.assertTrue(any("CACHE_CLOBBER_BUG" in e for e in bad["errors"]))

        good = validate_cache_publish(
            CachePublishSpec(
                dcache_clean_addr=0x00058F84,
                icache_inv_addr=0x00058F9C,
                uses_dsb_before_and_after=True,
                uses_isb_after=True,
            )
        )
        self.assertEqual(good["verdict"], "PASS")

    def test_rejects_early_boot_sd_call_and_accepts_post_fs_task(self) -> None:
        bad = validate_sd_call(
            SdCallSpec(
                wrapper_addr=0x014D5D18,
                execution_context="preload_early_boot",
                writable_ram_path=True,
                dcache_maintenance=True,
                checks_return_zero=True,
                once_or_locked=True,
            )
        )
        self.assertEqual(bad["verdict"], "REJECT")
        self.assertTrue(any("FORBIDDEN_SD_CONTEXT" in e for e in bad["errors"]))

        good = validate_sd_call(
            SdCallSpec(
                wrapper_addr=0x014D5D18,
                execution_context="post_fs_mount_task_context",
                writable_ram_path=True,
                dcache_maintenance=True,
                checks_return_zero=True,
                once_or_locked=True,
            )
        )
        self.assertEqual(good["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
