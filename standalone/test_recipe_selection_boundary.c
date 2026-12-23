#include "recipe_selection_boundary.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static zqsb_adapter a;
static uint8_t pack[ZQ_CAP+1], mutated[ZQ_CAP+1];
static size_t n;
static unsigned effective_iso=1600;
static int iso(void *p,unsigned *out){*out=*(unsigned*)p;return *out?0:-1;}
static const zqp_x100f_exposure exposure={&effective_iso,iso};
static void put16(uint8_t *p,uint16_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);}
static void put32(uint8_t *p,uint32_t v){
 for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));
}
static void fixture(uint8_t r[40],unsigned row){
 static const uint32_t code[]={UINT32_C(0x5a090008),UINT32_C(0x5a090009),UINT32_C(0x5a09000a)};
 assert(row<3);
 memset(r,0,40);r[0]=ZQSB_FIXTURE_MODE;r[1]=ZQSB_FIXTURE_ID;r[2]=ZQSB_FIXTURE_SUBTYPE;
 put16(r+8,ZQSB_FIXTURE_PROPERTY);put32(r+12,code[row]);put32(r+20,row);
}
static uint64_t open(void){
 uint64_t t=0;assert(zqsb_start(&a,&t)==ZQSB_OPEN&&t);return t;
}
static uint64_t focus(uint64_t t,unsigned row){
 uint8_t r[40];uint64_t rev=0;fixture(r,row);
 assert(zqsb_focus(&a,t,r,sizeof r,&rev)==ZQSB_STAGED&&rev);return rev;
}
static void intent(uint64_t t,uint8_t expected,int status){
 zqx100f_intent got,want;uint8_t id=0;
 const uint8_t *r=zq_find(pack,n,expected);assert(r&&zqx100f_project_record(r,&want)==0);
 assert(zqsb_intent(&a,t,&got,&id)==status&&id==expected);
 assert(got.count==want.count&&got.needs_special_policy==want.needs_special_policy&&got.wb_source==want.wb_source);
 for(unsigned i=0;i<got.count;i++){
  assert(got.value[i].property==want.value[i].property&&got.value[i].storage==want.value[i].storage&&got.value[i].internal==want.value[i].internal);
 }
}
static void absent(uint64_t t,int expected){
 zqx100f_intent got;uint8_t id=255;memset(&got,0xff,sizeof got);
 assert(zqsb_intent(&a,t,&got,&id)==expected&&id==0&&got.count==0);
}
static void rejected_snapshot(uint8_t r[40],size_t len){
 uint64_t t=open(),rev=99;focus(t,0);
 assert(zqsb_focus(&a,t,r,len,&rev)==ZQSB_RECORD&&rev==0);
 assert(zqsb_event_handle(&a,t,1,ZQSB_OK_EVENT,0)==ZQSB_STALE);
 absent(t,ZQSB_STALE);
}
static void pack_negatives(void){
 memset(mutated,0,n);mutated[0]='X';assert(zqsb_init(&a,mutated,n,&exposure)==ZQSB_PACK);
 uint64_t t=9;assert(zqsb_start(&a,&t)==ZQSB_PACK&&t==0);
 memcpy(mutated,pack,n);mutated[12]^=1;assert(zqsb_init(&a,mutated,n,&exposure)==ZQSB_PACK);
 assert(zqsb_init(&a,pack,n-1,&exposure)==ZQSB_PACK);
 memcpy(mutated,pack,n);mutated[3]='1';assert(zqsb_init(&a,mutated,n,&exposure)==ZQSB_PACK);
 memcpy(mutated,pack,n);mutated[ZQ_HEADER+ZQ_RECORD]=mutated[ZQ_HEADER];
 assert(zqsb_init(&a,mutated,n,&exposure)==ZQSB_PACK);
 /* A structurally valid, resealed catalog with missing required ID8. */
 memcpy(mutated,pack,n);assert(mutated[ZQ_HEADER+7*ZQ_RECORD]==8);
 mutated[ZQ_HEADER+7*ZQ_RECORD]=200;assert(zq_seal(mutated,n,1)==ZQ_OK);
 assert(zqsb_init(&a,mutated,n,&exposure)==ZQSB_PACK);
 puts("pack negatives: fake magic/CRC/truncation/wrong profile/duplicate/missing required ID PASS");
}
int main(int argc,char **argv){
 if(argc!=2){fputs("usage: selection-test PACK\n",stderr);return 2;}
 FILE *f=fopen(argv[1],"rb");if(!f){perror("pack");return 2;}
 n=fread(pack,1,sizeof pack,f);int err=ferror(f);fclose(f);
 if(err||n>ZQ_CAP||zq_validate(pack,n)!=ZQ_OK||zqsb_init(&a,pack,n,&exposure)!=ZQSB_CLOSED){
  fputs("REJECT invalid pack\n",stderr);return 3;
 }
 if(n!=ZQ_HEADER+107*ZQ_RECORD){fputs("REJECT not exact 107 test geometry\n",stderr);return 3;}
 const char *names[]={"Vintage Kodachrome","Kodak Gold 200","Classic Chrome"};
 for(unsigned i=0;i<3;i++){
  const uint8_t *r=zq_find(pack,n,(uint8_t)(i+8));size_t len=strlen(names[i]);
  assert(r&&r[14]==len&&!memcmp(r+15,names[i],len)&&r[1]==5);
 }
 pack_negatives();
 assert(zqsb_init(&a,pack,n,&exposure)==ZQSB_CLOSED);
 uint64_t t=open(),other=99;
 assert(zqsb_start(&a,&other)==ZQSB_STATE&&other==0);
 absent(t,ZQSB_CLOSED);
 assert(zqsb_event_handle(&a,t,0,ZQSB_OK_EVENT,0)==ZQSB_STALE);
 uint64_t r0=focus(t,0);intent(t,8,ZQSB_STAGED);
 assert(zqsb_event_handle(&a,t,r0,ZQSB_OK_EVENT,1)==ZQSB_IGNORED);
 uint64_t r1=focus(t,1);assert(r1!=r0);intent(t,9,ZQSB_STAGED);
 assert(zqsb_event_handle(&a,t,r0,ZQSB_OK_EVENT,0)==ZQSB_STALE);
 intent(t,9,ZQSB_STAGED);
 uint64_t r2=focus(t,2);intent(t,10,ZQSB_STAGED);
 assert(zqsb_event_handle(&a,t,r2,ZQSB_OK_EVENT,0)==ZQSB_SELECTED);
 intent(t,10,ZQSB_SELECTED);
 assert(zqsb_event_handle(&a,t,r2,ZQSB_OK_EVENT,0)==ZQSB_STATE);
 uint64_t stale=t;t=open();assert(stale!=t);absent(stale,ZQSB_STALE);
 assert(zqsb_event_handle(&a,stale,r2,ZQSB_BACK_EVENT,0)==ZQSB_STALE);
 focus(t,0);assert(zqsb_event_handle(&a,t,0,ZQSB_BACK_EVENT,1)==ZQSB_IGNORED);
 assert(zqsb_event_handle(&a,t,0,ZQSB_BACK_EVENT,0)==ZQSB_CLOSED);absent(t,ZQSB_STALE);
 t=open();focus(t,1);zqsb_revoke(&a);absent(t,ZQSB_STALE);
 puts("three real recipe projections, OK/Back/repeat/stale revision/session/revoke PASS");
 uint8_t r[40];fixture(r,0);rejected_snapshot(r,39);
 fixture(r,0);rejected_snapshot(r,41);
 memset(r,0,40);rejected_snapshot(r,40);
 for(unsigned i=0;i<3;i++){
  static const uint16_t prop[]={0x1e2,0x1d6,6};
  fixture(r,0);put16(r+8,prop[i]);rejected_snapshot(r,40);
 }
 fixture(r,0);r[1]=0x0c;rejected_snapshot(r,40);
 fixture(r,0);r[2]=0;rejected_snapshot(r,40);
 fixture(r,0);put32(r+20,3);rejected_snapshot(r,40);
 fixture(r,0);put32(r+12,0x5a090009);rejected_snapshot(r,40);
 t=open();fixture(r,0);uint64_t rev=5;
 assert(zqsb_focus(&a,t,NULL,40,&rev)==ZQSB_RECORD&&rev==0);absent(t,ZQSB_STALE);
 t=open();focus(t,0);fixture(r,1);
 assert(zqsb_focus(&a,t,r,40,NULL)==ZQSB_INPUT);absent(t,ZQSB_STALE);
 puts("snapshot negatives: short/long/default/stock/identity/subtype/range/index-value/null PASS");
 /* Force DR400 only in a synthetic resealed pack. Recheck at OK. */
 memcpy(mutated,pack,n);mutated[ZQ_HEADER+7*ZQ_RECORD+3]=3;
 assert(zq_seal(mutated,n,1)==ZQ_OK);
 assert(zqsb_init(&a,mutated,n,&exposure)==ZQSB_CLOSED);
 t=open();rev=focus(t,0);effective_iso=799;
 assert(zqsb_event_handle(&a,t,rev,ZQSB_OK_EVENT,0)==ZQSB_POLICY);
 absent(t,ZQSB_STALE);effective_iso=1600;
 puts("DR400 policy recheck: low ISO refuses confirm PASS");
 puts("FJ-095 host selection boundary PASS; native not qualified");
 return 0;
}
