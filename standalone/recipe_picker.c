#include "recipe_picker.h"

static int status(zqp_picker *p,int x){p->outcome=x;return x;}
static int rec(zqp_picker *p,uint8_t id,uint8_t r[ZQ_RECORD]) {
    if(!id||!p->by_id[id])return 0;
    if(p->compact){
        unsigned busy=p->busy;p->busy=1;
        int ok=zq_compact_record(p->compact,id,r)==ZQ_OK;
        p->busy=busy;return ok;
    }
#ifdef ZQP_COMPACT_DIRECT
    return 0;
#else
    if(!p->store)return 0;
    const uint8_t *src=p->store->current+ZQ_HEADER+((size_t)p->by_id[id]-1u)*ZQ_RECORD;
    for(unsigned i=0;i<ZQ_RECORD;i++)r[i]=src[i];
    return 1;
#endif
}
static uint8_t selected(const zqp_picker *p) {
    return p->opened && p->cursor<p->count?p->ordered[p->cursor]:0;
}
static int active_matches(const zqp_picker *p,const uint8_t *r) {
    if(!r || !p->active_id || p->active_id!=r[0]) return 0;
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++) if(p->active_fields[i]!=r[i+1u]) return 0;
    return 1;
}
void zqp_init(zqp_picker *p){if(p){const zqp_picker fresh={0};*p=fresh;p->outcome=ZQP_CLOSED;}}
void zqp_init_x100f(zqp_picker *p,const zqp_x100f_exposure *exposure){
    zqp_init(p);
    if(p){p->x100f_iso_guard=1;if(exposure)p->exposure=*exposure;}
}
int zqp_bind_favorites(zqp_picker *p,const zqp_bank_adapter *a){
#ifdef ZQP_COMPACT_DIRECT
    (void)p;(void)a;return 0;
#else
    if(!p || p->busy || p->pin_stage || p->pin_locked)return 0;
    p->favorites=a;
    return 1;
#endif
}
void zqp_invalidate_active(zqp_picker *p){if(p && !p->busy)p->active_id=0;}
void zqp_media_changed(zqp_picker *p){
    if(p && !p->busy){p->opened=0;p->count=0;p->store=0;p->compact=0;p->active_id=0;p->pin_stage=0;status(p,p->uncertain?ZQP_LOCKED:ZQP_CLOSED);}
}
static int storage_fault(zqp_picker *p) {
    zqp_media_changed(p);
    p->store_status=ZQ_IO;
    return status(p,ZQP_STORAGE_ERROR);
}
static int open_begin(zqp_picker *p) {
    if(!p)return ZQP_BAD_EVENT;
    if(p->busy)return ZQP_BUSY;
    if(p->uncertain)return status(p,ZQP_LOCKED);
    p->opened=1;p->store=0;p->compact=0;p->cursor=0;p->count=0;p->pin_stage=0;p->busy=1;
    return ZQP_VIEW;
}
static int open_finish(zqp_picker *p) {
    if(p->store_status!=ZQ_OK) {
        p->active_id=0;
        return status(p,p->store_status==ZQ_EMPTY?ZQP_EMPTY:ZQP_STORAGE_ERROR);
    }
    uint8_t r[ZQ_RECORD];
    if(p->active_id && p->by_id[p->active_id]){
        if(!rec(p,p->active_id,r))return storage_fault(p);
        if(!active_matches(p,r))p->active_id=0;
    }else p->active_id=0;
    for(unsigned i=1;i<=ZQ_LIMIT;i++)if(p->by_id[i]){
        if(i==p->active_id)p->cursor=p->count;
        p->ordered[p->count++]=(uint8_t)i;
    }
    return status(p,p->count?ZQP_VIEW:ZQP_EMPTY);
}
int zqp_open(zqp_picker *p,const zq_storage *s,zq_workspace *w){
#ifdef ZQP_COMPACT_DIRECT
    (void)p;(void)s;(void)w;return ZQP_BACKEND_MISSING;
#else
    int rc=open_begin(p);if(rc!=ZQP_VIEW)return rc;
    p->store_status=zq_load(s,w);p->busy=0;
    if(p->store_status==ZQ_OK){
        p->store=w;
        for(unsigned i=0;i<=ZQ_LIMIT;i++)p->by_id[i]=0;
        unsigned n=w->current[8]|((unsigned)w->current[9]<<8);
        for(unsigned i=0;i<n;i++){
            uint8_t id=w->current[ZQ_HEADER+(size_t)i*ZQ_RECORD];
            p->by_id[id]=(uint8_t)(i+1u);
        }
    }
    return open_finish(p);
#endif
}
int zqp_open_compact(zqp_picker *p,const zq_read_view *s,zq_compact *c){
    int rc=open_begin(p);if(rc!=ZQP_VIEW)return rc;
    p->store_status=zq_compact_open(c,s);p->busy=0;
    if(p->store_status==ZQ_OK){
        p->compact=c;
        for(unsigned i=0;i<=ZQ_LIMIT;i++)p->by_id[i]=c->index[i];
    }
    return open_finish(p);
}
#ifndef ZQP_COMPACT_DIRECT
static int bank_equal(const zqp_pinned_bank *a,const zqp_pinned_bank *b) {
    if(a->occupied!=b->occupied || a->id!=b->id)return 0;
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)if(a->fields[i]!=b->fields[i])return 0;
    return 1;
}
static int banks_equal(const zqp_favorites *a,const zqp_favorites *b) {
    for(unsigned i=0;i<ZQP_BANKS;i++)if(!bank_equal(&a->bank[i],&b->bank[i]))return 0;
    return 1;
}
static int banks_are_valid(const zqp_favorites *s) {
    for(unsigned i=0;i<ZQP_BANKS;i++) {
        const zqp_pinned_bank *a=&s->bank[i];
        if(a->occupied>1u)return 0;
        if(!a->occupied) {
            if(a->id)return 0;
            for(unsigned j=0;j<ZQ_ACTIVE_FIELDS;j++) if(a->fields[j])return 0;
            continue;
        }
        if(!zq_fields_valid(a->fields))return 0;
    }
    return 1;
}
static int read_favorites(zqp_picker *p,zqp_favorites *out) {
    p->busy=1;
    const int ok=p->favorites->read(p->favorites->context,out)==0 && banks_are_valid(out);
    p->busy=0;
    return ok;
}
static int pin_open(zqp_picker *p) {
    if(p->pin_locked)return status(p,ZQP_PIN_UNCERTAIN);
    if(!p->favorites||!p->favorites->read||!p->favorites->compare_replace)
        return status(p,ZQP_PIN_UNAVAILABLE);
    uint8_t r[ZQ_RECORD];
    if(!rec(p,selected(p),r))return storage_fault(p);
    if(p->store && zq_validate(p->store->current,p->store->length)!=ZQ_OK)
        return status(p,ZQP_PIN_NOT_SAVED);
    if(!read_favorites(p,&p->pin_before))return status(p,ZQP_PIN_NOT_SAVED);
    p->pin_recipe.occupied=1;p->pin_recipe.id=r[0];
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)p->pin_recipe.fields[i]=r[1u+i];
    p->pin_slot=0;p->pin_stage=1;
    return status(p,ZQP_PIN_CHOOSE);
}
static int pin_done(zqp_picker *p,int result) {
    p->pin_stage=0;
    return status(p,result);
}
static int pin_commit(zqp_picker *p) {
    uint8_t r[ZQ_RECORD];
    if(!rec(p,p->pin_recipe.id,r))return storage_fault(p);
    if(p->store && zq_validate(p->store->current,p->store->length)!=ZQ_OK)return storage_fault(p);
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)if(r[i+1u]!=p->pin_recipe.fields[i])return storage_fault(p);
    zqp_favorites actual={0};
    if(!read_favorites(p,&actual)) {
        p->pin_stage=1;
        return status(p,ZQP_PIN_NOT_SAVED);
    }
    if(!banks_equal(&actual,&p->pin_before)) {
        p->pin_before=actual;p->pin_stage=1;
        return status(p,ZQP_PIN_STALE);
    }
    if(bank_equal(&actual.bank[p->pin_slot],&p->pin_recipe))
        return pin_done(p,ZQP_PIN_ALREADY);
    zqp_favorites want=actual;want.bank[p->pin_slot]=p->pin_recipe;
    p->busy=1;
    const int result=p->favorites->compare_replace(p->favorites->context,&p->pin_before,&want);
    p->busy=0;
    if(read_favorites(p,&actual)) {
        if(result==0 && banks_equal(&actual,&want))return pin_done(p,ZQP_PIN_SAVED);
        if(result==1) {
            p->pin_before=actual;p->pin_stage=1;
            return status(p,ZQP_PIN_STALE);
        }
        if(result!=0 && banks_equal(&actual,&p->pin_before)) {
            p->pin_stage=1;
            return status(p,ZQP_PIN_NOT_SAVED);
        }
    }
    /* Missing or surprising readback: never attempt a blind overwrite. */
    p->pin_locked=1;
    return pin_done(p,ZQP_PIN_UNCERTAIN);
}
static int pin_handle(zqp_picker *p,enum zqp_event e,int repeat) {
    if(e==ZQP_BACK) {
        if(p->pin_stage==2){p->pin_stage=1;return status(p,ZQP_PIN_CHOOSE);}
        return pin_done(p,ZQP_VIEW);
    }
    if(e==ZQP_OK_KEY) {
        if(repeat)return p->outcome;
        if(p->pin_stage==1){p->pin_stage=2;return status(p,ZQP_PIN_CONFIRM);}
        return pin_commit(p);
    }
    if(p->pin_stage!=1)return status(p,ZQP_BAD_EVENT);
    switch(e){
      case ZQP_UP:case ZQP_PREV_PAGE:if(p->pin_slot)p->pin_slot--;break;
      case ZQP_DOWN:case ZQP_NEXT_PAGE:if(p->pin_slot<ZQP_BANKS-1u)p->pin_slot++;break;
      case ZQP_FIRST:p->pin_slot=0;break;
      case ZQP_LAST:p->pin_slot=ZQP_BANKS-1u;break;
      default:return status(p,ZQP_BAD_EVENT);
    }
    return status(p,ZQP_PIN_CHOOSE);
}
#endif
int zqp_event_handle(zqp_picker *p,enum zqp_event e,int repeat,
                     const zq_color_adapter *adapter){
    if(!p) return ZQP_BAD_EVENT;
    if(p->busy) return ZQP_BUSY;
#ifndef ZQP_COMPACT_DIRECT
    if(p->opened && p->pin_stage)return pin_handle(p,e,repeat);
#endif
    if(e==ZQP_BACK){p->opened=0;p->store=0;p->compact=0;p->count=0;return status(p,ZQP_CLOSED);}
    if(!p->opened)return status(p,ZQP_CLOSED);
    if(p->uncertain)return status(p,ZQP_LOCKED);
    uint8_t id=selected(p);
    if(!id)return p->outcome;
    unsigned last=p->count-1u;
    switch(e){
#ifdef ZQP_COMPACT_DIRECT
      case ZQP_PIN_MENU:return repeat?p->outcome:status(p,ZQP_PIN_UNAVAILABLE);
#else
      case ZQP_PIN_MENU:return repeat?p->outcome:pin_open(p);
#endif
      case ZQP_UP:if(p->cursor)p->cursor--;break;
      case ZQP_DOWN:if(p->cursor<last)p->cursor++;break;
      case ZQP_FIRST:p->cursor=0;break;
      case ZQP_LAST:p->cursor=last;break;
      case ZQP_PREV_PAGE:p->cursor=p->cursor>ZQP_ROWS?p->cursor-ZQP_ROWS:0;break;
      case ZQP_NEXT_PAGE:p->cursor=last-p->cursor<ZQP_ROWS?last:p->cursor+ZQP_ROWS;break;
      case ZQP_OK_KEY:{
        if(repeat)return p->outcome;
        if(!adapter||!adapter->read||!adapter->write)return status(p,ZQP_BACKEND_MISSING);
        uint8_t r[ZQ_RECORD];
        if(!rec(p,id,r))return storage_fault(p);
        p->busy=1;
        if(p->x100f_iso_guard && r[3]>=2u) {
            /* DR encoding: AUTO, 100, 200, 400. Read only, never alter ISO. */
            const unsigned minimum=r[3]==2u?400u:800u;
            unsigned known_iso=0;
            int available=p->exposure.read_min_effective_iso &&
                p->exposure.read_min_effective_iso(p->exposure.context,&known_iso)==0 && known_iso;
            /* The adapter call may outlive the previously verified read lease. */
            if(p->compact && p->compact->source->check(p->compact->source->context)!=0) {
                p->busy=0;
                return storage_fault(p);
            }
            if(!available || known_iso<minimum) {
                p->busy=0;
                return status(p,available?ZQP_DR_ISO_TOO_LOW:ZQP_DR_ISO_UNRESOLVED);
            }
        }
        /* Uses existing validation, complete WB readback and verified rollback.
         * Menu intent is deliberately not written to the SD journal.
         */
#ifdef ZQP_COMPACT_DIRECT
        int result=zq_apply_record(adapter,r);
#else
        int result=p->compact?zq_apply_record(adapter,r):
                   zq_apply_recipe(adapter,p->store->current,p->store->length,id);
#endif
        p->busy=0;
        if(result==ZQ_APPLIED||result==ZQ_ALREADY_APPLIED) {
            for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)p->active_fields[i]=r[i+1u];
            p->active_id=id;
            return status(p,result==ZQ_APPLIED?ZQP_APPLY_OK:ZQP_ALREADY);
        }
        p->active_id=0; /* no stale badge with an externally changed or unknown state */
        if(result==ZQ_APPLY_UNCERTAIN){p->uncertain=1;return status(p,ZQP_UNCERTAIN);}
        return status(p,result==ZQ_ROLLBACK_VERIFIED?ZQP_ROLLED_BACK:ZQP_APPLY_REJECTED);
      }
      default:return status(p,ZQP_BAD_EVENT);
    }
    return status(p,ZQP_VIEW);
}
int zqp_shooting_event_handle(zqp_picker *p,enum zqp_event e,int repeat,
                              const zq_color_adapter *adapter) {
    if(!p)return ZQP_BAD_EVENT;
    if(p->busy)return ZQP_BUSY;
    /* Do not let a held/replayed OK or SAVE event navigate or commit
     * another operation; the caller must consume it in the stock UI. */
    if(repeat && (e==ZQP_OK_KEY || e==ZQP_PIN_MENU))return p->outcome;
    const unsigned direct=p->opened && !p->pin_stage && e==ZQP_OK_KEY;
    const int rc=zqp_event_handle(p,e,repeat,adapter);
    if(direct && (rc==ZQP_APPLY_OK || rc==ZQP_ALREADY)){
        /* Do not erase verified active identity or result. No IO here.
         * Caller may now release the read lease and return to shooting. */
        p->opened=0;p->store=0;p->compact=0;p->count=0;p->pin_stage=0;
    }
    return rc;
}
/* Existing, named owner-library slots. A different catalog may reuse an ID:
 * hide a slot if the explicit DR100/film intent no longer matches. Warm also
 * requires a daylight WB with a deliberate red-positive/blue-negative bias.
 * Do not rewrite the recipe, scan for a substitute, or narrow All. */
