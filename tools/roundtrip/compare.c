#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "functions.c"
#include <recovered.h>

static uint64_t state = 88172645463325252ull;

static uint64_t next(void)
{
    state ^= state << 13;
    state ^= state >> 7;
    state ^= state << 17;
    return state;
}

static int number(void)
{
    switch (next() % 6) {
    case 0: return (int)(next() % 20);
    case 1: return -(int)(next() % 20);
    case 2: return (int)next();
    case 3: return (int)(1u << (next() % 32));
    case 4: return (int)(next() % 1000) - 500;
    default: return (int)(next() % 255);
    }
}

/* Compare the entire buffers, including bytes just outside each argument. */
static struct {
    unsigned char guard[64];
    _Alignas(16) int words[128];
    unsigned values[64];
    uint8_t bytes[640];
    char text[128];
} original, copy;

static unsigned comparisons;

static void check(const char *name, int sample, int64_t expected, int64_t actual)
{
    if (expected != actual) {
        fprintf(stderr, "%s case %d returned %lld, expected %lld\n", name, sample,
                (long long)actual, (long long)expected);
        exit(1);
    }
    if (memcmp(&original, &copy, sizeof original)) {
        fprintf(stderr, "%s case %d wrote different bytes\n", name, sample);
        exit(1);
    }
    comparisons++;
}

#define SCALAR(name, ...) check(#name, i, name(__VA_ARGS__), recovered_##name(__VA_ARGS__))
#define ARRAY(name, field, ...) check(#name, i, name(original.field, __VA_ARGS__), recovered_##name(copy.field, __VA_ARGS__))

static void numeric_text(char *s)
{
    static const char *samples[] = {
        "", " ", "-", "+7", "  -42x", "2147483629", "2147483639", "999999999999",
        "0", "007", " 12 3", "-0", "x1", "--1", "214748363", "2147483641"
    };
    if (next() % 2) {
        const char *sample = samples[next() % (sizeof samples / sizeof *samples)];
        memcpy(s, sample, strlen(sample) + 1);
        return;
    }
    for (int j = next() % 3; j > 0; j--)
        *s++ = ' ';
    if (next() % 2)
        *s++ = next() % 2 ? '-' : '+';
    for (int j = next() % 12; j > 0; j--)
        *s++ = '0' + next() % 10;
    if (next() % 2)
        *s++ = 'z';
    *s = 0;
}

