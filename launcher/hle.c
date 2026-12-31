/* Guest functions replaced by host code (names listed in hle.txt). */
#include "out/funcs.h"

/* OSReport: the game's debug print, so we can read what it says while starting */
void hle_OSReport(CPU* c) {
    uint32_t p = c->r[3];
    int gr = 4, fr = 1;
    fputs("[game] ", stdout);
    for (int ch; (ch = r8(c, p)) != 0; p++) {
        if (ch != '%') { putchar(ch); continue; }
        char spec[32] = "%";
        int n = 1;
        while (n < 30 && (ch = r8(c, ++p)) != 0) {
            if (ch != 'l' && ch != 'h') spec[n++] = ch;
            if (strchr("diuxXcspfge%", ch)) break;
        }
        spec[n] = 0;
        if (ch == '%') putchar('%');
        else if (strchr("fge", ch)) printf(spec, c->f[fr++]);
        else if (ch == 's') {
            char s[256];
            uint32_t a = c->r[gr++], i = 0;
            while (i < 255 && (s[i] = r8(c, a + i)) != 0) i++;
            s[i] = 0;
            printf(spec, s);
        } else printf(spec, c->r[gr++]);
    }
}

/* Wait for the graphics chip to finish: there is none yet (drawing commands are discarded), so it has finished. */
unsigned long stat_frames;
void gx_frame(unsigned long);
/* TRACE="3000,3100": at those frames write which functions ran since the previous frame to frames/trace_N.txt */
static void trace_frame(void) {
    static uint32_t mark;
    const char* t = getenv("TRACE");
    for (; t; t = strchr(t, ','), t = t ? t + 1 : 0)
        if (strtoul(t, 0, 10) == stat_frames) {
            char name[64];
            snprintf(name, sizeof name, "frames/trace_%06lu.txt", stat_frames);
            FILE* f = fopen(name, "w");
            for (uint32_t i = mark; f && i != trace_n; i++) fprintf(f, "%08X\n", trace_ring[i & 0xfffff]);
            if (f) fclose(f);
        }
    mark = trace_n;
}
void prof_frame(unsigned long frame);
void pause_here(void);
void hle_GXDrawDone(CPU* c) { (void)c; gx_frame(++stat_frames); trace_frame(); prof_frame(stat_frames); pause_here(); }

/* The game's opening goes through steps: 0 read the memory card, 1 logos, 2 movie (this makes the step's object). */
void orig_fn_8016CC40(CPU*);
void startup_hide(int on);
void gx_drain(void);
extern int only43;                           /* gpu.c */
void hle_fn_8016CC40(CPU* c) {
    if (c->r[3] == 3 && c->r[4] == 2 && getenv("INTRO") && !strcmp(getenv("INTRO"), "0")) {
        /* no opening movie: a step that has already ended takes its place (the memory card's, with nothing to do) */
        if (only43) { gx_drain(); only43 = 0; }
        c->r[4] = 0;
        orig_fn_8016CC40(c);
        uint32_t task = c->r[3], own = r32(c, task + 20);
        w32(c, own, task);                   /* not 0: ended.  The movie's own ending also looks here, for a task to end */
        w32(c, own + 12, 0);                 /* what to do each frame */
        w32(c, task + 12, 0x801d6ef4);       /* the movie's ending: it is what tells the game to go on to the title */
        return;
    }
    startup_hide(c->r[3] == 3 && c->r[4] == 0);
    int now = c->r[3] == 3 && (c->r[4] == 1 || c->r[4] == 2) ? c->r[4] : 0;
    if (now != only43) { gx_drain(); only43 = now; }
    orig_fn_8016CC40(c);
}

/* Draws a menu sprite: +14 its texture group, +18 the slot in it.  The original looks whether the slot exists, not whether its picture is there yet: a
   thread of the game unpacks them meanwhile, and normally wins.  On a PC that is busy it may not (the portraits of the character select), and
   the game stopped at address 0.  Until the picture is there the sprite is left out. */
