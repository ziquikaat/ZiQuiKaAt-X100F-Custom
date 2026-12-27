#ifndef X100F_V24_WEBSHARE_H
#define X100F_V24_WEBSHARE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/*
 * ZiQuiKaAt X100F Custom v2.4 — Freestanding HTTP/1.1 Photo Share,
 * Zero-Temp-File Streaming ZIP STORE, Captive Portal DNS (UDP 53),
 * and Pure-C ISO/IEC 18004 QR Version 3 (29x29) Encoder.
 *
 * Zero libc, zero heap, zero floating-point/VFP.
 * Designed to run inside X100F 2.12 Region C (0x000F0000..0x00100000)
 * on top of Treck TCP/IP (192.168.0.1) + FAT32 SD I/O.
 */

#define ZQV24_MAX_SHARE_FILES  64u
#define ZQV24_CHUNK_SIZE       32768u
#define ZQV24_QR_SIZE          29u   /* QR Version 3-L: 29x29 modules, up to 53 bytes */
#define ZQV24_QR_BUF_BYTES     106u  /* ceil(29*29 / 8) = 106 bytes */

typedef struct {
    char     name[32];   /* e.g. "DSCF0123.JPG" */
    char     path[64];   /* e.g. "A:\\DCIM\\100_FUJI\\DSCF0123.JPG" */
    uint32_t size;
    uint32_t crc32;
    uint32_t offset;
    uint8_t  selected;   /* transient per-request filter flag for /all.zip?f=... */
} zqv24_share_file_t;

/* Platform I/O vtable (mapped to X100F RTOS FAT32 + Treck sockets on hardware,
 * or POSIX fopen/fread/send on host verification tests). */
typedef struct {
    void *(*fs_open_rb)(const char *path);
    int   (*fs_read)(void *handle, void *buf, uint32_t len);
    void  (*fs_close)(void *handle);
    int   (*sock_send_all)(int sock, const void *buf, uint32_t len);
} zqv24_io_t;

/* Handle a single HTTP/1.1 request received on `sock`.
 * Routes:
 *   GET /                       -> embedded gzipped X100F Share HTML
 *   GET /list.json              -> JSON array of shared files
 *   GET /img/<name>             -> inline JPEG (path-traversal protected)
 *   GET /dl/<name>              -> attachment JPEG (path-traversal protected)
 *   GET /all.zip[?f=a,b,...]    -> streaming ZIP STORE (0 temp files)
 *   Captive Portal probes / any other path -> 302 Redirect to http://192.168.0.1/
 */
void zqv24_handle_http_request(
    int sock,
    const char *req_buf,
    uint32_t req_len,
    zqv24_share_file_t *files,
    uint32_t file_count,
    const zqv24_io_t *io
);

/* Build a Captive Portal UDP port 53 DNS reply pointing any A query to `ipv4_be`
 * (e.g. {192, 168, 0, 1}). Returns reply length in bytes (0 if invalid query). */
uint32_t zqv24_dns_build_reply(
    const uint8_t *req,
    uint32_t req_len,
    uint8_t *resp,
    uint32_t resp_cap,
    const uint8_t ipv4[4]
);

/* Encode ASCII text (up to 53 bytes, e.g. "WIFI:T:WPA;S:FUJIFILM-X100F;P:x100f2026;;")
 * into a 29x29 QR Version 3-L bit matrix stored in `out_bits[ZQV24_QR_BUF_BYTES]`.
 * Returns 1 on success, 0 if text too long (>53 B). */
int zqv24_qr_encode_v3(const char *text, uint8_t out_bits[ZQV24_QR_BUF_BYTES]);

/* Read module (x, y) in 0..28 from encoded QR matrix (1 = black, 0 = white). */
int zqv24_qr_get_module(const uint8_t bits[ZQV24_QR_BUF_BYTES], uint32_t x, uint32_t y);

/* LCD/EVF OSD overlay dimensions (rendered in 8-row strips into 320x8 RGB565 buffer). */
#define ZQV24_CARD_W       320u
#define ZQV24_CARD_H       264u
#define ZQV24_CARD_BAND_H  4u
#define ZQV24_PANEL_W      300u
#define ZQV24_PANEL_H      300u
#define ZQV24_PANEL_GAP    16u

/* Render horizontal band [y_top, y_top + band_h) of the left 300x300 rounded white QR panel
 * (29x29 modules @ 8px = 232x232 + 32px white quiet zone + 1px OEM silver border)
 * into `out_rgb565` (stride ZQV24_PANEL_W). */
void zqv24_qr_render_band_rgb565(
    const uint8_t qr_bits[ZQV24_QR_BUF_BYTES],
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
);

/* Render horizontal band [y_top, y_top + band_h) of the right 300x300 Fujifilm OEM
 * dark charcoal card chrome (rounded border, amber step badges, recessed black SSID/IP boxes,
 * divider). Text is stamped over it using X100F's native DynaType font rasterizer. */
void zqv24_info_render_band_rgb565(
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
);

/* Render horizontal band [y_top, y_top + band_h) of a 320px-wide Fujifilm OEM dark bar.
 * `style`: 0 = plain dark charcoal, 1 = metallic top header + silver bottom hairline,
 *          2 = top header left-cap with OEM white Wi-Fi icon,
 *          3 = bottom footer + silver top hairline + white pill BACK badge,
 *          4 = bottom footer plain (wings). */
void zqv24_oem_bar_band_rgb565(
    uint32_t style,
    uint32_t bar_h,
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
);

/* Render horizontal band [y_top, y_top + band_h) of a 320px-wide Fujifilm OEM picker banner
 * (metallic charcoal + silver hairline + crisp 5x7 text, safe on live picker). */
void zqv24_bar_render_band_rgb565(
    const char *title,
    uint32_t title_scale,
    uint16_t title_color,
    const char *subtitle,
    uint32_t bar_h,
    int accent_bottom,
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
);

#ifdef __cplusplus
}
#endif

#endif /* X100F_V24_WEBSHARE_H */
