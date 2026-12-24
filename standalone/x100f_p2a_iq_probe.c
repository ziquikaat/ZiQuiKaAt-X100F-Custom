/* ZiQuiKaAt FujiOS P2-A — 100% Read-Only IQ Database RAM Dump Probe
 * Target: Fujifilm X100F firmware 2.12 (Owner Full bfbdda4c...4358)
 *
 * Strictly READ-ONLY on camera state:
 * - Zero NOR Flash writes, zero NVRAM/EEPROM writes, zero C1-C7 writes,
 *   zero ISP register writes, zero Bank0 writes.
 * - Fires ONCE on the first menu close (cmd==2 inside 0x014C9248, post-FS-mount
 *   UI task context), guarded by once_flag.
 * - Verifies [0x00FD50B4] (expected 0x02C68000, writable 2 MiB DRAM IQ DB),
 *   writes A:\ZQP2IQ.BIN (2,097,152 B = 0x00200000 B) and A:\ZQP2HDR.BIN (512 B
 *   metadata + selector byte samples) via hardware-proven 0x014D5D18.
 */

#include <stdint.h>

#define ZQP2A_ADDR_IQ_BASE_PTR   UINT32_C(0x00FD50B4)
#define ZQP2A_ADDR_TTBR0_VAR     UINT32_C(0x0005BACC)
#define ZQP2A_ADDR_L2_COUNT      UINT32_C(0x0007F4F4)
#define ZQP2A_ADDR_L1_SEC1       UINT32_C(0x00108004)
#define ZQP2A_ADDR_L1_02C        UINT32_C(0x001080B0) /* 0x02C00000..0x02CFFFFF */
#define ZQP2A_ADDR_L1_02D        UINT32_C(0x001080B4) /* 0x02D00000..0x02DFFFFF */
#define ZQP2A_ADDR_L1_02E        UINT32_C(0x001080B8) /* 0x02E00000..0x02EFFFFF */
#define ZQP2A_ADDR_ISP_FILMSIM   UINT32_C(0x0112F5B7) /* 0x0112F560 + 0x57 */
#define ZQP2A_ADDR_DCACHE_CLEAN  UINT32_C(0x00058F84)
#define ZQP2A_ADDR_SD_RW_FILE    UINT32_C(0x014D5D18)

#define ZQP2A_IQ_DUMP_LEN        UINT32_C(0x00200000) /* 2 MiB full IQ DB */
#define ZQP2A_EXPECT_IQ_MIN      UINT32_C(0x01000000)
#define ZQP2A_EXPECT_IQ_MAX      UINT32_C(0x10000000)

typedef struct {
    uint8_t  magic[8];          /* +0x000 "ZQP2A1\0\0" */
    uint32_t iq_base;           /* +0x008 [0x00FD50B4] (expect 0x02C68000) */
    uint32_t iq_len;            /* +0x00C 0x00200000 */
    uint32_t iq_dump_rc;        /* +0x010 return code of 0x014D5D18(ZQP2IQ.BIN) */
    uint32_t hdr_dump_rc;       /* +0x014 sentinel 0xFFFFFFFF before write */
    uint32_t ttbr0;             /* +0x018 [0x0005BACC] */
    uint32_t l2_count;          /* +0x01C [0x0007F4F4] */
    uint32_t l1_sec1;           /* +0x020 [0x00108004] */
    uint32_t l1_02c;            /* +0x024 [0x001080B0] MMU desc for 0x02Cxxxxx */
    uint32_t l1_02d;            /* +0x028 [0x001080B4] MMU desc for 0x02Dxxxxx */
    uint32_t l1_02e;            /* +0x02C [0x001080B8] MMU desc for 0x02Exxxxx */
    uint32_t isp_filmsim;       /* +0x030 *(uint8_t*)0x0112F5B7 */
    uint32_t trigger_lr;        /* +0x034 caller LR of 0x014C9248 */
    uint32_t trigger_cmd;       /* +0x038 r0 (cmd==2) */
    uint32_t trigger_reason;    /* +0x03C r2 (reason) */
    uint8_t  sample_0000[64];   /* +0x040 IQ[0x00000..0x0003F] */
    uint8_t  sample_4a30[32];   /* +0x080 IQ[0x04A30..0x04A4F] (0x01715C00) */
    uint8_t  sample_65c0[32];   /* +0x0A0 IQ[0x065C0..0x065DF] (0x01702604) */
    uint8_t  sample_68d0[32];   /* +0x0C0 IQ[0x068D0..0x068EF] (0x01716C68) */
    uint8_t  sample_69a0[32];   /* +0x0E0 IQ[0x069A0..0x069BF] (0x01716FE0) */
    uint8_t  sample_13800[32];  /* +0x100 IQ[0x13800..0x1381F] (0x0171E7EC) */
    uint8_t  pad[208];          /* +0x120..+0x1EF */
    uint8_t  end_marker[16];    /* +0x1F0 "ZQP2A_END\0\0\0\0\0\0\0" */
} zqp2a_header;

