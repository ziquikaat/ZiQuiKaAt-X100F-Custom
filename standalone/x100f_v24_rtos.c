#include "x100f_v24_webshare.h"

#include <stddef.h>

/*
 * ZiQuiKaAt X100F Custom v2.4 — X100F 2.12 RTOS Driver (Treck TCP/IP + Async FAT32)
 *
 * Verified X100F 2.12 ROM addresses (from private_ffboot.bin static RE):
 *   Treck TCP/IP:
 *     socket            = 0x02A32810
 *     setsockopt        = 0x02A32C14
 *     bind              = 0x02A2F9AC
 *     listen            = 0x02A3024C
 *     accept            = 0x02A2F5BC
 *     recv              = 0x02A30844
 *     recvfrom          = 0x02A31348
 *     send              = 0x02A319BC
 *     sendto            = 0x02A3207C
 *     tfClose           = 0x02A2FAA4
 *     tfBlockingState   = 0x02A2F9C0
 *     tfRegisterSocketCB= 0x02A32A04
 *     tfGetSocketError  = 0x02A2FF14  (TM_EWOULDBLOCK == 235)
 *   RTOS Task & IPC:
 *     os_get_tid        = 0x00CCA5A8
 *     os_sleep_ms       = 0x00CCA5B8
 *     os_wait_event     = 0x00CCA9CC
 *     os_set_event      = 0x00CCAA40
 *     os_clr_event      = 0x00CCAAB4
 *     os_send_msg       = 0x00CCB12C  (Task 0x66 = Wi-Fi Socket Worker)
 *     dcache_clean      = 0x00058F84
 *   Async FAT32 FS:
 *     fs_open           = 0x00CC901C
 *     fs_read           = 0x00CC9118
 *     fs_close          = 0x00CC9178
 */

#ifdef __arm__
#define ZQV24_BSS __attribute__((section(".bss.zqv24_region_c"), aligned(32)))
#else
#define ZQV24_BSS
#endif

#define ADDR_SOCKET         UINT32_C(0x02A32810)
#define ADDR_SETSOCKOPT     UINT32_C(0x02A32C14)
#define ADDR_BIND           UINT32_C(0x02A2F9AC)
#define ADDR_LISTEN         UINT32_C(0x02A3024C)
#define ADDR_ACCEPT         UINT32_C(0x02A2F5BC)
#define ADDR_RECV           UINT32_C(0x02A30844)
#define ADDR_RECVFROM       UINT32_C(0x02A31348)
#define ADDR_SEND           UINT32_C(0x02A319BC)
#define ADDR_SENDTO         UINT32_C(0x02A3207C)
#define ADDR_TFCLOSE        UINT32_C(0x02A2FAA4)
#define ADDR_TFBLOCKING     UINT32_C(0x02A2F9C0)
#define ADDR_TFREGCB        UINT32_C(0x02A32A04)
#define ADDR_TFGETERR       UINT32_C(0x02A2FF14)

#define ADDR_OS_GET_TID     UINT32_C(0x00CCA5A8)
#define ADDR_OS_SLEEP_MS    UINT32_C(0x00CCA5B8)
#define ADDR_OS_WAIT_EVT    UINT32_C(0x00CCA9CC)
#define ADDR_OS_SET_EVT     UINT32_C(0x00CCAA40)
#define ADDR_OS_CLR_EVT     UINT32_C(0x00CCAAB4)
#define ADDR_OS_SEND_MSG    UINT32_C(0x00CCB12C)
#define ADDR_DCACHE_CLEAN   UINT32_C(0x00058F84)

#define ADDR_FS_OPEN            UINT32_C(0x00CC901C)
#define ADDR_FS_READ            UINT32_C(0x00CC9118)
#define ADDR_FS_CLOSE           UINT32_C(0x00CC9178)
#define ADDR_WIFI_PHOTO_CNT     UINT32_C(0x0227F728)
#define ADDR_WIFI_PHOTO_TBL     UINT32_C(0x395BD5C0)

#define ZQV24_MSG_HTTP      0x17FEu
#define ZQV24_MSG_DNS       0x17FFu
#define ZQV24_FS_EVT_MASK   0x2022u
#define ZQV24_FS_TIMEOUT_MS 1500
#define TM_EWOULDBLOCK      235
#define TM_CB_ACCEPT        2
#define TM_CB_RECV          4

