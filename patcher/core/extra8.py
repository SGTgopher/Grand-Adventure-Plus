import struct
import kijstub

CELL, MARK, EIGHTH = 0x31f88, 0x1c, 7
PACKS = ('luf_8p_a.pac', 'luf_8p_b.pac', 'luf_8p_d.pac', 'lug.pac', 'eng_luf_8p.pac')
NUMBERS = (0x8003fdc4, 0x8003fe98, 0x80040080, 0x80148730, 0x801488c8, 0x80148998)


def grow(D, code):
    """code and data behind the last section; the game's memory starts after it (as features.py does)"""
    from stagesel import _hl
    W = lambda *a: struct.pack('>%dI' % len(a), *a); i = max((i for i in range(18) if D.sz[i]), key=lambda i: D.addr[i]); end = D.addr[i] + D.sz[i]
    arena = D.lisaddi(0x801f57f0, 0x801f57f4); assert end <= arena < end + 64 and D.off[i] + D.sz[i] == len(D.d), 'the last section is not the end of the program'
    base = arena + 31 & ~31; blob = code(base); blob += bytes(-len(blob) % 32)
    D.d += bytes(base - end) + blob; D.sz[i] = base + len(blob) - D.addr[i]; D.d[144:216] = W(*D.sz); D.hdr()
    h, l = _hl(base + len(blob))
    for a, b in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)): D.put(a, 0x3c600000 | h); D.put(b, 0x38630000 | l)
    return base, len(blob)


def applied(D): return D.u32(0x80070d84) != 0x80070024


