#include <stddef.h>
#include <stdint.h>

#if !__STDC_HOSTED__
/* Clang may use memset to initialize the histogram in a freestanding build. */
void *memset(void *to, int value, size_t count)
{
    volatile unsigned char *p = to;
    for (size_t i = 0; i < count; i++)
        p[i] = (unsigned char)value;
    return to;
}
#endif

#define EXAMPLE __attribute__((noinline))

EXAMPLE int clamp_sum(const int *a, int n, int lo, int hi)
{
    int sum = 0;
    for (int i = 0; i < n; i++) {
        int v = a[i];
        if (v < lo)
            v = lo;
        else if (v > hi)
            v = hi;
        sum += v;
    }
    return sum;
}

EXAMPLE int is_prime(unsigned n)
{
    if (n < 2)
        return 0;
    if (n % 2 == 0)
        return n == 2;
    for (unsigned d = 3; d <= n / d; d += 2)
        if (n % d == 0)
            return 0;
    return 1;
}

EXAMPLE int collatz(uint64_t n, int limit)
{
    int steps = 0;
    while (n != 1 && steps < limit) {
        n = (n & 1) ? 3 * n + 1 : n >> 1;
        steps++;
    }
    return n == 1 ? steps : -1;
}

EXAMPLE void reverse_words(unsigned *a, int n)
{
    int i = 0, j = n - 1;
    while (i < j) {
        unsigned t = a[i];
        a[i] = a[j];
        a[j] = t;
        i++;
        j--;
    }
}

EXAMPLE int binary_search(const int *a, int n, int key)
{
    int lo = 0, hi = n;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (a[mid] < key)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo < n && a[lo] == key ? lo : -1;
}

EXAMPLE unsigned fletcher(const uint8_t *p, uint64_t n)
{
    unsigned a = 0, b = 0;
    while (n--) {
        a = (a + *p++) % 255;
        b = (b + a) % 255;
    }
    return b << 8 | a;
}

EXAMPLE int triangle(int a, int b, int c)
{
    if (a <= 0 || b <= 0 || c <= 0)
        return 0;
    if (a + b <= c || a + c <= b || b + c <= a)
        return 1;
    if (a == b && b == c)
        return 4;
    if (a == b || b == c || a == c)
        return 3;
    return 2;
}

EXAMPLE int parse_number(const char *s, int *out)
{
    int negative = 0, value = 0, digits = 0;
    while (*s == ' ')
        s++;
    if (*s == '-' || *s == '+')
        negative = *s++ == '-';
    while (*s >= '0' && *s <= '9') {
        if (value > 214748363)
            return -2;
        value = value * 10 + (*s++ - '0');
        digits++;
    }
    if (digits == 0)
        return -1;
    *out = negative ? -value : value;
    return digits;
}

EXAMPLE unsigned gray_decode(unsigned g)
{
    unsigned b = 0;
    for (; g; g >>= 1)
        b ^= g;
    return b;
}

EXAMPLE int count_runs(const char *s)
{
    int runs = 0;
    char last = 0;
    for (; *s; s++) {
        if (*s != last)
            runs++;
        last = *s;
    }
    return runs;
}

EXAMPLE int sort_words(int *a, int n)
{
    int swaps = 0;
    for (int end = n; end > 1; end--) {
        int changed = 0;
        for (int i = 1; i < end; i++) {
            if (a[i - 1] > a[i]) {
                int t = a[i];
                a[i] = a[i - 1];
                a[i - 1] = t;
                changed = 1;
                swaps++;
            }
        }
        if (!changed)
            break;
    }
    return swaps;
}

EXAMPLE int mixed_widths(const uint8_t *p, short s, int8_t c, unsigned n)
{
    int total = s;
    for (unsigned i = 0; i < n; i++) {
        short w = (short)(p[i] << 4);
        total += (w ^ c) & 0x7ff;
        total ^= (int)((unsigned)total << 3);
    }
    return total;
}

EXAMPLE int step(int value, int *state)
{
    *state = (*state * 5 + value) & 0xffff;
    return *state ^ value;
}

EXAMPLE int drive(int seed, int rounds)
{
    int state = seed ^ 0x55;
    int best = -1;
    for (int i = 0; i < rounds; i++) {
        int got = step(seed + i, &state);
        if (got > best)
            best = got;
        if (state == 0)
            return best;
    }
    return best + state;
}

EXAMPLE int digit_histogram(unsigned n)
{
    int seen[10] = {0};
    int most = 0;
    do {
        int d = n % 10;
        seen[d]++;
        if (seen[d] > seen[most])
            most = d;
        n /= 10;
    } while (n);
    return most * 100 + seen[most];
}

