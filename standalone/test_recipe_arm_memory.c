#include <stddef.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>

void __aeabi_memcpy(void *,const void *,size_t);
void __aeabi_memcpy4(void *,const void *,size_t);
void __aeabi_memcpy8(void *,const void *,size_t);
void __aeabi_memset(void *,size_t,int);
void __aeabi_memset4(void *,size_t,int);
void __aeabi_memset8(void *,size_t,int);
void __aeabi_memclr(void *,size_t);
void __aeabi_memclr4(void *,size_t);
void __aeabi_memclr8(void *,size_t);
typedef void (*copy_fn)(void *,const void *,size_t);
typedef void (*set_fn)(void *,size_t,int);
typedef void (*clear_fn)(void *,size_t);
int main(void) {
    unsigned char src[128], dst[128], want[128];
    copy_fn copies[]={__aeabi_memcpy,__aeabi_memcpy4,__aeabi_memcpy8};
    set_fn sets[]={__aeabi_memset,__aeabi_memset4,__aeabi_memset8};
    clear_fn clears[]={__aeabi_memclr,__aeabi_memclr4,__aeabi_memclr8};
    unsigned count=0;
    for(unsigned i=0;i<sizeof src;i++)src[i]=(unsigned char)(i*3u+7u);
    for(unsigned k=0;k<3;k++){
        /* Test byte lengths including zero, guard bytes, and pointer offsets.
           The implementation is byte-safe even for the aligned variants. */
        for(unsigned off=0;off<8;off++)for(unsigned n=0;n<=64;n++){
            memset(dst,0xCC,sizeof dst);memset(want,0xCC,sizeof want);
            memcpy(want+off,src+off,n);copies[k](dst+off,src+off,n);
            assert(!memcmp(dst,want,sizeof dst));
            memset(dst,0xCC,sizeof dst);memset(want,0xCC,sizeof want);
            memset(want+off,0x159,n);sets[k](dst+off,n,0x159);
            assert(!memcmp(dst,want,sizeof dst));
            memset(dst,0xCC,sizeof dst);memset(want,0xCC,sizeof want);
            memset(want+off,0,n);clears[k](dst+off,n);
            assert(!memcmp(dst,want,sizeof dst));count+=3;
        }
    }
    printf("ARM_HELPERS_HOST_PASS %u operations (not ARM execution)\n",count);
    return 0;
}
