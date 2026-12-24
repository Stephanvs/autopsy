/*
 * A small puzzle. Find a key that the program accepts without reading this file.
 *
 * It hides its messages, checks the shape of the key, and compares a checksum, which are the
 * first three things that a person meets in real software of this kind.
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static const uint8_t GRANTED[] = {0x1b, 0x39, 0x39, 0x3f, 0x29, 0x29, 0x7a, 0x3d, 0x28, 0x3b, 0x34, 0x2e, 0x3f, 0x3e, 0x00};
static const uint8_t DENIED[] = {0x1b, 0x39, 0x39, 0x3f, 0x29, 0x29, 0x7a, 0x3e, 0x3f, 0x34, 0x33, 0x3f, 0x3e, 0x00};

static void reveal(const uint8_t *hidden) {
	char text[32];
	size_t i = 0;
	for (; hidden[i] != 0 && i < sizeof text - 1; i++)
		text[i] = (char)(hidden[i] ^ 0x5a);
	text[i] = 0;
	puts(text);
}

/* The key looks like AAAA-0000, with four capital letters and four digits. */
static int has_right_shape(const char *key) {
	if (strlen(key) != 9 || key[4] != '-')
		return 0;
	for (int i = 0; i < 4; i++) {
		if (key[i] < 'A' || key[i] > 'Z')
			return 0;
		if (key[5 + i] < '0' || key[5 + i] > '9')
			return 0;
	}
	return 1;
}

static uint32_t checksum(const char *text, size_t length) {
	uint32_t hash = 0x811c9dc5u;
	for (size_t i = 0; i < length; i++) {
		hash ^= (uint8_t)text[i];
		hash *= 0x01000193u;
	}
	return hash;
}

int check_key(const char *key) {
	if (!has_right_shape(key))
		return 0;
	uint32_t wanted = checksum(key, 4) % 10000;
	uint32_t given = 0;
	for (int i = 5; i < 9; i++)
		given = given * 10 + (uint32_t)(key[i] - '0');
	return given == wanted;
}

int main(int argc, char **argv) {
	if (argc != 2) {
		printf("usage: %s KEY\n", argv[0]);
		return 2;
	}
	int accepted = check_key(argv[1]);
	reveal(accepted ? GRANTED : DENIED);
	return accepted ? 0 : 1;
}
