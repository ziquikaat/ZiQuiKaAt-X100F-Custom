#ifndef ZQ_X100F_RAM_VIEW_H
#define ZQ_X100F_RAM_VIEW_H
#include "recipe_compact.h"

/* Boot-loaded, immutable, single-pack source for the existing Recipe Library.
 * NOT a native boot entry or proof of a camera RAM reservation. The boot owner
 * must independently verify and pin the exact pack range for the whole session,
 * with no writers or DMA aliases; its nonblocking check must verify the same
 * range and boot epoch. Even on failed/revoked checks, bytes and view must stay
 * mapped until this serialized caller returns. All operations on ONE task.
 * No runtime SD, native handles, retries, writes to the pack or persistent IO. */
typedef int (*zqram_pin_check)(void *,const uint8_t *,size_t,uint32_t);
enum zqram_state { ZQRAM_FRESH=0,ZQRAM_READY=1,ZQRAM_RETIRED=2 };
typedef struct {
    zq_read_view view;
    const uint8_t *pack;
    size_t length;
    void *owner;
    zqram_pin_check pinned;
    uint32_t boot_epoch;
    unsigned state;
    uint8_t header[ZQ_HEADER];
} zqram_view;

/* Fresh zero-initialized stable object only. A failed validation or revoked
 * initialized object is retired; never rearm/reuse within this boot session.
 * Uses the existing ZQF validator. Slot 0 is the single pack, slot 1 absent. */
int zqram_init(zqram_view *,const uint8_t *,size_t,uint32_t,void *,zqram_pin_check);
const zq_read_view *zqram_read_view(zqram_view *);
void zqram_revoke(zqram_view *);
#endif
