/* Host-only regression tests for compact recipe open/read publication.
 *
 * Documented standalone command (from the project root):
 *   python -B standalone/run_recipe_compact_regression_host_test.py --zig <path-to-zig>
 *
 * The fixtures are synthetic and original to this test. They encode the
 * expected two-slot decision rules directly, rather than comparing against
 * another implementation or any bridge/checkpoint artifact.
 */
#include "recipe_compact.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint8_t pack_a[ZQ_CAP], pack_b[ZQ_CAP], pack_c[ZQ_CAP], pack_d[ZQ_CAP];
/* Genuinely sized for the oversize presentation: reported length
 * ZQ_CAP + 1 is backed by ZQ_CAP + 1 initialized bytes. */
static uint8_t pack_oversize[ZQ_CAP + 1];
static unsigned checks;

typedef struct {
    zq_read_view view; /* catalog retains this pointer; provider outlives it */
    const uint8_t *data[2];
    size_t len[2];      /* size reported to production */
    size_t capacity[2]; /* actual initialized backing bytes */
    int absent[2];
    int size_error[2];
    int read_error[2];
    int lease_revoked;
    unsigned reads;
    unsigned slot_reads[2];
    unsigned size_calls[2];
    size_t bytes;
    size_t slot_bytes[2];

    /* Deterministic phase hooks for chosen-slot rescan tests. Read/size
     * numbers are one-based within the named slot. */
    unsigned mutate_slot;
    unsigned mutate_on_read;
    const uint8_t *mutate_data;
    size_t mutate_len;
    unsigned lose_slot;
    unsigned lose_on_size_call;
    unsigned revoke_slot;
    unsigned revoke_on_read;

    /* Record-publication hooks: 1 = partial copy then error,
     * 2 = lease fails only at the final post-validation check. */
    int record_mode;
    int final_lease_armed;
    unsigned checks_after_arm;
} Provider;

static int provider_check(void *ctx)
{
    Provider *p = (Provider *)ctx;
    if (p->final_lease_armed) {
        p->checks_after_arm++;
        /* The first check after arming is read_exact's post-read check;
         * the second is zq_compact_record's final lease check. */
        return p->checks_after_arm >= 2 ? -1 : 0;
    }
    return p->lease_revoked ? -1 : 0;
}

static int provider_size(void *ctx, unsigned slot, size_t *n)
{
    Provider *p = (Provider *)ctx;
    assert(slot < 2);
    p->size_calls[slot]++;
    if (p->lose_on_size_call && slot == p->lose_slot &&
        p->size_calls[slot] == p->lose_on_size_call)
        p->absent[slot] = 1;
    if (p->absent[slot])
        return 1;
    if (p->size_error[slot])
        return -1;
    *n = p->len[slot];
    return 0;
}

static int provider_read(void *ctx, unsigned slot, size_t off,
                         uint8_t *out, size_t n)
{
    Provider *p = (Provider *)ctx;
    assert(slot < 2);
    p->reads++;
    p->slot_reads[slot]++;
    p->bytes += n;
    p->slot_bytes[slot] += n;

    if (p->mutate_on_read && slot == p->mutate_slot &&
        p->slot_reads[slot] == p->mutate_on_read) {
        p->data[slot] = p->mutate_data;
        p->len[slot] = p->mutate_len;
        p->capacity[slot] = p->mutate_len;
    }
    if (p->absent[slot] || p->read_error[slot])
        return -1;
    /* Bound by both the reported size and the actual backing capacity,
     * so an adversarial reported size can never make this fixture read
     * out of bounds even if production regresses and attempts the read. */
    if (off > p->len[slot] || n > p->len[slot] - off)
        return -1;
    if (off > p->capacity[slot] || n > p->capacity[slot] - off)
        return -1;
    if (p->record_mode == 1 && n == ZQ_RECORD && off >= ZQ_HEADER) {
        memcpy(out, p->data[slot] + off, 10);
        return -1;
    }
    memcpy(out, p->data[slot] + off, n);
    if (p->revoke_on_read && slot == p->revoke_slot &&
        p->slot_reads[slot] == p->revoke_on_read)
        p->lease_revoked = 1;
    if (p->record_mode == 2 && n == ZQ_RECORD && off >= ZQ_HEADER) {
        p->final_lease_armed = 1;
        p->checks_after_arm = 0;
    }
    return 0;
}

