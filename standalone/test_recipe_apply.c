#include "recipe_apply.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static uint8_t blob[ZQ_CAP], saved[ZQ_CAP];
static const unsigned N=ZQ_ACTIVE_FIELDS+ZQ_STOCK_WB_MODES*2u+2u;
typedef struct {
    zq_color_state state;
    int reads, writes, fail_read, fail_write, cut, silent_corrupt, rollback_fail, corrupt_custom, corrupt_kelvin, corrupt_protected, drop_scope, refuse_dr400, invalid_readback;
} mock;
static mock m;
static int read_state(void *ctx,zq_color_state *s) {
    mock *x=ctx;
    if(++x->reads==x->fail_read) return -1;
    *s=x->state; return 0;
}
static int write_state(void *ctx,const zq_color_state *s) {
    mock *x=ctx;
    ++x->writes;
    if(x->refuse_dr400) {
        if(x->writes>1) return -1; /* refusal must not trigger a second write */
        if(s->fields[2]==3u) return x->refuse_dr400==1?-1:0;
    }
    if(!x->state.protected_verified||memcmp(x->state.protected_digest,s->protected_digest,ZQ_PROTECTED_DIGEST))return -1;
    if(x->writes==2 && x->rollback_fail) return -1;
    if(x->writes==1 && x->fail_write) {
        unsigned k=(unsigned)x->cut;
        for(unsigned i=0;i<ZQ_ACTIVE_FIELDS && i<k;i++) x->state.fields[i]=s->fields[i];
        for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)
            for(unsigned j=0;j<2;j++)
                if(ZQ_ACTIVE_FIELDS+i*2+j<k) x->state.wb[i][j]=s->wb[i][j];
        if(k>ZQ_ACTIVE_FIELDS+ZQ_STOCK_WB_MODES*2u)x->state.manual_kelvin=s->manual_kelvin;
        if(x->corrupt_protected)x->state.protected_digest[0]^=1;
        return -1;
    }
    x->state=*s;
    if(x->writes==1 && x->silent_corrupt) x->state.wb[7][0]^=1;
    if(x->writes==1 && x->corrupt_custom) x->state.wb[11][0]^=1;
    if(x->writes==1 && x->corrupt_kelvin) x->state.manual_kelvin=4000;
    if(x->writes==1 && x->corrupt_protected)x->state.protected_digest[0]^=1;
    if(x->writes==1 && x->drop_scope)x->state.protected_verified=0;
    if(x->writes==1 && x->invalid_readback)x->state.fields[9]=99;
    return 0;
}
static zq_color_adapter a={&m,read_state,write_state};
static void reset(void) {
    memset(&m,0,sizeof m);
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++) {m.state.wb[i][0]=8;m.state.wb[i][1]=8;}
    m.state.wb[9][0]=3;m.state.wb[10][1]=13;m.state.wb[11][0]=12;
    m.state.manual_kelvin=6500;m.state.protected_verified=1;
    memset(m.state.protected_digest,0x5a,sizeof m.state.protected_digest);
    for(unsigned i=4;i<=10;i++) m.state.fields[i]=8;
    m.state.wb[7][0]=6;
}
static size_t make(void) {
    size_t n=ZQ_HEADER+255*ZQ_RECORD;
    memset(blob,0,n); memcpy(blob,"ZQF1",4); blob[8]=255;
    for(unsigned i=0;i<255;i++) {
        uint8_t *r=blob+ZQ_HEADER+i*ZQ_RECORD;
        r[0]=(uint8_t)(i+1);r[2]=1;
        for(unsigned j=5;j<=11;j++)r[j]=8;
        r[10]=(uint8_t)(2+(i%13));r[11]=(uint8_t)(14-(i%13));
        r[14]=1;r[15]='A';
    }
    assert(zq_seal(blob,n,1)==ZQ_OK);memcpy(saved,blob,n);return n;
}
int main(void) {
    size_t n=make();reset();
    for(unsigned i=1;i<=255;i++) {
        const uint8_t *r=zq_find(blob,n,(uint8_t)i);
        int status=zq_apply_recipe(&a,blob,n,(uint8_t)i);
        assert(status==ZQ_APPLIED || status==ZQ_ALREADY_APPLIED);
        assert(m.state.wb[1][0]==r[10] && m.state.wb[1][1]==r[11]);
        assert(m.state.wb[7][0]==6);
        assert(m.state.wb[9][0]==3&&m.state.wb[10][1]==13&&m.state.wb[11][0]==12);
        assert(m.state.manual_kelvin==6500&&m.state.protected_digest[0]==0x5a);
    }
    assert(!memcmp(blob,saved,n));
    int count=m.writes;assert(zq_apply_recipe(&a,blob,n,255)==ZQ_ALREADY_APPLIED&&m.writes==count);
    assert(zq_apply_recipe(&a,blob,n,0)==ZQ_APPLY_INVALID&&m.writes==count);
    blob[n-1]^=1;assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_INVALID&&m.writes==count);
    memcpy(blob,saved,n);
    uint8_t dr400[ZQ_RECORD];memcpy(dr400,blob+ZQ_HEADER,ZQ_RECORD);
    dr400[3]=3u; /* valid recipe: receiver has a policy that can refuse DR400 */
    for(int refusal=1;refusal<=2;refusal++) {
        reset();m.refuse_dr400=refusal;zq_color_state a_before=m.state;
        assert(zq_apply_record(&a,dr400)==ZQ_ROLLBACK_VERIFIED);
        assert(!memcmp(&a_before,&m.state,sizeof a_before)&&m.writes==1&&m.reads==2);
    }
    reset();m.refuse_dr400=1;m.fail_read=2;
    assert(zq_apply_record(&a,dr400)==ZQ_APPLY_UNCERTAIN&&m.writes==1);
    for(unsigned k=0;k<=N;k++) {
        reset();zq_color_state before=m.state;m.fail_write=1;m.cut=(int)k;
        int status=zq_apply_recipe(&a,blob,n,1);
        /* Exact cut classification: k<=1 unchanged valid; k=2..9 valid partial
           (mode changed, WB fields/pair still 8/8); k=10..16 internally
           inconsistent (fields 9/10 are 2/14 before wb[1] is fully copied),
           so fail closed with no second write; k>=17 valid partial/desired. */
        if(k>=10&&k<=16) {
            assert(status==ZQ_APPLY_UNCERTAIN&&m.writes==1);
            assert(memcmp(&before,&m.state,sizeof before));
            assert(m.state.protected_digest[0]==0x5a);
        } else {
            assert(status==ZQ_ROLLBACK_VERIFIED);
            assert(!memcmp(&before,&m.state,sizeof before)&&m.writes==(k<=1?1:2));
        }
    }
    reset();m.fail_read=1;assert(zq_apply_recipe(&a,blob,n,1)==ZQ_PRECHECK_FAILED&&!m.writes);
    reset();m.state.wb[0][0]=7;assert(zq_apply_recipe(&a,blob,n,1)==ZQ_PRECHECK_FAILED&&!m.writes);
    reset();zq_color_state before=m.state;m.silent_corrupt=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_ROLLBACK_VERIFIED&&!memcmp(&before,&m.state,sizeof before));
    reset();m.fail_read=2;before=m.state;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==1);
    assert(memcmp(&before,&m.state,sizeof before));
    reset();m.invalid_readback=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==1);
    assert(m.state.protected_digest[0]==0x5a);
    reset();m.silent_corrupt=1;m.rollback_fail=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==2);
    reset();m.silent_corrupt=1;m.fail_read=3;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==2);
    reset();m.state.protected_verified=0;assert(zq_apply_recipe(&a,blob,n,1)==ZQ_PRECHECK_FAILED&&!m.writes);
    reset();m.state.fields[1]=9;assert(zq_apply_recipe(&a,blob,n,1)==ZQ_PRECHECK_FAILED&&!m.writes);
    reset();m.state.manual_kelvin=0;assert(zq_apply_recipe(&a,blob,n,1)==ZQ_PRECHECK_FAILED&&!m.writes);
    reset();before=m.state;m.corrupt_custom=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_ROLLBACK_VERIFIED&&!memcmp(&before,&m.state,sizeof before));
    reset();before=m.state;m.corrupt_kelvin=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_ROLLBACK_VERIFIED&&!memcmp(&before,&m.state,sizeof before));
    reset();m.corrupt_protected=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==1);
    reset();m.drop_scope=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==1);
    reset();m.fail_write=1;m.corrupt_protected=1;
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLY_UNCERTAIN&&m.writes==1);
    reset();uint8_t kelvin[ZQ_RECORD];memcpy(kelvin,blob+ZQ_HEADER,ZQ_RECORD);
    kelvin[2]=8;kelvin[12]=0x88;kelvin[13]=0x13;
    assert(zq_apply_record(&a,kelvin)==ZQ_APPLIED&&m.state.manual_kelvin==5000);
    assert(zq_apply_recipe(&a,blob,n,1)==ZQ_APPLIED&&m.state.manual_kelvin==5000);
    assert(!memcmp(blob,saved,n));
    puts("PASS: 255 selections, all 12 WB shifts, retained Kelvin, 40 partial-write cases, fail-closed read/invalid readback, protected-scope, readback and rollback");
    return 0;
}
