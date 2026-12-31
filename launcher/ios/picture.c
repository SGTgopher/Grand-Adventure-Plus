/* The picture test: draws a few recorded frames of the game (picture.bin) with the real renderer, without the game.  The first step to an iPhone version.
   Environment as for gpu.c (gpu_init), and PIC_SECONDS: how long to go on (0 = until stopped). */
#include "gpu.c"
#include "ios/picture.h"
uint8_t ram[RAM_SIZE];
int variant, volume, paused, pause_steps, hidden, window_up;
volatile int real_cap;
PadState pad_keys, pad_host;
volatile int picture_stopped;                    /* the app is not in front: nothing may be drawn */

static void need(FILE* f, void* to, size_t n) { if (fread(to, 1, n, f) != n) { puts("STOPPED: picture.bin is cut short"); fflush(stdout); exit(1); } }
int picture(const char* path) {
    setvbuf(stdout, 0, _IONBF, 0);
    static struct { Regs regs; uint32_t len; uint8_t *cmd, *mem; } fr[8];
    FILE* f = fopen(path, "rb");
    if (!f) { printf("STOPPED: no recorded picture at %s\n", path); return 1; }
    PicHead h;
    need(f, &h, sizeof h);
    if (memcmp(h.mark, "GAPIC1", 7) || h.ram != RAM_SIZE || h.frames < 1 || h.frames > 8) { puts("STOPPED: picture.bin is something else"); return 1; }
    for (uint32_t i = 0; i < h.frames; i++) {
        need(f, &fr[i].regs, sizeof fr[i].regs), need(f, &fr[i].len, 4);
        if (fr[i].len > 64u << 20) { puts("STOPPED: picture.bin is damaged"); return 1; }
        fr[i].cmd = malloc(fr[i].len), fr[i].mem = malloc(RAM_SIZE);
        if (!fr[i].cmd || !fr[i].mem) { puts("STOPPED: out of memory"); return 1; }
        need(f, fr[i].cmd, fr[i].len), need(f, fr[i].mem, RAM_SIZE);
    }
    fclose(f);
    printf("[picture] %u frames, the last with %u bytes of commands\n", h.frames, fr[h.frames - 1].len);
    gpu_init();
    uint64_t start = now_ns(), last = start, most = 0, sum = 0;
    int seconds = getenv("PIC_SECONDS") ? atoi(getenv("PIC_SECONDS")) : 0, told = 0;
    for (unsigned long n = 0;; n++) {
        /* the first twice: the renderer leaves out models in a picture number 0.  The earlier ones make the textures copied from the screen; then the last again and again */
        uint32_t i = !n ? 0 : n <= h.frames ? n - 1 : h.frames - 1;
        while (picture_stopped) plat_sleep_us(50000);
        if (n <= h.frames) memcpy(ram, fr[i].mem, RAM_SIZE);
        regs_set(&fr[i].regs);
        uint64_t t = now_ns();
        size_t used = gpu_run(fr[i].cmd, fr[i].len);
        gpu_later();
        if (n <= h.frames && used != fr[i].len) printf("[picture] frame %u: only %zu of %u bytes were understood\n", i, used, fr[i].len);
        gpu_events();
        uint64_t now = now_ns();
        sum += now - t;
        if (now - t > most) most = now - t;
        if (n == h.frames) printf("[picture] first picture sent to the screen\n");
        if (now - last >= 1000000000u) {
            if (told++ < 20 || told % 10 == 0) printf("[picture] %.1f pictures a second, %.1f ms each, the longest %.1f\n", 1e9 * (n + 1) / (now - start), sum / 1e6 / (n + 1), most / 1e6);
            last = now, most = 0;
        }
        if (seconds && now - start > seconds * 1000000000ull) break;
    }
    puts("[picture] done");
    fflush(stdout);
    return 0;
}