static void put32(uint8_t *p, uint32_t x)
{
    unsigned i;
    for (i = 0; i < 4; i++)
        p[i] = (uint8_t)(x >> (8 * i));
}

static uint32_t crc_update(uint32_t c, const uint8_t *p, size_t n)
{
    size_t i;
    unsigned j;
    for (i = 0; i < n; i++) {
        c ^= p[i];
        for (j = 0; j < 8; j++)
            c = (c >> 1) ^ ((c & 1) ? UINT32_C(0xedb88320) : 0);
    }
    return c;
}

/* Seal even semantically malformed fixtures so each rejection below is
 * isolated to the named defect, not an incidental stale CRC. */
static void seal_raw(uint8_t *buf, size_t len)
{
    uint32_t crc = crc_update(UINT32_MAX, buf, 12);
    if (len > ZQ_HEADER)
        crc = crc_update(crc, buf + ZQ_HEADER, len - ZQ_HEADER);
    put32(buf + 12, ~crc);
}

static void make_record(uint8_t *r, unsigned id, unsigned seed)
{
    int name_len;
    memset(r, 0, ZQ_RECORD);
    r[0] = (uint8_t)id;
    r[1] = 0; /* film */
    r[2] = 0; /* white-balance mode */
    r[3] = 0; /* dynamic range */
    r[4] = 0; /* grain */
    r[5] = r[6] = r[7] = r[8] = r[9] = 8; /* neutral encoded tones */
    r[10] = r[11] = ZQ_WB_BIAS;
    name_len = snprintf((char *)r + 15, 81, "Recipe %u-%u", id, seed);
    assert(name_len > 0 && name_len <= 80);
    r[14] = (uint8_t)name_len;
}

static size_t make_pack(uint8_t *buf, uint32_t generation,
                        const unsigned *ids, unsigned count,
                        unsigned desired, unsigned seed)
{
    unsigned i;
    size_t len = ZQ_HEADER + (size_t)count * ZQ_RECORD;
    memset(buf, 0, len);
    memcpy(buf, ZQ_MAGIC, 4);
    put32(buf + 4, generation);
    buf[8] = (uint8_t)count;
    buf[9] = (uint8_t)(count >> 8);
    buf[10] = (uint8_t)desired;
    for (i = 0; i < count; i++)
        make_record(buf + ZQ_HEADER + (size_t)i * ZQ_RECORD, ids[i], seed);
    seal_raw(buf, len);
    return len;
}

static size_t make_range_pack(uint8_t *buf, uint32_t generation,
                              unsigned count, unsigned seed)
{
    unsigned ids[ZQ_LIMIT];
    unsigned i;
    for (i = 0; i < count; i++)
        ids[i] = i + 1;
    return make_pack(buf, generation, ids, count, count, seed);
}

static void provider_init(Provider *p)
{
    memset(p, 0, sizeof *p);
    p->absent[0] = p->absent[1] = 1;
}

static void set_slot(Provider *p, unsigned slot,
                     const uint8_t *data, size_t len)
{
    p->data[slot] = data;
    p->len[slot] = len;
    p->capacity[slot] = len;
    p->absent[slot] = 0;
}

/* Report a size distinct from the backing capacity. The capacity must
 * still cover every byte the fixture may be asked to copy. */
static void set_slot_reported(Provider *p, unsigned slot,
                              const uint8_t *data, size_t capacity,
                              size_t reported_len)
{
    p->data[slot] = data;
    p->len[slot] = reported_len;
    p->capacity[slot] = capacity;
    p->absent[slot] = 0;
}

static void assert_cleared(const zq_compact *catalog)
{
    unsigned i;
    assert(!catalog->valid);
    assert(!catalog->source);
    assert(!catalog->generation);
    assert(!catalog->count);
    assert(!catalog->slot);
    for (i = 0; i < 256; i++) {
        assert(!catalog->index[i]);
        assert(!catalog->fingerprint[i]);
    }
}

static int open_provider(Provider *p, zq_compact *catalog)
{
    p->view.context = p;
    p->view.check = provider_check;
    p->view.size = provider_size;
    p->view.read = provider_read;
    memset(catalog, 0xa5, sizeof *catalog);
    return zq_compact_open(catalog, &p->view);
}

