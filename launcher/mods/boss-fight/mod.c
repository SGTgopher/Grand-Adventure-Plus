/* Boss Fight: in Versus, player 2 is a boss.  Blows do half damage to it, every 15 seconds it rages for 5 (its blows do double damage),
   and player 1 has to win within a minute: when the time is up, player 1 is down */
#include "ga.h"
#include <stdio.h>
#ifndef MINUTE
#define MINUTE 60                            /* seconds, a test makes it shorter */
#endif
enum {STEPS = 60, CALM = 15 * STEPS, RAGE = 5 * STEPS};
KEEP(my, struct { int left, step, raging, over, hurt; })

static int versus(void) { return battle_get_type() == 1 && status(0) && status(1); }
static void rage(int on) {
    if (my->raging == on) return;
    my->raging = on;
    battle_music_heat_switch(on);
    if (on) camera_shake(12, 12, 30, 3);
    print("[boss-fight] frame %lu: rage %s\n", frame(), on ? "begins" : "ends");
}
ON_FIGHT_STEP {
    if (!versus()) return;
    Status *hero = status(0), *boss = status(1);
    int fresh = !hero->damage && !boss->damage;              /* a new round; or switched on in the middle of one */
    if (!my->step || (fresh && (my->over || my->hurt))) {
        my->left = MINUTE * STEPS, my->step = 1, my->over = my->hurt = 0;
        rage(0);
        print("[boss-fight] frame %lu: %d seconds from now\n", frame(), MINUTE);
        return;
    }
    if (!fresh) my->hurt = 1;
    if (my->over) return;
    if (hero->left <= 0 || boss->left <= 0) { my->over = 1; rage(0); print("[boss-fight] frame %lu: %s\n", frame(), hero->left > 0 ? "the boss is beaten" : "the boss wins"); return; }
    my->step++;
    rage(my->step % (CALM + RAGE) >= CALM);
    if (--my->left > 0) return;
    my->over = 2;
    rage(0);
    print("[boss-fight] frame %lu: time is up\n", frame());
    fighter_damage(hero, -hero->left, 0, 0, 0);
}
HOOK(fighter_damage, (Status* s, s16 amount, u32 flags, u32 hit, u32 show)) {
    if (s && amount < 0 && my->over != 2 && versus()) {
        if (s == status(1)) amount = amount / 2 ? amount / 2 : -1;
        else if (my->raging) amount = amount > -16000 ? amount * 2 : -32000;
    }
    ORIGINAL(fighter_damage, s, amount, flags, hit, show);
}
ON_DRAW {
    if (!versus() || !my->step) return;
    char t[32];
    if (my->over == 2) { draw_text_middle(180, 8, 0xe03020ff, "TIME UP"); return; }
    if (my->over) return;
    int s = (my->left + STEPS - 1) / STEPS;
    snprintf(t, sizeof t, "BOSS  %d:%02d", s / 60, s % 60);
    draw_text_middle(96, 3, s <= 10 && my->left / 15 % 2 ? 0xe03020ff : 0xffe070ff, t);
    if (my->raging) {
        draw_rect(0, 128, 640, 34, 0x90100080);
        draw_text_middle(134, 3, 0xffffffff, "RAGE! DOUBLE DAMAGE");
    }
}
ON_OFF { rage(0); my->step = 0; }
