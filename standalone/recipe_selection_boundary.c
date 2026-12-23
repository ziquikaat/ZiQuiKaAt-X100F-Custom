#include "recipe_selection_boundary.h"
#include <string.h>
#if !defined(ZQ_EXTENDED_FORMAT) || !ZQ_EXTENDED_FORMAT
#error "FJ-095 selection boundary requires the ZQF2 compile profile"
#endif

enum { IDLE, OPENED, ACCEPTED };
typedef struct { uint32_t code; uint8_t id; } binding;
/* Deliberate synthetic codes distinct from row index, recipe ID, and stock. */
static const binding rows[ZQSB_ROW_COUNT]={
 {UINT32_C(0x5a090008),8}, {UINT32_C(0x5a090009),9}, {UINT32_C(0x5a09000a),10}
};
static uint16_t le16(const uint8_t *p) {
 return (uint16_t)((uint16_t)p[0]|(uint16_t)p[1]<<8);
}
static uint32_t le32(const uint8_t *p) {
 return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}
static int check_view(void *p) { return ((zqsb_adapter*)p)->bound?0:-1; }
static int size_view(void *p,unsigned slot,size_t *n) {
 zqsb_adapter *a=p; *n=0;
 if(!a->bound)return -1;
 if(slot)return 1;
 *n=a->pack_size; return 0;
}
static int read_view(void *p,unsigned slot,size_t off,uint8_t *out,size_t n) {
 zqsb_adapter *a=p;
 if(!a->bound||slot||off>a->pack_size||n>a->pack_size-off)return -1;
 memcpy(out,a->pack+off,n);return 0;
}
static int current(const zqsb_adapter *a,uint64_t t) {
 return a&&a->bound&&t&&a->token==t&&a->phase!=IDLE;
}
void zqsb_revoke(zqsb_adapter *a) {
 if(!a)return;
 zqo_disable(&a->session);
 a->token=0;a->revision=0;a->phase=IDLE;a->staged_id=0;
}
static int fail(zqsb_adapter *a,int status) {zqsb_revoke(a);return status;}
int zqsb_init(zqsb_adapter *a,const uint8_t *p,size_t n,const zqp_x100f_exposure *e) {
 if(!a)return ZQSB_INPUT;
 memset(a,0,sizeof *a);
 if(!p||n<ZQ_HEADER||n>ZQ_CAP)return ZQSB_PACK;
 if(zq_validate(p,n)!=ZQ_OK)return ZQSB_PACK;
 memcpy(a->pack,p,n);a->pack_size=n;
 if(zq_validate(a->pack,n)!=ZQ_OK)return ZQSB_PACK;
 /* Reject a valid-looking catalog missing any of the three mapped IDs, or
  * with an unsupported projection. Actual names are read from the pack. */
 for(unsigned i=0;i<ZQSB_ROW_COUNT;i++){
  const uint8_t *r=zq_find(a->pack,n,rows[i].id);zqx100f_intent intent;
  if(!r||zqx100f_project_record(r,&intent)!=0)return ZQSB_PACK;
 }
 if(e)a->exposure=*e;
 a->view=(zq_read_view){a,check_view,size_view,read_view};
 a->bound=1;
 zqo_init(&a->session,&a->view,&a->exposure);
 return ZQSB_CLOSED;
}
int zqsb_start(zqsb_adapter *a,uint64_t *token) {
 if(!token)return ZQSB_INPUT;
 *token=0;
 if(!a||!a->bound)return ZQSB_PACK;
 if(a->phase==OPENED)return ZQSB_STATE;
 zqsb_revoke(a);
 if(a->serial==UINT64_MAX)return ZQSB_STATE;
 /* Reject changed/corrupt private snapshot before opening. */
 if(zq_validate(a->pack,a->pack_size)!=ZQ_OK)return ZQSB_PACK;
 zqo_init(&a->session,&a->view,&a->exposure);
 if(zqo_fn3(&a->session,0)!=ZQO_OPEN)return fail(a,ZQSB_PACK);
 a->token=++a->serial;a->phase=OPENED;*token=a->token;
 return ZQSB_OPEN;
}
static int snapshot_id(const uint8_t *p,size_t n,uint8_t *id) {
 if(!p||n!=ZQSB_RECORD_BYTES)return 0;
 if(p[0]!=ZQSB_FIXTURE_MODE||p[1]!=ZQSB_FIXTURE_ID||
    p[2]!=ZQSB_FIXTURE_SUBTYPE||le16(p+8)!=ZQSB_FIXTURE_PROPERTY)return 0;
 uint32_t row=le32(p+20);
 if(row>=ZQSB_ROW_COUNT||le32(p+12)!=rows[row].code)return 0;
 *id=rows[row].id;return 1;
}
static int traversable(int rc) {
 return rc==ZQO_STAGED||rc==ZQO_ISO_LOW||rc==ZQO_ISO_UNKNOWN;
}
int zqsb_focus(zqsb_adapter *a,uint64_t token,const uint8_t *p,size_t n,uint64_t *revision) {
 if(!revision)return current(a,token)&&a->phase==OPENED?fail(a,ZQSB_INPUT):ZQSB_INPUT;
 *revision=0;
 if(!current(a,token))return ZQSB_STALE;
 if(a->phase!=OPENED)return ZQSB_STATE;
 uint8_t id=0;
 if(!snapshot_id(p,n,&id))return fail(a,ZQSB_RECORD);
 if(a->revision==UINT64_MAX)return fail(a,ZQSB_STATE);
 a->staged_id=0;
 /* Use the real picker through the existing session API; the visual row
  * ordering may differ from file order. Intermediate ISO refusals are not
  * selections and are traversable. Target must actually stage. */
 int rc=zqo_focus(&a->session,ZQP_FIRST);
 if(!traversable(rc))return fail(a,ZQSB_PACK);
 zqp_screen screen;
 for(unsigned i=0;i<ZQ_LIMIT;i++){
  if(zqo_view(&a->session,&screen)!=ZQO_OPEN)return fail(a,ZQSB_PACK);
  if(screen.selected_id==id){
   if(rc!=ZQO_STAGED)return fail(a,ZQSB_POLICY);
   if(a->session.preview_id!=id)return fail(a,ZQSB_STATE);
   a->staged_id=id;*revision=++a->revision;return ZQSB_STAGED;
  }
  if(screen.position>=screen.count)break;
  rc=zqo_focus(&a->session,ZQP_DOWN);
  if(!traversable(rc))return fail(a,ZQSB_PACK);
 }
 return fail(a,ZQSB_PACK);
}
int zqsb_event_handle(zqsb_adapter *a,uint64_t token,uint64_t revision,
                      enum zqsb_event event,int repeat) {
 if(!current(a,token))return ZQSB_STALE;
 if(a->phase!=OPENED)return ZQSB_STATE;
 if(event!=ZQSB_OK_EVENT&&event!=ZQSB_BACK_EVENT)return fail(a,ZQSB_INPUT);
 if(repeat!=0&&repeat!=1)return fail(a,ZQSB_INPUT);
 if(repeat)return ZQSB_IGNORED;
 if(event==ZQSB_BACK_EVENT){
  int rc=zqo_back(&a->session,0);zqsb_revoke(a);
  return rc==ZQO_CLOSED?ZQSB_CLOSED:ZQSB_STATE;
 }
 if(!revision||revision!=a->revision||!a->staged_id)return ZQSB_STALE;
 uint8_t id=a->staged_id;int rc=zqo_ok(&a->session,0);
 if(rc==ZQO_ISO_LOW||rc==ZQO_ISO_UNKNOWN)return fail(a,ZQSB_POLICY);
 if(rc!=ZQO_SELECTED||a->session.selected_id!=id)return fail(a,ZQSB_STATE);
 a->phase=ACCEPTED;return ZQSB_SELECTED;
}
int zqsb_intent(zqsb_adapter *a,uint64_t token,zqx100f_intent *out,uint8_t *id) {
 if(!out||!id)return ZQSB_INPUT;
 memset(out,0,sizeof *out);*id=0;
 if(!current(a,token))return ZQSB_STALE;
 if(!a->staged_id)return ZQSB_CLOSED;
 int rc=zqo_intent(&a->session,out,id);
 if((a->phase==OPENED&&rc==ZQO_STAGED)||(a->phase==ACCEPTED&&rc==ZQO_SELECTED)){
  if(*id==a->staged_id)return a->phase==OPENED?ZQSB_STAGED:ZQSB_SELECTED;
 }
 memset(out,0,sizeof *out);*id=0;
 return fail(a,rc==ZQO_ISO_LOW||rc==ZQO_ISO_UNKNOWN?ZQSB_POLICY:ZQSB_STATE);
}
