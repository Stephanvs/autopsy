extern int other;
int value = 7;
int *local = &value;
int *remote = &other + 2;
int buffer[4];
int *inside = &buffer[2];
int read_value(void) { return value; }
int (*call)(void) = read_value;
