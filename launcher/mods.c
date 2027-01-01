/* Mods: small libraries that put their own code around the game's functions (ga.h is their side of this).
   MODS = the libraries, separated by ;   A later one lies outside an earlier one on the same function.  -name.dll: known, but off.
   "M+name" and "M-name" from the launcher switch one on and off while the game runs.
   All of the game's threads are fibers of one thread, so nothing here needs a lock.
   MODS_WATCH=1: a library whose file changes is exchanged while the game runs (a copy is loaded, so the file stays free). */
#include "out/funcs.h"
#if defined _WIN32 && !defined NO_MODS
#include "ga_api.h"
#include <stddef.h>
#include "wrapped.h"
extern uint8_t ram[];
extern unsigned long stat_frames;
#define API __declspec(dllimport)
API void* __stdcall LoadLibraryA(const char*);
API int __stdcall FreeLibrary(void*);
API void* __stdcall GetProcAddress(void*, const char*);
API unsigned long __stdcall GetLastError(void);
API unsigned long __stdcall GetCurrentProcessId(void);
API int __stdcall CopyFileA(const char*, const char*, int);
API int __stdcall DeleteFileA(const char*);
API int __stdcall GetFileAttributesExA(const char*, int, void*);

static CPU* cpu;
static ModHook** top;                        /* for each function the outermost hook, or 0 */
static void (**own)(GaCpu*);                 /* for each function the code a mod put in place of the game's, below all hooks, or 0 */
static uint8_t* wrapped;                     /* host code (hle.c) lies around this one: its replacement is reached through that */
static int through;                          /* number + 1 of the function whose own code is asked for: its check lets it pass once */
#define MOST_MODS 32
static struct Mod {
    char path[512];
    const char* name;
    ModInfo* info;
    uint64_t time, tried;                    /* of the file in use, of the last one looked at */
    struct Version {                         /* one loaded library.  An exchanged one stays until the last thread has left it: a hook may sleep */
        void* lib;
        char copy[540];
        int inside;                          /* how many of its functions are being carried out now, in any of the game's threads */
        int mod, retired;
        struct Version* next;
    }* now;
    int round;
    int on, wanted;                          /* at work; what the player chose: differs until the next step, or while it cannot be loaded */
    void* kept; uint32_t kept_size;
} mod[MOST_MODS];
static int started;
static struct Version* old;                  /* exchanged, not free yet */
static int mods, watching, current = -1;     /* current: the mod whose code was entered last, for a crash */

static void enter(ModHook* h) {
    struct Version* v = h->owner;
    int before = current;
    current = v->mod;
    v->inside++;
    h->enter((GaCpu*)cpu);
    v->inside--;
    current = before;
}
int mod_enter(CPU* c, int n) {
    if (through == n + 1) through = 0;
    else if (top[n]) { enter(top[n]); return 1; }
    if (!own[n] || wrapped[n]) return 0;
    own[n]((GaCpu*)c);
    return 1;
}
/* hle.c's calls of the game's own code come here (the linker's --wrap) */
#define X(name, at) void __real_orig_##name(CPU*); void __wrap_orig_##name(CPU* c) { \
    static int n = -1; \
    if (n < 0) n = guest_index(at); \
    if (own && own[n]) own[n]((GaCpu*)c); else __real_orig_##name(c); }
WRAPPED
#undef X
static void under(ModHook* h) {
    struct Version* v = h->owner;
    ModHook* next = h->under;
    if (v->retired || !mod[v->mod].on) for (next = top[h->number]; next && ((struct Version*)next->owner)->mod >= v->mod; ) next = next->under;    /* its own pointer may be out of date */
    if (next) { enter(next); return; }
    int before = current;
    current = -1;
    if (own[h->number] && !wrapped[h->number]) own[h->number]((GaCpu*)cpu);
    else { through = h->number + 1; dispatch(cpu, h->at); }
    current = before;
}
int mod_dispatch(CPU* c, uint32_t at) {      /* dispatch() found nothing there */
    for (int i = 0; i < mods; i++) if (mod[i].on) {
        const ModCode* t = mod[i].info->code;
        int lo = 0, hi = mod[i].info->codes - 1;
        while (lo <= hi) {
            int m = (lo + hi) / 2;
            if (t[m].at == at) { t[m].code((GaCpu*)c); return 1; }
            if (t[m].at < at) lo = m + 1; else hi = m - 1;
        }
    }
    return 0;
}
static void call(uint32_t at) { dispatch(cpu, at); }
static unsigned long frame(void) { return stat_frames; }

