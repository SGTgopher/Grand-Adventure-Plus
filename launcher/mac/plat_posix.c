/* What macOS and the Linux test share of plat.h: threads of the game as fibers, short sleeps, the test pipe, the sound queue. */
#include <pthread.h>
#ifdef __APPLE__
#include <pthread/qos.h>
#endif
#include <execinfo.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include "plat.h"
#include "plat_posix.h"

void plat_init(void) {}
static void (*crash_report)(unsigned, unsigned long long);
static void crashed(int sig, siginfo_t* info, void* unused) {
    static int once;
    (void)unused;
    if (__atomic_exchange_n(&once, 1, __ATOMIC_SEQ_CST)) for (;;) pause();      /* another thread is already reporting */
    void* at[40];
    signal(sig, SIG_DFL);                          /* a crash in the report itself, or its end, ends the program */
    backtrace_symbols_fd(at, backtrace(at, 40), 1);
    crash_report(sig, (uintptr_t)info->si_addr);
    raise(sig);
}
void plat_on_crash(void (*report)(unsigned, unsigned long long)) {
    crash_report = report;
    struct sigaction a = {0};
    a.sa_sigaction = crashed;
    a.sa_flags = SA_SIGINFO;
    int bad[] = {SIGSEGV, SIGBUS, SIGILL, SIGFPE, SIGABRT};
    for (int i = 0; i < 5; i++) sigaction(bad[i], &a, 0);
}
void plat_sleep_us(int us) {
    struct timespec t = {us / 1000000, us % 1000000 * 1000};
    nanosleep(&t, 0);
}

/* ---------------------------------------------------------------- fibers: only what the calling convention keeps is saved */
#ifdef __APPLE__
#define SYM "_fiber_swap"
#else
#define SYM "fiber_swap"
#endif
void fiber_swap(void** save, void* load);
#if defined __x86_64__
__asm__(".text\n.globl " SYM "\n" SYM ":\n"
        "pushq %rbp\npushq %rbx\npushq %r12\npushq %r13\npushq %r14\npushq %r15\n"
        "movq %rsp, (%rdi)\nmovq %rsi, %rsp\n"
        "popq %r15\npopq %r14\npopq %r13\npopq %r12\npopq %rbx\npopq %rbp\nretq\n");
#define SAVED 6                                    /* registers on the stack, below where it returns to */
#define RETURN 6
#elif defined __aarch64__                          /* x18 belongs to the system on Apple's; of v8 to v15 only the lower halves are kept */
__asm__(".text\n.p2align 2\n.globl " SYM "\n" SYM ":\n"
        "sub sp, sp, #160\n"
        "stp x19, x20, [sp]\nstp x21, x22, [sp, #16]\nstp x23, x24, [sp, #32]\nstp x25, x26, [sp, #48]\nstp x27, x28, [sp, #64]\nstp x29, x30, [sp, #80]\n"
        "stp d8, d9, [sp, #96]\nstp d10, d11, [sp, #112]\nstp d12, d13, [sp, #128]\nstp d14, d15, [sp, #144]\n"
        "mov x9, sp\nstr x9, [x0]\nmov sp, x1\n"
        "ldp x19, x20, [sp]\nldp x21, x22, [sp, #16]\nldp x23, x24, [sp, #32]\nldp x25, x26, [sp, #48]\nldp x27, x28, [sp, #64]\nldp x29, x30, [sp, #80]\n"
        "ldp d8, d9, [sp, #96]\nldp d10, d11, [sp, #112]\nldp d12, d13, [sp, #128]\nldp d14, d15, [sp, #144]\n"
        "add sp, sp, #160\nret\n");
#define SAVED 20
#define RETURN 11                                  /* x30 */
#else
#error No fiber_swap for this processor
#endif
typedef struct { void* sp; char* stack; size_t size; void (*fn)(int); int arg; } Fib;
static Fib first, *running = &first;               /* only the game's thread uses these */

static void begin(void) {
    running->fn(running->arg);
    puts("STOPPED: a fiber ended");
    fflush(stdout);
    _exit(1);
}
void* plat_fiber_main(void) { return running; }
void* plat_fiber_new(void (*fn)(int), int arg, size_t stack) {
    Fib* f = calloc(1, sizeof *f);
    f->size = stack + 65536;
    f->stack = mmap(0, f->size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (f->stack == MAP_FAILED) { puts("STOPPED: cannot create a fiber"); exit(1); }
    mprotect(f->stack, 65536, PROT_NONE);          /* running over the end stops instead of writing elsewhere */
    f->fn = fn, f->arg = arg;
    void** top = (void**)(f->stack + f->size);     /* on a multiple of 16 */
    void** sp = top - 2 - SAVED;                   /* fresh pages are 0 */
    sp[RETURN] = (void*)begin;                     /* where the first switch returns to */
    f->sp = sp;
    return f;
}
void plat_fiber_free(void* fiber) {
    Fib* f = fiber;
    if (f == &first || f == running) return;
    munmap(f->stack, f->size);
    free(f);
}
void plat_fiber_switch(void* to) {
    Fib* from = running;
    if (to == from) return;
    running = to;
    fiber_swap(&from->sp, running->sp);
}

int plat_stdin(char* buf, int max) {               /* tests send controller lines through a pipe; a Terminal is left alone */
    static int none = -1;
    if (none < 0) none = isatty(0);
    if (none) return 0;
    struct pollfd p = {0, POLLIN, 0};
    if (poll(&p, 1, 0) < 1 || !(p.revents & POLLIN)) return 0;
    int got = (int)read(0, buf, max);
    if (got <= 0) none = 1;
    return got > 0 ? got : 0;
}

struct Main { int argc; char** argv; };
static void* game(void* p) {
    struct Main* m = p;
    exit(game_main(m->argc, m->argv));
}
void start_game(int argc, char** argv) {           /* the game's first thread runs on this one: give it a big stack */
    static struct Main m;
    m.argc = argc, m.argv = argv;
    pthread_attr_t a;
    pthread_t t;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, 64 << 20);
#ifdef __APPLE__
    pthread_attr_set_qos_class_np(&a, QOS_CLASS_USER_INTERACTIVE, 0);
#endif
    if (pthread_create(&t, &a, game, &m)) { puts("STOPPED: cannot start the game's thread"); exit(1); }
}
