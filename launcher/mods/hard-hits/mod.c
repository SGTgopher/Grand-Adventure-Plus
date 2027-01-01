/* Hard Hits: every blow does double damage */
#include "ga.h"

HOOK(fighter_damage, (Status* s, s16 amount, u32 flags, u32 hit, u32 show)) {
    int before = s ? s->damage : 0;
    ORIGINAL(fighter_damage, s, amount < 0 ? amount * 2 : amount, flags, hit, show);
    if (s && amount < 0) print("[hard-hits] frame %lu: %d became %d\n", frame(), -amount, s->damage - before);
}
