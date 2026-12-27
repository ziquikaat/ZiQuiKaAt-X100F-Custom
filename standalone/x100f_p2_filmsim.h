#ifndef X100F_P2_FILMSIM_H
#define X100F_P2_FILMSIM_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* P2-B Hardware ISP Custom Film Simulation Engine for Fujifilm X100F fw 2.12.
 *
 * Hooks the single epilogue exit (0x014D81A0) of master ISP compiler 0x014D7860
 * (shared by Live View 0x016585E0 and Still JPEG / Burst / RAW Convert
 * 0x015CCF98 / 0x015CD0E0 / 0x015CD140).
 *
 * Zero NOR Flash writes. Zero NVRAM writes. Zero ZQP2IQ.BIN mutation.
 * When g_zqp2_custom_sim == 0 (stock FilmSim), 0x014D81A0 returns immediately
 * with 100% bit-exact stock behavior.
 */

#define ZQP2_BUILTIN_SIM_COUNT   5u
#define ZQP2_SD_SIM_MAX          5u
#define ZQP2_CUSTOM_SIM_COUNT    10u /* 1..5 built-in baked, 6..10 appended from A:\FILMSIM\01..05.ISP */
#define ZQP2_FS_TOK_BASE         UINT32_C(0x00000020)
#define ZQP2_FS_STR_NAME_BASE    UINT32_C(0x00000984) /* 0x0984..0x098D (10 empty/unused <= 0xAF3) */
#define ZQP2_FS_STR_DESC_BASE    UINT32_C(0x0000098E) /* 0x098E..0x0997 (10 empty/unused <= 0xAF3) */

enum {
    ZQP2_SIM_NONE          = 0u,
    ZQP2_SIM_CLASSIC_NEG   = 1u, /* tok 0x20: CLASSIC Neg. (baked) */
    ZQP2_SIM_ETERNA        = 2u, /* tok 0x21: ETERNA/CINEMA (baked) */
    ZQP2_SIM_BLEACH_BYPASS = 3u, /* tok 0x22: ETERNA BLEACH BYPASS (baked) */
    ZQP2_SIM_NOSTALGIC_NEG = 4u, /* tok 0x23: NOSTALGIC Neg. (baked) */
    ZQP2_SIM_REALA_ACE     = 5u, /* tok 0x24: REALA ACE (baked) */
    ZQP2_SIM_SD_FIRST      = 6u, /* tok 0x25..0x29: appended from A:\FILMSIM\01..05.ISP */
    ZQP2_SIM_SD_LAST       = 10u
};

/* Verified out_isp_regs (r5, 5,748 B) Still JPEG / RAW Convert byte offsets in 0x014D7860 */
#define ZQP2_ISP_OFF_TONE22_EN   0x008Au
#define ZQP2_ISP_OFF_TONE22      0x008Eu /* 22 x uint16_t (Q9: 512 = 1.0x) */
#define ZQP2_ISP_OFF_CCM_EN      0x0128u
#define ZQP2_ISP_OFF_CCM         0x012Au /* 9 x int16_t (Q10: 1024 = 1.0, row sum 1024) */
#define ZQP2_ISP_OFF_GAMMA_R     0x013Cu /* 28 x uint16_t (0..16383) */
#define ZQP2_ISP_OFF_GAMMA_G     0x0178u /* 28 x uint16_t (0..16383) */
#define ZQP2_ISP_OFF_GAMMA_B     0x01B4u /* 28 x uint16_t (0..16383) */
#define ZQP2_ISP_OFF_CBCR_EN     0x02B8u
#define ZQP2_ISP_OFF_CL_EN       0x02BBu
#define ZQP2_ISP_OFF_CBCR_M00    0x02E0u /* int16_t Cb->Cb (Q10) */
#define ZQP2_ISP_OFF_CBCR_M01    0x02E2u /* int16_t Cr->Cb (Q10) */
#define ZQP2_ISP_OFF_CBCR_M11    0x02E4u /* int16_t Cr->Cr (Q10) */
#define ZQP2_ISP_OFF_CBCR_M10    0x02E6u /* int16_t Cb->Cr (Q10) */
#define ZQP2_ISP_OFF_CL_KNEES    0x0316u /* 4 x uint8_t Y thresholds */
#define ZQP2_ISP_OFF_CL_PAIRS    0x031Au /* 5 x (int16_t off, uint16_t gain Q8) */

/* Verified out_isp_regs (r5, 5,748 B) Live View / Video byte offsets (r6 = r5 + 0x1338)
 * uploaded to ISP hardware via 0x014D859C -> 0x0152FBA8 (0x00C40750/08B8/0BDC/0F60). */
