#include <stddef.h>
/* Freestanding compiler helper implementations, not firmware calls. */
void __aeabi_memcpy(void *dest, const void *src, size_t n) {
    volatile unsigned char *d=dest;
    const volatile unsigned char *s=src;
    while(n--) *d++=*s++;
}
void __aeabi_memcpy4(void *d,const void *s,size_t n){__aeabi_memcpy(d,s,n);}
void __aeabi_memcpy8(void *d,const void *s,size_t n){__aeabi_memcpy(d,s,n);}
void __aeabi_memset(void *dest,size_t n,int c){
    volatile unsigned char *d=dest;
    while(n--) *d++=(unsigned char)c;
}
void __aeabi_memset4(void *d,size_t n,int c){__aeabi_memset(d,n,c);}
void __aeabi_memset8(void *d,size_t n,int c){__aeabi_memset(d,n,c);}
void __aeabi_memclr(void *d,size_t n){__aeabi_memset(d,n,0);}
void __aeabi_memclr4(void *d,size_t n){__aeabi_memset(d,n,0);}
void __aeabi_memclr8(void *d,size_t n){__aeabi_memset(d,n,0);}