int main(void)
{
    for (int i = 0; i < 1000; i++) {
        memset(&original, 0xAA, sizeof original);
        for (int j = 0; j < 64; j++)
            original.values[j] = number();
        for (int j = 0; j < 640; j++)
            original.bytes[j] = next();
        for (int j = 0; j < 40; j++)
            original.words[j] = number() / 64;
        copy = original;

        int n = next() % 40, lo = number() / 64, hi = number() / 64;
        ARRAY(clamp_sum, words, n, lo, hi);
        unsigned candidate = next() % 3 ? next() % 5000 : next() % 4000000 | 1;
        SCALAR(is_prime, candidate);
        int shift = 30 + next() % 30, limit = next() % 300;
        uint64_t start = (next() >> shift) + 1;
        SCALAR(collatz, start, limit);
        n = next() % 60;
        reverse_words(original.values, n);
        recovered_reverse_words(copy.values, n);
        check("reverse_words", i, 0, 0);

        n = next() % 100;
        int value = -200;
        for (int j = 0; j < n; j++)
            original.words[j] = value += (int)(next() % 9);
        int key = next() % 2 && n ? original.words[next() % n] : (int)(next() % 500) - 220;
        copy = original;
        ARRAY(binary_search, words, n, key);
        n = next() % 600;
        ARRAY(fletcher, bytes, n);
        int x = next() % 3 ? (int)(next() % 9) - 1 : number() / 4;
        int y = next() % 3 ? x : (int)(next() % 9);
        int z = next() % 3 ? y : (int)(next() % 12);
        SCALAR(triangle, x, y, z);

        numeric_text(original.text);
        copy = original;
        check("parse_number", i, parse_number(original.text, original.words),
              recovered_parse_number(copy.text, copy.words));
        unsigned g = number();
        SCALAR(gray_decode, g);
        n = next() % 80;
        for (int j = 0; j < n; j++)
            original.text[j] = next() % 5 ? 'a' + next() % 3 : 1 + next() % 255;
        original.text[n] = 0;
        copy = original;
        check("count_runs", i, count_runs(original.text), recovered_count_runs(copy.text));

        n = next() % 30;
        for (int j = 0; j < n; j++)
            original.words[j] = number();
        copy = original;
        ARRAY(sort_words, words, n);
        short s = (short)next();
        int8_t c = (int8_t)next();
        n = next() % 50;
        ARRAY(mixed_widths, bytes, s, c, n);
        int arg = number();
        check("step", i, step(arg, original.words), recovered_step(arg, copy.words));
        /* This seed reaches the early return in drive. */
        int seed = next() % 4 ? number() : 29638, rounds = next() % 50;
        SCALAR(drive, seed, rounds);
        unsigned digits = number();
        SCALAR(digit_histogram, digits);

        const int *row = original.words;
        uint64_t bias = next();
        SCALAR(weighted_total, row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], s, bias);
        ARRAY(combine_rows, words, s, bias);
        SCALAR(swap_rows, row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7], s, bias);

        static const int divisors[] = {-97, -3, -1, 1, 2, 19, 65536};
        int divisor = divisors[i % (sizeof divisors / sizeof *divisors)];
        if (arg == INT32_MIN && divisor == -1)
            divisor = 1;
        SCALAR(signed_quotient, arg, divisor);
        SCALAR(partial_wide, bias, g);

        static const uint64_t edges[][2] = {
            {UINT64_MAX, UINT64_MAX}, {UINT64_MAX, 1}, {UINT64_MAX, 0},
            {INT32_MAX, 1}, {INT32_MIN, 1}, {INT32_MIN, -1}, {INT32_MAX, -1},
            {INT64_MIN, INT64_MIN}, {INT64_MIN, -1}, {INT64_MAX, INT64_MAX},
            {0, 0}, {1, 0}, {1ull << 31, 0}, {1ull << 32, 0}, {0xaaaaaaaaaaaaaaaaull, 0}
        };
        uint64_t left = bias;
        uint64_t right = ((uint64_t)original.values[0] << 32) | original.values[1];
        if (i < sizeof edges / sizeof *edges) {
            left = edges[i][0];
            right = edges[i][1];
        }
        SCALAR(wide_product, left, right);
        SCALAR(signed_wide_product, (int64_t)left, (int64_t)right);
        SCALAR(carry_sum, (uint32_t)left, (uint32_t)right);
        SCALAR(carry_sum64, left, right);
        SCALAR(signed_add_overflow, (int32_t)left, (int32_t)right);
        SCALAR(signed_sub_overflow, (int32_t)left, (int32_t)right);
        SCALAR(leading32, (uint32_t)left);
        SCALAR(leading64, left);
        SCALAR(population32, (uint32_t)left);
        SCALAR(population64, left);
        SCALAR(rotate32, (uint32_t)left);
        SCALAR(rotate64, left);
        SCALAR(swap32, (uint32_t)left);
        SCALAR(swap64, left);

        ARRAY(mix_store, values, i % 65, digits);

        int offset = i % 2;
        check("alias_update", i, alias_update(original.words, original.words + offset, arg),
              recovered_alias_update(copy.words, copy.words + offset, arg));
        alter(original.words);
        recovered_alter(copy.words);
        check("alter", i, 0, 0);
        SCALAR(stack_escape, arg);
        check("tail_alter", i, tail_alter(original.words), recovered_tail_alter(copy.words));
        check("increment_read", i, increment_read(original.words), recovered_increment_read(copy.words));
        check("tail_forward", i, tail_forward(original.words), recovered_tail_forward(copy.words));
        alter_bits((uint64_t)original.words);
        recovered_alter_bits((uint64_t)copy.words);
        check("alter_bits", i, 0, 0);
        SCALAR(stack_escape_bits, arg);

        SCALAR(eight, row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7]);
        SCALAR(forward_eight, row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7]);
    }
    printf("%u comparisons passed\n", comparisons);
    return 0;
}
