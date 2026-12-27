#include "x100f_v24_webshare.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t g_out_buf[262144];
static uint32_t g_out_len = 0u;

static void reset_out(void) { g_out_len = 0u; }

static void *host_open_rb(const char *path) { return (void *)fopen(path, "rb"); }
static int host_read(void *h, void *buf, uint32_t len) {
    return (int)fread(buf, 1u, (size_t)len, (FILE *)h);
}
static void host_close(void *h) { fclose((FILE *)h); }
static int host_send_all(int sock, const void *buf, uint32_t len) {
    (void)sock;
    assert(g_out_len + len <= sizeof(g_out_buf));
    memcpy(g_out_buf + g_out_len, buf, len);
    g_out_len += len;
    return (int)len;
}

static const zqv24_io_t g_host_io = {
    host_open_rb, host_read, host_close, host_send_all
};

static const uint8_t *find_http_body(uint32_t *out_body_len) {
    for (uint32_t i = 0u; i + 4u <= g_out_len; i++) {
        if (g_out_buf[i] == '\r' && g_out_buf[i + 1] == '\n' &&
            g_out_buf[i + 2] == '\r' && g_out_buf[i + 3] == '\n') {
            *out_body_len = g_out_len - (i + 4u);
            return g_out_buf + i + 4u;
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    assert(argc == 2); /* argv[1] = temp dir */
    const char *dir = argv[1];

    /* 1. Create 3 synthetic JPEG files on disk */
    zqv24_share_file_t files[3];
    memset(files, 0, sizeof(files));
    const char *names[3] = { "DSCF0123.JPG", "DSCF0124.JPG", "DSCF0125.JPG" };
    for (int i = 0; i < 3; i++) {
        snprintf(files[i].name, sizeof(files[i].name), "%s", names[i]);
        snprintf(files[i].path, sizeof(files[i].path), "%s/%s", dir, names[i]);
        uint32_t sz = (uint32_t)(12000 + i * 3333);
        files[i].size = sz;
        FILE *f = fopen(files[i].path, "wb");
        assert(f != NULL);
        for (uint32_t k = 0; k < sz; k++) {
            uint8_t b = (uint8_t)((k * 31u + (uint32_t)i * 73u) ^ 0xA5u);
            fputc(b, f);
        }
        fclose(f);
    }

    /* 2. Test GET / (gzipped embedded HTML) */
    reset_out();
    const char *req_root = "GET / HTTP/1.1\r\nHost: 192.168.0.1\r\n\r\n";
    zqv24_handle_http_request(1, req_root, (uint32_t)strlen(req_root), files, 3u, &g_host_io);
    assert(strstr((const char *)g_out_buf, "Content-Encoding: gzip") != NULL);
    uint32_t body_len = 0u;
    const uint8_t *body = find_http_body(&body_len);
    assert(body != NULL && body_len > 500u && body[0] == 0x1Fu && body[1] == 0x8Bu);
    {
        char outp[256];
        snprintf(outp, sizeof(outp), "%s/index.html.gz", dir);
        FILE *f = fopen(outp, "wb");
        assert(f != NULL);
        fwrite(body, 1u, body_len, f);
        fclose(f);
    }

    /* 3. Test GET /list.json */
    reset_out();
    const char *req_list = "GET /list.json HTTP/1.1\r\nHost: 192.168.0.1\r\n\r\n";
    zqv24_handle_http_request(1, req_list, (uint32_t)strlen(req_list), files, 3u, &g_host_io);
    body = find_http_body(&body_len);
    assert(body != NULL);
    assert(strstr((const char *)body, "\"DSCF0123.JPG\"") != NULL);
    assert(strstr((const char *)body, "\"DSCF0125.JPG\"") != NULL);

    /* 4. Test GET /img/DSCF0123.JPG and path traversal protection */
    reset_out();
    const char *req_img = "GET /img/DSCF0123.JPG HTTP/1.1\r\nHost: 192.168.0.1\r\n\r\n";
    zqv24_handle_http_request(1, req_img, (uint32_t)strlen(req_img), files, 3u, &g_host_io);
    body = find_http_body(&body_len);
    assert(body != NULL && body_len == files[0].size);

    reset_out();
    const char *req_trav = "GET /dl/..%2F..%2Fetc%2Fpasswd HTTP/1.1\r\nHost: 192.168.0.1\r\n\r\n";
    zqv24_handle_http_request(1, req_trav, (uint32_t)strlen(req_trav), files, 3u, &g_host_io);
    assert(strstr((const char *)g_out_buf, "404 Not Found") != NULL);

    /* 5. Test GET /all.zip and selective GET /all.zip?f=DSCF0123.JPG,DSCF0125.JPG */
    reset_out();
    const char *req_zip = "GET /all.zip HTTP/1.1\r\nHost: 192.168.0.1\r\n\r\n";
    zqv24_handle_http_request(1, req_zip, (uint32_t)strlen(req_zip), files, 3u, &g_host_io);
    body = find_http_body(&body_len);
    assert(body != NULL && body_len > 30000u);
    {
        char outp[256];
        snprintf(outp, sizeof(outp), "%s/all.zip", dir);
        FILE *f = fopen(outp, "wb");
        assert(f != NULL);
        fwrite(body, 1u, body_len, f);
        fclose(f);
    }

    reset_out();
    const char *req_zip_sel = "GET /all.zip?f=DSCF0123.JPG%2CDSCF0125.JPG HTTP/1.1\r\nHost: 192.168.0.1\r\n\r\n";
    zqv24_handle_http_request(1, req_zip_sel, (uint32_t)strlen(req_zip_sel), files, 3u, &g_host_io);
    body = find_http_body(&body_len);
    assert(body != NULL && body_len > 20000u);
    {
        char outp[256];
        snprintf(outp, sizeof(outp), "%s/sel.zip", dir);
        FILE *f = fopen(outp, "wb");
        assert(f != NULL);
        fwrite(body, 1u, body_len, f);
        fclose(f);
    }

    /* 6. Test Captive Portal probes -> 302 Location: http://192.168.0.1/ */
    reset_out();
    const char *req_cp = "GET /hotspot-detect.html HTTP/1.1\r\nHost: captive.apple.com\r\n\r\n";
    zqv24_handle_http_request(1, req_cp, (uint32_t)strlen(req_cp), files, 3u, &g_host_io);
    assert(strstr((const char *)g_out_buf, "302 Found") != NULL);
    assert(strstr((const char *)g_out_buf, "Location: http://192.168.0.1/") != NULL);

    /* 7. Test Captive Portal UDP port 53 DNS reply */
    {
        const uint8_t dns_q[] = {
            0x12, 0x34, 0x01, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
            7, 'c','a','p','t','i','v','e', 5, 'a','p','p','l','e', 3, 'c','o','m', 0,
            0x00, 0x01, 0x00, 0x01
        };
        const uint8_t ip[4] = { 192u, 168u, 0u, 1u };
        uint8_t resp[128];
        uint32_t rlen = zqv24_dns_build_reply(dns_q, (uint32_t)sizeof(dns_q), resp, sizeof(resp), ip);
        assert(rlen == sizeof(dns_q) + 16u);
        assert(resp[0] == 0x12u && resp[1] == 0x34u);
        assert((resp[2] & 0x80u) != 0u && resp[7] == 1u);
        assert(resp[rlen - 4] == 192u && resp[rlen - 3] == 168u &&
               resp[rlen - 2] == 0u && resp[rlen - 1] == 1u);
    }

    /* 8. Test QR Version 3-L (29x29) encoder */
    {
        uint8_t qr[ZQV24_QR_BUF_BYTES];
        assert(zqv24_qr_encode_v3("WIFI:T:WPA;S:FUJIFILM-X100F-212;P:x100f2026;;", qr) == 1);
        /* Verify finder corners, alignment center (22,22), and dark module (8,21) */
        assert(zqv24_qr_get_module(qr, 0u, 0u) == 1);
        assert(zqv24_qr_get_module(qr, 3u, 3u) == 1);
        assert(zqv24_qr_get_module(qr, 25u, 3u) == 1);
        assert(zqv24_qr_get_module(qr, 3u, 25u) == 1);
        assert(zqv24_qr_get_module(qr, 22u, 22u) == 1);
        assert(zqv24_qr_get_module(qr, 8u, 21u) == 1);
        /* Reject >53 byte overflow */
        assert(zqv24_qr_encode_v3("012345678901234567890123456789012345678901234567890123", qr) == 0);

        /* 9. Test RGB565 LCD QR Card band renderer (top-down & OpenVG flip_y=1) */
        assert(zqv24_qr_encode_v3("WIFI:T:nopass;S:FUJIFILM-X100F-1234;;", qr) == 1);
        /* 9. Test split-screen 300x300 Fujifilm OEM QR panel + 300x300 OEM info chrome panel */
        {
            uint16_t band_td[ZQV24_PANEL_W * ZQV24_CARD_BAND_H];
            uint16_t band_vg[ZQV24_PANEL_W * ZQV24_CARD_BAND_H];
            uint32_t amber_lit = 0u;
            for (uint32_t y = 0u; y < ZQV24_PANEL_H; y += ZQV24_CARD_BAND_H) {
                uint32_t bh = ZQV24_PANEL_H - y;
                if (bh > ZQV24_CARD_BAND_H) bh = ZQV24_CARD_BAND_H;
                zqv24_qr_render_band_rgb565(qr, y, bh, 0, band_td);
                zqv24_qr_render_band_rgb565(qr, y, bh, 1, band_vg);
                for (uint32_t r = 0u; r < bh; r++) {
                    assert(memcmp(
                        band_td + r * ZQV24_PANEL_W,
                        band_vg + (bh - 1u - r) * ZQV24_PANEL_W,
                        ZQV24_PANEL_W * sizeof(uint16_t)
                    ) == 0);
                }
                if (y == 0u) {
                    /* Top edge center (x=150, y=0) is OEM neutral border 0x4A69 */
                    assert(band_td[150u] == 0x4A69u);
                }
                if (12u >= y && 12u < y + bh) {
                    /* Quiet zone (y=12, x=20) is white 0xFFFF */
                    assert(band_td[(12u - y) * ZQV24_PANEL_W + 20u] == 0xFFFFu);
                }
                if (34u >= y && 34u < y + bh) {
                    /* QR module (0,0) at panel (34,34) is black 0x0000 */
                    assert(band_td[(34u - y) * ZQV24_PANEL_W + 34u] == 0x0000u);
                }

                /* Also verify right-side 300x300 OEM charcoal chrome panel */
                zqv24_info_render_band_rgb565(y, bh, 0, band_td);
                zqv24_info_render_band_rgb565(y, bh, 1, band_vg);
                for (uint32_t r = 0u; r < bh; r++) {
                    assert(memcmp(
                        band_td + r * ZQV24_PANEL_W,
                        band_vg + (bh - 1u - r) * ZQV24_PANEL_W,
                        ZQV24_PANEL_W * sizeof(uint16_t)
                    ) == 0);
                }
                for (uint32_t i = 0u; i < bh * ZQV24_PANEL_W; i++) {
                    if (band_td[i] == 0xF5A7u) amber_lit++;
                }
            }
            assert(amber_lit > 800u);
        }

        /* 10. Test Fujifilm OEM picker header & Wi-Fi header/footer chrome renderers */
        {
            uint16_t hdr_td[ZQV24_CARD_W * ZQV24_CARD_BAND_H];
            uint16_t hdr_vg[ZQV24_CARD_W * ZQV24_CARD_BAND_H];
            uint32_t hdr_lit = 0u;
            for (uint32_t y = 0u; y < 48u; y += ZQV24_CARD_BAND_H) {
                uint32_t bh = 48u - y;
                if (bh > ZQV24_CARD_BAND_H) bh = ZQV24_CARD_BAND_H;
                zqv24_bar_render_band_rgb565("SEND VIA WI-FI", 2u, 0xFFFFu, "SELECT PHOTOS TO SHARE", 48u, 1, y, bh, 0, hdr_td);
                zqv24_bar_render_band_rgb565("SEND VIA WI-FI", 2u, 0xFFFFu, "SELECT PHOTOS TO SHARE", 48u, 1, y, bh, 1, hdr_vg);
                for (uint32_t r = 0u; r < bh; r++) {
                    assert(memcmp(
                        hdr_td + r * ZQV24_CARD_W,
                        hdr_vg + (bh - 1u - r) * ZQV24_CARD_W,
                        ZQV24_CARD_W * sizeof(uint16_t)
                    ) == 0);
                }
                for (uint32_t i = 0u; i < bh * ZQV24_CARD_W; i++) {
                    if (hdr_td[i] == 0xFFFFu) hdr_lit++;
                }
                if (47u >= y && 47u < y + bh) {
                    /* Bottom hairline of OEM header is silver gray 0x6B4D */
                    assert(hdr_td[(47u - y) * ZQV24_CARD_W] == 0x6B4Du);
                }
                zqv24_oem_bar_band_rgb565(2u, 48u, y, bh, 0, hdr_td);
                zqv24_oem_bar_band_rgb565(3u, 48u, y, bh, 1, hdr_vg);
            }
            assert(hdr_lit > 100u);
        }
    }

    puts("test_x100f_v24_webshare: ALL PASS");
    return 0;
}
