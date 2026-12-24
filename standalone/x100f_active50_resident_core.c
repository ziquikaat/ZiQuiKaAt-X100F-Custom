#include "x100f_active50_resident_core.h"

static void zqr_zero(void *dst, size_t n) {
    uint8_t *p = (uint8_t *)dst;
    size_t i;
    for (i = 0; i < n; i++) p[i] = 0u;
}

static int zqr_eq(const void *a, const void *b, size_t n) {
    const uint8_t *x = (const uint8_t *)a;
    const uint8_t *y = (const uint8_t *)b;
    size_t i;
    for (i = 0; i < n; i++) {
        if (x[i] != y[i]) return 0;
    }
    return 1;
}

static int lease_live(zqr_resident *r) {
    if (!r || r->state == ZQR_FRESH || r->state == ZQR_RETIRED) return 0;
    if (!r->port.lease_check || r->port.lease_check(r->port.context) != 0) {
        zqr_retire(r);
        return 0;
    }
    return 1;
}

static int restore_baseline(zqr_resident *r) {
    zq_color_state after;
    if (!r->port.color.read || !r->port.color.write) {
        zqr_retire(r);
        return ZQR_ERR_UNCERTAIN;
    }
    if (!zq_color_state_valid(&r->baseline)) {
        zqr_retire(r);
        return ZQR_ERR_UNCERTAIN;
    }
    if (r->port.color.read(r->port.color.context, &after) != 0 ||
        !zq_color_state_valid(&after)) {
        zqr_retire(r);
        return ZQR_ERR_UNCERTAIN;
    }
    if (!zqr_eq(after.protected_digest, r->baseline.protected_digest,
                ZQ_PROTECTED_DIGEST)) {
        zqr_retire(r);
        return ZQR_ERR_UNCERTAIN;
    }
    if (!zq_color_state_equal(&after, &r->baseline)) {
        if (r->port.color.write(r->port.color.context, &r->baseline) != 0) {
            /* Fall through to single readback check to classify uncertainty. */
        }
        zqr_zero(&after, sizeof(after));
        if (r->port.color.read(r->port.color.context, &after) != 0 ||
            !zq_color_state_valid(&after) ||
            !zq_color_state_equal(&after, &r->baseline)) {
            zqr_retire(r);
            return ZQR_ERR_UNCERTAIN;
        }
    }
    if (r->port.refresh_live_view) {
        zqx100f_intent base_intent;
        if (zqx100f_project_fields(r->baseline.fields, &base_intent) != ZQ_OK ||
            r->port.refresh_live_view(r->port.context, &base_intent) != 0) {
            zqr_retire(r);
            return ZQR_ERR_UNCERTAIN;
        }
        r->last_intent = base_intent;
    }
    r->preview_dirty = 0;
    return ZQR_OK;
}

void zqr_retire(zqr_resident *r) {
    if (!r) return;
    r->state = ZQR_RETIRED;
    r->pending_ok = 0;
    zqram_revoke(&r->ram);
}

