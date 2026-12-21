#include "x100f_recipe_projection.h"

/* Derived semantic tables checked against exact X100F 2.12 conversion
 * rows and the already-pinned independent legacy and wire-label maps. */
static const uint8_t film_storage[]={0,1,3,11,12,13,5,7,8,9,10,14,15,16,17};
static const uint8_t color_storage[]={10,9,7,8,0,6,5,4,3};
/* Portable WB mode -> stock source (not an internal selector).
 * Last three entries are protected Custom pairs for readback only. */
static const uint8_t wb_source[]={0,5,6,7,8,9,10,11,4,1,2,3};
static const uint16_t kelvin_points[]={10000,9100,8300,7700,7100,6700,6300,5900,
    5600,5300,5000,4800,4500,4300,4200,4000,3800,3700,3600,3400,3300,
    3200,3100,3000,2950,2850,2800,2700,2650,2550,2500};

static void zero_bytes(void *p,size_t n) {
    uint8_t *b=p; for(size_t i=0;i<n;i++)b[i]=0;
}
static int overlaps(const void *a,size_t n,const void *b,size_t m) {
    uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    if(!x||!y||x>UINTPTR_MAX-(n-1u)||y>UINTPTR_MAX-(m-1u))return 1;
    return x<=y?y-x<n:x-y<m;
}
static int index8(const uint8_t *p,size_t n,unsigned v) {
    for(size_t i=0;i<n;i++)if(p[i]==v)return (int)i;
    return -1;
}
static int kelvin_index(unsigned k) {
    for(size_t i=0;i<sizeof kelvin_points/sizeof kelvin_points[0];i++)
        if(k==kelvin_points[i])return (int)i;
    return -1;
}
static void add(zqx100f_intent *o,unsigned prop,unsigned raw,int32_t internal) {
    zqx100f_value *x=o->value+o->count++;
    x->property=(uint16_t)prop;x->storage=(uint8_t)raw;x->internal=internal;
}
int zqx100f_project_fields(const uint8_t r[ZQ_ACTIVE_FIELDS],zqx100f_intent *out) {
    if(!out)return -1;
    if(r&&overlaps(r,ZQ_ACTIVE_FIELDS,out,sizeof *out))return -1;
    zero_bytes(out,sizeof *out);
    if(!r||!zq_fields_valid(r))return -1;
    unsigned film=r[0],wb=r[1],raw_film=film_storage[film];
    int k=-1;
    if(wb==8u){
        k=kelvin_index((unsigned)r[11]|((unsigned)r[12]<<8));
        if(k<0)return -1;
    }
    out->needs_special_policy=(uint8_t)(film>=6u);
    out->wb_source=wb_source[wb];
    /* Numeric subtype intent only. Do not infer live application order from
     * these entries, particularly the remembered MONO and ACROS groups. */
    if(film>=7u&&film<=10u)add(out,0x1d8,raw_film,(int32_t)raw_film);
    if(film>=11u)add(out,0x1d7,raw_film,(int32_t)raw_film);
    add(out,0x1d6,raw_film,(int32_t)raw_film);
    add(out,0x1ae,wb,wb==8u?11:(int32_t)wb);
    add(out,0x1e2,r[2],r[2]);
    add(out,0x2a,2u-r[3],r[3]);
    add(out,0x1ef,12u-r[4],12-(int32_t)r[4]);
    add(out,0x1f0,12u-r[5],12-(int32_t)r[5]);
    if(film<6u)add(out,0x1ed,color_storage[r[6]-4u],12-(int32_t)r[6]);
    add(out,0x1ee,12u-r[7],(int32_t)r[7]-4);
    add(out,0x1b0,r[8]-4u,(int32_t)r[8]-4);
    if(k>=0)add(out,0x1af,(unsigned)k,30-k);
    int32_t sr=(int32_t)r[9]-ZQ_WB_BIAS,sb=(int32_t)r[10]-ZQ_WB_BIAS;
    add(out,0x1f3u+out->wb_source,(unsigned)(9-sr),sr);
    add(out,0x200u+out->wb_source,(unsigned)(9-sb),sb);
    return 0;
}
int zqx100f_project_record(const uint8_t r[ZQ_RECORD],zqx100f_intent *out) {
    if(!out)return -1;
    if(r&&overlaps(r,ZQ_RECORD,out,sizeof *out))return -1;
    if(!r||!zq_record_valid(r)){zero_bytes(out,sizeof *out);return -1;}
    return zqx100f_project_fields(r+1,out);
}
int zqx100f_decode_raw(const zqx100f_raw_color *r,zq_color_state *out) {
    if(!out)return -1;
    if(r&&overlaps(r,sizeof *r,out,sizeof *out))return -1;
    zero_bytes(out,sizeof *out);
    if(!r)return -1;
    const int film=index8(film_storage,sizeof film_storage,r->film);
    if(film<0||r->wb>8u||r->dr>3u||r->grain>2u||r->highlight>6u||
       r->shadow>6u||r->sharpness>8u||r->nr>8u||r->kelvin>=31u)return -1;
    if((film>=7&&film<=10&&r->mono!=r->film)||(film>=11&&r->acros!=r->film))
        return -1;
    const int ci=film<6?index8(color_storage,sizeof color_storage,r->color):0;
    if(ci<0)return -1;
    /* Read all pairs, including protected custom shifts; no writes. */
    for(unsigned i=0;i<ZQ_STOCK_WB_MODES;i++)
        for(unsigned j=0;j<2;j++){
            unsigned raw=r->wb_pair[wb_source[i]][j];
            if(raw>18u||!zq_wb_valid((unsigned)(9-(int)raw+ZQ_WB_BIAS))){
                zero_bytes(out,sizeof *out);return -1;
            }
            out->wb[i][j]=(uint8_t)(9-(int)raw+ZQ_WB_BIAS);
        }
    out->fields[0]=(uint8_t)film;
    out->fields[1]=r->wb;
    out->fields[2]=r->dr;
    out->fields[3]=(uint8_t)(2u-r->grain);
    out->fields[4]=(uint8_t)(12u-r->highlight);
    out->fields[5]=(uint8_t)(12u-r->shadow);
    out->fields[6]=film<6?(uint8_t)(ci+4):255u;
    out->fields[7]=(uint8_t)(12u-r->sharpness);
    out->fields[8]=(uint8_t)(r->nr+4u);
    out->fields[9]=out->wb[r->wb][0];
    out->fields[10]=out->wb[r->wb][1];
    out->manual_kelvin=kelvin_points[r->kelvin];
    if(r->wb==8u){
        out->fields[11]=(uint8_t)out->manual_kelvin;
        out->fields[12]=(uint8_t)(out->manual_kelvin>>8);
    }
    if(!zq_fields_valid(out->fields)){
        zero_bytes(out,sizeof *out);return -1;
    }
    /* Invariant: a decoder cannot create the independent protected receipt. */
    return 0;
}