void orig_fn_801C8488(CPU*);
void hle_fn_801C8488(CPU* c) {
    int group = (int16_t)r32(c, c->r[3] + 12), slot = (int16_t)r32(c, c->r[3] + 16);
    uint32_t table = group >= 0 && group < 64 ? r32(c, 0x803e3248u + 4 * group) : 0, first = table ? r32(c, table) : 0;
    if (first && !r32(c, first + 24 * slot)) {
        static int told;
        if (!told++) printf("[host] a picture of the menu is not loaded yet: drawn later\n");
        return;
    }
    orig_fn_801C8488(c);
}

/* The main loop's drawing, and the last call of its step: realdraw.c (REAL) draws in between instead */
void orig_fn_80258EE8(CPU*);
void orig_fn_80252030(CPU*);
void real_step(CPU*);
int real_skips(void);
void hle_fn_80258EE8(CPU* c) { if (!real_skips()) orig_fn_80258EE8(c); }
void hle_fn_80252030(CPU* c) {
    int step = c->lr == 0x8007f3bcu;
    orig_fn_80252030(c);
    if (step) real_step(c);
}

/* All the game's memory is given out here (size, heap, label): realdraw.c forgets what it knew about the place */
void orig_fn_802BC2C4(CPU*);
void real_new(uint32_t at, uint32_t size);
void hle_fn_802BC2C4(CPU* c) {
    uint32_t size = c->r[3];
    orig_fn_802BC2C4(c);
    if (c->r[3]) real_new(c->r[3], size);
}

/* GXSetProjection(matrix, type).  Grand Adventure+'s Widescreen setting (bits 3-4 of an options byte) means here "stretch 2D over the
   width"; it goes to the renderer in the stream, in a register the console does not have.  Some 2D is drawn with 3D cameras: the
   patcher's own list (its widescreen.py).  2 = this is one of them, 1 = stretch what is flat, 0 = no; 3 = not stretched, and the menu
   text's camera, which keeps things waiting beyond the edge of 4:3 ("Press START"): nothing of it may show at the sides. */
void orig_thunk_FUN_80411aa8(CPU*);
void gx_fifo(uint32_t v, int n);
void hle_thunk_FUN_80411aa8(CPU* c) {
    static uint32_t sent;
    static const uint32_t cameras[] = {0x8040e31c, 0x8040e35c, 0x8040e34c, 0x8040e33c, 0x8040e30c, 0x8040e2ec, 0x8040e32c, 0x8040e25c};
    uint32_t v = 0, matrix = c->r[3], options = r32(c, c->r[13] - 30640);
    if (r32(c, 0x80216c4c) >> 26 == 18 && options >= 0x80000000u && (r8(c, options + 1832) & 0x18) == 0x10
        && matrix != 0x8040e3b4) {                              /* not the camera that takes the fighters' shadows */
        v = 1;
        for (int i = 0; i < 8; i++) if (cameras[i] == matrix) v = 2;
    }
    if (!v && matrix == 0x8040e34c) v = 3;
    if (v != sent) { gx_fifo(0x61, 1); gx_fifo(0xee000000u | v, 4); sent = v; }
    orig_thunk_FUN_80411aa8(c);
}

/* ---------------------------------------------------------------- cheats (the window's menu): items at the middle of the stage, full special bars.
   A request is taken up by the game's own item spawner, which runs once a step during a fight: a safe place to act. */
#define CHEAT_LOOT 1                                  /* also in plat.h */
#define CHEAT_BAR1 2                                  /* also in plat.h; + 1 = player 2 */
#define ITEM_FIRST 0x1000
#define ITEM_LAST 0x103f
static int cheat_wanted;                              /* item type or CHEAT_LOOT; written by the window's thread */
static unsigned long cheat_asked, cheat_seen;         /* frames: of the request, of the spawner's last step */
static uint64_t cheat_have;                           /* bit n: this stage can show item ITEM_FIRST + n */
static int cheat_bars;                                /* bit n: player n + 1 is fighting and has a special bar */

/* realdraw.c: no step of the spawner lately though there was one: the fight stands still */
int fight_still(void) {
    unsigned long seen = __atomic_load_n(&cheat_seen, __ATOMIC_RELAXED);
    return seen && stat_frames - seen > 2;
}

