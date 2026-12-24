/* One function for each kind of data that a decompiler has to recognize. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum organ { HEART = 1, LIVER = 2, KIDNEY = 4, SPLEEN = 8 };

struct point {
	int x;
	int y;
};

/* Members of every size, so that the compiler has to add padding. */
struct specimen {
	uint8_t tag;
	uint16_t weight;
	uint32_t id;
	uint64_t taken_at;
	char label[12];
	struct point position;
	double temperature;
	struct specimen *next;
};

struct flags {
	unsigned open : 1;
	unsigned priority : 3;
	unsigned room : 12;
};

union word {
	uint32_t whole;
	uint8_t bytes[4];
	float real;
};

typedef int (*operation)(int, int);

static int add(int a, int b) { return a + b; }
static int subtract(int a, int b) { return a - b; }
static int multiply(int a, int b) { return a * b; }

static const operation OPERATIONS[] = {add, subtract, multiply};

int specimen_count = 0;
static const int WEIGHTS[3][4] = {{1, 2, 3, 4}, {5, 6, 7, 8}, {9, 10, 11, 12}};

struct specimen *push(struct specimen *head, uint32_t id, const char *label) {
	struct specimen *s = calloc(1, sizeof *s);
	if (s == NULL)
		return head;
	s->tag = 0xA5;
	s->weight = (uint16_t)(id * 3);
	s->id = id;
	s->taken_at = 1700000000ull + id;
	strncpy(s->label, label, sizeof s->label - 1);
	s->position.x = (int)id;
	s->position.y = -(int)id;
	s->temperature = 4.5 + id;
	s->next = head;
	specimen_count++;
	return s;
}

struct specimen *find(struct specimen *head, uint32_t id) {
	for (struct specimen *s = head; s != NULL; s = s->next)
		if (s->id == id)
			return s;
	return NULL;
}

double average_temperature(const struct specimen *head) {
	double sum = 0.0;
	int count = 0;
	for (; head != NULL; head = head->next, count++)
		sum += head->temperature;
	return count == 0 ? 0.0 : sum / count;
}

int matrix_sum(int row_limit) {
	int sum = 0;
	for (int row = 0; row < row_limit && row < 3; row++)
		for (int column = 0; column < 4; column++)
			sum += WEIGHTS[row][column];
	return sum;
}

int apply(unsigned index, int a, int b) {
	if (index >= sizeof OPERATIONS / sizeof OPERATIONS[0])
		return 0;
	return OPERATIONS[index](a, b);
}

struct flags set_room(struct flags f, unsigned room) {
	f.room = room;
	f.open = 1;
	return f;
}

struct point mirror(struct point p) {
	struct point result = {-p.x, -p.y};
	return result;
}

uint32_t swap_bytes(uint32_t value) {
	union word in = {value}, out;
	for (int i = 0; i < 4; i++)
		out.bytes[i] = in.bytes[3 - i];
	return out.whole;
}

/* Division and remainder by constants become multiplications and shifts. */
void split_seconds(int64_t total, int *hours, int *minutes, int *seconds) {
	*hours = (int)(total / 3600);
	*minutes = (int)(total / 60 % 60);
	*seconds = (int)(total % 60);
}

const char *organ_name(enum organ organ) {
	return organ == HEART ? "heart" : organ == LIVER ? "liver" : organ == KIDNEY ? "kidney" : "spleen";
}

void release(struct specimen *head) {
	while (head != NULL) {
		struct specimen *next = head->next;
		free(head);
		head = next;
	}
}

int main(void) {
	struct specimen *head = NULL;
	head = push(head, 1, "femur");
	head = push(head, 2, "tibia");
	head = push(head, 3, "patella");
	struct specimen *found = find(head, 2);
	printf("found %s at %d,%d\n", found->label, found->position.x, found->position.y);
	printf("average %.2f over %d\n", average_temperature(head), specimen_count);
	printf("matrix %d, apply %d\n", matrix_sum(2), apply(2, 6, 7));
	struct flags f = set_room((struct flags){0, 5, 0}, 101);
	printf("room %u, priority %u\n", f.room, f.priority);
	struct point p = mirror((struct point){3, -4});
	printf("mirror %d,%d, swapped %08x\n", p.x, p.y, swap_bytes(0x11223344u));
	int hours, minutes, seconds;
	split_seconds(98765, &hours, &minutes, &seconds);
	printf("time %d:%d:%d, organ %s\n", hours, minutes, seconds, organ_name(KIDNEY));
	release(head);
	return 0;
}
