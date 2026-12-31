/* A recorded piece of the game for the picture test: for each frame the graphics registers before it, its drawing commands, and the memory they read.
   Included behind gpu.c, whose registers these are.  Written by devtests/arm/record.h, read by picture.c.  It holds game data: never publish one. */
typedef struct { uint32_t cp[256], bpr[256], xf[0x1100], bpmask; float creg[4][4], kreg[4][4]; uint16_t tlut[1024 * 16 * 2]; int copy_w; } Regs;
typedef struct { char mark[8]; uint32_t frames, ram; } PicHead;            /* "GAPIC1", then per frame: Regs, uint32_t length, commands, memory */
static void regs_get(Regs* r) {
    memcpy(r->cp, cp, sizeof cp), memcpy(r->bpr, bpr, sizeof bpr), memcpy(r->xf, xf, sizeof xf), memcpy(r->creg, creg, sizeof creg), memcpy(r->kreg, kreg, sizeof kreg), memcpy(r->tlut, tlut_mem, sizeof tlut_mem);
    r->bpmask = bpmask, r->copy_w = copy_w;
}
static void regs_set(const Regs* r) {
    memcpy(cp, r->cp, sizeof cp), memcpy(bpr, r->bpr, sizeof bpr), memcpy(xf, r->xf, sizeof xf), memcpy(creg, r->creg, sizeof creg), memcpy(kreg, r->kreg, sizeof kreg), memcpy(tlut_mem, r->tlut, sizeof tlut_mem);
    bpmask = r->bpmask, copy_w = r->copy_w;
    dirty = xf_dirty = 1, tex_epoch++, vtx_epoch++;
}
