typedef unsigned char uint8_t;
typedef unsigned int uint32_t;
typedef unsigned long long uint64_t;
typedef int int32_t;
typedef long long int64_t;

__attribute__((noinline, used))
uint32_t mix_store(uint32_t *p, uint32_t count, uint32_t salt) {
    uint32_t sum = 0;
    for (uint32_t i = 0; i < count; ++i) {
        uint32_t value = p[i];
        p[i] = (value + salt) ^ (value >> 3);
        sum += p[i];
    }
    return sum;
}

__attribute__((noinline, used))
int32_t signed_quotient(int32_t value, int32_t divisor) {
    return value / divisor + value % divisor;
}

__attribute__((noinline, used))
uint64_t partial_wide(uint64_t a, uint32_t b) {
    return (a & ~0xFF00ull) | ((uint64_t)(b & 255) << 8);
}

__attribute__((noinline, used))
int32_t alias_update(int32_t *a, int32_t *b, int32_t n) {
    *a = n;
    *b += 3;
    return *a;
}

__attribute__((noinline, used))
void alter(int32_t *p) {
    *p = *p * 7 + 1;
}

__attribute__((noinline, used))
int32_t stack_escape(int32_t n) {
    int32_t local = n;
    alter(&local);
    return local;
}

__attribute__((noinline, used))
int32_t tail_alter(int32_t *p) {
    alter(p);
    return 17;
}

__attribute__((noinline, used))
int32_t increment_read(int32_t *p) {
    alter(p);
    return *p;
}

__attribute__((noinline, used))
int32_t tail_forward(int32_t *p) {
    return increment_read(p);
}

__attribute__((noinline, used))
int64_t eight(int64_t a, int64_t b, int64_t c, int64_t d,
              int64_t e, int64_t f, int64_t g, int64_t h) {
    return a - b + c * d - e + f - g * h;
}

__attribute__((noinline, used))
int64_t forward_eight(int64_t a, int64_t b, int64_t c, int64_t d,
                     int64_t e, int64_t f, int64_t g, int64_t h) {
    return eight(a, b, c, d, e, f, g, h);
}

__attribute__((noinline, used))
uint64_t wide_product(uint64_t a, uint64_t b) {
    return (uint64_t)(((unsigned __int128)a * b) >> 64);
}

__attribute__((noinline, used))
uint32_t carry_sum(uint32_t a, uint32_t b) {
    uint32_t sum = a + b;
    return sum < a ? 7 : 9;
}

__attribute__((noinline, used))
void alter_bits(uint64_t address) {
    int32_t *p = (int32_t *)address;
    *p = *p * 7 + 1;
}

__attribute__((noinline, used))
int32_t stack_escape_bits(int32_t n) {
    int32_t local = n;
    alter_bits((uint64_t)&local);
    return local;
}
