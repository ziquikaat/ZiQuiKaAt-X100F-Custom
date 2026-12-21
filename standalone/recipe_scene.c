#include "recipe_scene.h"

static int result(zqs_scene *s,int rc){s->result=rc;return rc;}
static int lock(zqs_scene *s){
    s->locked=1;s->opened=0;s->picker.uncertain=1;
    zqp_media_changed(&s->picker);
    return result(s,ZQS_LOCKED);
}
static void clear_selection(zqs_scene *s){
    s->staged=0;
    for(unsigned i=0;i<ZQ_RECORD;i++)s->candidate[i]=0;
}
static int same_record(const uint8_t *a,const uint8_t *b){
    for(unsigned i=0;i<ZQ_RECORD;i++)if(a[i]!=b[i])return 0;
    return 1;
}
static int baseline_unchanged(zqs_scene *s){
    zq_color_state readback={0};
    return s->color->read(s->color->context,&readback)==0 &&
           zq_color_state_valid(&readback) && zq_color_state_equal(&s->baseline,&readback);
}
static int committed_unchanged(zqs_scene *s,const uint8_t *r){
    zq_color_state desired=s->baseline,observed={0};
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)desired.fields[i]=r[i+1u];
    unsigned mode=desired.fields[1];
    desired.wb[mode][0]=desired.fields[9];desired.wb[mode][1]=desired.fields[10];
    if(mode==8u)desired.manual_kelvin=(uint16_t)(desired.fields[11]|((unsigned)desired.fields[12]<<8));
    return s->color->read(s->color->context,&observed)==0 &&
           zq_color_state_valid(&observed) && zq_color_state_equal(&desired,&observed);
}
static int close_clean(zqs_scene *s,int rc){
    zqp_media_changed(&s->picker);s->opened=0;clear_selection(s);
    return result(s,rc);
}
/* Caller busy: at most one clear attempt. Always check the independent active
 * state, even after a clear reports success. Never silently repair unexpected
 * active changes using preview callbacks or the generic write callback. */