/* Compile-time size check: header MUST be exact 512 bytes. */
typedef char zqp2a_hdr_size_check[(sizeof(zqp2a_header) == 512u) ? 1 : -1];

static volatile uint32_t g_once_flag = 0u;
static zqp2a_header g_hdr __attribute__((aligned(64)));
/* Writable RAM path buffers because 0x014D5D18 overwrites path[0] with drive letter. */
static char g_iq_path[16]  = "A:\\ZQP2IQ.BIN";
static char g_hdr_path[16] = "A:\\ZQP2HDR.BIN";

typedef void (*fn_dcache_clean)(uint32_t addr, uint32_t len);
typedef uint32_t (*fn_sd_rw_file)(char *path, uint32_t mode, void *buf, uint32_t len);

static void copy_bytes(uint8_t *dst, const volatile uint8_t *src, uint32_t n) {
    uint32_t i;
    for (i = 0u; i < n; i++) {
        dst[i] = src[i];
    }
}

static void zero_bytes(uint8_t *dst, uint32_t n) {
    uint32_t i;
    for (i = 0u; i < n; i++) {
        dst[i] = 0u;
    }
}

#ifndef ZQP2A_HOST_TEST
static inline void hw_dsb(void) {
    __asm__ volatile ("dsb sy" ::: "memory");
}
static uint32_t hw_rd32(uint32_t addr) {
    return *(const volatile uint32_t *)(uintptr_t)addr;
}
static uint8_t hw_rd8(uint32_t addr) {
    return *(const volatile uint8_t *)(uintptr_t)addr;
}
static void hw_dcache_clean(uint32_t addr, uint32_t len) {
    hw_dsb();
    ((fn_dcache_clean)(uintptr_t)ZQP2A_ADDR_DCACHE_CLEAN)(addr, len);
    hw_dsb();
}
static uint32_t hw_sd_write(char *path, void *buf, uint32_t len) {
    return ((fn_sd_rw_file)(uintptr_t)ZQP2A_ADDR_SD_RW_FILE)(path, 1u, buf, len);
}
static const volatile uint8_t *hw_iq_ptr(uint32_t iq_base, uint32_t off) {
    return (const volatile uint8_t *)(uintptr_t)(iq_base + off);
}
#else
extern uint32_t host_rd32(uint32_t addr);
extern uint8_t host_rd8(uint32_t addr);
extern void host_dcache_clean(uint32_t addr, uint32_t len);
extern uint32_t host_sd_write(char *path, void *buf, uint32_t len);
extern const volatile uint8_t *host_iq_ptr(uint32_t iq_base, uint32_t off);

#define hw_rd32(a)              host_rd32(a)
#define hw_rd8(a)               host_rd8(a)
#define hw_dcache_clean(a, l)   host_dcache_clean((a), (l))
#define hw_sd_write(p, b, l)    host_sd_write((p), (b), (l))
#define hw_iq_ptr(base, off)    host_iq_ptr((base), (off))
#endif