/* The last two parameters are on the stack on both targets. */
EXAMPLE uint64_t weighted_total(int a, int b, int c, int d, int e, int f, int g, int h, short scale, uint64_t bias)
{
    uint64_t left = (uint64_t)a + 2 * (uint64_t)b + 3 * (uint64_t)c + 4 * (uint64_t)d;
    uint64_t right = (uint64_t)e + 2 * (uint64_t)f + 3 * (uint64_t)g + 4 * (uint64_t)h;
    return left + right * scale + bias;
}

EXAMPLE uint64_t combine_rows(const int *row, short scale, uint64_t bias)
{
    uint64_t first = weighted_total(row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], scale, bias);
    uint64_t last = weighted_total(row[7], row[6], row[5], row[4], row[3], row[2], row[1], row[0], scale, first);
    return first ^ last;
}

EXAMPLE uint64_t swap_rows(int a, int b, int c, int d, int e, int f, int g, int h, short scale, uint64_t bias)
{
    return weighted_total(e, f, g, h, a, b, c, d, scale, bias);
}

EXAMPLE uint32_t mix_store(uint32_t *p, uint32_t count, uint32_t salt)
{
    uint32_t sum = 0;
    for (uint32_t i = 0; i < count; ++i) {
        uint32_t value = p[i];
        p[i] = (value + salt) ^ (value >> 3);
        sum += p[i];
    }
    return sum;
}

EXAMPLE int32_t signed_quotient(int32_t value, int32_t divisor)
{
    return value / divisor + value % divisor;
}

EXAMPLE uint64_t partial_wide(uint64_t a, uint32_t b)
{
    return (a & ~0xFF00ull) | ((uint64_t)(b & 255) << 8);
}

EXAMPLE uint64_t wide_product(uint64_t a, uint64_t b)
{
    return (uint64_t)(((unsigned __int128)a * b) >> 64);
}

EXAMPLE uint32_t carry_sum(uint32_t a, uint32_t b)
{
    return a + b < a ? 7 : 9;
}

EXAMPLE int64_t signed_wide_product(int64_t a, int64_t b)
{
    return (int64_t)(((__int128)a * b) >> 64);
}

EXAMPLE uint64_t carry_sum64(uint64_t a, uint64_t b)
{
    return a + b < a ? 7 : 9;
}

EXAMPLE int32_t signed_add_overflow(int32_t a, int32_t b)
{
    int32_t sum;
    return __builtin_add_overflow(a, b, &sum) ? 7 : 9;
}

EXAMPLE int32_t signed_sub_overflow(int32_t a, int32_t b)
{
    int32_t difference;
    return __builtin_sub_overflow(a, b, &difference) ? 7 : 9;
}

EXAMPLE int32_t alias_update(int32_t *a, int32_t *b, int32_t n)
{
    *a = n;
    *b += 3;
    return *a;
}

EXAMPLE void alter(int32_t *p)
{
    *p = *p * 7 + 1;
}

EXAMPLE int32_t stack_escape(int32_t n)
{
    int32_t local = n;
    alter(&local);
    return local;
}

EXAMPLE int32_t tail_alter(int32_t *p)
{
    alter(p);
    return 17;
}

EXAMPLE int32_t increment_read(int32_t *p)
{
    alter(p);
    return *p;
}

EXAMPLE int32_t tail_forward(int32_t *p)
{
    return increment_read(p);
}

EXAMPLE int64_t eight(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, int64_t h)
{
    return a - b + c * d - e + f - g * h;
}

EXAMPLE int64_t forward_eight(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e, int64_t f, int64_t g, int64_t h)
{
    return eight(a, b, c, d, e, f, g, h);
}

EXAMPLE void alter_bits(uint64_t address)
{
    int32_t *p = (int32_t *)address;
    *p = *p * 7 + 1;
}

EXAMPLE int32_t stack_escape_bits(int32_t n)
{
    int32_t local = n;
    alter_bits((uint64_t)&local);
    return local;
}

EXAMPLE int leading32(uint32_t x)
{
    return x ? __builtin_clz(x) : 32;
}

EXAMPLE int leading64(uint64_t x)
{
    return x ? __builtin_clzll(x) : 64;
}

#if defined(__x86_64__) && !__STDC_HOSTED__
__attribute__((target("popcnt")))
#endif
EXAMPLE int population32(uint32_t x)
{
    return __builtin_popcount(x);
}

#if defined(__x86_64__) && !__STDC_HOSTED__
__attribute__((target("popcnt")))
#endif
EXAMPLE int population64(uint64_t x)
{
    return __builtin_popcountll(x);
}

EXAMPLE uint32_t rotate32(uint32_t x)
{
    return (x << 7) | (x >> 25);
}

EXAMPLE uint64_t rotate64(uint64_t x)
{
    return (x >> 13) | (x << 51);
}

EXAMPLE uint32_t swap32(uint32_t x)
{
    return __builtin_bswap32(x);
}

EXAMPLE uint64_t swap64(uint64_t x)
{
    return __builtin_bswap64(x);
}