static void expect_open(Provider *p, int expected, unsigned expected_slot)
{
    zq_compact catalog;
    int rc = open_provider(p, &catalog);
    assert(rc == expected);
    checks++;
    if (expected == ZQ_OK) {
        assert(catalog.valid);
        assert(catalog.slot == expected_slot);
    } else {
        assert_cleared(&catalog);
    }
}

static void test_selection_and_precedence(void)
{
    static const unsigned sparse[] = {31, 32, 255};
    static const unsigned two[] = {1, 2};
    static const unsigned duplicate[] = {1, 1};
    Provider p;
    size_t len_a, len_b, len_c;
    zq_compact catalog;
    uint8_t out[ZQ_RECORD];

    /* Absence and one valid slot in either position. */
    provider_init(&p);
    expect_open(&p, ZQ_EMPTY, 0);

    len_a = make_pack(pack_a, 7, sparse, 3, 255, 1);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    expect_open(&p, ZQ_OK, 0);

    provider_init(&p);
    set_slot(&p, 1, pack_a, len_a);
    assert(open_provider(&p, &catalog) == ZQ_OK);
    checks++;
    assert(catalog.slot == 1 && catalog.count == 3);
    assert(zq_compact_record(&catalog, 31, out) == ZQ_OK && out[0] == 31);
    assert(zq_compact_record(&catalog, 32, out) == ZQ_OK && out[0] == 32);
    assert(zq_compact_record(&catalog, 255, out) == ZQ_OK && out[0] == 255);
    checks += 3;

    /* Generation selection, including the maximum generation, both orders. */
    len_a = make_pack(pack_a, UINT32_MAX, two, 2, 2, 1);
    len_b = make_pack(pack_b, UINT32_MAX - 1, two, 2, 2, 1);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_b);
    expect_open(&p, ZQ_OK, 0);
    provider_init(&p);
    set_slot(&p, 0, pack_b, len_b);
    set_slot(&p, 1, pack_a, len_a);
    expect_open(&p, ZQ_OK, 1);

    /* Equal generation: identical is accepted from slot 0; any divergence
     * in bytes, count, or desired ID is a conflict. */
    len_a = make_pack(pack_a, 9, two, 2, 1, 1);
    memcpy(pack_b, pack_a, len_a);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_a);
    expect_open(&p, ZQ_OK, 0);

    len_b = make_pack(pack_b, 9, two, 2, 1, 2);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_b);
    expect_open(&p, ZQ_CONFLICT, 0);

    len_b = make_pack(pack_b, 9, two, 1, 1, 1);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_b);
    expect_open(&p, ZQ_CONFLICT, 0);

    len_b = make_pack(pack_b, 9, two, 2, 2, 1);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_b);
    expect_open(&p, ZQ_CONFLICT, 0);

    /* Incompatible dominates a valid or invalid peer in either order. */
    len_a = make_pack(pack_a, 3, two, 2, 1, 1);
    memcpy(pack_b, pack_a, len_a);
    pack_b[3] = '1'; /* ZQF1 under the ZQF2 host profile */
    seal_raw(pack_b, len_a);
    provider_init(&p);
    set_slot(&p, 0, pack_b, len_a);
    set_slot(&p, 1, pack_a, len_a);
    expect_open(&p, ZQ_INCOMPATIBLE, 0);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_a);
    expect_open(&p, ZQ_INCOMPATIBLE, 0);

    /* Incompatible also dominates an invalid peer (duplicate ID with a
     * valid CRC, so only the semantic defect is present) in either order. */
    len_c = make_pack(pack_c, 3, duplicate, 2, 1, 1);
    provider_init(&p);
    set_slot(&p, 0, pack_b, len_a);
    set_slot(&p, 1, pack_c, len_c);
    expect_open(&p, ZQ_INCOMPATIBLE, 0);
    provider_init(&p);
    set_slot(&p, 0, pack_c, len_c);
    set_slot(&p, 1, pack_b, len_a);
    expect_open(&p, ZQ_INCOMPATIBLE, 0);

    /* IO also dominates an invalid peer in either order. */
    provider_init(&p);
    set_slot(&p, 0, pack_c, len_c);
    set_slot(&p, 1, pack_a, len_a);
    p.size_error[1] = 1;
    expect_open(&p, ZQ_IO, 0);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_c, len_c);
    p.size_error[0] = 1;
    expect_open(&p, ZQ_IO, 0);

    /* IO dominates valid and incompatible peers in either order. */
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    set_slot(&p, 1, pack_b, len_a);
    p.size_error[0] = 1;
    expect_open(&p, ZQ_IO, 0);
    provider_init(&p);
    set_slot(&p, 0, pack_b, len_a);
    set_slot(&p, 1, pack_a, len_a);
    p.read_error[1] = 1;
    expect_open(&p, ZQ_IO, 0);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len_a);
    p.read_error[0] = 1;
    expect_open(&p, ZQ_IO, 0);
    provider_init(&p);
    set_slot(&p, 1, pack_a, len_a);
    p.size_error[1] = 1;
    expect_open(&p, ZQ_IO, 0);
}

