/* Grand Adventure+ for mods.  EXPERIMENTAL.  The names of the game come from ga_game.h, which modheader.py makes.

   HOOK(function, (parameters)) { ... }      your code instead of the game's function; the parameters as in signatures.txt
   ORIGINAL(function, ...)                   inside it: the next mod's, or the game's own
   function(...)                             calls a game function from anywhere in a mod
   ON_STEP { ... }                           60 times a second, before the picture is drawn
   HOOK_RAW(function) { ... }                for a function whose parameters are not known: cpu->r[3].. and cpu->f[1].. hold them
   ORIGINAL_RAW(function)                    inside it, with the registers as they are
   game_call(AT_function, a, b, ...)         calls any game function with whole numbers; gives back r3
   ON_FIGHT_STEP { ... }                     once a step of a fight, not in menus nor while it is paused
   ON_DRAW { ... }                           when the health bars are drawn: draw_rect, draw_text.  Only draw here: with Native it comes more often than a step
   ON_OFF { ... }                            the player switched the mod off while playing: put back what you changed
   KEEP(my, struct {...});                   my->... stays when the mod is exchanged, zero at first
   Everything the game keeps in memory is reached through the structs; plain variables of the mod are the PC's and start anew when it is exchanged. */
#include "ga_api.h"
#include <stddef.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef int8_t s8; typedef int16_t s16; typedef int32_t s32; typedef float f32; typedef double f64;

static const ModApi* ga;
static GaCpu* cpu;
static ModInfo ga_mod;
#define print ga->print
#define frame() ga->frame()
static inline void* ptr(u32 at) { return at ? ga->ram + (at & 0x3fffffff) : 0; }             /* the game's address -> ours */
static inline u32 addr(const void* p) { return p ? 0x80000000u + (u32)((const u8*)p - ga->ram) : 0; }
#define GAME __attribute__((packed, scalar_storage_order("big-endian")))
#define ON_STEP static void ga_step(void); __attribute__((constructor)) static void ga_step_on(void) { ga_mod.step = ga_step; } static void ga_step(void)
#define ON_OFF static void ga_off(void); __attribute__((constructor)) static void ga_off_on(void) { ga_mod.off = ga_off; } static void ga_off(void)
#define KEEP(name, ...) typedef __VA_ARGS__ ga_kept_type; static ga_kept_type* name; __attribute__((constructor)) static void ga_keep_on(void) { ga_mod.keep_size = sizeof(ga_kept_type), ga_mod.kept = (void**)&name; }
__declspec(dllexport) ModInfo* mod_start(const ModApi* api) {
    if (api->version != MOD_API || api->registers_size < offsetof(GaCpu, msr) + 4) return 0;
    ga = api, cpu = api->cpu;
    return &ga_mod;
}
#define GA_HOOK(name) \
    static void ga_enter_##name(GaCpu* c); \
    static ModHook ga_hook_##name = {AT_##name, #name, ga_enter_##name}; \
    __attribute__((constructor)) static void ga_add_##name(void) { ga_hook_##name.next = ga_mod.hooks; ga_mod.hooks = &ga_hook_##name; }
#define HOOK(name, params) \
    static RET_##name ga_body_##name params; \
    GA_HOOK(name) \
    static void ga_enter_##name(GaCpu* c) { TAKE_##name(ga_body_##name) } \
    static RET_##name ga_body_##name params
#define ORIGINAL(name, ...) ({ GaCpu* c = cpu; GIVE_##name(__VA_ARGS__) ga->under(&ga_hook_##name); BACK_##name; })
#define HOOK_RAW(name) GA_HOOK(name) static void ga_enter_##name(GaCpu* c)
#define ORIGINAL_RAW(name) ga->under(&ga_hook_##name)
/* a call from a mod: the registers are put back afterwards, as the game code around the hook expects them */
#define GA_CALL(name, ...) ({ GaCpu* c = cpu; GaCpu ga_kept = *c; GIVE_##name(__VA_ARGS__) ga->call(AT_##name); RET_##name ga_back = BACK_##name; *c = ga_kept; ga_back; })
#define GA_DO(name, ...) ({ GaCpu* c = cpu; GaCpu ga_kept = *c; GIVE_##name(__VA_ARGS__) ga->call(AT_##name); *c = ga_kept; (void)0; })
static inline u32 ga_call_any(u32 at, int n, const u32* a) {
    GaCpu kept = *cpu;
    for (int i = 0; i < n && i < 8; i++) cpu->r[3 + i] = a[i];
    ga->call(at);
    u32 back = cpu->r[3];
    *cpu = kept;
    return back;
}
#define game_call(at, ...) ({ const u32 ga_a[] = {0, ##__VA_ARGS__}; ga_call_any(at, sizeof ga_a / 4 - 1, ga_a + 1); })

#include "ga_game.h"

#define ON_FIGHT_STEP static void ga_fight_step(void); HOOK_RAW(item_spawner_update) { GaCpu ga_kept = *cpu; ga_fight_step(); *cpu = ga_kept; ORIGINAL_RAW(item_spawner_update); } static void ga_fight_step(void)
#define ON_DRAW static void ga_draw(void); HOOK_RAW(hud_timer_draw) { ORIGINAL_RAW(hud_timer_draw); GaCpu ga_kept = *cpu; ga_draw(); *cpu = ga_kept; } static void ga_draw(void)
#include "ga_draw.h"

/* player 0 or 1; 0 when there is no such fighter now.  Read from memory, so it is free to use everywhere */
static inline Fighter* fighter(int player) {
    struct GAME { u32 at; }* slot = ptr(cpu->r[13] - 0x7f88 + 4 * player);
    Fighter* f = slot->at >= 0x80000000u ? ptr(slot->at) : 0;
    return f && (f->flags & 5) == 5 ? f : 0;
}
static inline Status* status(int player) { return Fighter_status(fighter(player)); }
static inline Status* opponent(Status* s) {
    for (int i = 0; i < 2; i++) if (status(i) == s) return status(1 - i);
    return 0;
}
