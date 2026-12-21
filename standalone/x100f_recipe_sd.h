#ifndef ZQ_X100F_SD_VIEW_H
#define ZQ_X100F_SD_VIEW_H
#include "recipe_compact.h"

/* Read-only Recipe Library bridge for a future independently qualified
 * X100F 2.12 native file-task port. NOT a stock ABI struct or a firmware
 * address binding. All entry points below are serialized on ONE worker
 * task; never call from the shooting UI or a completion interrupt.
 *
 * A live port must own an exclusive stable read lease and independently
 * synchronize publication/acquire of the completion + buffer. It alone
 * maps slot 0/1 to the approved recipe files, performs bounded stat or
 * exact positioned read using a private handle, and handles stock async
 * callbacks. No use of shared stock resource-loader completion globals.
 */
enum zqsd_op { ZQSD_SIZE=1, ZQSD_READ=2 };
enum zqsd_submit { ZQSD_ACCEPTED=0, ZQSD_NOT_QUEUED=1, ZQSD_SUBMIT_UNCERTAIN=-1 };
enum zqsd_poll { ZQSD_PENDING=0, ZQSD_TERMINAL=1, ZQSD_POLL_UNCERTAIN=-1 };
enum zqsd_completion { ZQSD_OK=0, ZQSD_ABSENT=1, ZQSD_IO_ERROR=2 };
enum zqsd_state { ZQSD_FRESH=0, ZQSD_IDLE=1, ZQSD_IN_FLIGHT=2,
                  ZQSD_QUARANTINED=3, ZQSD_RETIRED=4 };

typedef struct {
    uint32_t epoch,sequence,op,slot,offset,length;
    uint8_t data[ZQ_RECORD];
} zqsd_request;

typedef struct {
    uint32_t epoch,sequence,op,slot,result,bytes;
} zqsd_receipt;

typedef struct {
    void *context;
    /* 0 means exact unchanged media/lease and authorized worker context. */
    int (*check_lease)(void *,uint32_t);
    /* Accepted/uncertain: request may remain owned by port/stock; only
     * matching TERMINAL relinquishes all references. NOT_QUEUED guarantees
     * no future callback or access. Only data[] may be written by port. */
    int (*submit)(void *,zqsd_request *);
    /* Nonblocking. TERMINAL must be synchronized and prove ALL callback/
     * worker accesses to this request have ended. Fill every receipt field;
     * UINT32_MAX is reserved as an invalid byte count. Never fabricate receipt. */
    int (*poll)(void *,const zqsd_request *,zqsd_receipt *);
    uint32_t (*ticks_ms)(void *);
    /* Bounded nonblocking worker cooperation, not synchronous stock wait. */
    void (*cooperate)(void *);
} zqsd_port;

typedef struct {
    zq_read_view view;
    zqsd_port port;
    zqsd_request request;
    uint32_t epoch,next_sequence,timeout_ms,poll_limit,state;
    uint32_t expected_op,expected_slot,expected_offset,expected_length;
} zqsd_view;

/* Initialize ONLY a fresh zero-initialized, stable-address object.
 * A quarantined object (including its port context and request buffer)
 * MUST outlive late callbacks; never clear/reinitialize it. */
int zqsd_init(zqsd_view *,const zqsd_port *,uint32_t epoch,
              uint32_t timeout_ms,uint32_t poll_limit);
/* Returns the existing catalog ABI only for a qualified idle lease. */
const zq_read_view *zqsd_read_view(zqsd_view *);
/* One nonblocking attempt after uncertain/timed-out submission. A verified
 * terminal receipt retires the object; it never resumes the failed lease.
 * Does not abort, retry, close the native handle or invoke camera APIs. */
int zqsd_drain(zqsd_view *);
#endif