static void test_malformed_variants(void)
{
    static const unsigned two[] = {31, 32};
    static const unsigned duplicate[] = {31, 32, 32};
    static const unsigned duplicate_255[] = {255, 255};
    static const unsigned zero_id[] = {0, 32};
    Provider p;
    size_t valid_len, len;
    unsigned variant;
    const uint8_t *fixture;
    size_t fixture_capacity;

    valid_len = make_pack(pack_d, 4, two, 2, 32, 1);

    for (variant = 0; variant < 12; variant++) {
        fixture = pack_a;
        fixture_capacity = ZQ_CAP;
        switch (variant) {
        case 0: /* duplicate ID, valid CRC */
            len = make_pack(pack_a, 5, duplicate, 3, 32, 1);
            break;
        case 1: /* duplicate boundary ID 255, valid CRC */
            len = make_pack(pack_a, 5, duplicate_255, 2, 255, 1);
            break;
        case 2: /* zero ID, valid CRC */
            len = make_pack(pack_a, 5, zero_id, 2, 32, 1);
            break;
        case 3: /* invalid record field, valid CRC */
            len = make_pack(pack_a, 5, two, 2, 32, 1);
            pack_a[ZQ_HEADER + 1] = 99;
            seal_raw(pack_a, len);
            break;
        case 4: /* missing desired ID, valid CRC */
            len = make_pack(pack_a, 5, two, 2, 255, 1);
            break;
        case 5: /* CRC-only failure: record remains semantically valid */
            len = make_pack(pack_a, 5, two, 2, 32, 1);
            pack_a[ZQ_HEADER + 15] ^= 1;
            break;
        case 6: /* bad magic, valid CRC */
            len = make_pack(pack_a, 5, two, 2, 32, 1);
            memcpy(pack_a, "XXXX", 4);
            seal_raw(pack_a, len);
            break;
        case 7: /* reserved header byte, valid CRC */
            len = make_pack(pack_a, 5, two, 2, 32, 1);
            pack_a[11] = 1;
            seal_raw(pack_a, len);
            break;
        case 8: /* zero generation, valid CRC */
            len = make_pack(pack_a, 0, two, 2, 32, 1);
            break;
        case 9: /* count/length mismatch, valid CRC for presented bytes */
            len = make_pack(pack_a, 5, two, 2, 32, 1);
            pack_a[8] = 3;
            seal_raw(pack_a, len);
            break;
        case 10: /* truncated record */
            len = make_pack(pack_a, 5, two, 2, 32, 1) - 1;
            break;
        default: /* oversize presentation; rejected from size alone.
                  * Backing is genuinely ZQ_CAP + 1 initialized bytes, so
                  * even a regressed read of the extra byte stays in bounds
                  * and is caught by the zero-read assertions below. */
            len = make_pack(pack_oversize, 5, two, 2, 32, 1);
            memset(pack_oversize + len, 0xa5, (ZQ_CAP + 1) - len);
            fixture = pack_oversize;
            fixture_capacity = ZQ_CAP + 1;
            len = ZQ_CAP + 1;
            break;
        }

        /* Alone, and paired with an older valid pack in either order.
         * A malformed slot never blocks the one valid slot. The oversize
         * variant (11) must be rejected from its reported size alone:
         * zero read calls against that slot in every position. */
        provider_init(&p);
        set_slot_reported(&p, 0, fixture, fixture_capacity, len);
        expect_open(&p, ZQ_INVALID, 0);
        if (variant == 11)
            assert(p.slot_reads[0] == 0);
        provider_init(&p);
        set_slot_reported(&p, 1, fixture, fixture_capacity, len);
        expect_open(&p, ZQ_INVALID, 0);
        if (variant == 11)
            assert(p.slot_reads[1] == 0);
        provider_init(&p);
        set_slot_reported(&p, 0, fixture, fixture_capacity, len);
        set_slot(&p, 1, pack_d, valid_len);
        expect_open(&p, ZQ_OK, 1);
        if (variant == 11)
            assert(p.slot_reads[0] == 0);
        provider_init(&p);
        set_slot(&p, 0, pack_d, valid_len);
        set_slot_reported(&p, 1, fixture, fixture_capacity, len);
        expect_open(&p, ZQ_OK, 0);
        if (variant == 11)
            assert(p.slot_reads[1] == 0);
    }

    /* No valid slot: invalid+absent and invalid+invalid are INVALID,
     * not EMPTY. */
    len = make_pack(pack_a, 5, duplicate, 3, 32, 1);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len);
    set_slot(&p, 1, pack_a, len);
    expect_open(&p, ZQ_INVALID, 0);
}