int cheat_can(int item) {
    unsigned long seen = __atomic_load_n(&cheat_seen, __ATOMIC_RELAXED);
    if (!seen || stat_frames - seen > 10) return 0;                                           /* no fight */
    if (item == CHEAT_LOOT) return 1;
    if (item == CHEAT_BAR1 || item == CHEAT_BAR1 + 1) return __atomic_load_n(&cheat_bars, __ATOMIC_RELAXED) >> (item - CHEAT_BAR1) & 1;
    return item >= ITEM_FIRST && item <= ITEM_LAST && (__atomic_load_n(&cheat_have, __ATOMIC_RELAXED) >> (item - ITEM_FIRST) & 1);
}
void cheat_item(int item) {
    __atomic_store_n(&cheat_asked, stat_frames, __ATOMIC_RELAXED);
    __atomic_store_n(&cheat_wanted, item, __ATOMIC_RELEASE);
}

void f_800955D4(CPU*);   /* (player, 0): the pieces of that fighter's special bar setting */
void f_80092A2C(CPU*);   /* (status, amount): the game's own gain or loss of special bar, 100 a bar, kept within the fighter's bars */
void f_800D1F70(CPU*);   /* make a stage object from a layout record */
void f_8010ED34(CPU*);   /* (record): it lies free; returns its motion block, +4 = turn */
void f_8010EE34(CPU*);   /* (record, position) */
void f_8010F148(CPU*);   /* (record, type, -1, -1, -1) */
void f_8010F318(CPU*);   /* clear a layout record, 0x588 bytes */

/* What kinds of item the stage has: the object types' table of the stage says which model each one shows, and the model has to be loaded. */
static uint64_t items_loaded(CPU* c) {
    static const int tables[3][2] = {{-0x7678, -0x7674}, {-0x7680, -0x767c}, {-0x7688, -0x7684}};
    uint32_t r13 = c->r[13], models = r32(c, 0x803e2f48u);
    uint64_t have = 0;
    for (int t = 0; t < 3; t++) {
        uint32_t rec = r32(c, r13 + tables[t][0]), n = r32(c, r13 + tables[t][1]);
        if (rec < 0x80000000u || n > 2000 || models < 0x80000000u) continue;
        for (uint32_t i = 0; i < n; i++, rec += 0xd0) {
            uint32_t type = r32(c, rec + 8), model = r32(c, rec + 0x1c);
            if (type < ITEM_FIRST || type > ITEM_LAST || model > 4000 || r32(c, models + 0x14 * model + 8) < 0x80000000u) continue;
            have |= 1ull << (type - ITEM_FIRST);
        }
    }
    return have;
}

static void wf(CPU* c, uint32_t a, float v) { union { float f; uint32_t u; } x = {v}; w32(c, a, x.u); }
static float rf(CPU* c, uint32_t a) { union { uint32_t u; float f; } x = {r32(c, a)}; return x.f; }

/* what a chest of this stage would drop: one of its chest list (list 3 of the item set in use: type, odds), picked by those odds */
static int chest_pick(CPU* c) {
    uint32_t set = r32(c, c->r[13] - 0x7660) + 0x40 + 0x100 * r32(c, c->r[13] - 0x7664), n = r16(c, set + 6);
    float all = 0, odds[8];
    int type[8];
    if (n > 8) n = 8;
    for (uint32_t i = 0; i < n; i++) {
        type[i] = r32(c, set + 192 + 8 * i);
        int has = type[i] >= ITEM_FIRST && type[i] <= ITEM_LAST && (cheat_have >> (type[i] - ITEM_FIRST) & 1);
        all += odds[i] = has ? rf(c, set + 196 + 8 * i) : 0;
    }
    float at = all * (rand() % 10000) / 10000;                  /* the PC's own dice: the game's run of numbers stays as it was */
    for (uint32_t i = 0; i < n; i++) if (odds[i] > 0 && (at -= odds[i]) < 0) return type[i];
    return 0;
}

