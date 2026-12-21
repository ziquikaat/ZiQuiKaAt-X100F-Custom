#include "recipe_apply.h"

static int equal(const zq_color_state *a,const zq_color_state *b) {
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++)
        if(a->fields[i]!=b->fields[i]) return 0;
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)
        for(unsigned j=0;j<2;j++) if(a->wb[i][j]!=b->wb[i][j]) return 0;
    if(a->manual_kelvin!=b->manual_kelvin || a->protected_verified!=b->protected_verified)return 0;
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++)if(a->protected_digest[i]!=b->protected_digest[i])return 0;
    return 1;
}
static int valid(const zq_color_state *s) {
    if(!zq_fields_valid(s->fields))return 0;
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)
        for(unsigned j=0;j<2;j++) if(!zq_wb_valid(s->wb[i][j])) return 0;
    if(s->protected_verified!=1u || !s->manual_kelvin)return 0;
#if defined(ZQ_EXTENDED_FORMAT) && ZQ_EXTENDED_FORMAT
    if(!zq_kelvin_valid(s->manual_kelvin))return 0;
#endif
    unsigned mode=s->fields[1];
    if(mode==8u && s->manual_kelvin!=(uint16_t)(s->fields[11]|((unsigned)s->fields[12]<<8)))return 0;
    return mode<ZQ_SHARED_MODES && s->fields[9]==s->wb[mode][0] &&
        s->fields[10]==s->wb[mode][1];
}
int zq_color_state_valid(const zq_color_state *s){return s && valid(s);}
int zq_color_state_equal(const zq_color_state *a,const zq_color_state *b){return a && b && equal(a,b);}
int zq_apply_recipe(const zq_color_adapter *a,const uint8_t *blob,size_t n,uint8_t id) {
    const uint8_t *r=zq_find(blob,n,id);
    return zq_apply_record(a,r);
}
int zq_apply_record(const zq_color_adapter *a,const uint8_t r[ZQ_RECORD]) {
    if(!a||!a->read||!a->write||!zq_record_valid(r))return ZQ_APPLY_INVALID;
    zq_color_state before={0}, desired={0}, actual={0};
    if(a->read(a->context,&before)!=0 || !valid(&before)) return ZQ_PRECHECK_FAILED;
    desired=before;
    for(unsigned i=0;i<ZQ_ACTIVE_FIELDS;i++) desired.fields[i]=r[i+1];
    unsigned mode=desired.fields[1];
    desired.wb[mode][0]=desired.fields[9];
    desired.wb[mode][1]=desired.fields[10];
    if(mode==8u)desired.manual_kelvin=(uint16_t)(desired.fields[11]|((unsigned)desired.fields[12]<<8));
    if(!valid(&desired)) return ZQ_APPLY_INVALID;
    if(equal(&before,&desired)) return ZQ_ALREADY_APPLIED;
    int written=a->write(a->context,&desired);
    int observed=a->read(a->context,&actual);
    /* Fail closed: without a complete valid post-write snapshot the current
       state is unknown, so a second write could overwrite unobserved state.
       Never guess or blindly roll back. */
    if(observed!=0 || !valid(&actual)) return ZQ_APPLY_UNCERTAIN;
    if(written==0 && equal(&desired,&actual)) return ZQ_APPLIED;
    /* The requested setting may be refused without changing any state.
       A complete matching read verifies that nothing needs restoring. */
    if(equal(&before,&actual)) return ZQ_ROLLBACK_VERIFIED;
    /* If protected content is observably different, rollback by writing active
       fields alone cannot restore it. Refuse another write and lock.
       valid() above already requires protected_verified==1. */
    for(unsigned i=0;i<ZQ_PROTECTED_DIGEST;i++)
        if(actual.protected_digest[i]!=before.protected_digest[i])return ZQ_APPLY_UNCERTAIN;
    int reverted=a->write(a->context,&before);
    if(reverted==0 && a->read(a->context,&actual)==0 && valid(&actual) &&
       equal(&before,&actual)) return ZQ_ROLLBACK_VERIFIED;
    return ZQ_APPLY_UNCERTAIN;
}
