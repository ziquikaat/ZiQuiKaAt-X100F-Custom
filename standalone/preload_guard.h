#ifndef ZQ_PRELOAD_GUARD_H
#define ZQ_PRELOAD_GUARD_H
#include <stdint.h>

/* Original research-only contract. No camera API, no firmware address,
 * no cache operation, no device I/O and no boot/handoff function.
 * The adapter must implement an independently qualified, exclusive lease.\n * Two observations must agree; repeated fabricated receipts are not proof.
 * Every mutating callback must atomically reject a stale owner/lease.
 * MODEL_READY only denotes successful receipts from a test adapter. */
#define ZQPG_ABI 1u
enum { ZQPG_OK=0u, ZQPG_REJECTED=1u, ZQPG_UNKNOWN=2u };
enum { ZQPG_REFUSED=1u, ZQPG_UNCERTAIN=2u, ZQPG_RESTORED=3u, ZQPG_MODEL_READY=4u };
enum { ZQPG_BAD_ADAPTER=1u, ZQPG_INITIAL=2u, ZQPG_SET_REJECT=3u, ZQPG_SET_UNKNOWN=4u,
       ZQPG_OBSERVE_LOST=5u, ZQPG_AFFINITY_MISMATCH=6u, ZQPG_CACHE_REJECT=7u,
       ZQPG_CACHE_UNKNOWN=8u, ZQPG_CACHE_OWNER=9u, ZQPG_CACHE_PROOF=10u,
       ZQPG_RESTORE_UNKNOWN=11u, ZQPG_RESTORE_READBACK=12u, ZQPG_MODEL_COMPLETE=13u };
typedef struct { uint32_t owner, lease, mask, core, controllable; } zqpg_state;
typedef struct { uint32_t owner, lease, core, barriers_verified; } zqpg_cache_receipt;
typedef struct {
    uint32_t abi, bytes;
    void *ctx;
    uint32_t (*observe)(void *,zqpg_state *);
    uint32_t (*set_mask)(void *,uint32_t owner,uint32_t lease,uint32_t mask);
    uint32_t (*publish_cache)(void *,uint32_t owner,uint32_t lease,uint32_t core,zqpg_cache_receipt *);
} zqpg_adapter;
typedef struct {
    uint32_t result,reason,original_mask_restored,modeled_publication_complete,actual_handoff_permitted;
} zqpg_outcome;
/* Caller supplies disjoint, valid objects and serialized access. The context
 * must not alias either. The guard snapshots the adapter call table once.
 * A missing/unknown completion is a terminal outcome, never a retry. */
#if defined(_WIN32) && defined(ZQPG_HOST_EXPORT)
__declspec(dllexport)
#endif
uint32_t zqpg_run(const zqpg_adapter *adapter,zqpg_outcome *out);
#endif