def code(D, side, on=1):
    """side {name: (offset, size)} of the packs in the archive.  Changes D; returns (address of the on / off word, the places that were changed)"""
    from stagesel import Asm, _hl
    import kijstub
    assert not applied(D), 'the secret is in this program already'
    hooks, calls = {}, {}; rows = b''.join(struct.pack('>3I', kijstub.hsh(n), *side[n]) for n in sorted(side)); rows += bytes(12 * 12 - len(rows))
    old = {s: D.btarget(s) if D.u32(s) >> 26 == 18 else None for s in (*NUMBERS, 0x801486dc, 0x80148874, 0x80148944, 0x80252f98, 0x800adce0)}
    assert D.rd(D.lisaddi(0x8009867c, 0x80098680) + EIGHTH, 1) == b'\1', 'Luffy has an eighth costume already'
    def build(base):
        A = Asm(base); A.lab('ON'); A.raw(on)
        def gate(r, off): h, l = _hl(base); A.lis(r, h); A.lwz(r, l, r); A.cmpwi(r, 0); A.beq(off)
        def mark(obj, t, c):
            A.lwz(t, 0xfc, obj); A.addis(t, t, 4); A.lwz(t, -0x6098, t); A.lwz(c, 0x2c, obj); A.mulli(c, c, 100); A.add(t, t, c)
        A.lab('PICK'); hooks[0x801b59ac] = 0x9421fe80, 'PICK'
        gate(4, 'PX'); A.lwz(0, 0x18, 3); A.cmpwi(0, 0); A.bne('PX')
        A.lwz(4, 0xfc, 3); A.addis(4, 4, 3); A.lwz(5, 0xb4, 3); A.mulli(5, 5, 0x2c); A.add(4, 4, 5); A.lwz(4, CELL, 4)
        mark(3, 5, 6); A.li(0, 0); A.cmpwi(4, 0); A.bne('PS'); A.lis(7, 0x10); A.addi(7, 7, 0x10); A.raw(0x7fe73839); A.beq('PS'); A.li(0, 2)
        A.lab('PS'); A.stw(0, MARK, 5); A.lab('PX'); A.raw(0x9421fe80); A.b(0x801b59b0)
        A.lab('RND'); hooks[0x801b7850] = 0x9421ffc0, 'RND'
        gate(5, 'RX'); mark(3, 5, 6); A.li(0, 0); A.stw(0, MARK, 5); A.lab('RX'); A.raw(0x9421ffc0); A.b(0x801b7854)
        A.lab('SLOT'); hooks[0x8007172c] = 0x90030024, 'SLOT'
        A.lwz(12, 4, 3); A.cmpwi(12, 0); A.bne('SX'); A.cmpwi(0, 2); A.bne('SX'); A.li(0, 0); gate(12, 'SX'); A.li(0, EIGHTH); A.stb(0, 0x1c, 3); A.li(0, 0)
        A.lab('SX'); A.stw(0, 0x24, 3); A.b(0x80071730)
        A.lab('ULT'); hooks[0x80070d84] = 0x80070024, 'ULT'
        A.lwz(0, 0x24, 7); A.lwz(12, 4, 7); A.cmpwi(12, 0); A.bne('UX'); gate(12, 'UX'); A.li(0, 0); A.D(34, 12, 7, 0x1c); A.cmpwi(12, 4); A.bne('UX'); A.li(0, 1)
        A.lab('UX'); A.b(0x80070d88)
        A.lab('GA'); hooks[0x8019e9a8] = 0x38000002, 'GA'; A.li(0, 2); gate(12, 'GX'); A.li(0, 0); A.lab('GX'); A.b(0x8019e9ac)
        for s, c, n in zip(NUMBERS, (28, 29, 25, 26, 26, 25), (28, 29, 25, 6, 6, 6)):
            l = 'N%x' % s; A.lab(l); hooks[s] = None, l; A.D(11, 7 << 2, c, EIGHTH); A.bc(12, 30, l + 'x'); A.b(old[s]); A.lab(l + 'x'); A.li(n, EIGHTH + 1); A.b(s + 4)
        for s, who, cos, row in ((0x801486dc, 28, 26, 23), (0x80148874, 28, 26, 23), (0x80148944, 27, 25, 26)):
            l = 'E%x' % s; A.lab(l); calls[s] = l; A.cmpwi(cos, EIGHTH); A.bne(l + 'x'); A.cmpwi(who, 0); A.bne(l + 'x'); lis_at.append((len(A.w), row)); A.raw(0); A.raw(0); A.blr()
            A.lab(l + 'x'); A.b(old[s]) if old[s] else (A.raw(D.u32(s)), A.blr())
        A.lab('VS'); hooks[0x800adce0] = None, 'VS'; A.stwu(1, -16, 1); A.mflr(); A.stw(0, 20, 1); A.stw(3, 8, 1); A.mr(3, 29); A.bl(0x8005a418); A.cmpwi(3, EIGHTH); A.lwz(0, 20, 1); A.mtlr()
        A.beq('V8'); A.lwz(3, 8, 1); A.addi(1, 1, 16); A.b(old[0x800adce0]); A.lab('V8'); A.addi(1, 1, 16); A.stw(3, 12, 28); A.b(0x800adce4)
        A.lab('FILE'); hooks[0x80252f98] = None, 'FILE'
        A.addi(7, 1, 8); A.li(5, 0); A.lab('F1'); A.D(34, 0, 7, 0); A.cmpwi(0, 0); A.beq('F3'); A.addi(7, 7, 1); A.cmpwi(0, 0x2f); A.bne('F2'); A.li(5, 0); A.b('F1')
        A.lab('F2'); A.mulli(5, 5, 31); A.add(5, 5, 0); A.b('F1')
        A.lab('F3'); lis_at.append((len(A.w), 6)); A.raw(0); A.raw(0); A.lab('F4'); A.lwz(0, 0, 6); A.cmpwi(0, 0); A.beq('FO'); A.cmplw(0, 5); A.beq('F5'); A.addi(6, 6, 12); A.b('F4')
        A.lab('F5'); A.lwz(7, 4, 6); A.stw(7, 0, 28); A.lwz(7, 8, 6); A.stw(7, 0, 29); A.lwz(4, -28620, 13)
        A.lab('F6'); A.cmpwi(4, 0); A.beq('FO'); A.lwz(0, 84, 4); A.cmpwi(0, 0); A.beq('F7'); A.lwz(4, 4, 4); A.b('F6')
        A.lab('F7'); A.addi(4, 4, 8); A.mr(8, 27); A.lab('F8'); A.D(34, 0, 4, 0); A.stb(0, 0, 8); A.addi(4, 4, 1); A.addi(8, 8, 1); A.cmpwi(0, 0); A.bne('F8'); A.li(3, 1); A.b(0x80252f9c)
        A.lab('FO'); A.b(old[0x80252f98])
        data = A.pc(); text = data + 12; table = text + 16
        for (k, r), v in zip(lis_at, (data, data, data, table)): h, l = _hl(v); A.w[k] = 0x3c000000 | r << 21 | h; A.w[k + 1] = 0x38000000 | r << 21 | r << 16 | l
        labs.update(A.L); w = A.done()
        return struct.pack('>%dI' % len(w), *w) + struct.pack('>3I', text, text, text) + b'esoteric/lug\0\0\0\0' + rows
    lis_at, labs = [], {}; base, size = grow(D, build)
    for s, (was, l) in hooks.items():
        assert was is None or D.u32(s) == was, hex(s); D.put(s, 0x48000000 | labs[l] - s & 0x3fffffc)
    for s, l in calls.items(): D.put(s, 0x48000001 | labs[l] - s & 0x3fffffc)
    sites = [*hooks, *calls]; n = 0
    for s in range(0x801cf77c, 0x801cf954, 4):
        if (D.u32(s), D.u32(s + 4), D.u32(s + 8)) == (0x28030002, 0x4082000c, 0x38000000): D.put(s + 8, 0x38000002); n += 1
    assert n == 9, n
    assert D.u32(0x801cf924) == 0x80640070; D.put(0x801cf924, 0x806400d4)
    return base, sorted([*sites, 0x801cf758])


def place(made, end):
    """where the packs go behind an archive of that length: ({name: (offset, size)}, the bytes to add)"""
    side, tail = {}, bytearray(-end % 2048)
    for n, b in made.items(): side[n] = end + len(tail), len(b); tail += b + bytes(-len(b) % 2048)
    for k in 'abd' if made else '': side['luf_e_8p_%s.pac' % k] = side['luf_8p_%s.pac' % k]
    return side, bytes(tail)
