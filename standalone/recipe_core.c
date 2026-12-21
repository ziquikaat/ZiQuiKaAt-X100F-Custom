#include "recipe_core.h"

static uint32_t get32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) |
           ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static void put32(uint8_t *p, uint32_t x) {
    for (unsigned i=0;i<4;i++) p[i]=(uint8_t)(x>>(8*i));
}
static unsigned count(const uint8_t *p) { return p[8] | ((unsigned)p[9]<<8); }
static int eq(const uint8_t *a,const uint8_t *b,size_t n) {
    for(size_t i=0;i<n;i++) if(a[i]!=b[i]) return 0;
    return 1;
}
static void copy(uint8_t *a,const uint8_t *b,size_t n) {
    for(size_t i=0;i<n;i++) a[i]=b[i];
}
static uint32_t crc(const uint8_t *p,size_t n) {
    uint32_t c=UINT32_MAX;
    for(size_t i=0;i<n;i++) {
        if(i>=12 && i<16) continue;
        c^=p[i];
        for(unsigned j=0;j<8;j++) c=(c>>1)^((c&1)?UINT32_C(0xedb88320):0);
    }
    return ~c;
}
uint32_t zq_generation(const uint8_t *p) { return get32(p+4); }
static int mono(unsigned f) { return f>=6 && f<=14; }
/* UTF-8 names: no controls, overlong encodings, surrogates or >U+10FFFF. */
static int valid_name(const uint8_t *p,unsigned len) {
    if(len==0 || len>80) return 0;
    unsigned i=0, printable=0;
    while(i<len) {
        unsigned c=p[i++], extra=0, min=0, scalar=0;
        if(c<0x80) { if(c<32 || c==127)return 0; if(c!=32)printable=1; continue; }
        if(c>=0xc2 && c<=0xdf){extra=1;min=0x80;scalar=c&31;}
        else if(c>=0xe0 && c<=0xef){extra=2;min=0x800;scalar=c&15;}
        else if(c>=0xf0 && c<=0xf4){extra=3;min=0x10000;scalar=c&7;}
        else return 0;
        if(i+extra>len)return 0;
        for(unsigned j=0;j<extra;j++){c=p[i++];if((c&0xc0)!=0x80)return 0;scalar=(scalar<<6)|(c&63);}
        if(scalar<min || scalar>0x10ffff || (scalar>=0xd800&&scalar<=0xdfff) ||
           (scalar>=0x80 && scalar<=0x9f))return 0;
        printable=1;
    }
    for(i=len;i<80;i++) if(p[i])return 0;
    return printable;
}
int zq_wb_valid(unsigned v) {
#if defined(ZQ_EXTENDED_FORMAT) && ZQ_EXTENDED_FORMAT
    return v<=18;
#else
    return v>=2 && v<=14;
#endif
}
int zq_kelvin_valid(unsigned k) {
#if defined(ZQ_EXTENDED_FORMAT) && ZQ_EXTENDED_FORMAT
    /* X100F 2.12 discrete table, verified by offline projection audit.
       No interpolation or rounding. */
    static const uint16_t table[]={10000,9100,8300,7700,7100,6700,6300,5900,
        5600,5300,5000,4800,4500,4300,4200,4000,3800,3700,3600,3400,3300,
        3200,3100,3000,2950,2850,2800,2700,2650,2550,2500};
    for(unsigned i=0;i<sizeof table/sizeof table[0];i++)if(k==table[i])return 1;
    return 0;
#else
    return k==5000;
#endif
}
int zq_fields_valid(const uint8_t *f) {
    if(!f)return 0;
    unsigned k=f[11]|((unsigned)f[12]<<8);
    return f[0]<=14 && f[1]<=8 && f[2]<=3 && f[3]<=2 &&
        f[4]>=6 && f[4]<=12 && f[5]>=6 && f[5]<=12 &&
        ((mono(f[0]) && f[6]==255) || (!mono(f[0]) && f[6]>=4 && f[6]<=12)) &&
        f[7]>=4 && f[7]<=12 && f[8]>=4 && f[8]<=12 &&
        zq_wb_valid(f[9]) && zq_wb_valid(f[10]) &&
        ((f[1]==8 && zq_kelvin_valid(k)) || (f[1]!=8 && k==0));
}
int zq_record_valid(const uint8_t *r) {
    return r && r[0] && zq_fields_valid(r+1) &&
           valid_name(r+15,r[14]) && r[95]==0;
}
static int shape(const uint8_t *p,size_t n) {
    if(!p || n<ZQ_HEADER || n>ZQ_CAP)return ZQ_INVALID;
    if(p[0]=='Z'&&p[1]=='Q'&&p[2]=='F'&&p[3]!=ZQ_VERSION_CHAR)return ZQ_INCOMPATIBLE;
    if(!eq(p,(const uint8_t *)ZQ_MAGIC,4) || p[11] || count(p)>ZQ_LIMIT ||
       n!=ZQ_HEADER+(size_t)count(p)*ZQ_RECORD)return ZQ_INVALID;
    uint8_t seen[256]={0};
    for(unsigned i=0;i<count(p);i++) {
        const uint8_t *r=p+ZQ_HEADER+(size_t)i*ZQ_RECORD;
        if(!zq_record_valid(r)||seen[r[0]])return ZQ_INVALID;
        seen[r[0]]=1;
    }
    if(p[10] && !seen[p[10]])return ZQ_INVALID;
    return ZQ_OK;
}
int zq_seal(uint8_t *p,size_t n,uint32_t gen) {
    int s=shape(p,n); if(s!=ZQ_OK)return s;
    if(!gen)return ZQ_INVALID;
    put32(p+4,gen); put32(p+12,crc(p,n)); return ZQ_OK;
}
int zq_validate(const uint8_t *p,size_t n) {
    int s=shape(p,n);if(s!=ZQ_OK)return s;
    return zq_generation(p)!=0 && get32(p+12)==crc(p,n)?ZQ_OK:ZQ_INVALID;
}
const uint8_t *zq_find(const uint8_t *p,size_t n,uint8_t id) {
    if(!id || zq_validate(p,n)!=ZQ_OK)return 0;
    for(unsigned i=0;i<count(p);i++) {
        const uint8_t *r=p+ZQ_HEADER+(size_t)i*ZQ_RECORD;
        if(r[0]==id)return r;
    }
    return 0;
}
static int read_slot(const zq_storage *s,unsigned slot,uint8_t *p,size_t *n) {
    *n=0;
    int r=s->read(s->context,slot,p,ZQ_CAP,n);
    if(r==1)return ZQ_EMPTY;
    if(r!=0 || *n>ZQ_CAP)return ZQ_IO;
    return zq_validate(p,*n);
}
int zq_load(const zq_storage *s,zq_workspace *w) {
    if(!w)return ZQ_INVALID;
    w->valid=0;w->length=0;
    if(!s||!s->read)return ZQ_INVALID;
    size_t a=0,b=0;
    int x=read_slot(s,0,w->current,&a),y=read_slot(s,1,w->scratch,&b);
    if(x==ZQ_IO||y==ZQ_IO)return ZQ_IO;
    if(x==ZQ_INCOMPATIBLE||y==ZQ_INCOMPATIBLE)return ZQ_INCOMPATIBLE;
    if(x==ZQ_EMPTY&&y==ZQ_EMPTY)return ZQ_EMPTY;
    if(x!=ZQ_OK&&y!=ZQ_OK)return ZQ_INVALID;
    if(x==ZQ_OK&&y==ZQ_OK&&zq_generation(w->current)==zq_generation(w->scratch)
       &&(a!=b||!eq(w->current,w->scratch,a)))return ZQ_CONFLICT;
    if(x!=ZQ_OK||(y==ZQ_OK&&zq_generation(w->scratch)>zq_generation(w->current))) {
        copy(w->current,w->scratch,b); w->length=b;w->slot=1;
    } else { w->length=a;w->slot=0; }
    w->valid=1; return ZQ_OK;
}
int zq_commit(const zq_storage *s,zq_workspace *w,uint8_t *p,size_t n) {
    /* candidate must be separate from workspace storage and not concurrently changed. */
    if(!s||!s->replace||!w||!p||p==w->current||p==w->scratch)return ZQ_INVALID;
    int rc=shape(p,n);if(rc!=ZQ_OK)return rc;
    rc=zq_load(s,w);if(rc!=ZQ_OK&&rc!=ZQ_EMPTY)return rc;
    uint32_t gen=rc==ZQ_EMPTY?0:zq_generation(w->current);
    if(gen==UINT32_MAX)return ZQ_INVALID;
    unsigned slot=rc==ZQ_EMPTY?0:1-w->slot;
    if(zq_seal(p,n,gen+1)!=ZQ_OK)return ZQ_INVALID;
    if(s->replace(s->context,slot,p,n)!=0){w->valid=0;return ZQ_UNCERTAIN;}
    size_t actual=0;
    if(read_slot(s,slot,w->scratch,&actual)!=ZQ_OK||actual!=n||!eq(p,w->scratch,n)) {
        w->valid=0;return ZQ_UNCERTAIN;
    }
    copy(w->current,w->scratch,n);w->length=n;w->slot=slot;w->valid=1;
    return ZQ_OK;
}