typedef struct {
    uint8_t  sin_len;
    uint8_t  sin_family;
    uint16_t sin_port_be;
    uint32_t sin_addr;
    uint8_t  sin_zero[8];
} treck_sockaddr_in_t;

typedef struct {
    uint16_t msg_id;
    uint8_t  src_tid;
    uint8_t  dst_tid;
    uint32_t size;
    void    *payload;
} x100f_ipc_msg_t;

/* Global state in Region C BSS */
static int g_http_listen_fd = -1;
static int g_dns_udp_fd = -1;
static volatile uint8_t g_http_pending = 0u;
static volatile uint8_t g_dns_pending = 0u;

static volatile uint8_t g_fs_tid = 0u;
static volatile int g_fs_err = 0;
static volatile int g_fs_val = 0;

static zqv24_share_file_t g_share_files[ZQV24_MAX_SHARE_FILES] ZQV24_BSS;
static uint32_t g_share_count = 0u;
static uint8_t g_share_loaded = 0u;
static char g_http_req_buf[1024] ZQV24_BSS;
static uint8_t g_dns_pkt_buf[256] ZQV24_BSS;
static uint8_t g_dns_rsp_buf[256] ZQV24_BSS;
static uint8_t g_mrk_buf[4096] ZQV24_BSS;

/* --- Treck & RTOS thin call wrappers --- */

static int tk_socket(int af, int type, int proto) {
    return ((int (*)(int, int, int))(uintptr_t)ADDR_SOCKET)(af, type, proto);
}
static int tk_setsockopt(int fd, int lvl, int opt, const void *val, int len) {
    return ((int (*)(int, int, int, const void *, int))(uintptr_t)ADDR_SETSOCKOPT)(fd, lvl, opt, val, len);
}
static int tk_bind(int fd, const void *addr, int len) {
    return ((int (*)(int, const void *, int))(uintptr_t)ADDR_BIND)(fd, addr, len);
}
static int tk_listen(int fd, int backlog) {
    return ((int (*)(int, int))(uintptr_t)ADDR_LISTEN)(fd, backlog);
}
static int tk_accept(int fd, void *addr, int *addrlen) {
    return ((int (*)(int, void *, int *))(uintptr_t)ADDR_ACCEPT)(fd, addr, addrlen);
}
static int tk_recv(int fd, void *buf, int len, int flags) {
    return ((int (*)(int, void *, int, int))(uintptr_t)ADDR_RECV)(fd, buf, len, flags);
}
static int tk_recvfrom(int fd, void *buf, int len, int flags, void *src, int *srclen) {
    return ((int (*)(int, void *, int, int, void *, int *))(uintptr_t)ADDR_RECVFROM)(fd, buf, len, flags, src, srclen);
}
static int tk_send(int fd, const void *buf, int len, int flags) {
    return ((int (*)(int, const void *, int, int))(uintptr_t)ADDR_SEND)(fd, buf, len, flags);
}
static int tk_sendto(int fd, const void *buf, int len, int flags, const void *dst, int dstlen) {
    return ((int (*)(int, const void *, int, int, const void *, int))(uintptr_t)ADDR_SENDTO)(fd, buf, len, flags, dst, dstlen);
}
static int tk_close(int fd) {
    return ((int (*)(int))(uintptr_t)ADDR_TFCLOSE)(fd);
}
static int tk_blocking(int fd, int on) {
    return ((int (*)(int, int))(uintptr_t)ADDR_TFBLOCKING)(fd, on);
}
static int tk_reg_cb(int fd, void (*cb)(int, int), int flags) {
    return ((int (*)(int, void (*)(int, int), int))(uintptr_t)ADDR_TFREGCB)(fd, cb, flags);
}
static int tk_get_err(int fd) {
    return ((int (*)(int))(uintptr_t)ADDR_TFGETERR)(fd);
}