int zqr_init(
    zqr_resident *r,
    const uint8_t *pack,
    size_t pack_len,
    uint32_t boot_epoch,
    void *pin_owner,
    zqram_pin_check pin_check,
    const zqr_port *port
) {
    const zq_read_view *view;
    uint8_t rec[ZQ_RECORD];
    unsigned id;
    uint8_t n = 0;

    if (!r || !pack || !port || !port->lease_check ||
        !port->color.read || !port->color.write || !port->refresh_live_view ||
        port->private_desc_handle == 0u) {
        return ZQR_ERR_INVALID;
    }
    /* Reject RO/XN upper GB (0x40000000+) and unaligned descriptor handles. */
    if ((port->private_desc_handle & 3u) != 0u ||
        port->private_desc_handle >= UINT32_C(0x40000000)) {
        return ZQR_ERR_INVALID;
    }

    zqr_zero(r, sizeof(*r));
    r->port = *port;
    if (r->port.lease_check(r->port.context) != 0) {
        zqr_retire(r);
        return ZQR_ERR_RETIRED;
    }
    if (zqram_init(&r->ram, pack, pack_len, boot_epoch, pin_owner, pin_check) != ZQ_OK) {
        zqr_retire(r);
        return ZQR_ERR_INVALID;
    }
    view = zqram_read_view(&r->ram);
    if (!view || zq_compact_open(&r->catalog, view) != ZQ_OK ||
        r->catalog.count == 0u || r->catalog.count > ZQ_LIMIT) {
        zqr_retire(r);
        return ZQR_ERR_INVALID;
    }
    for (id = 1u; id <= ZQ_LIMIT; id++) {
        if (r->catalog.index[id] != 0u) {
            if (zq_compact_record(&r->catalog, (uint8_t)id, rec) != ZQ_OK) {
                zqr_retire(r);
                return ZQR_ERR_INVALID;
            }
            r->ordered_ids[n++] = (uint8_t)id;
        }
    }
    if (n != r->catalog.count) {
        zqr_retire(r);
        return ZQR_ERR_INVALID;
    }
    r->count = n;
    r->state = ZQR_READY;
    return ZQR_OK;
}

int zqr_fn3_open(zqr_resident *r) {
    zq_color_state snap;
    if (!r) return ZQR_ERR_INVALID;
    if (r->state == ZQR_RETIRED) return ZQR_ERR_RETIRED;
    if (r->state != ZQR_READY) return ZQR_ERR_STATE;
    if (!lease_live(r)) return ZQR_ERR_RETIRED;

    zqr_zero(&snap, sizeof(snap));
    if (r->port.color.read(r->port.color.context, &snap) != 0 ||
        !zq_color_state_valid(&snap)) {
        return ZQR_ERR_APPLY;
    }
    r->baseline = snap;
    r->focused_index = r->has_committed ? r->committed_index : 0u;
    r->pending_ok = 0u;
    r->preview_dirty = 0u;
    r->session_id++;
    r->state = ZQR_OPEN;
    return ZQR_OK;
}

int zqr_arm_ok(zqr_resident *r) {
    if (!r) return ZQR_ERR_INVALID;
    if (r->state == ZQR_RETIRED) return ZQR_ERR_RETIRED;
    if (r->state != ZQR_OPEN) return ZQR_ERR_STATE;
    if (!lease_live(r)) return ZQR_ERR_RETIRED;
    if (r->focused_index >= r->count) return ZQR_ERR_INVALID;
    r->pending_ok = 1u;
    return ZQR_OK;
}

static int is_menu_desc_reader_lr(uint32_t lr) {
    if (lr == UINT32_C(0x01363CD0)) return 0; /* dynamic menu writer: never touch */
    if (lr >= UINT32_C(0x01362F00) && lr <= UINT32_C(0x01366500)) return 1;
    if (lr >= UINT32_C(0x00B51200) && lr <= UINT32_C(0x00B52000)) return 1;
    return 0;
}

static int is_menu_avail_lr(uint32_t lr) {
    if (lr == ZQR_LR_AVAILABILITY) return 1;
    if (lr >= UINT32_C(0x01362F00) && lr <= UINT32_C(0x01366B00)) return 1;
    return 0;
}

int zqr_hook_lookup_desc(
    zqr_resident *r,
    uint32_t lr,
    uint32_t req_id,
    uint32_t *out_desc
) {
    if (!r || !out_desc) return ZQR_ERR_INVALID;
    if (r->state != ZQR_OPEN || !is_menu_desc_reader_lr(lr) || req_id != ZQR_REQ_FILM_MENU) {
        return ZQR_PASSTHROUGH_STOCK;
    }
    if (!lease_live(r)) return ZQR_ERR_RETIRED;
    *out_desc = r->port.private_desc_handle;
    return ZQR_HANDLED_SKIP_STOCK;
}

