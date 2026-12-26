/* Variables that a linker has to find a place for. */
int common_number;
__attribute__((aligned(64))) char common_text[100];
_Thread_local int thread_number = 4;
_Thread_local char thread_text[3];
extern _Thread_local int thread_far;
int *of_thread(void) { return &thread_number; }
int all_of_them(void) { return common_number + common_text[2] + thread_text[1] + thread_far; }