static void test_rescan_rejection(void)
{
    static const unsigned sparse[] = {31, 32, 255};
    Provider p;
    size_t len, changed_len;
    unsigned initial_reads = 4; /* header + three records */

    len = make_pack(pack_a, 8, sparse, 3, 255, 1);

    /* Identity/CRC changes before the rescan header is read. */
    changed_len = make_pack(pack_b, 8, sparse, 3, 255, 2);
    provider_init(&p);
    set_slot(&p, 1, pack_a, len);
    p.mutate_slot = 1;
    p.mutate_on_read = initial_reads + 1;
    p.mutate_data = pack_b;
    p.mutate_len = changed_len;
    expect_open(&p, ZQ_INVALID, 0);

    /* A record-only change after a matching rescan header still fails
     * the full CRC/summary validation; there is no fallback snapshot. */
    provider_init(&p);
    set_slot(&p, 1, pack_a, len);
    p.mutate_slot = 1;
    p.mutate_on_read = initial_reads + 2;
    p.mutate_data = pack_b;
    p.mutate_len = changed_len;
    expect_open(&p, ZQ_INVALID, 0);

    /* Generation change on rescan. */
    changed_len = make_pack(pack_b, 9, sparse, 3, 255, 1);
    provider_init(&p);
    set_slot(&p, 1, pack_a, len);
    p.mutate_slot = 1;
    p.mutate_on_read = initial_reads + 1;
    p.mutate_data = pack_b;
    p.mutate_len = changed_len;
    expect_open(&p, ZQ_INVALID, 0);

    /* Chosen slot disappears before rescan: reported as IO, cleared. */
    provider_init(&p);
    set_slot(&p, 1, pack_a, len);
    p.lose_slot = 1;
    p.lose_on_size_call = 2;
    expect_open(&p, ZQ_IO, 0);

    /* Lease is revoked during the rescan. */
    provider_init(&p);
    set_slot(&p, 1, pack_a, len);
    p.revoke_slot = 1;
    p.revoke_on_read = initial_reads + 1;
    expect_open(&p, ZQ_IO, 0);
}

static void assert_sentinel(const uint8_t *out)
{
    unsigned i;
    for (i = 0; i < ZQ_RECORD; i++)
        assert(out[i] == 0xa5);
}