/* these switch between the game's threads: they do not come back the way they were called */
static int refused(uint32_t at) {
    static const char* const names[] = {"SelectThread", "OSLoadContext", "OSSaveContext"};
    const char* n = guest_name(at);
    for (int i = 0; n && i < 3; i++) if (!strcmp(n, names[i])) return 1;
    return 0;
}
static uint64_t written(const char* path) {
    struct { uint32_t attributes, times[6], size[2]; } a;
    return GetFileAttributesExA(path, 0, &a) ? (uint64_t)a.times[5] << 32 | a.times[4] : 0;
}

/* load the file into m and check it; m stays as it was if anything is wrong with it */
static int load(struct Mod* m) {
    struct Mod n = *m;
    struct Version* v = calloc(1, sizeof *v);
    v->mod = (int)(m - mod);
    n.time = n.tried = written(n.path);
    const char* file = n.path;
    if (watching) {
        snprintf(v->copy, sizeof v->copy, "%s.%lu-%d.tmp", n.path, GetCurrentProcessId(), n.round++);
        if (!CopyFileA(n.path, v->copy, 0)) { free(v); m->tried = 0; return -1; }       /* just being written: look again */
        file = v->copy;
    }
    v->lib = LoadLibraryA(file);
    if (!v->lib) { printf("[mods] %s: cannot be loaded (error %lu)\n", n.name, GetLastError()); goto no_file; }
    ModInfo* (*start)(const ModApi*) = (void*)GetProcAddress(v->lib, "mod_start");
    static ModApi api;
    api = (ModApi){MOD_API, sizeof(CPU), offsetof(CPU, spr), (GaCpu*)cpu, ram, call, under, frame, printf};
    n.info = start ? start(&api) : 0;
    if (!n.info) { printf("[mods] %s: made for another version of the program\n", n.name); goto no; }
    if (started && (n.info->codes || n.info->load || m->on && (m->info->codes || m->info->load))) {
        printf("[mods] %s: brings code or data of its own, so it changes with the next start of the game\n", n.name);
        goto no;
    }
    for (ModHook* h = n.info->hooks; h; h = h->next) {       /* all or nothing */
        h->number = guest_index(h->at);
        h->owner = v;
        if (h->number < 0 || refused(h->at)) {
            printf("[mods] %s: %s (%08x) %s\n", n.name, h->name, h->at, h->number < 0 ? "is not a function of this game" : "cannot be hooked");
            goto no;
        }
    }
    if (n.info->keep_size) {                                 /* never freed: a version before this one may still use it */
        if (n.info->keep_size != n.kept_size) n.kept = calloc(1, n.kept_size = n.info->keep_size);
        *n.info->kept = n.kept;
    }
    n.now = v;
    *m = n;
    return 1;
no:
    FreeLibrary(v->lib);
no_file:
    if (watching) DeleteFileA(v->copy);
    free(v);
    m->round = n.round;
    return 0;
}

/* put all hooks in place anew, in the order of the mods */
static void place(void) {
    memset(top, 0, guest_functions * sizeof *top);
    memset(mod_on, 0, guest_functions);
    memset(own, 0, guest_functions * sizeof *own);
    for (int i = 0; i < mods; i++) if (mod[i].on)
        for (int k = 0; k < mod[i].info->codes; k++) {
            int n = guest_index(mod[i].info->code[k].at);
            if (n >= 0) own[n] = mod[i].info->code[k].code, mod_on[n] = !wrapped[n];
        }
    for (int i = 0; i < mods; i++) if (mod[i].on)
        for (ModHook* h = mod[i].info->hooks; h; h = h->next) h->under = top[h->number], top[h->number] = h, mod_on[h->number] = 1;
}
static void describe(struct Mod* m) {
    int n = 0;
    for (ModHook* h = m->info->hooks; h; h = h->next, n++)
        if (n < 8) printf("[mods] %s: around %s (%08x)%s\n", m->name, h->name, h->at, h->under ? ", outside another mod" : "");
    if (n > 8) printf("[mods] %s: %d functions in all\n", m->name, n);
    if (m->info->codes) printf("[mods] %s: brings %d functions of its own\n", m->name, m->info->codes);
    if (m->info->step) printf("[mods] %s: every step\n", m->name);
}

