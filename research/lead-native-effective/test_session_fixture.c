/* Host fixture, not native UI or storage. */
#include "native_session_bridge.h"
#include <string.h>
static zqo_session session;
static zq_read_view view;
static zqp_x100f_exposure exposure;
static const uint8_t *blob;
static size_t length;
static unsigned current_iso;
static int lost;
static int check(void *p){(void)p;return lost?-1:0;}
static int size(void *p,unsigned slot,size_t *n){(void)p;*n=0;if(lost)return -1;if(slot)return 1;*n=length;return 0;}
static int read_at(void *p,unsigned slot,size_t off,uint8_t *out,size_t n){(void)p;if(lost||slot||off>length||n>length-off)return -1;memcpy(out,blob+off,n);return 0;}
static int iso(void *p,unsigned *out){(void)p;*out=current_iso;return *out?0:-1;}
int fixture_init(const uint8_t *p,size_t n,unsigned iso_value){
 if(!p||n!=ZQ_HEADER+50*ZQ_RECORD||zq_validate(p,n)!=ZQ_OK)return -1;
 blob=p;length=n;current_iso=iso_value;lost=0;
 view=(zq_read_view){0,check,size,read_at};exposure=(zqp_x100f_exposure){0,iso};
 zqo_init(&session,&view,&exposure);return 0;
}
int fixture_event(unsigned e){
 switch(e){case 0:return zqo_fn3(&session,0);case 1:return zqo_preview(&session);
 case 2:return zqo_focus(&session,ZQP_DOWN);case 3:return zqo_ok(&session,0);
 case 4:return zqo_back(&session,0);case 5:zqo_disable(&session);return 0;
 case 6:return zqo_fn3(&session,1);case 7:return zqo_ok(&session,1);
 case 8:return zqo_back(&session,1);case 9:lost=1;return 0;
 case 10:lost=0;return 0;case 11:return zqo_focus(&session,ZQP_LAST);
 default:return ZQO_BAD_EVENT;}
}
int fixture_prepare(zqn_snapshot *s){return zqn_prepare(&session,s);}