int zqr_hook_availability(
    zqr_resident *r,
    uint32_t lr,
    uint32_t prop_id,
    uint32_t token,
    uint32_t *out_avail
) {
    uint32_t idx;
    uint8_t rec[ZQ_RECORD];
    zqx100f_intent intent;

    if (!r || !out_avail) return ZQR_ERR_INVALID;
    if (r->state != ZQR_OPEN || !is_menu_avail_lr(lr) ||
        (prop_id != ZQR_PROP_FILM_SIM && prop_id != ZQR_PROP_RECIPE_LIB)) {
        return ZQR_PASSTHROUGH_STOCK;
    }
    if (!lease_live(r)) return ZQR_ERR_RETIRED;
    if (token < ZQR_TOKEN_BASE) return ZQR_ERR_INVALID;
    idx = token - ZQR_TOKEN_BASE;
    if (idx >= r->count) return ZQR_ERR_INVALID;

    if (zq_compact_record(&r->catalog, r->ordered_ids[idx], rec) != ZQ_OK ||
        zqx100f_project_record(rec, &intent) != ZQ_OK) {
        zqr_retire(r);
        return ZQR_ERR_RETIRED;
    }
    if (intent.needs_special_policy ||
        (r->port.policy_allow && r->port.policy_allow(r->port.context, &intent) != 0)) {
        *out_avail = 2u; /* stock grayed/unavailable status */
    } else {
        *out_avail = 0u; /* stock selectable status */
    }
    return ZQR_HANDLED_SKIP_STOCK;
}

int zqr_hook_current_token(
    zqr_resident *r,
    uint32_t lr,
    uint32_t arg0,
    uint32_t arg1,
    uint32_t req_id,
    uint32_t prop_id,
    uint32_t *out_token
) {
    if (!r || !out_token) return ZQR_ERR_INVALID;
    if (prop_id == ZQR_PROP_RECIPE_LIB) {
        if (lr == ZQR_LR_BADGE_TOKEN) {
            if (r->state != ZQR_READY && r->state != ZQR_OPEN) {
                return ZQR_PASSTHROUGH_STOCK;
            }
            if (!lease_live(r)) return ZQR_ERR_RETIRED;
            *out_token = ZQR_TOKEN_NONE;
            return ZQR_HANDLED_SKIP_STOCK;
        }
        if (r->state != ZQR_OPEN || lr != ZQR_LR_CURRENT_TOKEN ||
            req_id != ZQR_REQ_IQ_MENU) {
            return ZQR_PASSTHROUGH_STOCK;
        }
        if (!lease_live(r)) return ZQR_ERR_RETIRED;
        if (r->focused_index >= r->count) {
            zqr_retire(r);
            return ZQR_ERR_RETIRED;
        }
        *out_token = ZQR_TOKEN_BASE + (uint32_t)r->focused_index;
        return ZQR_HANDLED_SKIP_STOCK;
    }
    if (r->state != ZQR_OPEN ||
        (lr != ZQR_LR_CURRENT_TOKEN && lr != ZQR_LR_BADGE_TOKEN) ||
        arg0 != 1u || arg1 != 1u || req_id != ZQR_REQ_FILM_MENU ||
        prop_id != ZQR_PROP_FILM_SIM) {
        return ZQR_PASSTHROUGH_STOCK;
    }
    if (!lease_live(r)) return ZQR_ERR_RETIRED;
    if (r->focused_index >= r->count) {
        zqr_retire(r);
        return ZQR_ERR_RETIRED;
    }
    *out_token = ZQR_TOKEN_BASE + (uint32_t)r->focused_index;
    return ZQR_HANDLED_SKIP_STOCK;
}