#define ZQP2_LV_OFF_CCM_EN       0x133Cu /* r6 + 0x0004 (0x014DE728) */
#define ZQP2_LV_OFF_CL_EN        0x1342u /* r6 + 0x000A (0x014DEECC) */
#define ZQP2_LV_OFF_CBCR_EN      0x1345u /* r6 + 0x000D (0x014DEC78) */
#define ZQP2_LV_OFF_TONE22       0x1366u /* r6 + 0x002E: 22 x uint16_t (0x014DE638) */
#define ZQP2_LV_OFF_CCM          0x1392u /* r6 + 0x005A: 9 x int16_t (0x014DE730) */
#define ZQP2_LV_OFF_GAMMA_R      0x13A4u /* r6 + 0x006C: 28 x uint16_t (0x014DE7C8) */
#define ZQP2_LV_OFF_GAMMA_G      0x13E0u /* r6 + 0x00A8: 28 x uint16_t (0x014DE8A8) */
#define ZQP2_LV_OFF_GAMMA_B      0x141Cu /* r6 + 0x00E4: 28 x uint16_t (0x014DE988) */
#define ZQP2_LV_OFF_CBCR_M00     0x145Cu /* r6 + 0x0124: int16_t Cb->Cb (0x014DEC84) */
#define ZQP2_LV_OFF_CBCR_M01     0x145Eu /* r6 + 0x0126: int16_t Cr->Cb (0x014DEC90) */
#define ZQP2_LV_OFF_CBCR_M11     0x1460u /* r6 + 0x0128: int16_t Cr->Cr (0x014DEC9C) */
#define ZQP2_LV_OFF_CBCR_M10     0x1462u /* r6 + 0x012A: int16_t Cb->Cr (0x014DECA8) */
#define ZQP2_LV_OFF_CL_KNEES     0x1492u /* r6 + 0x015A: 4 x uint8_t (0x014DEED4) */
#define ZQP2_LV_OFF_CL_PAIRS     0x1496u /* r6 + 0x015E: 5 x (s11, u16 Q8) (0x014DEEF8) */

/* Verified in_params (r4) byte offsets */
#define ZQP2_IN_OFF_FILMSIM      0x0052u /* 0=PROVIA, 4=Astia, 5=Velvia, 8=ClChrome... */
#define ZQP2_IN_OFF_COLOR        0x0055u /* 0..8 (4 = Color 0 neutral) */
#define ZQP2_IN_OFF_LV_MASK      0x006Cu /* uint32_t LV block bitmask (bit 2 = Tone22) */

typedef struct {
    int16_t ccm[9];              /* 3x3 Linear RGB CCM, Q10, each row sums to 1024 */
    int16_t cbcr_m00;            /* 2x2 YCbCr Chroma Matrix, Q10 */
    int16_t cbcr_m01;
    int16_t cbcr_m10;
    int16_t cbcr_m11;
    uint8_t cl_knees[4];         /* 5-band Chroma-by-Luma Y thresholds */
    int16_t cl_off[5];           /* 5-band chroma offsets (signed) */
    uint16_t cl_gain[5];         /* 5-band chroma gains (Q8: 256 = 1.0x) */
    int8_t gamma_luma_delta[28]; /* x32 in 14-bit gamma space (0..16383) */
    int8_t gamma_r_split[28];    /* x16 R channel split-tone delta */
    int8_t gamma_b_split[28];    /* x16 B channel split-tone delta */
    int8_t tone22_delta[22];     /* x8 in Q9 tone gain space (512 = 1.0x) */
} zqp2_isp_profile;

#define ZQP2_ISP_BLOB_SIZE       164u /* ZQI1: "ZQI1" (4) + ver (2) + crc16 (2) + profile (156) */
#define ZQP2_ISP_BLOB_V2_SIZE    192u /* ZQI2: ZQI1 (164) + name[18] + reserved[10] */
#define ZQP2_SD_NAME_MAX         17u  /* max ASCII chars in ZQI2 name field */

/* Active custom hardware Film Simulation ID (0 = stock/off, 1..5 = baked, 6..10 = SD). */
extern volatile uint8_t g_zqp2_custom_sim;
/* Number of valid dynamic SD FilmSims loaded from A:\FILMSIM\01..05.ISP (0..5). */
extern volatile uint8_t g_zqp2_sd_sim_count;
/* Latched to 1 on any custom FilmSim/Color Chrome transition so Task 3 forces
 * a Live View 0x014D7860 recompile even when base Bank0[0x1D6] stays unchanged. */
extern volatile uint8_t g_zqp2_lv_dirty;
/* Hardware ISP Color Chrome approximations (0 = OFF, 1 = WEAK, 2 = STRONG).
 * Applied on both Live View and Still JPEG across stock & custom color FilmSims. */
extern volatile uint8_t g_zqp2_chrome_blue;
extern volatile uint8_t g_zqp2_chrome_red;

/* Validate & load a 164-byte ZQI1 or 192-byte ZQI2 binary .ISP profile into
 * appended SD RAM slot (custom_sim_id in 6..10; built-in 1..5 are immutable).
 * Returns 1 on success, 0 on any magic/CRC/invariant failure. */
int zqp2_load_isp_blob(uint8_t custom_sim_id, const uint8_t *buf, uint32_t len);

/* Apply active custom Film Simulation (and Color Chrome overlay) to Still JPEG /
 * Burst / RAW Convert block (0x008A..0x032C) at Hook 9 (0x014D81A0). */
void zqp2_apply_still_isp(uint8_t *out_isp_regs, const uint8_t *in_params);

/* Apply active custom Film Simulation (and Color Chrome overlay) to Live View /
 * Video block (0x133C..0x14A8) at Hook 12 (0x014D859C). */
void zqp2_apply_lv_isp(
    uint8_t *out_isp_regs,
    const uint8_t *in_params,
    uint32_t lv_mask
);

/* Accessor for host verification tests (returns NULL if id not loaded / not in 1..10). */
const zqp2_isp_profile *zqp2_get_profile(uint8_t custom_sim_id);

#ifdef __cplusplus
}
#endif

#endif /* X100F_P2_FILMSIM_H */
