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
    uint64_t v1 = 0;
    uint64_t v9 = 0;
    uint64_t v15 = 0;
    uint64_t v34 = 0;
    uint64_t v45 = 0;
    uint64_t v46 = 0;
    uint64_t v48 = 0;
    uint64_t v51 = 0;
    uint64_t v53 = 0;
    uint64_t v58 = 0;
    uint64_t v59 = 0;
    uint64_t v60 = 0;
    v59 = (uintptr_t)values;
    v45 = (uint64_t)((uint32_t)((uint32_t)length - 1));
    if ((length < 1)) {
        b1:;
        return -1;
    }
    v1 = (uint64_t)((uint32_t)length);
    v51 = (uint64_t)(v59 + 4);
    v48 = 0;
    v46 = 0;
    v34 = (uint64_t)((uint32_t)((uint32_t)length + 1));
    for (;;) {
        uint32_t t289 = ld((uintptr_t)((uint64_t)(v59 + ((sh(v48, 2, 64, 0)) & UINT64_MAX))), 4);
        v15 = (uint64_t)(t289);
        if ((!(((int32_t)(t289) == sum)) && !(((int32_t)(t289) < sum)))) {
            b4:;
            int condition_4 = ((uint64_t)(v48 + 1) == v1);
            v45 = (uint64_t)(v45 - 1);
            v51 = (uint64_t)(v51 + 4);
            v48 = (uint64_t)(v48 + 1);
            v46 = (uint64_t)((uint32_t)((uint32_t)(v46) + (uint32_t)(v34)));
            if (condition_4) {
                break;
            }
            continue;
        }
        v9 = (uint64_t)((uint32_t)(v46));
        v58 = v45;
        v53 = v51;
        for (;;) {
            if ((v58 == 0)) {
                break;
            }
            uint32_t t597 = ld((uintptr_t)(v53), 4);
            v53 = (uint64_t)(v53 + 4);
            v60 = (uint64_t)(t597);
            if ((t597 == 0)) {
                break;
            }
            v9 = (uint64_t)((uint32_t)((uint32_t)(v9) + 1));
            v58 = (uint64_t)(v58 - 1);
            if (!(((int32_t)((uint32_t)((uint32_t)(v60) + (uint32_t)(v15))) == sum))) {
                continue;
            }
            return v9;
        }
        goto b4;
    }
    goto b1;
}
