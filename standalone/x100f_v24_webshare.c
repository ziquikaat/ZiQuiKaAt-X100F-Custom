#include "x100f_v24_webshare.h"
#include "x100f_v24_web_html_gz.h"

#include <stddef.h>

/*
 * Freestanding C99 implementation (zero libc, zero heap, zero VFP/NEON):
 *   1. Fast nibble-table IEEE 802.3 CRC-32 (64-byte table -> 4x faster than bit loop)
 *   2. HTTP/1.1 router + Captive Portal 302 Redirect
 *   3. Zero-temp-file Streaming ZIP STORE (method 0) with selective ?f=... filter
 *   4. Captive Portal UDP port 53 DNS responder (A -> 192.168.0.1)
 *   5. ISO/IEC 18004 QR Version 3-L (29x29, 55 data bytes, 15 EC bytes, mask 0)
 */

#ifdef __arm__
#define ZQV24_REGION_C_BSS __attribute__((section(".bss.zqv24_region_c"), aligned(32)))
#else
#define ZQV24_REGION_C_BSS
#endif

static uint8_t g_zqv24_io_buf[ZQV24_CHUNK_SIZE] ZQV24_REGION_C_BSS;

/* --- Freestanding string & formatting helpers --- */

static uint32_t zq_strlen(const char *s) {
    uint32_t n = 0u;
    while (s && s[n] != '\0') n++;
    return n;
}

static int zq_streq(const char *a, const char *b) {
    while (*a && *b) {
        if (*a != *b) return 0;
        a++; b++;
    }
    return (*a == '\0' && *b == '\0');
}

static int zq_startswith(const char *s, const char *prefix) {
    while (*prefix) {
        if (*s++ != *prefix++) return 0;
    }
    return 1;
}

static void put_le16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
}

static void put_le32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}

static void buf_append_str(char *dst, uint32_t cap, uint32_t *pos, const char *s) {
    while (*s && *pos + 1u < cap) {
        dst[(*pos)++] = *s++;
    }
    if (*pos < cap) dst[*pos] = '\0';
}

static void buf_append_u32(char *dst, uint32_t cap, uint32_t *pos, uint32_t v) {
    char tmp[12];
    uint32_t n = 0u;
    if (v == 0u) {
        tmp[n++] = '0';
    } else {
        while (v > 0u && n < sizeof(tmp)) {
            tmp[n++] = (char)('0' + (v % 10u));
            v /= 10u;
        }
    }
    while (n > 0u && *pos + 1u < cap) {
        dst[(*pos)++] = tmp[--n];
    }
    if (*pos < cap) dst[*pos] = '\0';
}

/* --- Fast 16-entry nibble CRC-32 (IEEE 802.3, 64 bytes ROM, ~4x faster than bit loop) --- */

static const uint32_t g_crc32_nibble[16] = {
    0x00000000u, 0x1DB71064u, 0x3B6E20C8u, 0x26D930ACu,
    0x76DC4190u, 0x6B6B51F4u, 0x4DB26158u, 0x5005713Cu,
    0xEDB88320u, 0xF00F9344u, 0xD6D6A3E8u, 0xCB61B38Cu,
    0x9B64C2B0u, 0x86D3D2D4u, 0xA00AE278u, 0xBDBDF21Cu
};

static uint32_t crc32_update(uint32_t crc, const uint8_t *data, uint32_t len) {
    uint32_t i;
    for (i = 0u; i < len; i++) {
        crc ^= (uint32_t)data[i];
        crc = (crc >> 4) ^ g_crc32_nibble[crc & 0x0Fu];
        crc = (crc >> 4) ^ g_crc32_nibble[crc & 0x0Fu];
    }
    return crc;
}

/* --- URL-decode & strict safe filename validation (prevents path traversal) --- */

static int hex_val(char c) {
    if (c >= '0' && c <= '9') return (int)(c - '0');
    if (c >= 'A' && c <= 'F') return (int)(c - 'A' + 10);
    if (c >= 'a' && c <= 'f') return (int)(c - 'a' + 10);
    return -1;
}