static int clear_stage(zqs_scene *s){
    const unsigned was=s->staged;
    clear_selection(s);
    if(was && s->preview->clear(s->preview->context)!=0)return lock(s);
    if(!baseline_unchanged(s))return lock(s);
    return ZQS_READY;
}
static int refetch(zqs_scene *s,uint8_t r[ZQ_RECORD]){
    if(!s->picker.opened || s->picker.cursor>=s->picker.count)return 0;
    unsigned id=s->picker.ordered[s->picker.cursor];
    return zq_compact_record(&s->catalog,(uint8_t)id,r)==ZQ_OK;
}
static int storage_fail(zqs_scene *s){
    if(clear_stage(s)!=ZQS_READY)return ZQS_LOCKED;
    return close_clean(s,ZQS_STORAGE);
}
static int guard(zqs_scene *s,const uint8_t *r){
    if(r[3]<2)return ZQS_READY;
    unsigned iso=0;
    const zqp_x100f_exposure *e=&s->picker.exposure;
    int known=e->read_min_effective_iso && e->read_min_effective_iso(e->context,&iso)==0 && iso;
    if(s->view->check(s->view->context)!=0)return ZQS_STORAGE;
    if(!known)return ZQS_ISO_UNRESOLVED;
    return iso<(r[3]==2?400u:800u)?ZQS_ISO_LOW:ZQS_READY;
}
static int stage_current(zqs_scene *s){
    uint8_t r[ZQ_RECORD],after[ZQ_RECORD];
    if(clear_stage(s)!=ZQS_READY)return ZQS_LOCKED;
    if(!refetch(s,r))return close_clean(s,ZQS_STORAGE);
    int g=guard(s,r);
    if(!baseline_unchanged(s))return lock(s);
    if(g==ZQS_STORAGE)return close_clean(s,ZQS_STORAGE);
    if(g!=ZQS_READY)return result(s,g);
    if(!refetch(s,after)||!same_record(r,after))return close_clean(s,ZQS_STORAGE);
    /* The attempted preview must be clearable even when show fails. */
    s->staged=1;
    int shown=s->preview->show(s->preview->context,r);
    if(!baseline_unchanged(s)){
        /* One clear of the temporary override, never a speculative write. */
        clear_selection(s);
        (void)s->preview->clear(s->preview->context);
        return lock(s);
    }
    if(!refetch(s,after)||!same_record(r,after))return storage_fail(s);
    if(shown!=0){
        if(clear_stage(s)!=ZQS_READY)return ZQS_LOCKED;
        return result(s,ZQS_PREVIEW_FAILED);
    }
    for(unsigned i=0;i<ZQ_RECORD;i++)s->candidate[i]=r[i];
    return result(s,ZQS_PREVIEW);
}
void zqs_init(zqs_scene *s,const zq_read_view *v,const zq_color_adapter *a,
              const zqp_x100f_exposure *e,const zqs_preview *p){
    if(!s)return;
    const zqs_scene fresh={0};*s=fresh;
    s->view=v;s->color=a;s->preview=p;
    zqp_init_x100f(&s->picker,e);
    s->bound=v&&v->check&&v->read&&v->size&&a&&a->read&&a->write&&p&&p->show&&p->clear&&p->confirm_committed;
    s->result=s->bound?ZQS_CLOSED:ZQS_UNBOUND;
}
static int available(zqs_scene *s){
    if(!s)return ZQS_BAD_EVENT;
    if(s->busy)return ZQS_BUSY;
    if(s->locked)return ZQS_LOCKED;
    if(!s->bound)return ZQS_UNBOUND;
    return ZQS_READY;
}
static int entered(zqs_scene *s){
    int rc=available(s);if(rc!=ZQS_READY)return rc;
    return s->opened?ZQS_READY:ZQS_CLOSED;
}
int zqs_fn3(zqs_scene *s,int repeat){
    int rc=available(s);if(rc!=ZQS_READY)return rc;
    if(repeat||s->opened)return s->result;
    s->busy=1;
    if(s->color->read(s->color->context,&s->baseline)!=0 ||
       !zq_color_state_valid(&s->baseline))rc=result(s,ZQS_REJECTED);
    else {
        int opened=zqp_open_compact(&s->picker,s->view,&s->catalog);
        if(!baseline_unchanged(s))rc=lock(s);
        else if(opened!=ZQP_VIEW)rc=close_clean(s,ZQS_STORAGE);
        else{s->opened=1;rc=result(s,ZQS_READY);}
    }
    s->busy=0;return rc;
}
int zqs_quick_choices(zqs_scene *s,uint8_t out[ZQP_QUICK_COUNT]){
    if(!out)return ZQS_BAD_EVENT;
    for(unsigned i=0;i<ZQP_QUICK_COUNT;i++)out[i]=0;
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    s->busy=1;
    if(zqp_beginner_view(&s->picker,out)!=ZQP_VIEW)rc=storage_fail(s);
    else rc=ZQS_READY;
    s->busy=0;return rc;
}
static int handle_focus(zqs_scene *s,int rc){
    if(rc==ZQP_VIEW)return stage_current(s);
    if(rc==ZQP_QUICK_UNAVAILABLE){
        if(clear_stage(s)!=ZQS_READY)return ZQS_LOCKED;
        return result(s,ZQS_QUICK_UNAVAILABLE);
    }
    if(rc==ZQP_STORAGE_ERROR)return storage_fail(s);
    return result(s,ZQS_BAD_EVENT);
}
int zqs_quick(zqs_scene *s,enum zqp_quick_slot slot){
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    s->busy=1;rc=handle_focus(s,zqp_beginner_focus(&s->picker,slot));
    s->busy=0;return rc;
}
int zqs_move(zqs_scene *s,enum zqp_event e){
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    if(e!=ZQP_UP&&e!=ZQP_DOWN&&e!=ZQP_PREV_PAGE&&e!=ZQP_NEXT_PAGE&&e!=ZQP_FIRST&&e!=ZQP_LAST)
        return result(s,ZQS_BAD_EVENT);
    s->busy=1;
    unsigned cursor=s->picker.cursor;
    int moved=zqp_event_handle(&s->picker,e,0,0);
    if(moved==ZQP_VIEW && s->staged && s->picker.cursor==cursor){
        /* The cursor hit a list boundary. Do not clear/repaint a valid
         * preview, but never retain it across stale media or exposure. */
        uint8_t r[ZQ_RECORD];
        if(!refetch(s,r)||!same_record(r,s->candidate))rc=storage_fail(s);
        else {
            int g=guard(s,r);
            if(g==ZQS_STORAGE || !refetch(s,r) || !same_record(r,s->candidate))
                rc=storage_fail(s);
            else if(g!=ZQS_READY || !baseline_unchanged(s))
                rc=clear_stage(s)==ZQS_READY ? result(s,g==ZQS_READY?ZQS_PREVIEW_FAILED:g) : ZQS_LOCKED;
            else rc=result(s,ZQS_PREVIEW);
        }
    }else rc=handle_focus(s,moved);
    s->busy=0;return rc;
}
int zqs_view(zqs_scene *s,zqp_screen *out){
    if(!out)return ZQS_BAD_EVENT;
    const zqp_screen empty={0};*out=empty;
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    s->busy=1;zqp_view(&s->picker,out);
    if(!s->picker.opened)rc=storage_fail(s);
    else rc=s->result;
    s->busy=0;return rc;
}
int zqs_preview_current(zqs_scene *s){
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    s->busy=1;rc=stage_current(s);s->busy=0;return rc;
}
int zqs_ok(zqs_scene *s,int repeat){
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    if(repeat)return s->result;
    if(!s->staged)return result(s,ZQS_PREVIEW_REQUIRED);
    s->busy=1;
    uint8_t r[ZQ_RECORD],after[ZQ_RECORD];
    if(!refetch(s,r)||!same_record(r,s->candidate))rc=storage_fail(s);
    else if(clear_stage(s)!=ZQS_READY)rc=ZQS_LOCKED;
    else if(!refetch(s,after)||!same_record(r,after))rc=close_clean(s,ZQS_STORAGE);
    else {
        /* Recheck actual effective ISO and the stable media lease in the
         * existing X100F picker, after removing the temporary preview. */
        int p=zqp_shooting_event_handle(&s->picker,ZQP_OK_KEY,0,s->color);
        if(p==ZQP_APPLY_OK||p==ZQP_ALREADY){
            if(s->preview->confirm_committed(s->preview->context,r)!=0||!committed_unchanged(s,r)||s->view->check(s->view->context)!=0)rc=lock(s);
            else {s->opened=0;rc=result(s,ZQS_COMMITTED);}
        }else if(p==ZQP_UNCERTAIN||p==ZQP_LOCKED)rc=lock(s);
        else if(p==ZQP_STORAGE_ERROR)rc=baseline_unchanged(s)?close_clean(s,ZQS_STORAGE):lock(s);
        else if(p==ZQP_DR_ISO_TOO_LOW)rc=baseline_unchanged(s)?result(s,ZQS_ISO_LOW):lock(s);
        else if(p==ZQP_DR_ISO_UNRESOLVED)rc=baseline_unchanged(s)?result(s,ZQS_ISO_UNRESOLVED):lock(s);
        else if(p==ZQP_ROLLED_BACK)rc=baseline_unchanged(s)?result(s,ZQS_ROLLED_BACK):lock(s);
        else rc=baseline_unchanged(s)?result(s,ZQS_REJECTED):lock(s);
    }
    s->busy=0;return rc;
}
int zqs_back(zqs_scene *s,int repeat){
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    if(repeat)return s->result;
    s->busy=1;
    if(clear_stage(s)!=ZQS_READY)rc=ZQS_LOCKED;
    else rc=close_clean(s,ZQS_CLOSED);
    s->busy=0;return rc;
}
int zqs_media_lost(zqs_scene *s){
    int rc=entered(s);if(rc!=ZQS_READY)return rc;
    s->busy=1;rc=storage_fail(s);s->busy=0;return rc;
}
int zqs_shooting_allowed(const zqs_scene *s){
    return s&&s->bound&&!s->opened&&!s->locked&&!s->busy;
}
