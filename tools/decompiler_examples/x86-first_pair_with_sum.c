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
int32_t first_pair_with_sum(int32_t * values, int32_t length, int32_t sum)
{
    uint64_t v0 = 0;
    uint64_t v5 = 0;
    uint64_t v17 = 0;
    uint64_t v22 = 0;
    uint64_t v28 = 0;
    uint64_t v31 = 0;
    uint64_t v47 = 0;
    uint64_t v76 = 0;
    uint64_t v97 = 0;
    uint64_t v99 = 0;
    v47 = (uintptr_t)length;
    v99 = UINT64_C(4294967295);
    if (!((((uint32_t)(v47) == 0) || (0 != ((int32_t)((uint32_t)(v47)) < 0))))) {
        v0 = 0;
        v17 = 0;
        v31 = (uint64_t)((uint32_t)((uint64_t)(v47 + UINT64_C(18446744073709551615))));
        v28 = (uint64_t)((uint32_t)(v47));
        v47 = (uint64_t)((uint32_t)(~(uint32_t)((uint32_t)(v47))));
        v22 = (uint64_t)((uint64_t)(uintptr_t)values + 4);
        for (;;) {
            uint32_t t474 = ld((uintptr_t)((uint64_t)((uint64_t)(uintptr_t)values + (uint64_t)((u128)(v0) * (4)))), 4);
            v76 = (uint64_t)(t474);
            if ((!(((int32_t)(t474) == sum)) && !(((int32_t)(t474) < sum)))) {
                b4:;
                int condition_4 = ((uint64_t)(v0 + 1) == v28);
                v0 = (uint64_t)(v0 + 1);
                v99 = UINT64_C(4294967295);
                v31 = (uint64_t)(v31 + UINT64_C(18446744073709551615));
                v22 = (uint64_t)(v22 + 4);
                v17 = (uint64_t)(v17 + v47);
                if (!(condition_4)) {
                    continue;
                }
                break;
            }
            v97 = 0;
            for (;;) {
                if ((v31 == v97)) {
                    break;
                }
                uint32_t t1000 = ld((uintptr_t)((uint64_t)(v22 + (uint64_t)((u128)(v97) * (4)))), 4);
                v5 = (uint64_t)(t1000);
                if ((t1000 == 0)) {
                    break;
                }
                v97 = (uint64_t)(v97 + 1);
                if (!(((int32_t)((uint32_t)((uint32_t)(v5) + (uint32_t)(v76))) == sum))) {
                    continue;
                }
                goto b10;
            }
            goto b4;
        }
        b8:;
    }
    return v99;
    b10:;
    v99 = (uint64_t)((uint32_t)((uint32_t)(v97) - (uint32_t)(v17)));
    goto b8;
}