static int quick_entry(zqp_picker *p,unsigned slot) {
    static const uint8_t id[ZQP_QUICK_COUNT]={1,2,4,7};
    static const uint8_t film[ZQP_QUICK_COUNT]={0,2,5,11};
    const uint8_t want=id[slot];
    uint8_t r[ZQ_RECORD];
    if(!p->by_id[want])return 0;
    if(!rec(p,want,r) || !zq_record_valid(r))return storage_fault(p);
    if(r[3]!=1u || r[1]!=film[slot])return 0;
    if(slot==ZQP_QUICK_WARM &&
       (r[2]!=1u || r[10]<=ZQ_WB_BIAS || r[11]>=ZQ_WB_BIAS))return 0;
    return want;
}
static int quick_ready(zqp_picker *p) {
    if(!p)return ZQP_BAD_EVENT;
    if(p->busy)return ZQP_BUSY;
    if(p->uncertain)return ZQP_LOCKED;
    if(!p->opened)return ZQP_CLOSED;
    if(p->pin_stage)return ZQP_BAD_EVENT;
    return ZQP_VIEW;
}
int zqp_beginner_view(zqp_picker *p,uint8_t out[ZQP_QUICK_COUNT]) {
    if(!out)return ZQP_BAD_EVENT;
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++)out[i]=0;
    const int rc=quick_ready(p);
    if(rc!=ZQP_VIEW)return rc;
    uint8_t ready[ZQP_QUICK_COUNT];
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++){
        int id=quick_entry(p,i);
        if(id<0)return id;
        ready[i]=(uint8_t)id;
    }
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++)out[i]=ready[i];
    return ZQP_VIEW;
}
int zqp_beginner_focus(zqp_picker *p,enum zqp_quick_slot slot) {
    const int rc=quick_ready(p);
    if(rc!=ZQP_VIEW)return rc;
    if((unsigned)slot>=ZQP_QUICK_COUNT)return status(p,ZQP_BAD_EVENT);
    int id=quick_entry(p,(unsigned)slot);
    if(id<0)return id;
    if(!id)return status(p,ZQP_QUICK_UNAVAILABLE);
    for(unsigned i=0;i<p->count;i++)if(p->ordered[i]==id){
        p->cursor=i;return status(p,ZQP_VIEW);
    }
    return storage_fault(p);
}
void zqp_view(zqp_picker *p,zqp_screen *out) {
    if(!out)return;
    const zqp_screen empty={0};*out=empty;
    if(!p||p->busy)return;
    out->opened=p->opened;out->outcome=p->outcome;out->store_status=p->store_status;
    out->active_id=p->active_id;out->count=p->count;
#ifndef ZQP_COMPACT_DIRECT
    out->pin_stage=p->pin_stage;
    if(p->pin_stage) {
        out->pin_slot=p->pin_slot+1u;out->pin_recipe_id=p->pin_recipe.id;
        const zqp_pinned_bank *old=&p->pin_before.bank[p->pin_slot];
        out->pin_overwrite=old->occupied && !bank_equal(old,&p->pin_recipe);
        for(unsigned i=0;i<ZQP_BANKS;i++) {
            out->pinned_ids[i]=p->pin_before.bank[i].id;
            out->pinned_occupied[i]=p->pin_before.bank[i].occupied;
        }
    }
#endif
    uint8_t id=selected(p);
    if(!id)return;
    uint8_t r[ZQ_RECORD];if(!rec(p,id,r))goto failed;
    out->selected_id=id;out->position=p->cursor+1u;
    out->film=r[1];out->wb_mode=r[2];out->red=(int8_t)((int)r[10]-ZQ_WB_BIAS);out->blue=(int8_t)((int)r[11]-ZQ_WB_BIAS);
    out->kelvin=(uint16_t)(r[12]|((unsigned)r[13]<<8));
    unsigned first=p->cursor/ZQP_ROWS*ZQP_ROWS;
    out->first_position=first+1u;
    for(unsigned i=first;i<p->count && i-first<ZQP_ROWS;i++){
        zqp_row *v=&out->row[out->rows++];
        v->id=p->ordered[i];if(!rec(p,v->id,r))goto failed;
        v->highlighted=(uint8_t)(v->id==id);v->active=(uint8_t)(v->id==p->active_id);
        v->name_length=r[14];
        for(unsigned j=0;j<v->name_length;j++)v->name[j]=(char)r[15u+j];
    }
    return;
failed:
    storage_fault(p);*out=empty;out->outcome=p->outcome;out->store_status=p->store_status;
}