static uint8_t os_get_tid(void) {
    return (uint8_t)((uint32_t (*)(void))(uintptr_t)ADDR_OS_GET_TID)();
}
static void os_sleep_ms(uint32_t ms) {
    ((void (*)(uint32_t))(uintptr_t)ADDR_OS_SLEEP_MS)(ms);
}
static void os_wait_evt(uint32_t mask, uint32_t *out, int timeout) {
    ((void (*)(uint32_t, uint32_t *, int))(uintptr_t)ADDR_OS_WAIT_EVT)(mask, out, timeout);
}
static void os_set_evt(uint32_t tid, uint32_t mask) {
    ((void (*)(uint32_t, uint32_t))(uintptr_t)ADDR_OS_SET_EVT)(tid, mask);
}
static void os_clr_evt(void) {
    ((void (*)(void))(uintptr_t)ADDR_OS_CLR_EVT)();
}
static void os_send_msg(uint32_t dst_tid, const x100f_ipc_msg_t *msg) {
    ((void (*)(uint32_t, const x100f_ipc_msg_t *))(uintptr_t)ADDR_OS_SEND_MSG)(dst_tid, msg);
}
static void dcache_clean(const void *buf, uint32_t len) {
    ((void (*)(const void *, uint32_t))(uintptr_t)ADDR_DCACHE_CLEAN)(buf, len);
    __asm__ volatile ("dsb" ::: "memory");
}

/* --- Async FAT32 synchronous wrappers (finite timeout, deadlock-proof) --- */

static void fs_open_cb(int err, int fd) {
    g_fs_err = err;
    g_fs_val = fd;
    os_set_evt((uint32_t)g_fs_tid, ZQV24_FS_EVT_MASK);
}

static void fs_rw_cb(int err, int nbytes) {
    g_fs_err = err;
    g_fs_val = nbytes;
    os_set_evt((uint32_t)g_fs_tid, ZQV24_FS_EVT_MASK);
}

static void fs_close_cb(int err) {
    g_fs_err = err;
    os_set_evt((uint32_t)g_fs_tid, ZQV24_FS_EVT_MASK);
}

static void *rtos_fs_open_rb(const char *path) {
    uint32_t evt = 0u;
    int fd_ret;
    g_fs_tid = os_get_tid();
    g_fs_err = -1;
    g_fs_val = 0;
    os_clr_evt();
    fd_ret = ((int (*)(void (*)(int, int), const char *, uint32_t))(uintptr_t)ADDR_FS_OPEN)(
        fs_open_cb, path, 0u
    );
    os_wait_evt(ZQV24_FS_EVT_MASK, &evt, ZQV24_FS_TIMEOUT_MS);
    if (g_fs_err != 0) return NULL;
    if (g_fs_val != 0) fd_ret = g_fs_val;
    if (fd_ret <= 0) return NULL;
    return (void *)(uintptr_t)(uint32_t)fd_ret;
}

static int rtos_fs_read(void *handle, void *buf, uint32_t len) {
    uint32_t evt = 0u;
    int fd = (int)(uintptr_t)handle;
    if (fd <= 0 || !buf || len == 0u) return 0;
    dcache_clean(buf, len);
    g_fs_tid = os_get_tid();
    g_fs_err = -1;
    g_fs_val = 0;
    os_clr_evt();
    ((void (*)(void (*)(int, int), int, uint32_t, void *))(uintptr_t)ADDR_FS_READ)(
        fs_rw_cb, fd, len, buf
    );
    os_wait_evt(ZQV24_FS_EVT_MASK, &evt, ZQV24_FS_TIMEOUT_MS);
    dcache_clean(buf, len);
    if (g_fs_err != 0 || g_fs_val <= 0) return 0;
    return g_fs_val;
}

static void rtos_fs_close(void *handle) {
    uint32_t evt = 0u;
    int fd = (int)(uintptr_t)handle;
    if (fd <= 0) return;
    g_fs_tid = os_get_tid();
    os_clr_evt();
    ((void (*)(void (*)(int), int, uint32_t, uint32_t))(uintptr_t)ADDR_FS_CLOSE)(
        fs_close_cb, fd, 0u, 0u
    );
    os_wait_evt(ZQV24_FS_EVT_MASK, &evt, ZQV24_FS_TIMEOUT_MS);
}

static int rtos_sock_send_all(int sock, const void *buf, uint32_t len) {
    const uint8_t *p = (const uint8_t *)buf;
    uint32_t sent = 0u;
    uint32_t retries = 0u;
    while (sent < len) {
        int n = tk_send(sock, p + sent, (int)(len - sent), 0);
        if (n > 0) {
            sent += (uint32_t)n;
            retries = 0u;
        } else {
            int err = tk_get_err(sock);
            if (err == TM_EWOULDBLOCK && retries < 200u) {
                os_sleep_ms(10u);
                retries++;
                continue;
            }
            return -1;
        }
    }
    return (int)sent;
}

static const zqv24_io_t g_rtos_io = {
    rtos_fs_open_rb, rtos_fs_read, rtos_fs_close, rtos_sock_send_all
};

