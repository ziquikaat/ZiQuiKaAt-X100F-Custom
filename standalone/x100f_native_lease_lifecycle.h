#ifndef ZQ_X100F_NATIVE_LEASE_LIFECYCLE_H
#define ZQ_X100F_NATIVE_LEASE_LIFECYCLE_H

/* Private pure lifecycle decisions for the exact 2.12 native scene
 * candidate. No stock access, addresses or callbacks live here; the
 * caller performs the lease check and passes only its outcome.
 *
 * An initialized session that observes an unavailable/rejected
 * exclusive lease is retired irreversibly: a later check returning
 * success must never re-admit the same session, and restoring a flag
 * is not recovery. Fresh/uninitialized storage is rejected without
 * retiring it, so a later legitimate bind is not poisoned.
 */
static inline int zqx100f_lease_observe(unsigned initialized,
                                        unsigned *retired,int lease_ok){
    if(!initialized||!retired||*retired)return 0;
    if(!lease_ok){*retired=1;return 0;}
    return 1;
}

/* Snapshot verification distinguishes an observation failure
 * (incomplete, invalid or digest-inconsistent snapshot, including a
 * lease loss inside the raw-read path) from a complete valid snapshot
 * whose values merely differ. Only the latter may enter compensation,
 * and only under the caller's exact attempted-prefix, protected
 * digest, current-owner and admission checks. */
enum {
    ZQX100F_SNAPSHOT_OBSERVATION_FAILURE=-1,
    ZQX100F_SNAPSHOT_MATCH=0,
    ZQX100F_SNAPSHOT_VALID_MISMATCH=1
};
static inline int zqx100f_snapshot_classify(int observation_ok,
                                            int values_match){
    if(!observation_ok)return ZQX100F_SNAPSHOT_OBSERVATION_FAILURE;
    return values_match?ZQX100F_SNAPSHOT_MATCH
                       :ZQX100F_SNAPSHOT_VALID_MISMATCH;
}
static inline int zqx100f_compensation_allowed(int classification){
    return classification==ZQX100F_SNAPSHOT_VALID_MISMATCH;
}
#endif