static uint32_t url_decode(const char *src, uint32_t src_len, char *dst, uint32_t dst_cap) {
    uint32_t i = 0u, o = 0u;
    while (i < src_len && o + 1u < dst_cap) {
        if (src[i] == '%' && i + 2u < src_len) {
            int h1 = hex_val(src[i + 1u]);
            int h2 = hex_val(src[i + 2u]);
            if (h1 >= 0 && h2 >= 0) {
                dst[o++] = (char)((h1 << 4) | h2);
                i += 3u;
                continue;
            }
        }
        dst[o++] = src[i++];
    }
    dst[o] = '\0';
    return o;
}

static int is_safe_filename(const char *name) {
    uint32_t i = 0u;
    if (!name || name[0] == '\0' || name[0] == '.') return 0;
    while (name[i] != '\0') {
        char c = name[i];
        int ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
                 (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-';
        if (!ok) return 0;
        if (c == '.' && name[i + 1u] == '.') return 0;
        i++;
        if (i >= 31u) return 0;
    }
    return 1;
}

static const zqv24_share_file_t *find_file_by_name(
    const zqv24_share_file_t *files,
    uint32_t count,
    const char *name
) {
    uint32_t i;
    if (!is_safe_filename(name)) return NULL;
    for (i = 0u; i < count; i++) {
        if (zq_streq(files[i].name, name)) return &files[i];
    }
    return NULL;
}

/* --- HTTP Responses --- */

static void send_redirect_root(int sock, const zqv24_io_t *io) {
    static const char k_redir[] =
        "HTTP/1.1 302 Found\r\n"
        "Location: http://192.168.0.1/\r\n"
        "Content-Length: 0\r\n"
        "Connection: close\r\n\r\n";
    (void)io->sock_send_all(sock, k_redir, (uint32_t)(sizeof(k_redir) - 1u));
}

static void send_404(int sock, const zqv24_io_t *io) {
    static const char k_404[] =
        "HTTP/1.1 404 Not Found\r\n"
        "Content-Type: text/plain\r\n"
        "Content-Length: 9\r\n"
        "Connection: close\r\n\r\n"
        "Not Found";
    (void)io->sock_send_all(sock, k_404, (uint32_t)(sizeof(k_404) - 1u));
}

static void handle_get_index(int sock, const zqv24_io_t *io) {
    char hdr[224];
    uint32_t pos = 0u;
    buf_append_str(hdr, sizeof(hdr), &pos,
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: text/html; charset=utf-8\r\n"
        "Content-Encoding: gzip\r\n"
        "Cache-Control: no-store\r\n"
        "Content-Length: ");
    buf_append_u32(hdr, sizeof(hdr), &pos, ZQV24_INDEX_HTML_GZ_LEN);
    buf_append_str(hdr, sizeof(hdr), &pos, "\r\nConnection: close\r\n\r\n");
    if (io->sock_send_all(sock, hdr, pos) < 0) return;
    (void)io->sock_send_all(sock, g_zqv24_index_html_gz, ZQV24_INDEX_HTML_GZ_LEN);
}

static void handle_get_list_json(
    int sock,
    const zqv24_share_file_t *files,
    uint32_t count,
    const zqv24_io_t *io
) {
    /* Build JSON into g_zqv24_io_buf (8 KB holds >120 files easily) */
    char *body = (char *)g_zqv24_io_buf;
    uint32_t bpos = 0u;
    uint32_t i;
    char hdr[192];
    uint32_t hpos = 0u;

    buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, "{\"files\":[");
    for (i = 0u; i < count; i++) {
        if (i > 0u) buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, ",");
        buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, "{\"name\":\"");
        buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, files[i].name);
        buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, "\",\"size\":");
        buf_append_u32(body, ZQV24_CHUNK_SIZE, &bpos, files[i].size);
        buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, "}");
    }
    buf_append_str(body, ZQV24_CHUNK_SIZE, &bpos, "]}");

    buf_append_str(hdr, sizeof(hdr), &hpos,
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: application/json\r\n"
        "Cache-Control: no-store\r\n"
        "Content-Length: ");
    buf_append_u32(hdr, sizeof(hdr), &hpos, bpos);
    buf_append_str(hdr, sizeof(hdr), &hpos, "\r\nConnection: close\r\n\r\n");

    if (io->sock_send_all(sock, hdr, hpos) < 0) return;
    (void)io->sock_send_all(sock, body, bpos);
}

