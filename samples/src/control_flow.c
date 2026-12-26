/* One function for each control flow shape that a decompiler has to recover. */
#include <stdio.h>
#include <stdlib.h>

int classify(int n) {
	if (n < 0)
		return -1;
	else if (n == 0)
		return 0;
	else if (n < 10)
		return 1;
	return 2;
}

/* The cases are consecutive, so compilers emit a jump table. */
int days_in_month(int month, int leap) {
	switch (month) {
	case 1: return 31;
	case 2: return leap ? 29 : 28;
	case 3: return 31;
	case 4: return 30;
	case 5: return 31;
	case 6: return 30;
	case 7: return 31;
	case 8: return 31;
	case 9: return 30;
	case 10: return 31;
	case 11: return 30;
	case 12: return 31;
	default: return 0;
	}
}

/* Cases that fall through, with a call in each so that they stay separate. */
void countdown(int from) {
	switch (from) {
	case 5: puts("five"); /* fall through */
	case 4: puts("four"); /* fall through */
	case 3: puts("three"); /* fall through */
	case 2: puts("two"); /* fall through */
	case 1: puts("one"); break;
	case 0: puts("zero"); break;
	default: puts("too far"); break;
	}
}

/* The cases are far apart, so compilers emit a tree of comparisons. */
const char *http_reason(int status) {
	switch (status) {
	case 200: return "OK";
	case 301: return "Moved Permanently";
	case 404: return "Not Found";
	case 418: return "I'm a teapot";
	case 500: return "Internal Server Error";
	default: return "Unknown";
	}
}

unsigned gcd(unsigned a, unsigned b) {
	while (b != 0) {
		unsigned rest = a % b;
		a = b;
		b = rest;
	}
	return a;
}

int digits(unsigned n) {
	int count = 0;
	do {
		count++;
		n /= 10;
	} while (n != 0);
	return count;
}

/* Nested loops with a continue, a break and an early exit from both. */
int first_pair_with_sum(const int *values, int length, int sum) {
	for (int i = 0; i < length; i++) {
		if (values[i] > sum)
			continue;
		for (int j = i + 1; j < length; j++) {
			if (values[j] == 0)
				break;
			if (values[i] + values[j] == sum)
				return i * length + j;
		}
	}
	return -1;
}

int in_box(int x, int y, int size) {
	return x >= 0 && x < size && y >= 0 && y < size;
}

unsigned fibonacci(unsigned n) {
	return n < 2 ? n : fibonacci(n - 1) + fibonacci(n - 2);
}

/* A shared cleanup path that is reached with goto. */
int copy_twice(const char *text) {
	int result = -1;
	char *first = malloc(64);
	char *second = NULL;
	if (first == NULL)
		goto done;
	second = malloc(64);
	if (second == NULL)
		goto done;
	snprintf(first, 64, "%s", text);
	snprintf(second, 64, "%s%s", first, first);
	puts(second);
	result = 0;
done:
	free(second);
	free(first);
	return result;
}

int main(int argc, char **argv) {
	int n = argc > 1 ? atoi(argv[1]) : 7;
	int values[] = {9, 4, 2, 7, 0, 5};
	printf("classify: %d\n", classify(n));
	printf("days: %d\n", days_in_month(n, 1));
	countdown(n);
	printf("reason: %s\n", http_reason(n));
	printf("gcd: %u\n", gcd(n, 84));
	printf("digits: %d\n", digits(n));
	printf("pair: %d\n", first_pair_with_sum(values, 6, n));
	printf("in box: %d\n", in_box(n, 3, 8));
	printf("fibonacci: %u\n", fibonacci(n));
	return copy_twice("cut ");
}