static void test_record_publication(void)
{
    static const unsigned sparse[] = {31, 32, 255};
    Provider p;
    zq_compact catalog;
    uint8_t out[ZQ_RECORD];
    size_t len;
    unsigned mode;

    for (mode = 0; mode < 7; mode++) {
        len = make_pack(pack_a, 6, sparse, 3, 255, 1);
        provider_init(&p);
        set_slot(&p, 1, pack_a, len);
        assert(open_provider(&p, &catalog) == ZQ_OK);
        memset(out, 0xa5, sizeof out);

        switch (mode) {
        case 0: /* partial copy into staging, then provider error */
            p.record_mode = 1;
            assert(zq_compact_record(&catalog, 255, out) == ZQ_IO);
            break;
        case 1: /* final post-validation lease check fails */
            p.record_mode = 2;
            assert(zq_compact_record(&catalog, 255, out) == ZQ_IO);
            break;
        case 2: /* invalid record bytes */
            pack_a[ZQ_HEADER + 2 * ZQ_RECORD + 1] = 99;
            assert(zq_compact_record(&catalog, 255, out) == ZQ_INVALID);
            break;
        case 3: /* wrong ID */
            pack_a[ZQ_HEADER + 2 * ZQ_RECORD] = 254;
            assert(zq_compact_record(&catalog, 255, out) == ZQ_INVALID);
            break;
        case 4: /* valid record, different fingerprint */
            pack_a[ZQ_HEADER + 2 * ZQ_RECORD + 15] ^= 1;
            assert(zq_compact_record(&catalog, 255, out) == ZQ_INVALID);
            break;
        case 5: /* ID absent from catalog */
            assert(zq_compact_record(&catalog, 254, out) == ZQ_INVALID);
            break;
        default: /* zero ID */
            assert(zq_compact_record(&catalog, 0, out) == ZQ_INVALID);
            break;
        }
        assert_sentinel(out);
        checks++;
    }
}

static void expect_bounds(Provider *p, unsigned slot, unsigned count,
                          size_t bytes, unsigned reads,
                          size_t slot0_bytes, size_t slot1_bytes)
{
    zq_compact catalog;
    assert(open_provider(p, &catalog) == ZQ_OK);
    assert(catalog.valid && catalog.slot == slot && catalog.count == count);
    assert(p->bytes == bytes);
    assert(p->reads == reads);
    assert(p->slot_bytes[0] == slot0_bytes);
    assert(p->slot_bytes[1] == slot1_bytes);
    checks++;
}

static void test_read_bounds_for(unsigned count)
{
    Provider p;
    size_t len = make_range_pack(pack_a, 2, count, 1); /* newer */
    size_t older_len = make_range_pack(pack_b, 1, count, 1);
    size_t newest_len = make_range_pack(pack_c, 3, count, 1);
    unsigned scan_reads = count + 1;
    unsigned compare_reads = (unsigned)((len + ZQ_RECORD - 1) / ZQ_RECORD);
    assert(len == older_len && len == newest_len);

    /* Single slot 0: one scan, no extra selected-slot read. */
    provider_init(&p);
    set_slot(&p, 0, pack_a, len);
    expect_bounds(&p, 0, count, len, scan_reads, len, 0);

    /* Single slot 1: summary scan plus exactly one selected-slot rescan. */
    provider_init(&p);
    set_slot(&p, 1, pack_a, len);
    expect_bounds(&p, 1, count, 2 * len, 2 * scan_reads, 0, 2 * len);

    /* Both present, slot 0 newer: two scans, no rescan. */
    provider_init(&p);
    set_slot(&p, 0, pack_a, len);
    set_slot(&p, 1, pack_b, older_len);
    expect_bounds(&p, 0, count, 2 * len, 2 * scan_reads, len, len);

    /* Both present, slot 1 newer: two scans plus selected-slot rescan. */
    provider_init(&p);
    set_slot(&p, 0, pack_b, older_len);
    set_slot(&p, 1, pack_c, newest_len);
    expect_bounds(&p, 1, count, 3 * len, 3 * scan_reads, len, 2 * len);

    /* Equal identical: two scans plus a byte comparison of both slots.
     * This is distinct from, and larger than, the selected-slot rescan. */
    memcpy(pack_d, pack_a, len);
    provider_init(&p);
    set_slot(&p, 0, pack_a, len);
    set_slot(&p, 1, pack_d, len);
    expect_bounds(&p, 0, count, 4 * len,
                  2 * scan_reads + 2 * compare_reads, 2 * len, 2 * len);
}

int main(void)
{
    test_selection_and_precedence();
    test_malformed_variants();
    test_rescan_rejection();
    test_record_publication();
    test_read_bounds_for(107);
    test_read_bounds_for(255);
    printf("PASS compact regression: %u checks "
           "(selection/precedence, malformed, rescan, record sentinel, "
           "107/255 read bounds)\n", checks);
    return 0;
}
