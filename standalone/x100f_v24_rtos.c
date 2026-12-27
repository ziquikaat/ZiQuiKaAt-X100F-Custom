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
#define ADDR_SD_RW_FILE         UINT32_C(0x014D5D18)

#define ADDR_VG_SETI            UINT32_C(0x00D2ECF8)
#define ADDR_VG_GETI            UINT32_C(0x00D2EE58)
#define ADDR_VG_CLEAR           UINT32_C(0x00D2FC64)
#define ADDR_VG_WRITE_PIXELS    UINT32_C(0x00D30B54)
#define VG_SCISSORING           UINT32_C(0x1102)
#define VG_SRGB_565             UINT32_C(3) /* Khronos OpenVG 1.1: 3=sRGB_565 (4=sRGBA_5551!) */

#define ADDR_SOFTAP_CFG         UINT32_C(0x0216E618) /* { const char *ssid; uint32_t len; ... } */
#define ADDR_SOFTAP_CTX_PTR     UINT32_C(0x0227ADEC) /* *ptr + 4 = 32-byte SSID */
#define ADDR_SET212             UINT32_C(0x00BB6FFC) /* RAM-only Bank0/slot7 setter */
#define ADDR_WLAN_SET_MODE      UINT32_C(0x014A2E2C) /* (9 = Smartphone Send / Playback Wi-Fi) */
#define ADDR_UI_REQ_MODE        UINT32_C(0x0149DB30) /* (8 = UI_MODE_WIFI) */
#define ADDR_PLAY_DPOF_IPC      UINT32_C(0x01530408) /* Task 29 DPOF IPC (subcmd 0x36 = CLEAR ALL) */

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

typedef struct {
    uint16_t subcmd;
    uint16_t pad;
    void    *result_ptr;
    uint32_t seq_token;
} x100f_dpof_ipc_req_t;

/* Global state in Region C BSS */
static int g_http_listen_fd = -1;
static int g_dns_udp_fd = -1;
static volatile uint8_t g_http_pending = 0u;
static volatile uint8_t g_dns_pending = 0u;

static volatile uint8_t g_fs_tid = 0u;
static volatile int g_fs_err = 0;
static volatile int g_fs_val = 0;

volatile uint8_t g_v24_qr_ready = 0u;
volatile uint8_t g_v24_send_after_dpof = 0u;
volatile uint8_t g_v24_dpof_saved = 0u;
static volatile uint8_t g_v24_clear_dpof_on_stop = 0u;

static zqv24_share_file_t g_share_files[ZQV24_MAX_SHARE_FILES] ZQV24_BSS;
static uint32_t g_share_count = 0u;
static uint8_t g_share_loaded = 0u;
static uint32_t g_v24_dpof_clr_status ZQV24_BSS;
static char g_http_req_buf[1024] ZQV24_BSS;
static uint8_t g_dns_pkt_buf[256] ZQV24_BSS;
static uint8_t g_dns_rsp_buf[256] ZQV24_BSS;
static uint8_t g_mrk_buf[4096] ZQV24_BSS;
static uint8_t g_v24_qr_bits[ZQV24_QR_BUF_BYTES] ZQV24_BSS;
static char g_v24_ssid[36] ZQV24_BSS;
static uint16_t g_v24_qr_strip[ZQV24_CARD_W * ZQV24_CARD_BAND_H] ZQV24_BSS;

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

/* --- Async FAT32 streaming wrappers (path & fd guarded, finite timeout) --- */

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

static int valid_fs_fd(uint32_t fd) {
    return (fd >= 1u && fd < 0x0FFFFFFEu);
}

