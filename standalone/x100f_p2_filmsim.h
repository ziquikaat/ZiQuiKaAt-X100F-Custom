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

#define ZQP2_CUSTOM_SIM_COUNT    5u
#define ZQP2_FS_TOK_BASE         UINT32_C(0x00000020)
#define ZQP2_FS_STR_NAME_BASE    UINT32_C(0x00000504) /* 0x0504..0x0508 (unused <= 0xAF3) */
#define ZQP2_FS_STR_DESC_BASE    UINT32_C(0x00000509) /* 0x0509..0x050D (unused <= 0xAF3) */

enum {
    ZQP2_SIM_NONE          = 0u,
    ZQP2_SIM_CLASSIC_NEG   = 1u, /* tok 0x20: CLASSIC Neg. */
    ZQP2_SIM_ETERNA        = 2u, /* tok 0x21: ETERNA/CINEMA */
    ZQP2_SIM_BLEACH_BYPASS = 3u, /* tok 0x22: ETERNA BLEACH BYPASS */
    ZQP2_SIM_NOSTALGIC_NEG = 4u, /* tok 0x23: NOSTALGIC Neg. */
    ZQP2_SIM_REALA_ACE     = 5u  /* tok 0x24: REALA ACE */
};

/* Verified out_isp_regs (r5, 5,748 B) byte offsets in X100F fw 2.12 0x014D7860 */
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

/* Verified in_params (r4) byte offsets */
#define ZQP2_IN_OFF_FILMSIM      0x0052u /* 0=PROVIA, 4=Astia, 5=Velvia, 8=ClChrome... */
#define ZQP2_IN_OFF_COLOR        0x0055u /* 0..8 (4 = Color 0 neutral) */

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

/* Active custom hardware Film Simulation ID (0 = stock/off, 1..5 = custom). */
extern volatile uint8_t g_zqp2_custom_sim;

/* Apply active custom Film Simulation to compiled out_isp_regs (5,748 B).
 * Safe no-op if g_zqp2_custom_sim == 0 or > 5, or if in_params FilmSim != 0. */
void zqp2_apply_isp_profile(uint8_t *out_isp_regs, const uint8_t *in_params);

/* Accessor for host verification tests (returns NULL if id not in 1..5). */
const zqp2_isp_profile *zqp2_get_profile(uint8_t custom_sim_id);

#ifdef __cplusplus
}
#endif

#endif /* X100F_P2_FILMSIM_H */
