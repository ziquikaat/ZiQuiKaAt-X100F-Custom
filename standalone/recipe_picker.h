#ifndef ZQ_RECIPE_PICKER_H
#define ZQ_RECIPE_PICKER_H
#include "recipe_apply.h"
#include "recipe_compact.h"

/* Display/input-independent C UI logic. No firmware/USB/display driver.
 * Allocation-free, single-threaded: the adapter must provide synchronous,
 * exclusive active-color access for the duration of an OK event.
 * While open, the caller must keep the workspace dedicated and immutable;
 * close/notify media changes before reusing it. Reentrant input is refused.
 */
#define ZQP_ROWS 7u
#define ZQP_NAME_BYTES 80u
#define ZQP_BANKS 7u
enum zqp_event {
    ZQP_UP, ZQP_DOWN, ZQP_PREV_PAGE, ZQP_NEXT_PAGE, ZQP_FIRST, ZQP_LAST,
    ZQP_OK_KEY, ZQP_BACK, ZQP_PIN_MENU
};
enum zqp_outcome {
    ZQP_VIEW=0, ZQP_APPLY_OK=1, ZQP_ALREADY=2, ZQP_CLOSED=3,
    ZQP_EMPTY=4, ZQP_BUSY=5, ZQP_PIN_CHOOSE=6, ZQP_PIN_CONFIRM=7,
    ZQP_PIN_SAVED=8, ZQP_PIN_ALREADY=9,
    ZQP_BACKEND_MISSING=-1, ZQP_STORAGE_ERROR=-2, ZQP_APPLY_REJECTED=-3,
    ZQP_ROLLED_BACK=-4, ZQP_UNCERTAIN=-5, ZQP_LOCKED=-6, ZQP_BAD_EVENT=-7,
    ZQP_PIN_UNAVAILABLE=-8, ZQP_PIN_NOT_SAVED=-9, ZQP_PIN_STALE=-10,
    ZQP_PIN_UNCERTAIN=-11,
    ZQP_DR_ISO_UNRESOLVED=-12, ZQP_DR_ISO_TOO_LOW=-13,
    ZQP_QUICK_UNAVAILABLE=-14
};
typedef struct {
    uint8_t occupied;                  /* 1 even for pre-existing unlinked stock settings */
    uint8_t id;                        /* 0 = unlinked, not necessarily empty */
    uint8_t fields[ZQ_ACTIVE_FIELDS]; /* independent full logical color + WB */
} zqp_pinned_bank;
typedef struct { zqp_pinned_bank bank[ZQP_BANKS]; } zqp_favorites;

/* Separate from active-color apply. An implementation must preserve active
 * settings, the SD library and other properties. compare_replace is atomic:
 * 0 committed, 1 stale (did not write), 2 refused without writes, otherwise
 * uncertain. Receivers must compare all seven banks under exclusive access.
 * An occupied but unlinked slot uses id=0 and valid fields; empty slots
 * must have occupied=0, id=0 and zero fields. An adapter unable to read all
 * existing custom settings must refuse. No native implementation is supplied.
 */
typedef struct {
    void *context;
    int (*read)(void *,zqp_favorites *);
    int (*compare_replace)(void *,const zqp_favorites *,const zqp_favorites *);
} zqp_bank_adapter;

/* Read-only X100F exposure context. Return 0 with nonzero known effective
 * ISO or its guaranteed lower bound through apply; do not report an Auto
 * dial label. Return nonzero if unresolved. It must share the caller's
 * serialized exposure/color scope; no camera adapter is supplied. */
typedef struct {
    void *context;
    int (*read_min_effective_iso)(void *,unsigned *);
} zqp_x100f_exposure;

typedef struct {
    const zq_workspace *store;
    const zq_compact *compact; /* caller owns the locked read-only snapshot */
    uint8_t ordered[ZQ_LIMIT], by_id[ZQ_LIMIT+1u]; /* packed record index + 1 */
    uint8_t active_fields[ZQ_ACTIVE_FIELDS], active_id;
    unsigned count, cursor, opened, busy, uncertain;
    int store_status, outcome;
    const zqp_bank_adapter *favorites;
    zqp_favorites pin_before;
    zqp_pinned_bank pin_recipe;
    unsigned pin_stage, pin_slot, pin_locked;
    unsigned x100f_iso_guard;
    zqp_x100f_exposure exposure;
} zqp_picker;
typedef struct {
    uint8_t id, highlighted, active, name_length;
    char name[ZQP_NAME_BYTES+1u]; /* valid UTF-8; a renderer must clip by glyph */
} zqp_row;
typedef struct {
    unsigned opened, count, position, first_position, rows;
    uint8_t selected_id, active_id, film, wb_mode;
    int8_t red, blue;
    uint16_t kelvin;
    int outcome, store_status;
    unsigned pin_stage, pin_slot, pin_overwrite; /* slot 1..7 while dialog open */
    uint8_t pin_recipe_id, pinned_ids[ZQP_BANKS], pinned_occupied[ZQP_BANKS];
    zqp_row row[ZQP_ROWS];
} zqp_screen;

/* Generic initializer is for unqualified logical/host testing. */
void zqp_init(zqp_picker *); /* only a fresh verified/authorized session */
/* Initialize a fresh X100F session before opening the picker, not to reset
 * uncertainty. Any direct OK enforces DR200 >=400, DR400 >=800; a NULL
 * exposure reader refuses those two modes. AUTO/DR100 and optional SAVE
 * do not consult ISO. Both event entry points honor the same guard. */
void zqp_init_x100f(zqp_picker *,const zqp_x100f_exposure *);
int zqp_open(zqp_picker *, const zq_storage *, zq_workspace *);
int zqp_open_compact(zqp_picker *,const zq_read_view *,zq_compact *);
int zqp_event_handle(zqp_picker *, enum zqp_event, int is_repeat,
                     const zq_color_adapter *);
/* Production menu policy, still portable and unbound on X100F:
 * One non-repeat direct OK returns to shooting ONLY after verified apply.
 * The caller consumes the triggering event (including release/repeats),
 * releases the media lease on close, and handles scene handoff separately.
 * SAVE confirmation remains inside the library. Host core API is retained. */
int zqp_shooting_event_handle(zqp_picker *, enum zqp_event, int is_repeat,
                              const zq_color_adapter *);
int zqp_bind_favorites(zqp_picker *, const zqp_bank_adapter *); /* bind outside dialog */
void zqp_invalidate_active(zqp_picker *); /* external settings/scene mutation */
void zqp_media_changed(zqp_picker *);     /* close before reusing workspace */
/* Four optional shortcuts for the original owner library, separate from
 * full traversal. Zero id = absent/not a compatible quick pick; display only
 * available entries. Localized label intent: Tu nhien / Am / Film co / Den trang.
 * View and focus never call an ISO, color or favorites adapter. The real
 * scene may not claim rendered preview based on focus. Normal OK/Back
 * continue through the same existing apply/cancel path. */
enum zqp_quick_slot { ZQP_QUICK_NATURAL, ZQP_QUICK_WARM, ZQP_QUICK_CLASSIC,
                      ZQP_QUICK_MONO, ZQP_QUICK_COUNT };
int zqp_beginner_view(zqp_picker *, uint8_t [ZQP_QUICK_COUNT]);
int zqp_beginner_focus(zqp_picker *, enum zqp_quick_slot);
void zqp_view(zqp_picker *, zqp_screen *); /* snapshot failure closes menu */
#endif