static void *rtos_fs_open_rb(const char *path) {
    uint32_t evt = 0u;
    int fd_ret;
    uint32_t fd_u;
    if (!path || path[0] != 'A' || path[1] != ':' || path[2] != '\\') return NULL;
    g_fs_tid = os_get_tid();
    g_fs_err = -1;
    g_fs_val = 0;
    os_clr_evt();
    fd_ret = ((int (*)(void (*)(int, int), const char *, uint32_t))(uintptr_t)ADDR_FS_OPEN)(
        fs_open_cb, path, 0u
    );
    os_wait_evt(ZQV24_FS_EVT_MASK, &evt, ZQV24_FS_TIMEOUT_MS);
    if (g_fs_err != 0) return NULL;
    fd_u = (g_fs_val > 0) ? (uint32_t)g_fs_val : (uint32_t)fd_ret;
    if (!valid_fs_fd(fd_u)) return NULL;
    return (void *)(uintptr_t)fd_u;
}

static int rtos_fs_read(void *handle, void *buf, uint32_t len) {
    uint32_t evt = 0u;
    uint32_t fd = (uint32_t)(uintptr_t)handle;
    if (!valid_fs_fd(fd) || !buf || len == 0u) return 0;
    dcache_clean(buf, len);
    g_fs_tid = os_get_tid();
    g_fs_err = -1;
    g_fs_val = 0;
    os_clr_evt();
    ((void (*)(void (*)(int, int), uint32_t, uint32_t, void *))(uintptr_t)ADDR_FS_READ)(
        fs_rw_cb, fd, len, buf
    );
    os_wait_evt(ZQV24_FS_EVT_MASK, &evt, ZQV24_FS_TIMEOUT_MS);
    dcache_clean(buf, len);
    if (g_fs_err != 0 || g_fs_val <= 0) return 0;
    return g_fs_val;
}