void mods_load(CPU* c) {
    cpu = c;
    const char* s = getenv("MODS");
    if (!s || !*s) return;
    watching = getenv("MODS_WATCH") != 0;
    top = calloc(guest_functions, sizeof *top);
    own = calloc(guest_functions, sizeof *own);
    wrapped = calloc(guest_functions, 1);
#define X(name, at) wrapped[guest_index(at)] = 1;
    WRAPPED
#undef X
    while (*s) {
        size_t n = strcspn(s, ";");
        struct Mod* m = mod + mods;
        if (mods == MOST_MODS) { printf("[mods] more than %d mods: the rest is left out\n", MOST_MODS); break; }
        int off = *s == '-';
        s += off, n -= off;
        if (n && n < sizeof m->path) {
            memset(m, 0, sizeof *m);
            memcpy(m->path, s, n);
            char* a = strrchr(m->path, '/'), *b = strrchr(m->path, '\\');
            m->name = a > b ? a + 1 : b ? b + 1 : m->path;
            m->wanted = !off;
            m->on = !off && load(m) > 0;
            mods++;
        }
        s += n + (s[n] == ';');
    }
    place();
    for (int i = 0; i < mods; i++) if (mod[i].on) { describe(mod + i); if (mod[i].info->load) mod[i].info->load(); }
    started = 1;
}

static void run(struct Mod* m, void (*code)(void)) {
    struct Version* v = m->now;
    current = (int)(m - mod);
    v->inside++;
    code();
    v->inside--;
    current = -1;
}
static void retire(struct Version* v) { if (v) v->retired = 1, v->next = old, old = v; }
/* the launcher's "+name" or "-name"; done between two steps */
void mods_switch(const char* s) {
    size_t n = strcspn(s + 1, "\r\n");
    for (struct Mod* m = mod; m < mod + mods; m++)
        if (strlen(m->name) == n + 4 && !strncmp(m->name, s + 1, n) && !strcmp(m->name + n, ".dll")) m->wanted = *s == '+', m->tried = 0;
}
static void turn(struct Mod* m) {
    if (m->wanted) {
        uint64_t t = written(m->path);
        if (m->tried && m->tried == t) return;               /* did not work; look again when the file has changed */
        if (!m->info || m->time != t) {
            struct Version* before = m->now;
            int done = load(m);
            if (done < 0) return;                            /* just being written */
            m->tried = t ? t : 1;
            if (!done) return;
            retire(before);
        }
        m->on = 1;
        place();
        printf("[mods] %s: on at frame %lu\n", m->name, stat_frames);
        return;
    }
    if (m->info->codes || m->info->load) {
        printf("[mods] %s: brings code or data of its own, so it changes with the next start of the game\n", m->name);
        m->wanted = 1;
        return;
    }
    if (m->info->off) run(m, m->info->off);
    m->on = 0;
    place();
    printf("[mods] %s: off at frame %lu\n", m->name, stat_frames);
}
/* between two steps: exchange what has changed */
static void look(void) {
    for (struct Mod* m = mod; m < mod + mods; m++) if (m->on) {
        uint64_t t = written(m->path);
        if (!t || t == m->tried) continue;
        m->tried = t;
        struct Version* before = m->now;
        int done = load(m);
        if (!done) printf("[mods] %s: the one before goes on\n", m->name);
        if (done <= 0) continue;
        retire(before);
        place();
        printf("[mods] %s: exchanged at frame %lu (%d)\n", m->name, stat_frames, m->round - 1);
    }
    for (struct Version** p = &old; *p; ) {
        struct Version* v = *p;
        if (v->inside) { p = &v->next; continue; }
        *p = v->next;
        FreeLibrary(v->lib);
        DeleteFileA(v->copy);
        free(v);
    }
}
void mods_step(void) {
    static int n;
    n++;
    for (int i = 0; i < mods; i++) if (mod[i].wanted != mod[i].on && (!mod[i].tried || n % 15 == 0)) turn(mod + i);
    if (watching && n % 15 == 0) look();
    for (int i = 0; i < mods; i++) if (mod[i].on && mod[i].info->step) run(mod + i, mod[i].info->step);
}

/* for the crash report (boot.c) */
void mods_report(void) {
    if (!mods) return;
    printf("  mods:");
    for (int i = 0; i < mods; i++) if (mod[i].on) printf(" %s", mod[i].name);
    printf("\n");
    if (current >= 0) printf("  the code of %s was running\n", mod[current].name);
}
#else                                        /* no mods here: nothing ever asks for one */
void mods_load(CPU* c) {}
void mods_step(void) {}
void mods_switch(const char* s) {}
void mods_report(void) {}
int mod_enter(CPU* c, int n) { return 0; }
int mod_dispatch(CPU* c, uint32_t at) { return 0; }
#endif
