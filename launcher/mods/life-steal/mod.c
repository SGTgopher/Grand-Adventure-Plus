/* Life Steal: whoever lands a blow heals a quarter of the damage */
#include "ga.h"

HOOK(fighter_damage, (Status* s, s16 amount, u32 flags, u32 hit, u32 show)) {
    int before = s ? s->damage : 0;
    ORIGINAL(fighter_damage, s, amount, flags, hit, show);
    if (!s || amount >= 0) return;
    int lost = s->damage - before;
    Status* other = opponent(s);
    if (lost <= 0 || !other || other->left <= 0) return;
    int heal = lost / 4 < other->damage ? lost / 4 : other->damage;
    other->damage -= heal;
    other->left += heal;
    print("[life-steal] frame %lu: %d lost, %d healed (%d and %d left)\n", frame(), lost, heal, s->left, other->left);
}