void zqp2a_on_menu_close(uint32_t lr, uint32_t cmd, uint32_t reason) {
    uint32_t iq_base;
    static const uint8_t magic[8] = {'Z','Q','P','2','A','1',0,0};
    static const uint8_t endm[10] = {'Z','Q','P','2','A','_','E','N','D',0};

    if (cmd != 2u || g_once_flag != 0u) {
        return;
    }
    g_once_flag = 1u;

    zero_bytes((uint8_t *)&g_hdr, sizeof(g_hdr));
    copy_bytes(g_hdr.magic, magic, 8u);
    copy_bytes(g_hdr.end_marker, endm, 10u);

    iq_base            = hw_rd32(ZQP2A_ADDR_IQ_BASE_PTR);
    g_hdr.iq_base      = iq_base;
    g_hdr.iq_len       = ZQP2A_IQ_DUMP_LEN;
    g_hdr.iq_dump_rc   = UINT32_C(0xFFFFFFFE); /* skipped/bad base sentinel */
    g_hdr.hdr_dump_rc  = UINT32_C(0xFFFFFFFF);
    g_hdr.ttbr0        = hw_rd32(ZQP2A_ADDR_TTBR0_VAR);
    g_hdr.l2_count     = hw_rd32(ZQP2A_ADDR_L2_COUNT);
    g_hdr.l1_sec1      = hw_rd32(ZQP2A_ADDR_L1_SEC1);
    g_hdr.l1_02c       = hw_rd32(ZQP2A_ADDR_L1_02C);
    g_hdr.l1_02d       = hw_rd32(ZQP2A_ADDR_L1_02D);
    g_hdr.l1_02e       = hw_rd32(ZQP2A_ADDR_L1_02E);
    g_hdr.isp_filmsim  = (uint32_t)hw_rd8(ZQP2A_ADDR_ISP_FILMSIM);
    g_hdr.trigger_lr   = lr;
    g_hdr.trigger_cmd  = cmd;
    g_hdr.trigger_reason = reason;

    /* Fail-closed pointer validation before reading/dumping 2 MiB DRAM IQ DB. */
    if (iq_base >= ZQP2A_EXPECT_IQ_MIN &&
        iq_base <= ZQP2A_EXPECT_IQ_MAX &&
        (iq_base & UINT32_C(0xFFF)) == 0u) {
        copy_bytes(g_hdr.sample_0000,  hw_iq_ptr(iq_base, UINT32_C(0x00000)), 64u);
        copy_bytes(g_hdr.sample_4a30,  hw_iq_ptr(iq_base, UINT32_C(0x04A30)), 32u);
        copy_bytes(g_hdr.sample_65c0,  hw_iq_ptr(iq_base, UINT32_C(0x065C0)), 32u);
        copy_bytes(g_hdr.sample_68d0,  hw_iq_ptr(iq_base, UINT32_C(0x068D0)), 32u);
        copy_bytes(g_hdr.sample_69a0,  hw_iq_ptr(iq_base, UINT32_C(0x069A0)), 32u);
        copy_bytes(g_hdr.sample_13800, hw_iq_ptr(iq_base, UINT32_C(0x13800)), 32u);

        hw_dcache_clean(iq_base, ZQP2A_IQ_DUMP_LEN);
        g_hdr.iq_dump_rc = hw_sd_write(
            g_iq_path, (void *)(uintptr_t)iq_base, ZQP2A_IQ_DUMP_LEN
        );
    }

    hw_dcache_clean((uint32_t)(uintptr_t)&g_hdr, (uint32_t)sizeof(g_hdr));
    g_hdr.hdr_dump_rc = hw_sd_write(g_hdr_path, &g_hdr, (uint32_t)sizeof(g_hdr));
}

#ifdef ZQP2A_HOST_TEST
void zqp2a_host_reset(void) {
    g_once_flag = 0u;
    zero_bytes((uint8_t *)&g_hdr, sizeof(g_hdr));
}
const zqp2a_header *zqp2a_host_get_hdr(void) {
    return &g_hdr;
}
#endif
