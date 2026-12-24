typedef unsigned char uint8_t;
typedef unsigned int uint32_t;
typedef unsigned long long uint64_t;
typedef int int32_t;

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
