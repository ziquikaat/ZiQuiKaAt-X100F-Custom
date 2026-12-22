#include "recipe_overlay_session.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

typedef struct {uint8_t blob[ZQ_CAP];size_t n;unsigned iso;int lost;} media_mock;
static int check(void *p){return ((media_mock*)p)->lost?-1:0;}
static int size(void *p,unsigned slot,size_t *n){
 media_mock *m=p;*n=0;if(m->lost)return -1;if(slot)return 1;*n=m->n;return 0;
}
static int read_at(void *p,unsigned slot,size_t off,uint8_t *out,size_t n){
 media_mock *m=p;if(m->lost||slot||off>m->n||n>m->n-off)return -1;
 memcpy(out,m->blob+off,n);return 0;
}
static int iso(void *p,unsigned *out){*out=((media_mock*)p)->iso;return *out?0:-1;}
static void init(zqo_session *s,media_mock *m,zq_read_view *v,zqp_x100f_exposure *e){
 *v=(zq_read_view){m,check,size,read_at};*e=(zqp_x100f_exposure){m,iso};zqo_init(s,v,e);
}
static void assert_intent(zqo_session *s,media_mock *m,uint8_t expected,int status) {
 zqx100f_intent got,ref;uint8_t id;
 assert(zqo_intent(s,&got,&id)==status);assert(id==expected);
 const uint8_t *r=zq_find(m->blob,m->n,expected);assert(r&&zqx100f_project_record(r,&ref)==0);
 assert(memcmp(&got,&ref,sizeof got)==0);
}
static void assert_clear(zqo_session *s){
 zqx100f_intent r;uint8_t id=255;assert(zqo_intent(s,&r,&id)==ZQO_CLOSED);assert(id==0&&r.count==0);
}
static void traverse(media_mock *m,unsigned count){
 zqo_session s;zq_read_view v;zqp_x100f_exposure e;zqp_screen screen;
 init(&s,m,&v,&e);assert(zqo_fn3(&s,1)==ZQO_CLOSED);
 assert(zqo_fn3(&s,0)==ZQO_OPEN);assert(zqo_fn3(&s,0)==ZQO_OPEN);
 assert(zqo_view(&s,&screen)==ZQO_OPEN && screen.count==count);
 assert(zqo_ok(&s,0)==ZQO_NEED_STAGE);assert(zqo_preview(&s)==ZQO_STAGED);
 uint8_t first=screen.selected_id;assert_intent(&s,m,first,ZQO_STAGED);
 assert(zqo_ok(&s,1)==ZQO_STAGED);assert(zqo_ok(&s,0)==ZQO_SELECTED);
 assert_intent(&s,m,first,ZQO_SELECTED);
 assert(zqo_fn3(&s,0)==ZQO_OPEN);assert(zqo_focus(&s,ZQP_FIRST)==ZQO_STAGED);
 unsigned seen[256]={0};
 for(unsigned i=0;i<count;i++){
  if(i)assert(zqo_focus(&s,ZQP_DOWN)==ZQO_STAGED);
  assert(zqo_view(&s,&screen)==ZQO_OPEN);assert(screen.count==count && screen.position==i+1);
  uint8_t id=screen.selected_id;assert(id&&!seen[id]++);assert_intent(&s,m,id,ZQO_STAGED);
 }
 assert(zqo_focus(&s,ZQP_DOWN)==ZQO_STAGED);assert(zqo_view(&s,&screen)==ZQO_OPEN && screen.position==count);
 assert(zqo_focus(&s,ZQP_OK_KEY)==ZQO_BAD_EVENT);
 assert(zqo_back(&s,1)==ZQO_OPEN);
 assert(zqo_back(&s,0)==ZQO_CLOSED);assert_intent(&s,m,first,ZQO_SELECTED);
 assert(zqo_fn3(&s,0)==ZQO_OPEN);assert(zqo_focus(&s,ZQP_LAST)==ZQO_STAGED);
 assert(zqo_view(&s,&screen)==ZQO_OPEN);uint8_t last=screen.selected_id;
 assert(zqo_ok(&s,0)==ZQO_SELECTED);assert_intent(&s,m,last,ZQO_SELECTED);
 m->lost=1;zqx100f_intent x;uint8_t id=255;assert(zqo_intent(&s,&x,&id)==ZQO_MEDIA&&id==0&&x.count==0);
 m->lost=0;assert_clear(&s);
 assert(zqo_fn3(&s,0)==ZQO_OPEN);assert(zqo_preview(&s)==ZQO_STAGED);zqo_disable(&s);assert_clear(&s);
 printf("catalog %u: all records browsed/projected, unique IDs, accept/back/repeat/disable/revocation PASS\n",count);
}
static void iso_test(media_mock *m){
 zqo_session s;zq_read_view v;zqp_x100f_exposure e;zqp_screen screen;
 init(&s,m,&v,&e);m->blob[ZQ_HEADER+3]=3;assert(zq_seal(m->blob,m->n,1)==ZQ_OK);
 assert(zqo_fn3(&s,0)==ZQO_OPEN);
 /* Catalog sort need not match file order, find a DR400 record. */
 for(unsigned i=0;i<s.picker.count;i++){
   assert(zqo_view(&s,&screen)==ZQO_OPEN);
   if(screen.selected_id==m->blob[ZQ_HEADER])break;
   assert(zqo_focus(&s,ZQP_DOWN)==ZQO_STAGED);
 }
 assert(screen.selected_id==m->blob[ZQ_HEADER]);
 m->iso=0;assert(zqo_preview(&s)==ZQO_ISO_UNKNOWN);
 m->iso=799;assert(zqo_preview(&s)==ZQO_ISO_LOW);
 m->iso=800;assert(zqo_preview(&s)==ZQO_STAGED);
 m->iso=799;assert(zqo_ok(&s,0)==ZQO_ISO_LOW);
 m->iso=800;assert(zqo_preview(&s)==ZQO_STAGED);assert(zqo_ok(&s,0)==ZQO_SELECTED);
 m->iso=400;zqx100f_intent x;uint8_t id=255;assert(zqo_intent(&s,&x,&id)==ZQO_ISO_LOW&&id==0);
 m->iso=1600;assert_clear(&s);puts("DR400 guard at preview/confirm/read: PASS");
}
int main(int argc,char **argv){
 assert(argc==2);FILE *f=fopen(argv[1],"rb");assert(f);media_mock m={0};m.iso=1600;
 m.n=fread(m.blob,1,sizeof m.blob,f);assert(feof(f));fclose(f);
 assert(zq_validate(m.blob,m.n)==ZQ_OK);assert(m.n==ZQ_HEADER+107*ZQ_RECORD);
 traverse(&m,107);
 uint8_t r[ZQ_RECORD];memcpy(r,m.blob+ZQ_HEADER,sizeof r);
 m.n=ZQ_CAP;m.blob[8]=255;m.blob[9]=0;m.blob[10]=0;
 for(unsigned i=0;i<255;i++){r[0]=(uint8_t)(i+1);memcpy(m.blob+ZQ_HEADER+i*ZQ_RECORD,r,sizeof r);}
 assert(zq_seal(m.blob,m.n,1)==ZQ_OK);traverse(&m,255);
 iso_test(&m);
 zqo_session s;zq_read_view v;zqp_x100f_exposure e;init(&s,&m,&v,&e);
 assert(zqo_fn3(&s,0)==ZQO_OPEN);assert(zqo_preview(&s)==ZQO_STAGED);
 unsigned idx=s.catalog.index[s.preview_id];assert(idx);
 m.blob[ZQ_HEADER+(idx-1)*ZQ_RECORD+95]=1;
 assert(zqo_ok(&s,0)==ZQO_MEDIA);assert_clear(&s);
 puts("changed record rejects confirmation: PASS");
 return 0;
}
