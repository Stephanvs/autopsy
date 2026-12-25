#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
typedef unsigned __int128 u128;
typedef __int128 i128;
static u128 bm(unsigned n) { return n == 128 ? ~(u128)0 : (((u128)1 << n) - 1); }
static i128 sx(u128 x, unsigned n) { return (i128)(x << (128 - n)) >> (128 - n); }
static u128 ud(u128 a, u128 b, int remainder) {
    if (!b) abort();
    if (a <= UINT64_MAX && b <= UINT64_MAX) return remainder ? (uint64_t)a % (uint64_t)b : (uint64_t)a / (uint64_t)b;
    u128 q = 0, r = 0;
    for (unsigned i = 128; i-- > 0;) {
        int carry = (r >> 127) != 0;
        r = (r << 1) | ((a >> i) & 1);
        if (carry || r >= b) { r -= b; q |= (u128)1 << i; }
    }
    return remainder ? r : q;
}
static u128 sd(u128 a, u128 b, unsigned n, int r) {
    int na = (a >> (n - 1)) & 1, nb = (b >> (n - 1)) & 1;
    u128 aa = na ? (-a & bm(n)) : a, bb = nb ? (-b & bm(n)) : b;
    u128 q = ud(aa, bb, r); return ((r ? na : na != nb) ? -q : q) & bm(n);
}
static u128 sh(u128 a, u128 b, unsigned n, int k) {
    if (b >= n) return k == 2 && ((a >> (n - 1)) & 1) ? bm(n) : 0;
    return k == 0 ? (a << (unsigned)b) & bm(n) : k == 1 ? a >> (unsigned)b : (u128)(sx(a, n) >> (unsigned)b) & bm(n);
}
static u128 subpiece(u128 a, u128 b) { return b >= 16 ? 0 : a >> ((unsigned)b * 8); }
static u128 cy(u128 a, u128 b, unsigned n) { return ((a + b) & bm(n)) < a; }
static u128 sc(u128 a, u128 b, unsigned n, int sub) {
    u128 x = sub ? a - b : a + b; return ((sub ? a ^ b : ~(a ^ b)) & (a ^ x)) >> (n - 1) & 1;
}
static u128 pc(u128 a) { unsigned n = 0; while (a) { n += (unsigned)(a & 1); a >>= 1; } return n; }
static u128 lz(u128 a, unsigned n) { unsigned z = 0; while (z < n && !(a >> (n - z - 1) & 1)) ++z; return z; }
static u128 ld(uintptr_t a, unsigned n) {
    u128 v = 0; for (unsigned i = 0; i < n; ++i) v |= (u128)((const volatile unsigned char *)a)[i] << (8 * i); return v;
}
static void st(uintptr_t a, u128 v, unsigned n) { for (unsigned i = 0; i < n; ++i) ((volatile unsigned char *)a)[i] = (unsigned char)(v >> (8 * i)); }
int32_t classify(int32_t n)
{
    uint64_t v15 = 0;
    uint64_t v22 = 0;
    uint32_t v23 = 0;
    uint32_t v27 = 0;
    uint32_t v30 = 0;
    v22 = (uintptr_t)n;
    v23 = 1;
    if (!(!((10 <= (uint32_t)(v22))))) {
        v23 = 2;
    }
    v15 = (uint64_t)(v23);
    v27 = 0;
    if (!(((uint32_t)(v22) == 0))) {
        v27 = (uint32_t)(v15);
    }
    v15 = (uint64_t)(v27);
    v30 = UINT64_C(4294967295);
    if (!(!((((uint32_t)(v22) & UINT64_C(2147483648)) == 0)))) {
        v30 = (uint32_t)(v15);
    }
    return v30;
}