static void rtos_fs_close(void *handle) {
    uint32_t evt = 0u;
    uint32_t fd = (uint32_t)(uintptr_t)handle;
    if (!valid_fs_fd(fd)) return;
    g_fs_tid = os_get_tid();
    os_clr_evt();
    ((void (*)(void (*)(int), uint32_t, uint32_t, uint32_t))(uintptr_t)ADDR_FS_CLOSE)(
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
            if (err == TM_EWOULDBLOCK && retries < 2000u) {
                os_sleep_ms(1u);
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

/* --- Photo list loader: AUTXFER.MRK -> AUTPRINT.MRK (DPOF) -> SHARE.TXT --- */

static int name_eq(const char *a, const char *b) {
    while (*a != '\0' && *a == *b) { a++; b++; }
    return (*a == '\0' && *b == '\0');
}

static void add_share_path_sz(const char *full_path, uint32_t size) {
    uint32_t i = 0u, last_sep = 0u, ni = 0u, k;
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
    for (k = 0u; k < g_share_count; k++) {
        if (name_eq(g_share_files[k].name, dst->name)) return;
    }
    dst->size = size;
    dst->crc32 = 0u;
    dst->offset = 0u;
    dst->selected = 1u;
    g_share_count++;
}

static void load_mrk_file(const char *mrk_path) {
    void *fh = rtos_fs_open_rb(mrk_path);
    int n;
    const char *p;
    if (!fh) return;
    n = rtos_fs_read(fh, g_mrk_buf, (uint32_t)(sizeof(g_mrk_buf) - 1u));
    rtos_fs_close(fh);
    if (n <= 0) return;
    g_mrk_buf[n] = 0u;
    p = (const char *)g_mrk_buf;
    /* Scan anywhere on each line for SRC = "../DCIM/..." (handles <IMG SRC = "...">) */
    while (*p != '\0' && g_share_count < ZQV24_MAX_SHARE_FILES) {
        if (p[0] == 'S' && p[1] == 'R' && p[2] == 'C') {
            p += 3;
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
                if (ti > 6u && tmp[0] == 'A' && tmp[1] == ':') {
                    add_share_path_sz(tmp, 0u);
                }
            }
        } else {
            p++;
        }
    }
}

static void refresh_share_list(void) {
    void *fh;
    int n;
    g_share_count = 0u;

    /* 1. SEND VIA WI-FI / DPOF picker writes A:\MISC\AUTPRINT.MRK — prioritize it
     *    so a stale AUTXFER.MRK on SD can never shadow freshly selected photos. */
    load_mrk_file("A:\\MISC\\AUTPRINT.MRK");
    if (g_share_count > 0u) return;

    /* 2. Fallback: Fujifilm Image Transfer Order A:\MISC\AUTXFER.MRK */
    load_mrk_file("A:\\MISC\\AUTXFER.MRK");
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
                    if (line[0] == 'A' && line[1] == ':') {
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
}

static int req_needs_share_list(const char *req) {
    /* Only load photo list for /list.json, /thumb/, /img/, /dl/, /all.zip */
    if (req[0] != 'G' || req[1] != 'E' || req[2] != 'T' || req[3] != ' ') return 0;
    if (req[4] != '/') return 0;
    if (req[5] == 'l' && req[6] == 'i' && req[7] == 's' && req[8] == 't') return 1;
    if (req[5] == 't' && req[6] == 'h' && req[7] == 'u' && req[8] == 'm') return 1;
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

/* --- SoftAP SSID capture & QR encoding --- */

static int valid_ram_ptr(uint32_t addr) {
    return (addr >= 0x00100000u && addr < 0x3F000000u);
}

static void capture_ssid_and_encode_qr(void) {
    const volatile uint32_t *cfg = (const volatile uint32_t *)(uintptr_t)ADDR_SOFTAP_CFG;
    uint32_t ssid_addr = cfg[0];
    uint32_t ssid_len  = cfg[1];
    uint32_t out_len = 0u;
    uint32_t i;

    if (!valid_ram_ptr(ssid_addr) || ssid_len == 0u || ssid_len > 32u) {
        uint32_t ctx_addr = *(const volatile uint32_t *)(uintptr_t)ADDR_SOFTAP_CTX_PTR;
        if (valid_ram_ptr(ctx_addr)) {
            ssid_addr = ctx_addr + 4u;
            ssid_len  = *(const volatile uint32_t *)(uintptr_t)(ctx_addr + 36u);
            if (ssid_len == 0u || ssid_len > 32u) ssid_len = 32u;
        }
    }

    if (valid_ram_ptr(ssid_addr)) {
        const volatile uint8_t *s = (const volatile uint8_t *)(uintptr_t)ssid_addr;
        for (i = 0u; i < ssid_len && i < 32u; i++) {
            uint8_t c = s[i];
            if (c == 0u) break;
            if (c < 0x20u || c > 0x7Eu) {
                out_len = 0u;
                break;
            }
            g_v24_ssid[out_len++] = (char)c;
        }
    }

    if (out_len == 0u) {
        const char *fb = "FUJIFILM-X100F";
        while (fb[out_len] != '\0') {
            g_v24_ssid[out_len] = fb[out_len];
            out_len++;
        }
    }
    g_v24_ssid[out_len] = '\0';

    /* Build Wi-Fi QR payload: "WIFI:T:nopass;S:<SSID>;;" (max 50 B <= 53 B v3-L limit) */
    {
        char payload[64];
        const char *pre = "WIFI:T:nopass;S:";
        uint32_t p = 0u;
        for (i = 0u; pre[i] != '\0'; i++) payload[p++] = pre[i];
        for (i = 0u; i < out_len && p + 3u < sizeof(payload); i++) payload[p++] = g_v24_ssid[i];
        payload[p++] = ';';
        payload[p++] = ';';
        payload[p] = '\0';
        if (zqv24_qr_encode_v3(payload, g_v24_qr_bits)) {
            __asm__ volatile ("dmb" ::: "memory");
            g_v24_qr_ready = 1u;
        } else {
            g_v24_qr_ready = 0u;
        }
    }
}

/* --- OpenVG LCD/EVF Overlay (called on UI render thread before vgFinish) --- */

#define ADDR_PLAY_STATE UINT32_C(0x01B560CE) /* uint16_t: 14 == DPOF picker active */

static void osd_draw_full_bar(
    uint32_t surf_w,
    uint32_t surf_h,
    uint32_t bar_y_top,
    uint32_t bar_h,
    int accent_bottom,
    const char *title,
    uint32_t title_scale,
    uint16_t title_color,
    const char *subtitle
) {
    typedef void (*vg_write_fn)(const void *, int, uint32_t, int, int, int, int);
    uint32_t center_x = (surf_w > ZQV24_CARD_W) ? ((surf_w - ZQV24_CARD_W) / 2u) : 0u;
    uint32_t y;

    for (y = 0u; y < bar_h; y += ZQV24_CARD_BAND_H) {
        uint32_t bh = bar_h - y;
        int vg_dy;
        uint32_t x;
        if (bh > ZQV24_CARD_BAND_H) bh = ZQV24_CARD_BAND_H;
        vg_dy = (int)(surf_h - (bar_y_top + y + bh));

        /* 1. Fill left & right wings with plain dark slate + accent edge */
        if (center_x > 0u) {
            zqv24_bar_render_band_rgb565(
                NULL, 1u, 0xFFFFu, NULL, bar_h, accent_bottom, y, bh, 1, g_v24_qr_strip
            );
            for (x = 0u; x < center_x; x += ZQV24_CARD_W) {
                uint32_t w = center_x - x;
                if (w > ZQV24_CARD_W) w = ZQV24_CARD_W;
                ((vg_write_fn)(uintptr_t)ADDR_VG_WRITE_PIXELS)(
                    g_v24_qr_strip, (int)(ZQV24_CARD_W * 2u), VG_SRGB_565,
                    (int)x, vg_dy, (int)w, (int)bh
                );
            }
            for (x = center_x + ZQV24_CARD_W; x < surf_w; x += ZQV24_CARD_W) {
                uint32_t w = surf_w - x;
                if (w > ZQV24_CARD_W) w = ZQV24_CARD_W;
                ((vg_write_fn)(uintptr_t)ADDR_VG_WRITE_PIXELS)(
                    g_v24_qr_strip, (int)(ZQV24_CARD_W * 2u), VG_SRGB_565,
                    (int)x, vg_dy, (int)w, (int)bh
                );
            }
        }

        /* 2. Draw centered 320px title/guide strip */
        zqv24_bar_render_band_rgb565(
            title, title_scale, title_color, subtitle, bar_h, accent_bottom, y, bh, 1, g_v24_qr_strip
        );
        ((vg_write_fn)(uintptr_t)ADDR_VG_WRITE_PIXELS)(
            g_v24_qr_strip, (int)(ZQV24_CARD_W * 2u), VG_SRGB_565,
            (int)center_x, vg_dy, (int)ZQV24_CARD_W, (int)bh
        );
    }
}

void zqv24_osd_draw_qr(uint32_t surf_w, uint32_t surf_h) {
    int saved_scissor;
    uint32_t dx, dy_top, y;
    uint8_t qr_on = g_v24_qr_ready;
    uint8_t picker_on = (uint8_t)(
        !qr_on && g_v24_send_after_dpof &&
        (*(const volatile uint16_t *)(uintptr_t)ADDR_PLAY_STATE == 14u)
    );
    typedef int  (*vg_geti_fn)(uint32_t);
    typedef void (*vg_seti_fn)(uint32_t, int);
    typedef void (*vg_clear_fn)(int, int, int, int);
    typedef void (*vg_write_fn)(const void *, int, uint32_t, int, int, int, int);

    if (!qr_on && !picker_on) return;
    if (surf_w < ZQV24_CARD_W || surf_h < ZQV24_CARD_H) return;

    saved_scissor = ((vg_geti_fn)(uintptr_t)ADDR_VG_GETI)(VG_SCISSORING);
    if (saved_scissor) {
        ((vg_seti_fn)(uintptr_t)ADDR_VG_SETI)(VG_SCISSORING, 0);
    }

    if (picker_on) {
        /* Cover exact stock "PRINT ORDER (DPOF)" header bar (y=34..82, 48px tall)
         * with opaque VG_sRGB_565 dark slate; leave stock bottom "< > FRAME  OK SET" clean. */
        osd_draw_full_bar(
            surf_w, surf_h, 34u, 48u, 1,
            "SEND VIA WI-FI", 2u, 0xFFFFu, "[UP] SELECT PHOTO   [OK] START WI-FI"
        );
    } else {
        uint32_t total_w = ZQV24_PANEL_W * 2u + ZQV24_PANEL_GAP;
        uint32_t left_x, right_x;
        int split_ok = (surf_w >= total_w);

        /* Wipe stock "WIRELESS COMMUNICATION / START UP / HELP" clutter completely */
        ((vg_clear_fn)(uintptr_t)ADDR_VG_CLEAR)(0, 0, (int)surf_w, (int)surf_h);

        /* Clean full-width top header */
        osd_draw_full_bar(
            surf_w, surf_h, 0u, 44u, 1,
            "SEND VIA WI-FI", 2u, 0x3DFBu, NULL
        );

        dy_top = (surf_h > 44u + ZQV24_PANEL_H)
            ? (44u + (surf_h - 44u - ZQV24_PANEL_H) / 2u)
            : 44u;
        left_x = split_ok
            ? ((surf_w - total_w) / 2u)
            : ((surf_w > ZQV24_PANEL_W) ? ((surf_w - ZQV24_PANEL_W) / 2u) : 0u);
        right_x = left_x + ZQV24_PANEL_W + ZQV24_PANEL_GAP;

        for (y = 0u; y < ZQV24_PANEL_H; y += ZQV24_CARD_BAND_H) {
            uint32_t bh = ZQV24_PANEL_H - y;
            int vg_dy;
            if (bh > ZQV24_CARD_BAND_H) bh = ZQV24_CARD_BAND_H;
            vg_dy = (int)(surf_h - (dy_top + y + bh));

            /* Left half: giant 300x300 QR panel (232x232 QR @ 8px/module + 32px quiet zone) */
            zqv24_qr_render_band_rgb565(
                g_v24_qr_bits, y, bh, 1 /* OpenVG bottom-up */, g_v24_qr_strip
            );
            ((vg_write_fn)(uintptr_t)ADDR_VG_WRITE_PIXELS)(
                g_v24_qr_strip,
                (int)(ZQV24_PANEL_W * 2u),
                VG_SRGB_565,
                (int)left_x,
                vg_dy,
                (int)ZQV24_PANEL_W,
                (int)bh
            );

            /* Right half: 300x300 instructions panel (SSID, 192.168.0.1 @ 3x, [BACK] STOP WI-FI) */
            if (split_ok) {
                zqv24_info_render_band_rgb565(
                    g_v24_ssid, y, bh, 1 /* OpenVG bottom-up */, g_v24_qr_strip
                );
                ((vg_write_fn)(uintptr_t)ADDR_VG_WRITE_PIXELS)(
                    g_v24_qr_strip,
                    (int)(ZQV24_PANEL_W * 2u),
                    VG_SRGB_565,
                    (int)right_x,
                    vg_dy,
                    (int)ZQV24_PANEL_W,
                    (int)bh
                );
            }
        }
        (void)dx;
    }

    if (saved_scissor) {
        ((vg_seti_fn)(uintptr_t)ADDR_VG_SETI)(VG_SCISSORING, saved_scissor);
    }
}

/* --- Playback -> MENU/OK -> SEND VIA WI-FI -> DPOF Picker -> Auto Wi-Fi --- */

static void send_dpof_clear_ipc(void) {
    x100f_dpof_ipc_req_t req;
    req.subcmd = 0x0036u; /* DPOF_CLEAR: wipes in-RAM DPOF list + A:\MISC\AUTPRINT.MRK */
    req.pad = 0u;
    req.result_ptr = &g_v24_dpof_clr_status;
    req.seq_token = 0u;   /* invalid UI seq token -> reply 0x4142 ignored silently by UI task */
    ((void (*)(const x100f_dpof_ipc_req_t *))(uintptr_t)ADDR_PLAY_DPOF_IPC)(&req);
}

void zqv24_clear_send_after_dpof(void) {
    g_v24_send_after_dpof = 0u;
    g_v24_dpof_saved = 0u;
    g_v24_clear_dpof_on_stop = 0u;
}

void zqv24_on_send_via_wifi_selected(void) {
    typedef uint32_t (*set212_fn)(uint32_t, uint32_t, uint32_t, uint32_t);
    g_v24_send_after_dpof = 1u;
    g_v24_dpof_saved = 0u;
    g_v24_clear_dpof_on_stop = 0u;
    /* Clear any leftover selection in Task 29 FIFO before DPOF_SET_START (0x4B) runs */
    send_dpof_clear_ipc();
    /* Select DPOF WITHOUT DATE (1) in working RAM only (0 NVRAM writes) */
    (void)((set212_fn)(uintptr_t)ADDR_SET212)(0x0375u, 1u, 0u, 7u);
}

void zqv24_on_dpof_saved(void) {
    if (g_v24_send_after_dpof) {
        g_v24_dpof_saved = 1u;
    }
}

uint32_t zqv24_on_dpof_exit(void) {
    typedef void (*mode_fn)(int);
    uint8_t launch = (uint8_t)(g_v24_send_after_dpof && g_v24_dpof_saved);
    g_v24_send_after_dpof = 0u;
    g_v24_dpof_saved = 0u;
    if (launch) {
        g_v24_clear_dpof_on_stop = 1u;
        ((mode_fn)(uintptr_t)ADDR_WLAN_SET_MODE)(9);
        ((mode_fn)(uintptr_t)ADDR_UI_REQ_MODE)(8);
        return 1u;
    }
    return 0u;
}

/* --- Public RTOS Hook Entrypoints called from x100f_v24_tramp.S --- */

static void rtos_close_sockets(void) {
    g_v24_qr_ready = 0u;
    g_v24_send_after_dpof = 0u;
    g_v24_dpof_saved = 0u;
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

void zqv24_rtos_on_ap_stop(void) {
    rtos_close_sockets();
    if (g_v24_clear_dpof_on_stop) {
        g_v24_clear_dpof_on_stop = 0u;
        send_dpof_clear_ipc();
    }
}

void zqv24_rtos_on_ap_start(void) {
    treck_sockaddr_in_t sa;
    int one = 1;
    uint32_t i;

    rtos_close_sockets();
    capture_ssid_and_encode_qr();
    for (i = 0u; i < sizeof(sa); i++) ((uint8_t *)&sa)[i] = 0u;
    sa.sin_len = 16u;
    sa.sin_family = 2u; /* AF_INET */

    /* 1. TCP Port 80 HTTP Server (UDP :53 paused; LCD QR + http://192.168.0.1 shown instead) */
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
        for (uint32_t iter = 0u; iter < 8u; iter++) {
            int cfd = tk_accept(g_http_listen_fd, NULL, NULL);
            int sndbuf = 65536;
            int nodelay = 1;
            if (cfd < 0) break;
            (void)tk_blocking(cfd, 0);
            (void)tk_setsockopt(cfd, 0xFFFF, 0x1001, &sndbuf, 4); /* SO_SNDBUF = 64 KB */
            (void)tk_setsockopt(cfd, 6, 1, &nodelay, 4);          /* TCP_NODELAY = 1 */
            /* Poll briefly (up to 400ms) for HTTP GET headers */
            {
                int got = 0;
                for (uint32_t w = 0u; w < 200u; w++) {
                    int r = tk_recv(cfd, g_http_req_buf + got, (int)(sizeof(g_http_req_buf) - 1u - (uint32_t)got), 0);
                    if (r > 0) {
                        got += r;
                        g_http_req_buf[got] = '\0';
                        if (got >= 4 && g_http_req_buf[got - 1] == '\n') break;
                    } else if (tk_get_err(cfd) == TM_EWOULDBLOCK) {
                        os_sleep_ms(2u);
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