static int apply_index(zqr_resident *r, uint32_t idx) {
    uint8_t rec[ZQ_RECORD];
    zqx100f_intent intent;
    int ar;

    if (idx >= r->count) return ZQR_ERR_INVALID;
    if (zq_compact_record(&r->catalog, r->ordered_ids[idx], rec) != ZQ_OK ||
        zqx100f_project_record(rec, &intent) != ZQ_OK) {
        zqr_retire(r);
        return ZQR_ERR_RETIRED;
    }
    if (intent.needs_special_policy ||
        (r->port.policy_allow && r->port.policy_allow(r->port.context, &intent) != 0)) {
        return ZQR_ERR_POLICY;
    }
    ar = zq_apply_record(&r->port.color, rec);
    if (ar == ZQ_APPLY_UNCERTAIN) {
        zqr_retire(r);
        return ZQR_ERR_UNCERTAIN;
    }
    if (ar != ZQ_APPLIED && ar != ZQ_ALREADY_APPLIED) {
        return ZQR_ERR_APPLY;
    }
    if (r->port.refresh_live_view(r->port.context, &intent) != 0) {
        int rb = restore_baseline(r);
        return (rb == ZQR_OK) ? ZQR_ERR_APPLY : ZQR_ERR_UNCERTAIN;
    }
    r->focused_index = (uint8_t)idx;
    r->last_intent = intent;
    r->preview_dirty = 1u;
    r->pending_ok = 0u;
    return ZQR_OK;
}

int zqr_hook_notify_entry_ex(
    zqr_resident *r,
    uint32_t lr,
    uint32_t native_index,
    uint32_t close_reason
) {
    int rc;

    if (!r) return ZQR_ERR_INVALID;
    if (r->state != ZQR_OPEN) return ZQR_PASSTHROUGH_STOCK;

    if (lr == ZQR_LR_OPEN_NOTIFY) {
        if (!lease_live(r)) return ZQR_ERR_RETIRED;
        return ZQR_HANDLED_SKIP_STOCK;
    }

    if (lr == ZQR_LR_NAV_NOTIFY) {
        if (!lease_live(r)) return ZQR_ERR_RETIRED;
        rc = apply_index(r, native_index);
        return (rc == ZQR_OK) ? ZQR_HANDLED_SKIP_STOCK : rc;
    }

    if (lr == ZQR_LR_CLOSE_NOTIFY || lr == ZQR_LR_SUBMENU_NOTIFY) {
        int is_ok;
        if (!lease_live(r)) return ZQR_ERR_RETIRED;
        is_ok = r->pending_ok ||
                close_reason == ZQR_CLOSE_OK_A ||
                close_reason == ZQR_CLOSE_OK_B;
        if (is_ok) {
            /* If user opened Recipe Library and pressed OK immediately without
             * navigating, apply the highlighted recipe before committing. */
            if (!r->preview_dirty) {
                rc = apply_index(r, r->focused_index);
                if (rc != ZQR_OK) {
                    if (r->state == ZQR_OPEN) r->state = ZQR_READY;
                    return rc;
                }
            }
            /* Commit focused previewed recipe without writing C1-C7 or NVRAM. */
            r->committed_index = r->focused_index;
            r->has_committed = 1u;
            r->pending_ok = 0u;
            r->preview_dirty = 0u;
            r->state = ZQR_READY;
            return ZQR_HANDLED_SKIP_STOCK;
        }
        /* BACK / Cancel (0x22 / 0x24 / default): exact baseline restore. */
        if (r->preview_dirty) {
            int rb = restore_baseline(r);
            if (rb != ZQR_OK) return rb;
        }
        r->pending_ok = 0u;
        r->state = ZQR_READY;
        return ZQR_HANDLED_SKIP_STOCK;
    }

    return ZQR_PASSTHROUGH_STOCK;
}

int zqr_hook_notify_entry(
    zqr_resident *r,
    uint32_t lr,
    uint32_t native_index
) {
    return zqr_hook_notify_entry_ex(r, lr, native_index, 0u);
}
