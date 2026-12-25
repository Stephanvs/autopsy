_Thread_local long current = 42;
_Thread_local long spare = 21;
_Thread_local long empty;
long read_current(void) { return current + spare + empty; }
