/* One of each kind of reference that a compiler makes. */
extern int far(int);
extern int far_data[8];
extern __attribute__((weak)) int maybe(int);

int number = 3;
static int hidden = 5;
int table[40];
static const char text[] = "a string";
const char *names[4] = {"zero", "one", text, text + 3};
int *inside = &table[7];

static int local(int x) { return x * 3 + hidden; }
int (*functions[3])(int) = {local, far, 0};

__attribute__((noinline)) int choose(int x) {
	switch (x) {
	case 0: return far(1);
	case 1: return 17 + number;
	case 2: return local(4);
	case 3: return table[1];
	case 4: return far_data[3];
	case 5: return names[x & 3][0];
	case 6: return 99;
	}
	return -1;
}

__attribute__((noinline)) int both(int x) {
	int sum = choose(x);
	for (int i = 0; i < x; i++) sum += table[i % 40] + functions[i % 2](i);
	hidden = sum;
	return sum + (maybe ? maybe(x) : 0) + *inside;
}