/* --- Photo list loader: AUTXFER.MRK -> AUTPRINT.MRK (DPOF) -> SHARE.TXT -> Wi-Fi RAM table --- */

static void add_share_path_sz(const char *full_path, uint32_t size) {
    uint32_t i = 0u, last_sep = 0u, ni = 0u;
    zqv24_share_file_t *dst;
    if (g_share_count >= ZQV24_MAX_SHARE_FILES) return;
    dst = &g_share_files[g_share_count];
    while (full_path[i] != '\0' && i + 1u < sizeof(dst->path)) {
        char c = (full_path[i] == '/') ? '\\' : full_path[i];
        dst->path[i] = c;
        if (c == '\\') last_sep = i + 1u;
        i++;
    }
    dst->path[i] = '\0';
    while (dst->path[last_sep + ni] != '\0' && ni + 1u < sizeof(dst->name)) {
        dst->name[ni] = dst->path[last_sep + ni];
        ni++;
    }
    dst->name[ni] = '\0';
    if (ni < 5u) return;
    dst->size = size;
    dst->crc32 = 0u;
    dst->offset = 0u;
    dst->selected = 1u;
    g_share_count++;
}

static void load_mrk_file(const char *mrk_path) {
    void *fh = rtos_fs_open_rb(mrk_path);
    int n;
    if (!fh) return;
    n = rtos_fs_read(fh, g_mrk_buf, (uint32_t)(sizeof(g_mrk_buf) - 1u));
    rtos_fs_close(fh);
    if (n <= 0) return;
    {
        const char *p = (const char *)g_mrk_buf;
        g_mrk_buf[n] = 0u;
        while (*p != '\0' && g_share_count < ZQV24_MAX_SHARE_FILES) {
            if (p[0] == 'S' && p[1] == 'R' && p[2] == 'C') {
                while (*p != '\0' && *p != '"' && *p != '\n') p++;
                if (*p == '"') {
                    char tmp[64];
                    uint32_t ti = 0u;
                    p++;
                    if (p[0] == '.' && p[1] == '.' && (p[2] == '/' || p[2] == '\\')) {
                        tmp[ti++] = 'A'; tmp[ti++] = ':';
                        p += 2;
                    }
                    while (*p != '\0' && *p != '"' && *p != '\r' && *p != '\n' && ti + 1u < sizeof(tmp)) {
                        tmp[ti++] = *p++;
                    }
                    tmp[ti] = '\0';
                    if (ti > 6u) add_share_path_sz(tmp, 0u);
                }
            }
            while (*p != '\0' && *p != '\n') p++;
            if (*p == '\n') p++;
        }
    }
}

static void load_from_wifi_ram_table(void) {
    uint32_t cnt = *(const volatile uint32_t *)(uintptr_t)ADDR_WIFI_PHOTO_CNT;
    const volatile uint8_t *base = (const volatile uint8_t *)(uintptr_t)ADDR_WIFI_PHOTO_TBL;
    if (cnt == 0u || cnt > 30000u) return;
    /* Take up to 64 newest entries from X100F's own Wi-Fi RAM index (zero FS calls!) */
    for (uint32_t i = cnt; i > 0u && g_share_count < ZQV24_MAX_SHARE_FILES; i--) {
        const volatile uint8_t *ent = base + (i - 1u) * 60u;
        char full[64];
        const char *pre = "A:\\DCIM\\100_FUJI\\";
        uint32_t fi = 0u, k = 0u, nlen = 0u;
        uint32_t sz = *(const volatile uint32_t *)(const volatile void *)(ent + 36u);
        if (ent[0] < '0' || ent[0] > 'Z') continue;
        while (pre[k]) full[fi++] = pre[k++];
        while (nlen < 15u && ent[nlen] != 0u && fi + 1u < sizeof(full)) {
            char c = (char)ent[nlen++];
            full[fi++] = c;
        }
        full[fi] = '\0';
        if (nlen >= 5u &&
            (full[fi - 3u] == 'J' || full[fi - 3u] == 'j') &&
            (full[fi - 2u] == 'P' || full[fi - 2u] == 'p') &&
            (full[fi - 1u] == 'G' || full[fi - 1u] == 'g')) {
            add_share_path_sz(full, sz);
        }
    }
}