static void cheat_spawn(CPU* c, int item) {
    /* halfway between where the two fighters start on this stage: the game's table, 0x30 bytes a stage (position and turn of each) */
    uint32_t stage = r32(c, r32(c, 0x803f85a0u) + 16);
    if (stage >= 34) return;
    uint32_t start = 0x80301488u + 0x30 * stage;
    float x = (rf(c, start) + rf(c, start + 24)) / 2, z = (rf(c, start + 8) + rf(c, start + 32)) / 2;
    float y = rf(c, start + 4) > rf(c, start + 28) ? rf(c, start + 4) : rf(c, start + 28);
    if (item == CHEAT_LOOT && !(item = chest_pick(c))) return;
    CPU saved = *c;
    uint32_t sp = (c->r[1] - 0x700) & ~31u, pos = sp + 0x600, record = sp + 0x20;
    w32(c, sp, c->r[1]);
    wf(c, pos, x), wf(c, pos + 4, y + 1.5f), wf(c, pos + 8, z);
    c->r[1] = sp;
    c->r[3] = record; f_8010F318(c);
    c->r[3] = record, c->r[4] = item, c->r[5] = c->r[6] = c->r[7] = 0xffffffffu; f_8010F148(c);
    c->r[3] = record, c->r[4] = pos; f_8010EE34(c);
    c->r[3] = record; f_8010ED34(c);
    wf(c, c->r[3] + 4, 0);
    c->r[3] = record; f_800D1F70(c);
    printf("[cheat] item %04x at %.1f %.1f %.1f: %s %08x\n", item, rf(c, pos), rf(c, pos + 4), rf(c, pos + 8), c->r[3] ? "made" : "the game made none", c->r[3]);
    *c = saved;
}

/* The status of player n + 1's fighter, as the game's own readers find it (80097174); 0 = no such fighter */
static uint32_t fighter_status(CPU* c, int n) {
    uint32_t f = r32(c, c->r[13] - 0x7f88 + 4 * n);
    return f >= 0x80000000u && (r32(c, f + 0x38) & 5) == 5 ? r32(c, f + 0x1e8) : 0;
}

/* a call into the game from here, the registers kept */
static uint32_t game_call(CPU* c, void (*f)(CPU*), uint32_t a, uint32_t b) {
    CPU saved = *c;
    uint32_t sp = (c->r[1] - 0x100) & ~31u;
    w32(c, sp, c->r[1]);
    c->r[1] = sp, c->r[3] = a, c->r[4] = b;
    f(c);
    uint32_t r = c->r[3];
    *c = saved;
    return r;
}

/* The bars a fighter can hold: none to three, by the game's count of the pieces (as in 80092A2C) */
static int bars_most(CPU* c, uint32_t status) {
    uint32_t pieces = game_call(c, f_800955D4, r16(c, status + 0x132), 0) & 0xff;
    return pieces < 3 ? 0 : pieces < 7 ? 1 : pieces < 15 ? 2 : 3;
}

static void cheat_fill(CPU* c, int n) {
    uint32_t status = fighter_status(c, n);
    if (!status) return;
    game_call(c, f_80092A2C, status, 400);                       /* four bars: more than any fighter holds */
    printf("[cheat] player %d special bar: %d of %d\n", n + 1, r16(c, status + 0x12a), bars_most(c, status));
}

/* The item spawner's step (spawner) */
void orig_fn_800BD348(CPU*);
void hle_fn_800BD348(CPU* c) {
    uint32_t spawner = c->r[3];
    orig_fn_800BD348(c);
    uint64_t have = items_loaded(c);
    __atomic_store_n(&cheat_have, have, __ATOMIC_RELAXED);
    int bars = 0;
    for (int n = 0; n < 2; n++) {
        uint32_t status = fighter_status(c, n);
        if (status && bars_most(c, status)) bars |= 1 << n;
    }
    __atomic_store_n(&cheat_bars, bars, __ATOMIC_RELAXED);
    __atomic_store_n(&cheat_seen, stat_frames, __ATOMIC_RELAXED);
    int item = __atomic_exchange_n(&cheat_wanted, 0, __ATOMIC_ACQUIRE);
    if (!item || stat_frames - cheat_asked > 600) return;                                     /* too long ago: another fight */
    if (item == CHEAT_BAR1 || item == CHEAT_BAR1 + 1) cheat_fill(c, item - CHEAT_BAR1);
    else if (item == CHEAT_LOOT || (item >= ITEM_FIRST && item <= ITEM_LAST && (have >> (item - ITEM_FIRST) & 1))) cheat_spawn(c, item);
}
