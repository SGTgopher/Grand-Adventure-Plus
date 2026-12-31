/* The few things card_vulkan.c takes from Windows, for the systems without it (iPhone, Mac, Linux).  Nothing here is used on Windows. */
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#ifdef __APPLE__
#include <pthread/qos.h>
#else
#include <dlfcn.h>
#endif
#define __stdcall
#define WINAPI
typedef unsigned DWORD;
typedef long LONG;
typedef void* HANDLE;
typedef pthread_mutex_t CRITICAL_SECTION;
#define InitializeCriticalSection(m) pthread_mutex_init(m, 0)
#define EnterCriticalSection pthread_mutex_lock
#define LeaveCriticalSection pthread_mutex_unlock
typedef struct { long long QuadPart; } LARGE_INTEGER;
static void QueryPerformanceFrequency(LARGE_INTEGER* f) { f->QuadPart = 1000000000; }
static void QueryPerformanceCounter(LARGE_INTEGER* n) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); n->QuadPart = t.tv_sec * 1000000000ll + t.tv_nsec; }
static void Sleep(int ms) { struct timespec t = {ms / 1000, ms % 1000 * 1000000l}; nanosleep(&t, 0); }
#define MemoryBarrier() __sync_synchronize()
#define InterlockedIncrement(p) __sync_add_and_fetch(p, 1)
/* an event that one waiting thread takes */
typedef struct { pthread_mutex_t mu; pthread_cond_t set; int on; } Event;
#define INFINITE 0
#define FALSE 0
static HANDLE CreateEventA(void* a, int b, int c, void* d) { Event* e = calloc(1, sizeof *e); pthread_mutex_init(&e->mu, 0); pthread_cond_init(&e->set, 0); return e; }
static void SetEvent(HANDLE h) { Event* e = h; pthread_mutex_lock(&e->mu); e->on = 1; pthread_cond_signal(&e->set); pthread_mutex_unlock(&e->mu); }
static void WaitForSingleObject(HANDLE h, int forever) { Event* e = h; pthread_mutex_lock(&e->mu); while (!e->on) pthread_cond_wait(&e->set, &e->mu); e->on = 0; pthread_mutex_unlock(&e->mu); }
typedef struct { DWORD (*fn)(void*); void* arg; } Begin;
static void* thread_begin(void* p) { Begin b = *(Begin*)p; free(p); b.fn(b.arg); return 0; }
static HANDLE CreateThread(void* a, size_t stack, DWORD (*fn)(void*), void* arg, int b, void* c) {
    pthread_attr_t at;
    pthread_t t;
    Begin* p = malloc(sizeof *p);
    *p = (Begin){fn, arg};
    pthread_attr_init(&at);
    pthread_attr_setstacksize(&at, stack);
    pthread_attr_setdetachstate(&at, PTHREAD_CREATE_DETACHED);
    if (pthread_create(&t, &at, thread_begin, p)) exit(2);
    return 0;
}
#define CloseHandle(h) (void)(h)
#ifdef __APPLE__                                 /* the only use: the thread that makes shaders goes after the others */
#define SetThreadPriority(t, p) pthread_set_qos_class_self_np(QOS_CLASS_UTILITY, 0)
#else
#define SetThreadPriority(t, p) (void)0
#endif