static void refresh_share_list(void) {
    void *fh;
    int n;
    g_share_count = 0u;

    /* 1. Fujifilm Image Transfer Order: A:\MISC\AUTXFER.MRK */
    load_mrk_file("A:\\MISC\\AUTXFER.MRK");
    if (g_share_count > 0u) return;

    /* 2. Fujifilm Print Order (DPOF): A:\MISC\AUTPRINT.MRK */
    load_mrk_file("A:\\MISC\\AUTPRINT.MRK");
    if (g_share_count > 0u) return;

    /* 3. Optional manual list: A:\SHARE.TXT */
    fh = rtos_fs_open_rb("A:\\SHARE.TXT");
    if (fh) {
        n = rtos_fs_read(fh, g_mrk_buf, (uint32_t)(sizeof(g_mrk_buf) - 1u));
        rtos_fs_close(fh);
        if (n > 0) {
            const char *p = (const char *)g_mrk_buf;
            g_mrk_buf[n] = 0u;
            while (*p != '\0' && g_share_count < ZQV24_MAX_SHARE_FILES) {
                char line[64];
                uint32_t li = 0u;
                while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n') p++;
                if (*p == '\0') break;
                while (*p != '\0' && *p != '\r' && *p != '\n' && li + 1u < sizeof(line)) {
                    line[li++] = *p++;
                }
                line[li] = '\0';
                if (li > 4u) {
                    if (line[1] == ':') {
                        add_share_path_sz(line, 0u);
                    } else {
                        char full[64];
                        const char *pre = "A:\\DCIM\\100_FUJI\\";
                        uint32_t fi = 0u, k = 0u;
                        while (pre[k]) full[fi++] = pre[k++];
                        for (k = 0u; k < li && fi + 1u < sizeof(full); k++) full[fi++] = line[k];
                        full[fi] = '\0';
                        add_share_path_sz(full, 0u);
                    }
                }
            }
        }
    }
    if (g_share_count > 0u) return;

    /* 4. Zero-FS fallback: read X100F's own Wi-Fi RAM photo table if populated */
    load_from_wifi_ram_table();
}

static int req_needs_share_list(const char *req) {
    /* Only load photo list for /list.json, /img/, /dl/, /all.zip (never on / or Captive Portal) */
    if (req[0] != 'G' || req[1] != 'E' || req[2] != 'T' || req[3] != ' ') return 0;
    if (req[4] != '/') return 0;
    if (req[5] == 'l' && req[6] == 'i' && req[7] == 's' && req[8] == 't') return 1;
    if (req[5] == 'i' && req[6] == 'm' && req[7] == 'g' && req[8] == '/') return 1;
    if (req[5] == 'd' && req[6] == 'l' && req[7] == '/') return 1;
    if (req[5] == 'a' && req[6] == 'l' && req[7] == 'l' && req[8] == '.') return 1;
    return 0;
}

/* --- Treck Socket Callbacks (post lightweight IPC msg to Task 0x66) --- */

static void post_t66_msg(uint16_t msg_id) {
    x100f_ipc_msg_t msg;
    msg.msg_id = msg_id;
    msg.src_tid = 0x66u;
    msg.dst_tid = 0x66u;
    msg.size = 0u;
    msg.payload = NULL;
    os_send_msg(0x66u, &msg);
}

static void http_accept_cb(int fd, int flags) {
    (void)fd;
    if ((flags & TM_CB_ACCEPT) != 0 && !g_http_pending) {
        g_http_pending = 1u;
        post_t66_msg(ZQV24_MSG_HTTP);
    }
}

static void dns_recv_cb(int fd, int flags) {
    (void)fd;
    if ((flags & TM_CB_RECV) != 0 && !g_dns_pending) {
        g_dns_pending = 1u;
        post_t66_msg(ZQV24_MSG_DNS);
    }
}

/* --- Public RTOS Hook Entrypoints called from x100f_v24_tramp.S --- */

void zqv24_rtos_on_ap_stop(void) {
    if (g_http_listen_fd >= 0) {
        (void)tk_close(g_http_listen_fd);
        g_http_listen_fd = -1;
    }
    if (g_dns_udp_fd >= 0) {
        (void)tk_close(g_dns_udp_fd);
        g_dns_udp_fd = -1;
    }
    g_http_pending = 0u;
    g_dns_pending = 0u;
    g_share_loaded = 0u;
    g_share_count = 0u;
}

