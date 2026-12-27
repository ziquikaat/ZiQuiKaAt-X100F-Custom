#ifndef ZIQUIKAAT_X100F_V2_SD_RECIPES_H
#define ZIQUIKAAT_X100F_V2_SD_RECIPES_H

#include <stdint.h>

/*
 * ZiQuiKaAt X100F Custom v2.0 — Dynamic SD-card /RECIPE/ Loader & Parser
 *
 * Loads up to 50 user recipes dynamically from A:\RECIPE\ on the FAT32 SD card:
 *   1. If A:\RECIPE\INDEX.TXT exists, reads up to 50 filenames (one per line,
 *      ignoring blank lines and '#' comments) and loads A:\RECIPE\<filename>.
 *   2. Otherwise probes A:\RECIPE\01.TXT..50.TXT (and .JSON if .TXT missing),
 *      stopping early after 3 consecutive missing slots.
 *   3. Each file may be simple key=value (.txt) OR flat JSON (.json).
 *   4. If 0 recipes are found, exposes 1 safe info row ("No recipes in /RECIPE")
 *      so RECIPE LIBRARY never crashes and all 5 custom FilmSims stay active.
 *
 * Zero libc, zero heap, zero NVRAM writes, zero NOR Flash writes.
 */

#define ZQV2_MAX_RECIPES     50u
#define ZQV2_NAME_MAX        24u   /* ASCII chars (NUL-terminated -> 25 UTF-16LE units) */
#define ZQV2_DESC_MAX        22u   /* ASCII chars (NUL-terminated -> 23 UTF-16LE units) */
#define ZQV2_READ_BUF_SIZE   384u
#define ZQV2_INDEX_BUF_SIZE  768u

#define ZQV2_TOKEN_BASE      0x100u
#define ZQV2_TOKEN_EMPTY     0x1FFu
#define ZQV2_STR_NAME_BASE   0x0475u
#define ZQV2_STR_DESC_BASE   0x04A7u /* 0x0475 + 50 = 0x04A7 */

/* Film simulation storage values (exact X100F 2.12 0x1D6 + v5 custom hardware ISP 0x20..0x24) */
#define ZQV2_FS_PROVIA         0u
#define ZQV2_FS_VELVIA         1u
#define ZQV2_FS_ASTIA          3u
#define ZQV2_FS_SEPIA          5u
#define ZQV2_FS_MONO           7u
#define ZQV2_FS_MONO_YE        8u
#define ZQV2_FS_MONO_R         9u
#define ZQV2_FS_MONO_G         10u
#define ZQV2_FS_CLASSIC_CHROME 11u
#define ZQV2_FS_PRO_NEG_HI     12u
#define ZQV2_FS_PRO_NEG_STD    13u
#define ZQV2_FS_ACROS          14u
#define ZQV2_FS_ACROS_YE       15u
#define ZQV2_FS_ACROS_R        16u
#define ZQV2_FS_ACROS_G        17u
#define ZQV2_FS_CLASSIC_NEG    0x20u
#define ZQV2_FS_ETERNA         0x21u
#define ZQV2_FS_ETERNA_BLEACH  0x22u
#define ZQV2_FS_NOSTALGIC_NEG  0x23u
#define ZQV2_FS_REALA_ACE      0x24u
#define ZQV2_FS_SD1            0x25u
#define ZQV2_FS_SD2            0x26u
#define ZQV2_FS_SD3            0x27u
#define ZQV2_FS_SD4            0x28u
#define ZQV2_FS_SD5            0x29u

#define ZQV2_SD_FS_MAX         5u
#define ZQV2_SD_FS_NAME_MAX    17u
#define ZQV2_SD_FS_DESC_MAX    21u

typedef struct {
    uint8_t  valid;
    uint8_t  film_sim;     /* stock 0..18, baked 0x20..0x24, or appended SD 0x25..0x29 */
    uint8_t  wb_mode;      /* 0=Auto, 1=Daylight, 2=Shade, 3..5=Fluor, 6=Incand, 7=UW, 8=Kelvin */
    uint8_t  dr_mode;      /* 0=Auto, 1=DR100, 2=DR200, 3=DR400 */
    uint8_t  grain;        /* 0=Off, 1=Weak, 2=Strong */
    int8_t   wb_r;         /* -9..+9 */
    int8_t   wb_b;         /* -9..+9 */
    int8_t   highlight;    /* -2..+4 */
    int8_t   shadow;       /* -2..+4 */
    int8_t   color;        /* -4..+4 */
    int8_t   sharpness;    /* -4..+4 */
    int8_t   nr;           /* -4..+4 */
    uint16_t kelvin;       /* 2500..10000 (used when wb_mode == 8) */
    uint8_t  chrome_blue;  /* 0=Off, 1=Weak, 2=Strong (Color Chrome FX Blue approx) */
    uint8_t  chrome_red;   /* 0=Off, 1=Weak, 2=Strong (Color Chrome Effect approx) */
    char     name[ZQV2_NAME_MAX + 1u];
} zqv2_recipe_t;

/* Callback for reading a file from SD card: returns 0 on success, non-zero on error.
 * Implementation MUST NUL-terminate buf[max_len - 1] = 0 for text reads. */
typedef int (*zqv2_sd_read_fn)(char *path_mut, uint8_t *buf, uint32_t max_len);

/* Callback to validate and commit a 164/192-byte ZQI1/ZQI2 .ISP blob into appended SD slot 6..10. */
typedef int (*zqv2_isp_commit_fn)(uint8_t sim_id, const uint8_t *buf, uint32_t len);

/* Parse a single .txt or .json recipe buffer into *out (with fallback_name).
 * Returns 1 if at least one valid recipe field was parsed, 0 otherwise. */
int zqv2_parse_recipe_text(const char *text,
                           const char *fallback_name,
                           zqv2_recipe_t *out);

/* Load up to ZQV2_MAX_RECIPES from A:\RECIPE\ using sd_read callback.
 * Populates g_zqv2_recipes[], g_zqv2_recipe_count, and dynamic UI tables.
 * Returns number of recipes loaded (0..50). */
uint32_t zqv2_load_from_sd(zqv2_sd_read_fn sd_read);

/* Optionally load up to 5 additional custom FilmSims from A:\FILMSIM\01.ISP..05.ISP
 * (appended AFTER the 5 baked built-in FilmSims NC/E/EB/NN/RA; never overwrites them).
 * Populates g_zqp2_sd_name_u16 / g_zqp2_sd_desc_u16 and returns count loaded (0..5). */
uint32_t zqv2_load_sd_filmsims(zqv2_sd_read_fn sd_read, zqv2_isp_commit_fn commit_fn);

/* Accessors for UI & native hooks */
uint32_t zqv2_recipe_count(void);
const zqv2_recipe_t *zqv2_get_recipe(uint32_t index);
const uint16_t *zqv2_get_string(uint32_t str_id);

/* Dynamic UI menu tables & SD FilmSim strings (placed in Region A RW DRAM) */
extern uint32_t g_zqv2_ui_rows[(ZQV2_MAX_RECIPES + 1u) * 2u];
extern uint32_t g_zqv2_ui_disp[ZQV2_MAX_RECIPES * 12u];
extern uint16_t g_zqp2_sd_name_u16[ZQV2_SD_FS_MAX][ZQV2_SD_FS_NAME_MAX + 1u];
extern uint16_t g_zqp2_sd_desc_u16[ZQV2_SD_FS_MAX][ZQV2_SD_FS_DESC_MAX + 1u];

#endif /* ZIQUIKAAT_X100F_V2_SD_RECIPES_H */
