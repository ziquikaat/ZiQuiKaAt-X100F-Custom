#include "recipe_overlay_session.h"
#include <string.h>

static void clear_preview(zqo_session *s) {
 s->preview_id=0; memset(&s->preview,0,sizeof s->preview);
 memset(s->candidate,0,sizeof s->candidate);
}
static void close_scene(zqo_session *s) {
 clear_preview(s); zqp_media_changed(&s->picker); s->opened=0;
}
static void clear_all(zqo_session *s) {
 close_scene(s); s->selected_id=0; memset(&s->selected,0,sizeof s->selected);
 memset(s->selected_record,0,sizeof s->selected_record);
}
static int media(zqo_session *s) {
 if(s->view->check(s->view->context)!=0){clear_all(s);return ZQO_MEDIA;}
 return ZQO_OPEN;
}
static int avail(zqo_session *s) {
 if(!s||!s->bound)return ZQO_UNBOUND;
 return s->busy?ZQO_BUSY:ZQO_OPEN;
}
static int begin(zqo_session *s) {
 int rc=avail(s);if(rc!=ZQO_OPEN)return rc;
 s->busy=1;rc=media(s);if(rc!=ZQO_OPEN)s->busy=0;return rc;
}
static int done(zqo_session *s,int rc){s->busy=0;return rc;}
static int fetch(zqo_session *s,uint8_t r[ZQ_RECORD]) {
 if(!s->opened||!s->picker.opened||s->picker.cursor>=s->picker.count)return 0;
 return zq_compact_record(&s->catalog,s->picker.ordered[s->picker.cursor],r)==ZQ_OK;
}
static int guard(zqo_session *s,const uint8_t r[ZQ_RECORD]) {
 if(r[3]<2)return ZQO_OPEN;
 unsigned iso=0;
 int known=s->exposure.read_min_effective_iso &&
   s->exposure.read_min_effective_iso(s->exposure.context,&iso)==0 && iso;
 if(media(s)!=ZQO_OPEN)return ZQO_MEDIA;
 if(!known)return ZQO_ISO_UNKNOWN;
 return iso<(r[3]==2?400u:800u)?ZQO_ISO_LOW:ZQO_OPEN;
}
static int stage(zqo_session *s) {
 uint8_t r[ZQ_RECORD],after[ZQ_RECORD]; zqx100f_intent intent;
 clear_preview(s);
 if(!fetch(s,r)){clear_all(s);return ZQO_MEDIA;}
 int rc=guard(s,r);if(rc!=ZQO_OPEN)return rc;
 if(!fetch(s,after)||memcmp(r,after,sizeof r)){clear_all(s);return ZQO_MEDIA;}
 if(zqx100f_project_record(r,&intent)!=0){clear_all(s);return ZQO_MEDIA;}
 memcpy(s->candidate,r,sizeof r);s->preview=intent;s->preview_id=r[0];
 return ZQO_STAGED;
}
void zqo_init(zqo_session *s,const zq_read_view *v,const zqp_x100f_exposure *e) {
 if(!s)return;
 memset(s,0,sizeof *s);s->view=v;if(e)s->exposure=*e;
 s->bound=v&&v->check&&v->size&&v->read;zqp_init_x100f(&s->picker,e);
}
int zqo_fn3(zqo_session *s,int repeat) {
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 if(repeat||s->opened)return done(s,s->opened?ZQO_OPEN:ZQO_CLOSED);
 if(zqp_open_compact(&s->picker,s->view,&s->catalog)!=ZQP_VIEW){
   clear_all(s);return done(s,ZQO_MEDIA);
 }
 s->opened=1;return done(s,ZQO_OPEN);
}
int zqo_focus(zqo_session *s,enum zqp_event e) {
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 if(!s->opened)return done(s,ZQO_CLOSED);
 if(e!=ZQP_UP&&e!=ZQP_DOWN&&e!=ZQP_PREV_PAGE&&e!=ZQP_NEXT_PAGE&&e!=ZQP_FIRST&&e!=ZQP_LAST)
   return done(s,ZQO_BAD_EVENT);
 /* Only pure navigation permits a call into picker. Never pass OK/PIN or adapter. */
 if(zqp_event_handle(&s->picker,e,0,0)!=ZQP_VIEW){clear_all(s);return done(s,ZQO_MEDIA);}
 return done(s,stage(s));
}
int zqo_preview(zqo_session *s) {
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 return done(s,s->opened?stage(s):ZQO_CLOSED);
}
int zqo_ok(zqo_session *s,int repeat) {
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 if(!s->opened)return done(s,ZQO_CLOSED);
 if(repeat)return done(s,s->preview_id?ZQO_STAGED:ZQO_OPEN);
 if(!s->preview_id)return done(s,ZQO_NEED_STAGE);
 uint8_t r[ZQ_RECORD],after[ZQ_RECORD]; zqx100f_intent intent;
 if(!fetch(s,r)||memcmp(r,s->candidate,sizeof r)){clear_all(s);return done(s,ZQO_MEDIA);}
 rc=guard(s,r);if(rc!=ZQO_OPEN){clear_preview(s);return done(s,rc);}
 if(!fetch(s,after)||memcmp(r,after,sizeof r)||zqx100f_project_record(r,&intent)!=0){
   clear_all(s);return done(s,ZQO_MEDIA);
 }
 s->selected=intent;s->selected_id=r[0];memcpy(s->selected_record,r,sizeof r);close_scene(s);
 return done(s,ZQO_SELECTED);
}
int zqo_back(zqo_session *s,int repeat) {
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 if(s->opened&&!repeat)close_scene(s);
 return done(s,s->opened?ZQO_OPEN:ZQO_CLOSED);
}
int zqo_view(zqo_session *s,zqp_screen *out) {
 if(!out)return ZQO_BAD_EVENT;
 memset(out,0,sizeof *out);
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 if(!s->opened)return done(s,ZQO_CLOSED);
 zqp_view(&s->picker,out);
 if(!s->picker.opened||media(s)!=ZQO_OPEN){
   clear_all(s);memset(out,0,sizeof *out);return done(s,ZQO_MEDIA);
 }
 /* Do not label numeric selection as actual active/committed native color. */
 return done(s,ZQO_OPEN);
}
int zqo_intent(zqo_session *s,zqx100f_intent *out,uint8_t *id) {
 if(!out||!id)return ZQO_BAD_EVENT;
 memset(out,0,sizeof *out);*id=0;
 int rc=begin(s);if(rc!=ZQO_OPEN)return rc;
 if(s->preview_id){
   rc=guard(s,s->candidate);if(rc!=ZQO_OPEN){clear_preview(s);return done(s,rc);}
   *out=s->preview;*id=s->preview_id;return done(s,ZQO_STAGED);
 }
 if(s->selected_id){
   rc=guard(s,s->selected_record);if(rc!=ZQO_OPEN){clear_all(s);return done(s,rc);}
   *out=s->selected;*id=s->selected_id;return done(s,ZQO_SELECTED);
 }
 return done(s,ZQO_CLOSED);
}
/* Call only after prior synchronous operation returned. No callbacks or writes. */
void zqo_media_lost(zqo_session *s){if(s&&!s->busy)clear_all(s);}
void zqo_disable(zqo_session *s){if(s&&!s->busy)clear_all(s);}