static void handle_get_file(
    int sock,
    const zqv24_share_file_t *f,
    int as_attachment,
    const zqv24_io_t *io
) {
    void *fh;
    char hdr[288];
    uint32_t hpos = 0u;
    int n;

    if (!f) { send_404(sock, io); return; }
    fh = io->fs_open_rb(f->path);
    if (!fh) { send_404(sock, io); return; }

    buf_append_str(hdr, sizeof(hdr), &hpos,
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: image/jpeg\r\n");
    if (as_attachment) {
        buf_append_str(hdr, sizeof(hdr), &hpos, "Content-Disposition: attachment; filename=\"");
        buf_append_str(hdr, sizeof(hdr), &hpos, f->name);
        buf_append_str(hdr, sizeof(hdr), &hpos, "\"\r\n");
    }
    if (f->size > 0u) {
        buf_append_str(hdr, sizeof(hdr), &hpos, "Content-Length: ");
        buf_append_u32(hdr, sizeof(hdr), &hpos, f->size);
        buf_append_str(hdr, sizeof(hdr), &hpos, "\r\n");
    }
    buf_append_str(hdr, sizeof(hdr), &hpos, "Connection: close\r\n\r\n");

    if (io->sock_send_all(sock, hdr, hpos) < 0) {
        io->fs_close(fh);
        return;
    }
    while ((n = io->fs_read(fh, g_zqv24_io_buf, ZQV24_CHUNK_SIZE)) > 0) {
        if (io->sock_send_all(sock, g_zqv24_io_buf, (uint32_t)n) < 0) break;
    }
    io->fs_close(fh);
}

/* --- Streaming ZIP STORE (Method 0, 0 temp files on SD) --- */

static void apply_zip_filter(
    zqv24_share_file_t *files,
    uint32_t count,
    const char *query
) {
    uint32_t i;
    if (!query || !zq_startswith(query, "f=")) {
        for (i = 0u; i < count; i++) files[i].selected = 1u;
        return;
    }
    for (i = 0u; i < count; i++) files[i].selected = 0u;

    {
        char decoded[512];
        const char *p = query + 2;
        uint32_t qlen = zq_strlen(p);
        uint32_t pos = 0u;
        (void)url_decode(p, qlen, decoded, sizeof(decoded));
        while (decoded[pos] != '\0') {
            char tok[32];
            uint32_t ti = 0u;
            while (decoded[pos] != '\0' && decoded[pos] != ',') {
                if (ti + 1u < sizeof(tok)) tok[ti++] = decoded[pos];
                pos++;
            }
            tok[ti] = '\0';
            if (decoded[pos] == ',') pos++;
            if (is_safe_filename(tok)) {
                for (i = 0u; i < count; i++) {
                    if (zq_streq(files[i].name, tok)) files[i].selected = 1u;
                }
            }
        }
    }
}

static uint32_t prepare_zip_metadata(
    zqv24_share_file_t *files,
    uint32_t count,
    const zqv24_io_t *io,
    uint16_t *out_sel_count
) {
    uint32_t cursor = 0u;
    uint32_t cd_size = 0u;
    uint16_t sel_n = 0u;
    uint32_t i;

    for (i = 0u; i < count; i++) {
        void *fh;
        uint32_t crc = 0xFFFFFFFFu;
        uint32_t total = 0u;
        uint16_t nlen;
        int n;

        if (!files[i].selected) continue;
        fh = io->fs_open_rb(files[i].path);
        if (!fh) {
            files[i].selected = 0u;
            continue;
        }
        while ((n = io->fs_read(fh, g_zqv24_io_buf, ZQV24_CHUNK_SIZE)) > 0) {
            crc = crc32_update(crc, g_zqv24_io_buf, (uint32_t)n);
            total += (uint32_t)n;
        }
        io->fs_close(fh);

        nlen = (uint16_t)zq_strlen(files[i].name);
        files[i].size = total;
        files[i].crc32 = ~crc;
        files[i].offset = cursor;

        cursor  += 30u + (uint32_t)nlen + total;
        cd_size += 46u + (uint32_t)nlen;
        sel_n++;
    }
    *out_sel_count = sel_n;
    return cursor + cd_size + 22u;
}

static void handle_get_all_zip(
    int sock,
    zqv24_share_file_t *files,
    uint32_t count,
    const char *query,
    const zqv24_io_t *io
) {
    uint16_t sel_n = 0u;
    uint32_t total_len;
    uint32_t cd_offset = 0u;
    uint32_t cd_size = 0u;
    uint32_t i;
    char hdr[256];
    uint32_t hpos = 0u;
    uint8_t eocd[22];

    apply_zip_filter(files, count, query);
    total_len = prepare_zip_metadata(files, count, io, &sel_n);

    buf_append_str(hdr, sizeof(hdr), &hpos,
        "HTTP/1.1 200 OK\r\n"
        "Content-Type: application/zip\r\n"
        "Content-Disposition: attachment; filename=\"X100F_Share.zip\"\r\n"
        "Content-Length: ");
    buf_append_u32(hdr, sizeof(hdr), &hpos, total_len);
    buf_append_str(hdr, sizeof(hdr), &hpos, "\r\nConnection: close\r\n\r\n");
    if (io->sock_send_all(sock, hdr, hpos) < 0) return;

    /* 1. Stream Local File Headers + raw JPEG bytes */
    for (i = 0u; i < count; i++) {
        uint8_t lfh[30];
        uint16_t nlen;
        void *fh;
        uint32_t j;
        int n;

        if (!files[i].selected) continue;
        nlen = (uint16_t)zq_strlen(files[i].name);
        for (j = 0u; j < 30u; j++) lfh[j] = 0u;
        put_le32(lfh + 0,  0x04034B50u);
        put_le16(lfh + 4,  20u);
        put_le16(lfh + 8,  0u); /* Method 0 = STORE */
        put_le32(lfh + 14, files[i].crc32);
        put_le32(lfh + 18, files[i].size);
        put_le32(lfh + 22, files[i].size);
        put_le16(lfh + 26, nlen);

        if (io->sock_send_all(sock, lfh, 30u) < 0) return;
        if (io->sock_send_all(sock, files[i].name, nlen) < 0) return;

        fh = io->fs_open_rb(files[i].path);
        if (fh) {
            while ((n = io->fs_read(fh, g_zqv24_io_buf, ZQV24_CHUNK_SIZE)) > 0) {
                if (io->sock_send_all(sock, g_zqv24_io_buf, (uint32_t)n) < 0) {
                    io->fs_close(fh);
                    return;
                }
            }
            io->fs_close(fh);
        }
        cd_offset += 30u + (uint32_t)nlen + files[i].size;
    }

    /* 2. Stream Central Directory */
    for (i = 0u; i < count; i++) {
        uint8_t cd[46];
        uint16_t nlen;
        uint32_t j;

        if (!files[i].selected) continue;
        nlen = (uint16_t)zq_strlen(files[i].name);
        for (j = 0u; j < 46u; j++) cd[j] = 0u;
        put_le32(cd + 0,  0x02014B50u);
        put_le16(cd + 4,  20u);
        put_le16(cd + 6,  20u);
        put_le16(cd + 10, 0u);
        put_le32(cd + 16, files[i].crc32);
        put_le32(cd + 20, files[i].size);
        put_le32(cd + 24, files[i].size);
        put_le16(cd + 28, nlen);
        put_le32(cd + 42, files[i].offset);

        if (io->sock_send_all(sock, cd, 46u) < 0) return;
        if (io->sock_send_all(sock, files[i].name, nlen) < 0) return;
        cd_size += 46u + (uint32_t)nlen;
    }

    /* 3. Stream End of Central Directory (EOCD) */
    for (i = 0u; i < 22u; i++) eocd[i] = 0u;
    put_le32(eocd + 0,  0x06054B50u);
    put_le16(eocd + 8,  sel_n);
    put_le16(eocd + 10, sel_n);
    put_le32(eocd + 12, cd_size);
    put_le32(eocd + 16, cd_offset);
    (void)io->sock_send_all(sock, eocd, 22u);
}

static void handle_get_thumb(
    int sock,
    const zqv24_share_file_t *f,
    const zqv24_io_t *io
) {
    void *fh;
    int n;
    uint32_t i, soi = 0u, eoi = 0u;
    char hdr[192];
    uint32_t hpos = 0u;

    if (!f) {
        send_404(sock, io);
        return;
    }
    fh = io->fs_open_rb(f->path);
    if (!fh) {
        send_404(sock, io);
        return;
    }
    /* Read first 32 KB: Fujifilm X100F embeds the 160x120 EXIF JPEG thumbnail inside APP1 */
    n = io->fs_read(fh, g_zqv24_io_buf, ZQV24_CHUNK_SIZE);
    io->fs_close(fh);

    if (n > 64) {
        uint32_t len = (uint32_t)n;
        /* Skip outer SOI at offset 0; locate embedded EXIF SOI (FF D8 FF) */
        for (i = 16u; i + 3u < len; i++) {
            if (g_zqv24_io_buf[i] == 0xFFu &&
                g_zqv24_io_buf[i + 1u] == 0xD8u &&
                g_zqv24_io_buf[i + 2u] == 0xFFu) {
                soi = i;
                break;
            }
        }
        if (soi > 0u) {
            for (i = soi + 3u; i + 1u < len; i++) {
                if (g_zqv24_io_buf[i] == 0xFFu && g_zqv24_io_buf[i + 1u] == 0xD9u) {
                    eoi = i + 2u;
                    break;
                }
            }
        }
    }

    if (soi > 0u && eoi > soi + 32u) {
        uint32_t tlen = eoi - soi;
        buf_append_str(hdr, sizeof(hdr), &hpos,
            "HTTP/1.1 200 OK\r\n"
            "Content-Type: image/jpeg\r\n"
            "Cache-Control: max-age=3600\r\n"
            "Content-Length: ");
        buf_append_u32(hdr, sizeof(hdr), &hpos, tlen);
        buf_append_str(hdr, sizeof(hdr), &hpos, "\r\nConnection: close\r\n\r\n");
        if (io->sock_send_all(sock, hdr, hpos) >= 0) {
            (void)io->sock_send_all(sock, g_zqv24_io_buf + soi, tlen);
        }
        return;
    }

    /* Fallback if no EXIF thumbnail found in first 32 KB */
    handle_get_file(sock, f, 0, io);
}

void zqv24_handle_http_request(
    int sock,
    const char *req_buf,
    uint32_t req_len,
    zqv24_share_file_t *files,
    uint32_t file_count,
    const zqv24_io_t *io
) {
    char target[540];
    uint32_t i = 0u, ti = 0u;
    char *query = NULL;

    if (!req_buf || req_len < 5u || !io) return;
    if (!(req_buf[0] == 'G' && req_buf[1] == 'E' && req_buf[2] == 'T' && req_buf[3] == ' ')) {
        send_404(sock, io);
        return;
    }

    i = 4u;
    while (i < req_len && req_buf[i] != ' ' && req_buf[i] != '\r' && req_buf[i] != '\n') {
        if (ti + 1u < sizeof(target)) target[ti++] = req_buf[i];
        i++;
    }
    target[ti] = '\0';

    for (i = 0u; i < ti; i++) {
        if (target[i] == '?') {
            target[i] = '\0';
            query = &target[i + 1u];
            break;
        }
    }

    if (zq_streq(target, "/") || zq_streq(target, "/index.html")) {
        handle_get_index(sock, io);
    } else if (zq_streq(target, "/list.json")) {
        handle_get_list_json(sock, files, file_count, io);
    } else if (zq_startswith(target, "/thumb/")) {
        char fname[36];
        (void)url_decode(target + 7, zq_strlen(target + 7), fname, sizeof(fname));
        handle_get_thumb(sock, find_file_by_name(files, file_count, fname), io);
    } else if (zq_startswith(target, "/img/")) {
        char fname[36];
        (void)url_decode(target + 5, zq_strlen(target + 5), fname, sizeof(fname));
        handle_get_file(sock, find_file_by_name(files, file_count, fname), 0, io);
    } else if (zq_startswith(target, "/dl/")) {
        char fname[36];
        (void)url_decode(target + 4, zq_strlen(target + 4), fname, sizeof(fname));
        handle_get_file(sock, find_file_by_name(files, file_count, fname), 1, io);
    } else if (zq_streq(target, "/all.zip")) {
        handle_get_all_zip(sock, files, file_count, query, io);
    } else {
        /* Captive Portal probes (/hotspot-detect.html, /generate_204, etc.) */
        send_redirect_root(sock, io);
    }
}

/* --- Captive Portal UDP Port 53 DNS Responder --- */

uint32_t zqv24_dns_build_reply(
    const uint8_t *req,
    uint32_t req_len,
    uint8_t *resp,
    uint32_t resp_cap,
    const uint8_t ipv4[4]
) {
    uint32_t pos = 12u;
    uint32_t q_end;
    uint32_t i;

    if (!req || !resp || !ipv4 || req_len < 17u) return 0u;
    /* Must be standard query (QR == 0) with QDCOUNT >= 1 */
    if ((req[2] & 0x80u) != 0u) return 0u;
    if (req[4] == 0u && req[5] == 0u) return 0u;

    /* Walk QNAME labels */
    while (pos < req_len && req[pos] != 0u) {
        uint8_t lab = req[pos];
        if ((lab & 0xC0u) != 0u) return 0u; /* reject compressed query */
        pos += 1u + (uint32_t)lab;
    }
    if (pos + 5u > req_len) return 0u;
    q_end = pos + 5u; /* NUL + QTYPE(2) + QCLASS(2) */
    if (q_end + 16u > resp_cap) return 0u;

    for (i = 0u; i < q_end; i++) resp[i] = req[i];
    /* Header: QR=1, AA=1, RD copied, RA=0, RCODE=0; QDCOUNT=1, ANCOUNT=1 */
    resp[2] = (uint8_t)(0x84u | (req[2] & 0x01u));
    resp[3] = 0x00u;
    resp[4] = 0x00u; resp[5] = 0x01u;
    resp[6] = 0x00u; resp[7] = 0x01u;
    resp[8] = 0x00u; resp[9] = 0x00u;
    resp[10] = 0x00u; resp[11] = 0x00u;

    /* Answer RR: pointer 0xC00C, TYPE=A(1), CLASS=IN(1), TTL=60, RDLENGTH=4, RDATA=ipv4 */
    resp[q_end + 0u]  = 0xC0u; resp[q_end + 1u]  = 0x0Cu;
    resp[q_end + 2u]  = 0x00u; resp[q_end + 3u]  = 0x01u;
    resp[q_end + 4u]  = 0x00u; resp[q_end + 5u]  = 0x01u;
    resp[q_end + 6u]  = 0x00u; resp[q_end + 7u]  = 0x00u;
    resp[q_end + 8u]  = 0x00u; resp[q_end + 9u]  = 0x3Cu;
    resp[q_end + 10u] = 0x00u; resp[q_end + 11u] = 0x04u;
    resp[q_end + 12u] = ipv4[0];
    resp[q_end + 13u] = ipv4[1];
    resp[q_end + 14u] = ipv4[2];
    resp[q_end + 15u] = ipv4[3];
    return q_end + 16u;
}

/* --- Pure-C ISO/IEC 18004 QR Version 3-L (29x29, 55 data bytes, 15 EC bytes) --- */

static uint8_t gf_mul(uint8_t a, uint8_t b) {
    uint8_t res = 0u;
    uint32_t i;
    for (i = 0u; i < 8u; i++) {
        if (b & 1u) res ^= a;
        a = (a & 0x80u) ? (uint8_t)((a << 1) ^ 0x1Du) : (uint8_t)(a << 1);
        b >>= 1;
    }
    return res;
}

static void qr_set_bit(uint8_t bits[ZQV24_QR_BUF_BYTES], uint32_t x, uint32_t y, int dark) {
    uint32_t idx = y * ZQV24_QR_SIZE + x;
    if (dark) bits[idx >> 3] |= (uint8_t)(1u << (idx & 7u));
    else      bits[idx >> 3] &= (uint8_t)~(1u << (idx & 7u));
}

int zqv24_qr_get_module(const uint8_t bits[ZQV24_QR_BUF_BYTES], uint32_t x, uint32_t y) {
    uint32_t idx;
    if (!bits || x >= ZQV24_QR_SIZE || y >= ZQV24_QR_SIZE) return 0;
    idx = y * ZQV24_QR_SIZE + x;
    return (int)((bits[idx >> 3] >> (idx & 7u)) & 1u);
}

static void qr_mark_func(
    uint8_t bits[ZQV24_QR_BUF_BYTES],
    uint8_t func[ZQV24_QR_BUF_BYTES],
    uint32_t x, uint32_t y, int dark
) {
    qr_set_bit(bits, x, y, dark);
    qr_set_bit(func, x, y, 1);
}

int zqv24_qr_encode_v3(const char *text, uint8_t out_bits[ZQV24_QR_BUF_BYTES]) {
    /* Version 3-L: 55 data codewords + 15 RS EC codewords = 70 total codewords.
     * Byte mode header: 4-bit mode (0100) + 8-bit length -> max 53 bytes payload. */
    static const uint8_t rs_gen[15] = {
        8u, 183u, 61u, 91u, 202u, 37u, 51u, 58u,
        58u, 237u, 140u, 124u, 5u, 99u, 105u
    };
    uint8_t code[70];
    uint8_t func[ZQV24_QR_BUF_BYTES];
    uint32_t len = zq_strlen(text);
    uint32_t bit_pos = 0u;
    uint32_t i, x, y;

    if (!text || !out_bits || len > 53u) return 0;
    for (i = 0u; i < 70u; i++) code[i] = 0u;
    for (i = 0u; i < ZQV24_QR_BUF_BYTES; i++) { out_bits[i] = 0u; func[i] = 0u; }

    /* 1. Pack Byte-mode bitstream into code[0..54] */
    {
        /* Helper macro to push N MSB-first bits */
        uint32_t hdr = (0x4u << 8) | (len & 0xFFu);
        for (i = 0u; i < 12u; i++) {
            if ((hdr >> (11u - i)) & 1u) code[bit_pos >> 3] |= (uint8_t)(0x80u >> (bit_pos & 7u));
            bit_pos++;
        }
        for (i = 0u; i < len; i++) {
            uint8_t ch = (uint8_t)text[i];
            uint32_t b;
            for (b = 0u; b < 8u; b++) {
                if ((ch >> (7u - b)) & 1u) code[bit_pos >> 3] |= (uint8_t)(0x80u >> (bit_pos & 7u));
                bit_pos++;
            }
        }
        /* 4-bit terminator + align to byte boundary + 0xEC / 0x11 pad bytes */
        bit_pos += 4u;
        if (bit_pos > 55u * 8u) bit_pos = 55u * 8u;
        {
            uint32_t byte_pos = (bit_pos + 7u) >> 3;
            uint32_t pad = 0u;
            while (byte_pos < 55u) {
                code[byte_pos++] = (pad & 1u) ? 0x11u : 0xECu;
                pad++;
            }
        }
    }

    /* 2. Reed-Solomon 15-byte EC over GF(256) */
    for (i = 0u; i < 55u; i++) {
        uint8_t factor = (uint8_t)(code[i] ^ code[55]);
        uint32_t j;
        for (j = 0u; j < 14u; j++) {
            code[55u + j] = (uint8_t)(code[55u + j + 1u] ^ gf_mul(rs_gen[j], factor));
        }
        code[69] = gf_mul(rs_gen[14], factor);
    }

    /* 3. Place Finder patterns (3 corners) + separators */
    {
        static const uint8_t fx[3] = { 0u, 22u, 0u };
        static const uint8_t fy[3] = { 0u, 0u, 22u };
        uint32_t f;
        for (f = 0u; f < 3u; f++) {
            for (int dy = -1; dy <= 7; dy++) {
                for (int dx = -1; dx <= 7; dx++) {
                    int px = (int)fx[f] + dx;
                    int py = (int)fy[f] + dy;
                    if (px < 0 || py < 0 || px >= 29 || py >= 29) continue;
                    int dark = (dx >= 0 && dx <= 6 && dy >= 0 && dy <= 6) &&
                               (dx == 0 || dx == 6 || dy == 0 || dy == 6 ||
                                (dx >= 2 && dx <= 4 && dy >= 2 && dy <= 4));
                    qr_mark_func(out_bits, func, (uint32_t)px, (uint32_t)py, dark);
                }
            }
        }
    }

    /* 4. Alignment pattern for Version 3 centered at (22, 22) */
    for (int dy = -2; dy <= 2; dy++) {
        for (int dx = -2; dx <= 2; dx++) {
            int dark = (dx == -2 || dx == 2 || dy == -2 || dy == 2 || (dx == 0 && dy == 0));
            qr_mark_func(out_bits, func, (uint32_t)(22 + dx), (uint32_t)(22 + dy), dark);
        }
    }

    /* 5. Timing patterns (row 6 & col 6) */
    for (i = 8u; i < 21u; i++) {
        int dark = ((i & 1u) == 0u);
        qr_mark_func(out_bits, func, i, 6u, dark);
        qr_mark_func(out_bits, func, 6u, i, dark);
    }

    /* 6. Format information for ECC Level L (01) + Mask 0 (000) -> 15-bit 0x77C4 */
    {
        const uint32_t fmt = 0x77C4u;
        qr_mark_func(out_bits, func, 8u, 21u, 1); /* dark module (4*V + 9 = 21) */
        for (i = 0u; i < 15u; i++) {
            int dark = (int)((fmt >> i) & 1u);
            /* Around top-left finder */
            if (i < 6u)       qr_mark_func(out_bits, func, 8u, i, dark);
            else if (i < 8u)  qr_mark_func(out_bits, func, 8u, i + 1u, dark);
            else if (i == 8u) qr_mark_func(out_bits, func, 7u, 8u, dark);
            else              qr_mark_func(out_bits, func, 14u - i, 8u, dark);
            /* Split across top-right & bottom-left */
            if (i < 8u)       qr_mark_func(out_bits, func, 28u - i, 8u, dark);
            else              qr_mark_func(out_bits, func, 8u, 21u + (i - 7u), dark);
        }
    }

    /* 7. Zig-zag data placement + Mask 0 ((x + y) % 2 == 0) */
    {
        uint32_t bi = 0u;
        int up = 1;
        for (int right = 28; right >= 1; right -= 2) {
            if (right == 6) right = 5;
            for (uint32_t vert = 0u; vert < 29u; vert++) {
                y = up ? (28u - vert) : vert;
                for (uint32_t j = 0u; j < 2u; j++) {
                    x = (uint32_t)(right - (int)j);
                    if (zqv24_qr_get_module(func, x, y)) continue;
                    {
                        int bit = 0;
                        if (bi < 70u * 8u) {
                            bit = (int)((code[bi >> 3] >> (7u - (bi & 7u))) & 1u);
                            bi++;
                        }
                        if (((x + y) & 1u) == 0u) bit ^= 1; /* Mask 0 */
                        qr_set_bit(out_bits, x, y, bit);
                    }
                }
            }
            up = !up;
        }
    }
    return 1;
}
