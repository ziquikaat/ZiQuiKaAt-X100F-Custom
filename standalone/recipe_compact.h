#ifndef ZQ_RECIPE_COMPACT_H
#define ZQ_RECIPE_COMPACT_H
#include "recipe_core.h"

/* Read-only, exact random access to a stable media snapshot. The owner
 * acquires a lease before open and retains it until picker close. check()
 * must reject media replacement, revocation, or mutation, even if the same
 * generation is presented. No camera implementation exists yet.
 * size returns 0 present, 1 absent, negative error; read returns 0 only
 * after copying exactly n bytes. Never writes or acquires a lease itself. */
typedef struct {
    void *context;
    int (*check)(void *);
    int (*size)(void *,unsigned,size_t *);
    int (*read)(void *,unsigned,size_t,uint8_t *,size_t);
} zq_read_view;
typedef struct {
    const zq_read_view *source;
    uint32_t fingerprint[256];
    uint8_t index[256]; /* one-based encoded record index */
    uint32_t generation;
    unsigned count,slot,valid;
} zq_compact;
/* Open validates both slots without a second stack catalog: slot 1 is
 * summary-validated and, only if chosen, rescanned into the caller catalog
 * with exact identity/generation/count/desired/CRC match required. A changed
 * chosen snapshot or lost lease rejects the open (catalog cleared, no
 * fallback). Extra IO is at most one complete pack (255 records). */
int zq_compact_open(zq_compact *,const zq_read_view *);
/* out must be writable for ZQ_RECORD bytes and must not alias the catalog,
 * source/provider buffers, or anything a provider callback may mutate.
 * On non-OK, a valid out buffer is left unchanged: bytes are staged locally
 * and published only after full record/fingerprint validation and a final
 * lease check. CRC/fingerprint agreement is consistency, not authenticity;
 * the lease check cannot prove live native isolation or concurrency safety.
 * Malformed pointers remain outside this contract. */
int zq_compact_record(const zq_compact *,uint8_t,uint8_t [ZQ_RECORD]);
#endif
