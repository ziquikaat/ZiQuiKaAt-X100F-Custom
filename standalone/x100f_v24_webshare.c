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
     * Byte mode header: 4-bit mode (0100) + 8-bit length -> max 53 bytes payload.
     * Exact GF(256) (poly 0x11D) generator prod_{k=0..14}(x - alpha^k), excluding leading 1: */
    static const uint8_t rs_gen[15] = {
        29u, 196u, 111u, 163u, 112u, 74u, 10u, 105u,
        105u, 139u, 132u, 151u, 32u, 134u, 26u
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

/* --- Pure-C RGB565 LCD/EVF QR Card + 5x7 Bitmap Font Renderer (0 float/VFP) --- */

/* Compact 5x7 uppercase/symbol font (ASCII 0x20..0x5F, 5 columns x 7 bits LSB=top). */
static const uint8_t g_font5x7[64][5] = {
    {0x00,0x00,0x00,0x00,0x00}, /* ' ' */
    {0x00,0x00,0x5F,0x00,0x00}, /* '!' */
    {0x00,0x07,0x00,0x07,0x00}, /* '"' */
    {0x14,0x7F,0x14,0x7F,0x14}, /* '#' */
    {0x24,0x2A,0x7F,0x2A,0x12}, /* '$' */
    {0x23,0x13,0x08,0x64,0x62}, /* '%' */
    {0x36,0x49,0x55,0x22,0x50}, /* '&' */
    {0x00,0x05,0x03,0x00,0x00}, /* ''' */
    {0x00,0x1C,0x22,0x41,0x00}, /* '(' */
    {0x00,0x41,0x22,0x1C,0x00}, /* ')' */
    {0x14,0x08,0x3E,0x08,0x14}, /* '*' */
    {0x08,0x08,0x3E,0x08,0x08}, /* '+' */
    {0x00,0x50,0x30,0x00,0x00}, /* ',' */
    {0x08,0x08,0x08,0x08,0x08}, /* '-' */
    {0x00,0x60,0x60,0x00,0x00}, /* '.' */
    {0x20,0x10,0x08,0x04,0x02}, /* '/' */
    {0x3E,0x51,0x49,0x45,0x3E}, /* '0' */
    {0x00,0x42,0x7F,0x40,0x00}, /* '1' */
    {0x42,0x61,0x51,0x49,0x46}, /* '2' */
    {0x21,0x41,0x45,0x4B,0x31}, /* '3' */
    {0x18,0x14,0x12,0x7F,0x10}, /* '4' */
    {0x27,0x45,0x45,0x45,0x39}, /* '5' */
    {0x3C,0x4A,0x49,0x49,0x30}, /* '6' */
    {0x01,0x71,0x09,0x05,0x03}, /* '7' */
    {0x36,0x49,0x49,0x49,0x36}, /* '8' */
    {0x06,0x49,0x49,0x29,0x1E}, /* '9' */
    {0x00,0x36,0x36,0x00,0x00}, /* ':' */
    {0x00,0x56,0x36,0x00,0x00}, /* ';' */
    {0x08,0x14,0x22,0x41,0x00}, /* '<' */
    {0x14,0x14,0x14,0x14,0x14}, /* '=' */
    {0x00,0x41,0x22,0x14,0x08}, /* '>' */
    {0x02,0x01,0x51,0x09,0x06}, /* '?' */
    {0x32,0x49,0x79,0x41,0x3E}, /* '@' */
    {0x7E,0x11,0x11,0x11,0x7E}, /* 'A' */
    {0x7F,0x49,0x49,0x49,0x36}, /* 'B' */
    {0x3E,0x41,0x41,0x41,0x22}, /* 'C' */
    {0x7F,0x41,0x41,0x22,0x1C}, /* 'D' */
    {0x7F,0x49,0x49,0x49,0x41}, /* 'E' */
    {0x7F,0x09,0x09,0x09,0x01}, /* 'F' */
    {0x3E,0x41,0x49,0x49,0x7A}, /* 'G' */
    {0x7F,0x08,0x08,0x08,0x7F}, /* 'H' */
    {0x00,0x41,0x7F,0x41,0x00}, /* 'I' */
    {0x20,0x40,0x41,0x3F,0x01}, /* 'J' */
    {0x7F,0x08,0x14,0x22,0x41}, /* 'K' */
    {0x7F,0x40,0x40,0x40,0x40}, /* 'L' */
    {0x7F,0x02,0x0C,0x02,0x7F}, /* 'M' */
    {0x7F,0x04,0x08,0x10,0x7F}, /* 'N' */
    {0x3E,0x41,0x41,0x41,0x3E}, /* 'O' */
    {0x7F,0x09,0x09,0x09,0x06}, /* 'P' */
    {0x3E,0x41,0x51,0x21,0x5E}, /* 'Q' */
    {0x7F,0x09,0x19,0x29,0x46}, /* 'R' */
    {0x46,0x49,0x49,0x49,0x31}, /* 'S' */
    {0x01,0x01,0x7F,0x01,0x01}, /* 'T' */
    {0x3F,0x40,0x40,0x40,0x3F}, /* 'U' */
    {0x1F,0x20,0x40,0x20,0x1F}, /* 'V' */
    {0x3F,0x40,0x38,0x40,0x3F}, /* 'W' */
    {0x63,0x14,0x08,0x14,0x63}, /* 'X' */
    {0x07,0x08,0x70,0x08,0x07}, /* 'Y' */
    {0x61,0x51,0x49,0x45,0x43}, /* 'Z' */
    {0x00,0x7F,0x41,0x41,0x00}, /* '[' */
    {0x02,0x04,0x08,0x10,0x20}, /* '\' */
    {0x00,0x41,0x41,0x7F,0x00}, /* ']' */
    {0x04,0x02,0x01,0x02,0x04}, /* '^' */
    {0x40,0x40,0x40,0x40,0x40}  /* '_' */
};

static uint32_t qr_cstr_len(const char *s) {
    uint32_t n = 0u;
    if (!s) return 0u;
    while (s[n] != '\0') n++;
    return n;
}

static void qr_draw_text_row(
    uint16_t *row_buf,
    uint32_t row_w,
    uint32_t card_y,
    const char *text,
    uint32_t text_y,
    uint32_t scale,
    uint16_t color
) {
    uint32_t glyph_h = 7u * scale;
    uint32_t char_w = 6u * scale;
    uint32_t len, total_w, start_x, gy, i;
    if (!text || card_y < text_y || card_y >= text_y + glyph_h) return;
    len = qr_cstr_len(text);
    if (len == 0u) return;
    total_w = len * char_w - scale;
    start_x = (total_w < row_w) ? ((row_w - total_w) / 2u) : 0u;
    gy = (card_y - text_y) / scale;
    for (i = 0u; i < len; i++) {
        unsigned char ch = (unsigned char)text[i];
        uint32_t cx = start_x + i * char_w;
        uint32_t col;
        if (ch >= 'a' && ch <= 'z') ch = (unsigned char)(ch - 'a' + 'A');
        if (ch < 0x20u || ch > 0x5Fu) ch = (unsigned char)' ';
        for (col = 0u; col < 5u; col++) {
            if ((g_font5x7[ch - 0x20u][col] >> gy) & 1u) {
                uint32_t sx;
                for (sx = 0u; sx < scale; sx++) {
                    uint32_t px = cx + col * scale + sx;
                    if (px < row_w) row_buf[px] = color;
                }
            }
        }
    }
}

/* Integer rounded-rect row helper (0 float/VFP). Draws horizontal slice `y` of rect [x0..x0+w, y0..y0+h). */
static void oem_draw_rrect_row(
    uint16_t *row,
    uint32_t row_w,
    uint32_t y,
    uint32_t x0,
    uint32_t y0,
    uint32_t w,
    uint32_t h,
    uint32_t rad,
    uint16_t fill_c,
    int has_border,
    uint16_t bdr_c
) {
    uint32_t dy, cy, dx;
    if (y < y0 || y >= y0 + h) return;
    dy = y - y0;
    cy = (dy < (h - 1u - dy)) ? dy : (h - 1u - dy);
    for (dx = 0u; dx < w; dx++) {
        uint32_t px = x0 + dx;
        uint32_t cx;
        int is_bdr;
        if (px >= row_w) break;
        cx = (dx < (w - 1u - dx)) ? dx : (w - 1u - dx);
        if (rad > 0u && cx < rad && cy < rad) {
            uint32_t rx = rad - 1u - cx;
            uint32_t ry = rad - 1u - cy;
            uint32_t d2 = rx * rx + ry * ry;
            uint32_t r1 = rad - 1u;
            if (d2 > r1 * r1 + rad) continue;
            is_bdr = has_border && (rad >= 2u) && (d2 >= (rad - 2u) * (rad - 2u));
        } else {
            is_bdr = has_border && (dx == 0u || dx + 1u == w || dy == 0u || dy + 1u == h);
        }
        row[px] = is_bdr ? bdr_c : fill_c;
    }
}

void zqv24_qr_render_band_rgb565(
    const uint8_t qr_bits[ZQV24_QR_BUF_BYTES],
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
) {
    /* Left half of LCD: 300x300 rounded white card on #101010 canvas with 1px #4E4E4E OEM border,
     * 34px (4.25-module) white quiet zone, and 29x29 QR @ 8px/module = 232x232 px. */
    const uint16_t col_canvas = 0x1082u; /* #101010 matte black */
    const uint16_t col_border = 0x4A69u; /* #4E4E4E OEM neutral gray */
    const uint16_t col_white  = 0xFFFFu; /* #FFFFFF */
    const uint16_t col_black  = 0x0000u; /* #000000 */
    const uint32_t qr_x0 = 34u;
    const uint32_t qr_y0 = 34u;
    const uint32_t qr_px = 8u;
    uint32_t r;

    if (!out_rgb565 || band_h == 0u) return;

    for (r = 0u; r < band_h; r++) {
        uint32_t y = y_top + r;
        uint32_t dst_row = flip_y ? (band_h - 1u - r) : r;
        uint16_t *row = out_rgb565 + dst_row * ZQV24_PANEL_W;
        uint32_t x;

        for (x = 0u; x < ZQV24_PANEL_W; x++) row[x] = col_canvas;
        if (y >= ZQV24_PANEL_H) continue;

        oem_draw_rrect_row(row, ZQV24_PANEL_W, y, 0u, 0u, ZQV24_PANEL_W, ZQV24_PANEL_H, 6u, col_white, 1, col_border);

        if (qr_bits && y >= qr_y0 && y < qr_y0 + ZQV24_QR_SIZE * qr_px) {
            uint32_t my = (y - qr_y0) / qr_px;
            uint32_t mx;
            for (mx = 0u; mx < ZQV24_QR_SIZE; mx++) {
                if (zqv24_qr_get_module(qr_bits, mx, my)) {
                    uint32_t px0 = qr_x0 + mx * qr_px;
                    uint32_t k;
                    for (k = 0u; k < qr_px; k++) row[px0 + k] = col_black;
                }
            }
        }
    }
}

void zqv24_info_render_band_rgb565(
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
) {
    /* Right half of LCD: 300x300 Fujifilm OEM dark charcoal card (#1E1E1E) with rounded border,
     * warm Fujifilm amber step badges (1, 2), recessed black SSID/IP boxes (#0E0E0E), and divider.
     * Official anti-aliased Fujifilm DynaType text is blitted over these boxes in zqv24_osd_draw_qr. */
    const uint16_t col_canvas    = 0x1082u; /* #101010 matte black */
    const uint16_t col_panel_bg  = 0x18E3u; /* #1E1E1E Fujifilm dark charcoal */
    const uint16_t col_panel_bdr = 0x4A69u; /* #4E4E4E OEM neutral gray */
    const uint16_t col_inset_bg  = 0x0861u; /* #0E0E0E recessed black bar */
    const uint16_t col_inset_bdr = 0x39E7u; /* #3A3A3A recessed border */
    const uint16_t col_divider   = 0x31A6u; /* #363636 subtle divider */
    const uint16_t col_amber     = 0xF5A7u; /* #F2B63A Fujifilm warm gold/amber */
    uint32_t r;

    if (!out_rgb565 || band_h == 0u) return;

    for (r = 0u; r < band_h; r++) {
        uint32_t y = y_top + r;
        uint32_t dst_row = flip_y ? (band_h - 1u - r) : r;
        uint16_t *row = out_rgb565 + dst_row * ZQV24_PANEL_W;
        uint32_t x;

        for (x = 0u; x < ZQV24_PANEL_W; x++) row[x] = col_canvas;
        if (y >= ZQV24_PANEL_H) continue;

        /* Outer OEM charcoal rounded card */
        oem_draw_rrect_row(row, ZQV24_PANEL_W, y, 0u, 0u, ZQV24_PANEL_W, ZQV24_PANEL_H, 6u, col_panel_bg, 1, col_panel_bdr);

        /* Step 1 amber badge (16, 16, 24x24) + recessed black SSID bar (14, 66, 272x36) */
        oem_draw_rrect_row(row, ZQV24_PANEL_W, y, 16u, 16u, 24u, 24u, 4u, col_amber, 0, 0u);
        oem_draw_rrect_row(row, ZQV24_PANEL_W, y, 14u, 66u, 272u, 36u, 4u, col_inset_bg, 1, col_inset_bdr);

        /* Subtle divider at y = 132 */
        if (y == 132u) {
            for (x = 16u; x < ZQV24_PANEL_W - 16u; x++) row[x] = col_divider;
        }

        /* Step 2 amber badge (16, 146, 24x24) + recessed black IP box (14, 180, 272x52) */
        oem_draw_rrect_row(row, ZQV24_PANEL_W, y, 16u, 146u, 24u, 24u, 4u, col_amber, 0, 0u);
        oem_draw_rrect_row(row, ZQV24_PANEL_W, y, 14u, 180u, 272u, 52u, 4u, col_inset_bg, 1, col_inset_bdr);
    }
}

void zqv24_oem_bar_band_rgb565(
    uint32_t style,
    uint32_t bar_h,
    uint32_t y_top,
    uint32_t band_h,
    int flip_y,
    uint16_t *out_rgb565
) {
    const uint16_t col_hdr_line = 0x6B4Du; /* #686868 OEM silver hairline */
    const uint16_t col_ftr_bg   = 0x18C3u; /* #181818 bottom bar */
    const uint16_t col_ftr_line = 0x4A49u; /* #484848 bottom top hairline */
    const uint16_t col_white    = 0xF7BEu; /* #F8F8F8 crisp Fujifilm white */
    const uint16_t col_black    = 0x0000u;
    const uint16_t col_green    = 0x4E90u; /* #48D080 subtle ready LED */
    uint32_t r;

    if (!out_rgb565 || band_h == 0u || bar_h == 0u) return;

    for (r = 0u; r < band_h; r++) {
        uint32_t y = y_top + r;
        uint32_t dst_row = flip_y ? (band_h - 1u - r) : r;
        uint16_t *row = out_rgb565 + dst_row * ZQV24_CARD_W;
        uint32_t x;
        uint16_t fill = col_ftr_bg;

        if (style == 1u || style == 2u || style == 5u) {
            /* Metallic Fujifilm charcoal gradient (#2E2E2E -> #1C1C1C) + 1px silver bottom hairline */
            if (y + 1u == bar_h) {
                fill = col_hdr_line;
            } else {
                uint32_t v = 46u - ((18u * y) / bar_h);
                fill = (uint16_t)(((v >> 3) << 11) | ((v >> 2) << 5) | (v >> 3));
            }
        } else if (style == 3u || style == 4u) {
            fill = (y == 0u) ? col_ftr_line : col_ftr_bg;
        }

        for (x = 0u; x < ZQV24_CARD_W; x++) row[x] = fill;
        if (y >= bar_h) continue;

        if (style == 2u) {
            /* OEM white rounded-square Wi-Fi icon at (20, 13, 30x22) */
            oem_draw_rrect_row(row, ZQV24_CARD_W, y, 20u, 13u, 30u, 22u, 4u, col_white, 0, 0u);
            if (y >= 15u && y <= 33u) {
                int dy = (int)y - 30;
                int dx;
                for (dx = -12; dx <= 12; dx++) {
                    int adx = (dx < 0) ? -dx : dx;
                    if (dy <= 1 && adx <= (-dy) + 2) {
                        int d2 = dx * dx + dy * dy;
                        if (d2 <= 4 || (d2 >= 22 && d2 <= 40) ||
                            (d2 >= 72 && d2 <= 104) || (d2 >= 148 && d2 <= 190)) {
                            row[35 + dx] = col_black;
                        }
                    }
                }
            }
        } else if (style == 5u) {
            /* Right-side header cap: subtle green AP READY LED dot at (202, 19, 10x10) */
            oem_draw_rrect_row(row, ZQV24_CARD_W, y, 202u, 19u, 10u, 10u, 5u, col_green, 0, 0u);
        } else if (style == 3u) {
            /* Authentic Fujifilm white pill BACK capsule at (20, 12, 74x24) */
            oem_draw_rrect_row(row, ZQV24_CARD_W, y, 20u, 12u, 74u, 24u, 10u, col_white, 0, 0u);
        }
    }
}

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
) {
    /* Fujifilm OEM metallic charcoal picker header + 1px silver hairline (matches stock X100F UI) */
    const uint16_t col_line = 0x6B4Du; /* #686868 OEM silver hairline */
    const uint16_t col_sub  = 0xF5A7u; /* #F2B63A Fujifilm warm amber guide */
    uint32_t r;
    uint32_t t_h = 7u * (title_scale ? title_scale : 1u);
    uint32_t title_y;
    uint32_t sub_y = 0u;

    if (!out_rgb565 || band_h == 0u || bar_h == 0u) return;

    if (subtitle && subtitle[0] != '\0') {
        uint32_t gap = 4u;
        uint32_t total = t_h + gap + 7u;
        title_y = (bar_h > total) ? ((bar_h - total) / 2u) : 2u;
        sub_y = title_y + t_h + gap;
    } else {
        title_y = (bar_h > t_h) ? ((bar_h - t_h) / 2u) : 2u;
    }

    for (r = 0u; r < band_h; r++) {
        uint32_t y = y_top + r;
        uint32_t dst_row = flip_y ? (band_h - 1u - r) : r;
        uint16_t *row = out_rgb565 + dst_row * ZQV24_CARD_W;
        uint32_t x;
        int is_line = accent_bottom ? (y + 1u == bar_h) : (y == 0u);
        uint16_t fill;

        if (is_line) {
            fill = col_line;
        } else {
            uint32_t v = 46u - ((18u * (y < bar_h ? y : bar_h)) / bar_h);
            fill = (uint16_t)(((v >> 3) << 11) | ((v >> 2) << 5) | (v >> 3));
        }

        for (x = 0u; x < ZQV24_CARD_W; x++) row[x] = fill;
        if (y >= bar_h) continue;
        if (title && title[0] != '\0') {
            qr_draw_text_row(row, ZQV24_CARD_W, y, title, title_y, title_scale ? title_scale : 1u, title_color);
        }
        if (subtitle && subtitle[0] != '\0') {
            qr_draw_text_row(row, ZQV24_CARD_W, y, subtitle, sub_y, 1u, col_sub);
        }
    }
}
