/* Rectangles and text over the fight's picture, from inside ON_DRAW.  The picture is 640 wide and 448 high, (0, 0) is the top left.
   Colours are 0xRRGGBBAA; AA below ff lets the fight shine through.  Everything goes through the game's own draw_quad_2d. */
static inline void draw_rect(float x, float y, float w, float h, u32 colour) {
    typedef struct GAME { f32 x, y, w, h; u32 colour; } Quad;
    GaCpu kept = *cpu;
    u32 at = (cpu->r[1] - 0x180) & ~31u, state = at + 0x40;      /* on the game's own stack, below what is in use */
    *(Quad*)ptr(at + 0x10) = (Quad){x / 640, y / 448, w / 640, h / 448, (colour & ~255u) | ((colour & 255) + 1) / 2};      /* the game counts from 0 to 1, and to it 0x80 is solid */
    cpu->r[1] = at;
    cpu->r[3] = state;                      ga->call(0x802dc3e8u);      /* a fresh drawing state */
    cpu->r[3] = state, cpu->r[4] = 1;       ga->call(0x802dc170u);      /* write the colour (0: nothing is seen) */
    cpu->r[3] = state, cpu->r[4] = 0;       ga->call(0x802dc158u);      /* leave the picture's alpha alone, as the health bars do */
    cpu->r[3] = state, cpu->r[4] = cpu->r[5] = 0; ga->call(0x802dc0dcu);
    cpu->r[3] = state;                      ga->call(0x802dc200u);
    cpu->r[3] = at + 0x10, cpu->r[4] = at + 0x20, cpu->r[5] = cpu->r[6] = 0;
    ga->call(AT_draw_quad_2d);
    *cpu = kept;
}
/* letters of 5 x 7 points: space to Z; small letters are drawn as capitals */
static const u8 ga_font[59][7] = {
    {0}, {4,4,4,4,4,0,4}, {10,10,0,0,0,0,0}, {10,10,31,10,31,10,10}, {4,15,20,14,5,30,4}, {24,25,2,4,8,19,3}, {12,18,20,8,21,18,13}, {4,4,0,0,0,0,0},
    {2,4,8,8,8,4,2}, {8,4,2,2,2,4,8}, {0,4,21,14,21,4,0}, {0,4,4,31,4,4,0}, {0,0,0,0,12,4,8}, {0,0,0,31,0,0,0}, {0,0,0,0,0,12,12}, {1,1,2,4,8,16,16},
    {14,17,19,21,25,17,14}, {4,12,4,4,4,4,14}, {14,17,1,2,4,8,31}, {31,2,4,2,1,17,14}, {2,6,10,18,31,2,2}, {31,16,30,1,1,17,14}, {6,8,16,30,17,17,14},
    {31,1,2,4,8,8,8}, {14,17,17,14,17,17,14}, {14,17,17,15,1,2,12}, {0,12,12,0,12,12,0}, {0,12,12,0,12,4,8}, {2,4,8,16,8,4,2}, {0,0,31,0,31,0,0}, {8,4,2,1,2,4,8}, {14,17,1,2,4,0,4},
    {14,17,1,13,21,21,14}, {14,17,17,17,31,17,17}, {30,17,17,30,17,17,30}, {14,17,16,16,16,17,14}, {28,18,17,17,17,18,28}, {31,16,16,30,16,16,31}, {31,16,16,30,16,16,16},
    {14,17,16,23,17,17,15}, {17,17,17,31,17,17,17}, {14,4,4,4,4,4,14}, {7,2,2,2,2,18,12}, {17,18,20,24,20,18,17}, {16,16,16,16,16,16,31}, {17,27,21,21,17,17,17},
    {17,17,25,21,19,17,17}, {14,17,17,17,17,17,14}, {30,17,17,30,16,16,16}, {14,17,17,17,21,18,13}, {30,17,17,30,20,18,17}, {15,16,16,14,1,1,30}, {31,4,4,4,4,4,4},
    {17,17,17,17,17,17,14}, {17,17,17,17,17,10,4}, {17,17,17,21,21,21,10}, {17,17,10,4,10,17,17}, {17,17,17,10,4,4,4}, {31,1,2,4,8,16,31}};
static inline float text_width(const char* s, float size) { return strlen(s) ? (strlen(s) * 6 - 1) * size : 0; }
static inline void ga_letters(float x, float y, float size, u32 colour, const char* s) {
    for (; *s; s++, x += 6 * size) {
        int k = *s >= 'a' && *s <= 'z' ? *s - 'a' + 33 : *s >= ' ' && *s <= 'Z' ? *s - ' ' : 31;
        u8 row[7];
        memcpy(row, ga_font[k], 7);
        for (int r = 0; r < 7; r++) for (int a = 0; a < 5; a++) if (row[r] >> (4 - a) & 1) {      /* the largest rectangle from here on, so that a letter takes few */
            int wide = 1, high = 1;
            while (a + wide < 5 && row[r] >> (4 - a - wide) & 1) wide++;
            int bits = ((1 << wide) - 1) << (5 - a - wide);
            while (r + high < 7 && (row[r + high] & bits) == bits) high++;
            for (int i = 0; i < high; i++) row[r + i] &= ~bits;
            draw_rect(x + a * size, y + r * size, wide * size, high * size, colour);
        }
    }
}
/* one point of a letter is `size` pixels: letters are 7 * size high.  With a dark edge, readable on any stage */
static inline void draw_text(float x, float y, float size, u32 colour, const char* s) {
    ga_letters(x + size * .7f, y + size * .7f, size, colour & 0xff, s);
    ga_letters(x, y, size, colour, s);
}
static inline void draw_text_middle(float y, float size, u32 colour, const char* s) { draw_text(320 - text_width(s, size) / 2, y, size, colour, s); }
