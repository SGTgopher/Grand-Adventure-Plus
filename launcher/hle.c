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
void mods_step(void);
int real_skips(void);
void hle_fn_80258EE8(CPU* c) { if (!real_skips()) orig_fn_80258EE8(c); }
void hle_fn_80252030(CPU* c) {
    int step = c->lr == 0x8007f3bcu;
    orig_fn_80252030(c);
    if (step) mods_step();                   /* before the pictures of this step are drawn */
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

/* The sound mode the console is set to (1 = stereo, 0 = mono).  When a save is loaded, 8007621C puts it over the save's own Options > Sound: on a
   console the two agree, since changing the option also sets the console.  Here the console settings do not outlast the program, so a save set to
   Mono turned to Stereo.  That one caller gets the option of the save just loaded (its +1840: 1 = mono). */
void orig_fn_80231208(CPU*);
void hle_fn_80231208(CPU* c) {
    if (c->lr == 0x8007625cu) c->r[3] = r32(c, r32(c, c->r[13] - 30640) + 1840) != 1;
    else orig_fn_80231208(c);
}

/* The dark line around fighters and other models: a pass over the finished picture, all of it in this one function */
void orig_fn_802E13F8(CPU*);
extern int outlines;                         /* gpu.c */
void hle_fn_802E13F8(CPU* c) { if (__atomic_load_n(&outlines, __ATOMIC_RELAXED)) orig_fn_802E13F8(c); }

/* ---------------------------------------------------------------- cheats (the window's menu): items at the middle of the stage, full special bars.
   A request is taken up by the game's own item spawner, which runs once a step during a fight: a safe place to act. */
#define CHEAT_LOOT 1                                  /* also in plat.h */
#define CHEAT_BAR1 2                                  /* also in plat.h; + 1 = player 2 */
#define ITEM_FIRST 0x1000
#define ITEM_LAST 0x103f
#define FILTER_SUPPORT 0x103f                         /* also in plat.h */
#define FILTER_STAGE 0x103e                           /* also in plat.h */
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

/* ---- Cheats > Filter items: which kinds may turn up.  The game's own lists stay as they are; the draws from them are steered.
   Left alone: what fighters and stages throw as an attack (a move's bombs, a cannon's), and items asked for with Spawn item. */
#define BARREL 0x1000
#define BOX 0x1007
#define CHEST 0x101a
#define CONTAINERS (1ull << (BARREL - ITEM_FIRST) | 1ull << (BOX - ITEM_FIRST) | 1ull << (CHEST - ITEM_FIRST))
#define SUPPORT_BIT (1ull << (FILTER_SUPPORT - ITEM_FIRST))          /* not an item: what beaten support characters drop */
#define STAGE_BIT (1ull << (FILTER_STAGE - ITEM_FIRST))              /* the same: what the stage itself brings (bringer[], its coins, the rolling barrel) */
#define STAGE_KINDS (PRIZES | COINS | 1ull << 0x13 | 1ull << 0x19 | 1ull << 0x14 | 1ull << 0x06 | 1ull << 0x05 | 1ull << 0x11)
#define PRIZES (1ull << 0x16 | 1ull << 0x17 | 1ull << 0x18 | 1ull << 0x23)                    /* the four kinds they can drop (four[]) */
#define COINS (1ull << (0x101f - ITEM_FIRST) | 1ull << (0x1020 - ITEM_FIRST))
static uint64_t items_off;                            /* bit n: ITEM_FIRST + n is unchecked; the window's thread writes it */

/* Grand Adventure+ has a setting of its own on stage select (Items: On, Coins Only, No Buffs, Off = 0 to 3); 0 without one.  Where it is kept
   differs by version: its hook at the start of the item spawner loads it (lis r12, addi r12, lwz r12). */
int filter_game(void) {
    #define WORD(a) ((uint32_t)ram[(a) & 0x3ffffff] << 24 | ram[((a) & 0x3ffffff) + 1] << 16 | ram[((a) & 0x3ffffff) + 2] << 8 | ram[((a) & 0x3ffffff) + 3])
    uint32_t jump = WORD(0x800bd348u), to = 0x800bd348u + (((jump & 0x3fffffc) ^ 0x2000000) - 0x2000000);
    if (jump >> 26 != 18 || (jump & 3) || to < 0x80003100u || to >= MEMORY_TOP) return 0;
    uint32_t high = WORD(to), low = WORD(to + 4);
    if (high >> 16 != 0x3d80 || low >> 16 != 0x398c || WORD(to + 8) != 0x818c0000u) return 0;
    uint32_t at = (high << 16) + (uint32_t)(int16_t)low;
    if (at < 0x80003100u || at >= MEMORY_TOP || (at & 3)) return 0;
    uint32_t mode = WORD(at);
    return mode < 4 ? (int)mode : 0;
    #undef WORD
}
int filter_shows(int item) { return !(__atomic_load_n(&items_off, __ATOMIC_RELAXED) >> (item - ITEM_FIRST) & 1); }
/* one of the places this kind comes from is left: a container, or for some kinds a support character or the stage */
int filter_source(int item) {
    uint64_t on = ~__atomic_load_n(&items_off, __ATOMIC_RELAXED);
    uint64_t kind = item ? 1ull << (item - ITEM_FIRST) : ~0ull;
    return (on & CONTAINERS) || ((on & SUPPORT_BIT) && (kind & PRIZES)) || ((on & STAGE_BIT) && (kind & STAGE_KINDS));
}
void filter_toggle(int item) {
    uint64_t now = __atomic_xor_fetch(&items_off, 1ull << (item - ITEM_FIRST), __ATOMIC_RELAXED);
    printf("[filter] %llx\n", (unsigned long long)now);           /* the launcher remembers it */
    fflush(stdout);
}
void filter_start(const char* saved) { if (saved) items_off = strtoull(saved, 0, 16); }

/* the kinds that must not turn up now, support characters and the stage aside; without any container nothing does */
static uint64_t kinds_off(void) {
    uint64_t off = __atomic_load_n(&items_off, __ATOMIC_RELAXED);
    return !(off & ~(SUPPORT_BIT | STAGE_BIT)) || filter_game() ? 0 : (off & CONTAINERS) == CONTAINERS ? ~0ull : off;
}
/* the same for what beaten support characters drop: they do not need the containers */
static uint64_t prizes_off(void) {
    uint64_t off = __atomic_load_n(&items_off, __ATOMIC_RELAXED);
    return !off || filter_game() ? 0 : off & SUPPORT_BIT ? ~0ull : off & PRIZES;
}
/* and for what the stage brings */
static uint64_t stage_off(void) {
    uint64_t off = __atomic_load_n(&items_off, __ATOMIC_RELAXED) & ~SUPPORT_BIT;
    return !off || filter_game() ? 0 : off & STAGE_BIT ? ~0ull : off;
}
/* The barrel that rolls down Arabasta is the stage's, not one of the containers: the Barrel check does not touch it */
static int rolling_off(void) { return stage_off() == ~0ull; }
static int stage_loot;                                /* what broke is not a container but something of the stage (the rolling barrel) */
static uint64_t loot_off(void) { return stage_loot ? stage_off() : kinds_off(); }
static int is_off(CPU* c, uint64_t off, uint32_t item) {
    if (item == 0x1023) {                             /* in two kinds of battle the game makes dash shoes of the Den Den Mushi (800D1F94) */
        uint32_t battle = r32(c, r32(c, 0x803f85a0u) + 4);
        if (battle == 11 || battle == 17) item = 0x1017;
    }
    if (item == 0x102a || item == 0x102b) return (off & CONTAINERS) == CONTAINERS;           /* two more the game's own Off counts as containers */
    return item >= ITEM_FIRST && item <= ITEM_LAST && (off >> (item - ITEM_FIRST) & 1);
}
/* one of these (up to a 0) that is allowed, by the PC's own dice; 0 = none */
static uint32_t one_of(CPU* c, uint64_t off, const uint16_t* kinds) {
    int left = 0;
    for (int i = 0; kinds[i]; i++) left += !is_off(c, off, kinds[i]);
    int at = left ? rand() % left : -1;
    for (int i = 0; kinds[i]; i++) if (!is_off(c, off, kinds[i]) && !at--) return kinds[i];
    return 0;
}
/* what else but containers brings items: where it makes the object (the lr there) and what it picks from */
static const uint16_t four[] = {0x1016, 0x1017, 0x1018, 0x1023, 0};
static const uint16_t foosha[] = {BOX, BARREL, CHEST, 0x1006, 0x1005, 0x1018, 0x1016, 0x1017, 0};
static const uint16_t chef[] = {0x1013, 0x1016, 0x1017, 0x1018, 0};
static const uint16_t seven[] = {0x1019, 0x1014, 0x1023, 0x1013, 0x1018, 0x1016, 0x1017, 0};
static const uint16_t ten[] = {0x1006, 0x1005, 0x1011, 0x1014, 0x1019, 0x1016, 0x1017, 0x1018, 0x1013, 0x1023, 0};
#define SUPPORT_DROP 0x80121da4u
static const struct { uint32_t from; const uint16_t* kinds; } bringer[] = {
    {SUPPORT_DROP, four},         /* 80304B00: a beaten support character */
    {0x800d69fcu, four},          /* 803035F0: Pell over Arabasta, when hit */
    {0x800f1c78u, foosha},        /* 8033E878: a figure of Foosha */
    {0x800d8094u, chef},          /* 8033E520: the chef of Arlong Park */
    {0x800657ecu, seven},         /* 8033B7B0 */
    {0x80113a9cu, ten},           /* 8033F9BC */
};

static uint32_t item_set(CPU* c) { return r32(c, c->r[13] - 0x7660) + 0x40 + 0x100 * r32(c, c->r[13] - 0x7664); }

/* An item place gets something (spawner, place, entry of list 0 or -1 = draw one): the draw is done here, among what is allowed */
void orig_fn_800BCD80(CPU*);
void hle_fn_800BCD80(CPU* c) {
    uint64_t off = kinds_off();
    if (off) {
        uint32_t set = item_set(c), n = r16(c, set + 2);
        if (n > 4) n = 4;
        if ((int32_t)c->r[5] < 0) {
            float all = 0, odds[4];
            for (uint32_t i = 0; i < n; i++) all += odds[i] = is_off(c, off, r32(c, set + 0x60 + 8 * i)) ? 0 : rf(c, set + 0x64 + 8 * i);
            float at = all * (rand() % 10000) / 10000;
            for (uint32_t i = 0; i < n; i++) if (odds[i] > 0 && (at -= odds[i]) < 0) { c->r[5] = i; break; }
        }
        if (c->r[5] >= n || is_off(c, off, r32(c, set + 0x60 + 8 * c->r[5]))) { c->r[3] = 0; return; }
    }
    orig_fn_800BCD80(c);
}

/* The draw from a container's list (entry getter, count, kind not wanted twice, flags): what is off has no odds while it runs */
void orig_fn_800C6728(CPU*);
void hle_fn_800C6728(CPU* c) {
    uint64_t off = loot_off();
    uint32_t list = c->r[3] == 0x80129678u ? 0x80 : c->r[3] == 0x80129658u ? 0xc0 : 0, n = c->r[4] & 0xffff, odds[8];
    if (!off || !list || n > 8) { orig_fn_800C6728(c); return; }
    list += item_set(c);
    CPU before = *c;
    for (uint32_t i = 0; i < n; i++) {
        odds[i] = r32(c, list + 8 * i + 4);
        if (is_off(c, off, r32(c, list + 8 * i))) w32(c, list + 8 * i + 4, 0);
    }
    orig_fn_800C6728(c);
    if (c->r[3] == 0xffff || is_off(c, off, c->r[3])) {                /* one kind left, and it was the last one too: again */
        *c = before;
        c->r[5] = 0xffff;
        orig_fn_800C6728(c);
    }
    for (uint32_t i = 0; i < n; i++) w32(c, list + 8 * i + 4, odds[i]);
}

/* A container broke (its kind, place, turn, size, flags).  Its loot was drawn when the one before it broke: drawn again if it is off by now.
   Nothing left on its list: coins, as with the game's own Coins Only, if they are allowed. */
void f_800C6728(CPU*);
void f_80104D18(CPU*);
void f_80129628(CPU*);
void f_80129640(CPU*);
void orig_fn_800C5EF4(CPU*);
static void drop_loot(CPU* c) {
    uint64_t off = loot_off();
    uint32_t battle = r32(c, c->r[13] - 0x77f0);
    if (!off || battle < 0x80000000u) { orig_fn_800C5EF4(c); return; }
    int chest = c->r[3] == CHEST;
    uint32_t ring = battle + (chest ? 0x8ac : 0x8a0), slot = ring + 4 + 4 * ((r32(c, ring) + 1) & 1), was = r32(c, slot);
    CPU saved = *c;
    if (was == 0xffff || is_off(c, off, was)) {
        uint32_t sp = (c->r[1] - 0x100) & ~31u;
        w32(c, sp, c->r[1]);
        c->r[1] = sp, c->r[3] = chest ? 0x80129658u : 0x80129678u, c->r[4] = r16(c, item_set(c) + (chest ? 6 : 4)), c->r[5] = 0xffff, c->r[6] = saved.r[7];
        f_800C6728(c);
        was = c->r[3];
        *c = saved;
        w32(c, slot, was);
    }
    orig_fn_800C5EF4(c);
    if (was != 0xffff || (off & COINS) == COINS || (r32(c, battle + 8) & 4)) return;
    CPU after = *c;
    uint32_t low = game_call(c, f_80129640, 0, 0) & 0xff, high = game_call(c, f_80129628, 0, 0) & 0xff, sp = (c->r[1] - 0x100) & ~31u;
    static const int number[5] = {-26684, -26680, -26768, -26676, -26672};                         /* as at 800C61F4 */
    w32(c, sp, c->r[1]);
    c->r[1] = sp, c->r[3] = saved.r[4], c->r[4] = 0x8030340cu, c->r[5] = low, c->r[6] = high, c->r[7] = 1;
    for (int i = 0; i < 5; i++) c->f[i + 1] = c->ps1[i + 1] = rf(c, c->r[2] + number[i]);
    f_80104D18(c);
    *c = after;
}

void hle_fn_800C5EF4(CPU* c) {
    int was = stage_loot;
    stage_loot = c->r[3] != BARREL && c->r[3] != BOX && c->r[3] != CHEST;
    drop_loot(c);
    stage_loot = was;
}

/* Two that hand their new object on without a look (Pell, the figure of Foosha): not run at all when nothing they could bring is allowed */
void orig_fn_800D6960(CPU*);
void hle_fn_800D6960(CPU* c) {
    uint64_t off = stage_off();
    if (!off || one_of(c, off, four)) orig_fn_800D6960(c);
}
void orig_fn_800F1974(CPU*);
void hle_fn_800F1974(CPU* c) {
    uint64_t off = stage_off();
    if (!off || one_of(c, off, foosha)) orig_fn_800F1974(c);
}
/* Something is thrown (thrower, where to, from where, kind).  Buggy's men throw silver coins and now and then meat: not when it is off. */
void orig_fn_800783AC(CPU*);
void hle_fn_800783AC(CPU* c) {
    if (c->lr == 0x80106e98u && is_off(c, stage_off(), c->r[6])) return;
    orig_fn_800783AC(c);
}
/* The rolling barrel: one on its way goes on, no new one is made */
void orig_fn_800D34E4(CPU*);
void hle_fn_800D34E4(CPU* c) {
    if (rolling_off() && !r32(c, 0x80363f0cu)) return;
    orig_fn_800D34E4(c);
}

/* Coins thrown about: by the stage (its scenery, a coin generator), or by a fighter (the callers in 8003C3C0) */
static int stage_coins;
void orig_fn_80105174(CPU*);
void hle_fn_80105174(CPU* c) {
    int was = stage_coins;
    stage_coins = c->lr < 0x8003c3c0u || c->lr > 0x8003d454u;
    orig_fn_80105174(c);
    stage_coins = was;
}
void orig_fn_8010490C(CPU*);
void hle_fn_8010490C(CPU* c) {
    int was = stage_coins;
    stage_coins = 1;
    orig_fn_8010490C(c);
    stage_coins = was;
}
/* what is off for an object made at this place */
static uint64_t place_off(uint32_t from) {
    if (from == SUPPORT_DROP) return prizes_off();
    if (from == 0x800c61b8u) return loot_off();
    int stage = from == 0x800d35f4u || from == 0x800cea98u || from >= 0x80411000u || (from == 0x80104f98u && stage_coins);
    for (int i = 0; i < (int)(sizeof bringer / sizeof *bringer); i++) stage |= from == bringer[i].from;
    return stage ? stage_off() : kinds_off();
}

/* Making an object from a layout record.  The caller (lr) says what it is for; only those that can take "none" get it. */
void orig_fn_800D1F70(CPU*);
void hle_fn_800D1F70(CPU* c) {
    uint32_t from = c->lr, kind = r32(c, c->r[3]);
    uint64_t off = place_off(from);
    if (off) {
        uint32_t other = 0;
        int refuse = 0;
        if (from == 0x800d35f4u) refuse = rolling_off();                                 /* the rolling barrel */
        else if (is_off(c, off, kind)) switch (from) {
            case 0x80104f98u:                                                                      /* a coin: the other sort */
                other = kind == 0x101f ? 0x1020 : 0x101f;
                if (is_off(c, off, other)) other = 0, refuse = 1;
                break;
            case 0x80062f74u: case 0x8005da24u:                                                    /* the stage's own layout */
            case 0x800bcee0u: case 0x800c61b8u:                                                    /* an item place, loot */
            case 0x800cea98u: refuse = 1; break;                                                   /* what a broken object leaves */
            default:
                for (int i = 0; i < (int)(sizeof bringer / sizeof *bringer); i++) if (from == bringer[i].from) { other = one_of(c, off, bringer[i].kinds); refuse = !other; }
                if (other || refuse) break;
                /* added stages (Jaya's diver brings a chest): what the game's own filter refuses there */
                refuse = from >= 0x80411000u && (kind == BARREL || kind == BOX || kind == CHEST || (kind >= 0x1016 && kind <= 0x1018));
        }
        if (refuse) { c->r[3] = 0; return; }
        if (other) w32(c, c->r[3], other);
    }
    orig_fn_800D1F70(c);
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
    c->lr = 0;                                                  /* asked for: no filter */
    c->r[3] = record; f_800D1F70(c);
    printf("[cheat] item %04x at %.1f %.1f %.1f: %s %08x\n", item, rf(c, pos), rf(c, pos + 4), rf(c, pos + 8), c->r[3] ? "made" : "the game made none", c->r[3]);
    *c = saved;
}

/* The status of player n + 1's fighter, as the game's own readers find it (80097174); 0 = no such fighter */
static uint32_t fighter_status(CPU* c, int n) {
    uint32_t f = r32(c, c->r[13] - 0x7f88 + 4 * n);
    return f >= 0x80000000u && (r32(c, f + 0x38) & 5) == 5 ? r32(c, f + 0x1e8) : 0;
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