void zqv24_rtos_on_ap_start(void) {
    treck_sockaddr_in_t sa;
    int one = 1;
    uint32_t i;

    zqv24_rtos_on_ap_stop();
    for (i = 0u; i < sizeof(sa); i++) ((uint8_t *)&sa)[i] = 0u;
    sa.sin_len = 16u;
    sa.sin_family = 2u; /* AF_INET */

    /* 1. TCP Port 80 HTTP Server */
    g_http_listen_fd = tk_socket(2, 1, 0);
    if (g_http_listen_fd >= 0) {
        sa.sin_port_be = 0x5000u; /* htons(80) */
        (void)tk_setsockopt(g_http_listen_fd, 0xFFFF, 4, &one, 4);
        if (tk_bind(g_http_listen_fd, &sa, 16) >= 0 &&
            tk_listen(g_http_listen_fd, 4) >= 0 &&
            tk_blocking(g_http_listen_fd, 0) >= 0) {
            (void)tk_reg_cb(g_http_listen_fd, http_accept_cb, TM_CB_ACCEPT);
        } else {
            (void)tk_close(g_http_listen_fd);
            g_http_listen_fd = -1;
        }
    }

    /* 2. UDP Port 53 Captive Portal DNS Responder */
    g_dns_udp_fd = tk_socket(2, 2, 0);
    if (g_dns_udp_fd >= 0) {
        sa.sin_port_be = 0x3500u; /* htons(53) */
        (void)tk_setsockopt(g_dns_udp_fd, 0xFFFF, 4, &one, 4);
        if (tk_bind(g_dns_udp_fd, &sa, 16) >= 0 &&
            tk_blocking(g_dns_udp_fd, 0) >= 0) {
            (void)tk_reg_cb(g_dns_udp_fd, dns_recv_cb, TM_CB_RECV);
        } else {
            (void)tk_close(g_dns_udp_fd);
            g_dns_udp_fd = -1;
        }
    }
}

void zqv24_rtos_handle_msg(uint32_t msg_id) {
    if (msg_id == ZQV24_MSG_DNS) {
        g_dns_pending = 0u;
        if (g_dns_udp_fd < 0) return;
        for (uint32_t iter = 0u; iter < 16u; iter++) {
            treck_sockaddr_in_t peer;
            int plen = 16;
            int n = tk_recvfrom(g_dns_udp_fd, g_dns_pkt_buf, (int)sizeof(g_dns_pkt_buf), 0, &peer, &plen);
            if (n <= 0) break;
            {
                static const uint8_t ap_ip[4] = { 192u, 168u, 0u, 1u };
                uint32_t rlen = zqv24_dns_build_reply(
                    g_dns_pkt_buf, (uint32_t)n, g_dns_rsp_buf, (uint32_t)sizeof(g_dns_rsp_buf), ap_ip
                );
                if (rlen > 0u) {
                    (void)tk_sendto(g_dns_udp_fd, g_dns_rsp_buf, (int)rlen, 0, &peer, plen);
                }
            }
        }
        return;
    }

    if (msg_id == ZQV24_MSG_HTTP) {
        g_http_pending = 0u;
        if (g_http_listen_fd < 0) return;
        for (uint32_t iter = 0u; iter < 4u; iter++) {
            int cfd = tk_accept(g_http_listen_fd, NULL, NULL);
            if (cfd < 0) break;
            (void)tk_blocking(cfd, 0);
            /* Poll briefly (up to 400ms) for HTTP GET headers */
            {
                int got = 0;
                for (uint32_t w = 0u; w < 40u; w++) {
                    int r = tk_recv(cfd, g_http_req_buf + got, (int)(sizeof(g_http_req_buf) - 1u - (uint32_t)got), 0);
                    if (r > 0) {
                        got += r;
                        g_http_req_buf[got] = '\0';
                        if (got >= 4 && g_http_req_buf[got - 1] == '\n') break;
                    } else if (tk_get_err(cfd) == TM_EWOULDBLOCK) {
                        os_sleep_ms(10u);
                    } else {
                        break;
                    }
                }
                if (got > 0) {
                    if (!g_share_loaded && req_needs_share_list(g_http_req_buf)) {
                        refresh_share_list();
                        g_share_loaded = 1u;
                    }
                    zqv24_handle_http_request(
                        cfd, g_http_req_buf, (uint32_t)got,
                        g_share_files, g_share_count, &g_rtos_io
                    );
                }
            }
            (void)tk_close(cfd);
        }
    }
}
