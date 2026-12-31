import struct, sys

JP0, JP1 = 0x8011c938, 0x8011d44c
JT15, JCB, JT14 = 0x8011c938, 0x8011cc58, 0x8011d05c
NEW = 0x804104c0
TABLE, DEFAULT = 0x8033c1cc, 0x8008d998
SOUND_JP = 0x8010bb74

FMAP = {0x8006744c: 0x800cd030, 0x80067430: 0x800cd014, 0x802a00d4: 0x802c7328, 0x80089fa0: 0x8006c638, 0x8008a028: 0x8006c6c0,
        0x80089f44: 0x8006c590, 0x80064198: 0x800ca548, 0x800872ec: 0x800694f8, 0x80036850: 0x80040fb0, 0x8008a030: 0x8006c6c8,
        0x8028617c: 0x802bb660, 0x8007b460: 0x801323e0, 0x8007b2c8: 0x80132244, 0x80084f00: 0x80067104, 0x8007b4b4: 0x80132438,
        0x80286310: 0x802bb7f4, 0x80286158: 0x802bb63c, 0x80089edc: 0x8006c528, 0x8004b000: 0x800587e0, 0x800369d0: 0x80041130,
        0x80286264: 0x802bb748, 0x80055324: 0x800c48ec, 0x80026020: 0x8002e2dc, 0x80045158: 0x80052810, 0x802a1850: 0x802c8bc8,
        0x802896cc: 0x802beadc, 0x802a11f8: 0x802c85b8, 0x802a0a00: 0x802c7c64, 0x8029fce0: 0x802c6f34, 0x8029fb20: 0x802c6d74,
        0x8001e4f0: 0x80023b6c, 0x8029fbc0: 0x802c6e14, 0x8029fe1c: 0x802c7070, 0x8010ead0: 0x8009e124}
R2 = {-27172: -29052, -26856: -29056, -27516: -28816, -27476: -28776, -27260: -29212, -27256: -28724}
P = {8: 8, 40: 40, 44: 44, 60: 64, 64: 68, 72: 76, 76: 80, 488: 496, 556: 564, 632: 640, 968: 976, 972: 980, 1336: 1308,
     3696: 4336, 3752: 4392, 4008: 4648, 7128: 7772, 7132: 7776, 7136: 7780, 7140: 7784, 7652: 8292, 7656: 8296,
     15480: 25684, 15484: 25688, 15488: 25692}
O = {0: 0, 96: 108, 252: 360, 288: 396, 292: 400, 296: 404}
M = {28: 28, 336: 336, 340: 340, 748: 712}
KEEP = {}
RULES = {
    'T15': {27: O, 29: M, 30: P, 3: {96: 108}},
    'CB':  {28: P, 31: O, 3: {3752: 4392, 4008: 4648, 7656: 8296}, 29: {3688: 4328}},
    'T14': {29: O, 30: M, 31: {**P, 28: 28}, 4: {7128: 7772, 7132: 7776, 7136: 7780, 7140: 7784}, 5: {252: 360}, 3: {96: 108}},
}
ABS = {
    (0x8011d16c, 0x8011d174): None,
    (0x8011cdf4, 0x8011cdfc): 0x803259f8,
    (0x8011cfe4, 0x8011cfec): 0x80363ed0,
}

DISP = {0x8011cb04: 144, 0x8011cb0c: 148, 0x8011cb14: 152}

def _s16(v): return v - 65536 if v & 0x8000 else v
def _hl(v): return ((v + 0x8000) >> 16) & 0xffff, v & 0xffff
def _br(src, dst, lk): return 0x48000000 | ((dst - src) & 0x03fffffc) | lk

class _Dol:
    def __init__(s, d): s.d = d
    def hdr(s): return [list(struct.unpack('>18I', s.d[o:o + 72])) for o in (0, 72, 144)]
    def off(s, a, n=4):
        off, addr, sz = s.hdr()
        for i in range(18):
            if sz[i] and addr[i] <= a and a + n <= addr[i] + sz[i]: return off[i] + a - addr[i]
        raise SystemExit('foxyobj: address %08x not in DOL' % a)
    def u32(s, a): o = s.off(a); return struct.unpack('>I', s.d[o:o + 4])[0]
    def put(s, a, w): o = s.off(a); s.d[o:o + 4] = struct.pack('>I', w & 0xffffffff)

def port(jp):
    J = _Dol(bytearray(open(jp, 'rb').read()))
    words = [J.u32(a) for a in range(JP0, JP1, 4)]
    newcb = NEW + (JCB - JP0); abs_ = dict(ABS); abs_[(0x8011d16c, 0x8011d174)] = newcb
    his = {h: v for (h, l), v in abs_.items()}; los = {l: v for (h, l), v in abs_.items()}
    out = []
    for k, w in enumerate(words):
        a = JP0 + 4 * k; n = NEW + 4 * k; op = w >> 26
        rtn = 'T15' if a < JCB else 'CB' if a < JT14 else 'T14'
        if op == 18:
            li = w & 0x3fffffc; li -= (1 << 26) if li & 0x2000000 else 0; t = (a + li) & 0xffffffff
            assert not w & 2
            if not JP0 <= t < JP1:
                if t == SOUND_JP: w = 0x60000000
                elif t in FMAP: w = _br(n, FMAP[t], w & 1)
                else: raise SystemExit('foxyobj: unmapped call %08x at %08x' % (t, a))
        elif op == 16:
            t = (a + _s16(w & 0xfffc)) & 0xffffffff; assert JP0 <= t < JP1, hex(a)
        elif a in DISP:
            assert op == 48 and _s16(w & 0xffff) in (156, 160, 164), hex(a); w = (w & 0xffff0000) | DISP[a]
        elif a in his:
            assert op == 15; w = (w & 0xffff0000) | _hl(his[a])[0]
        elif a in los:
            assert op == 14; w = (w & 0xffff0000) | _hl(los[a])[1]
        elif op == 14 or 32 <= op <= 55:
            rA = (w >> 16) & 31; disp = _s16(w & 0xffff)
            if rA == 2:
                if disp not in R2: raise SystemExit('foxyobj: unmapped r2 %d at %08x' % (disp, a))
                w = (w & 0xffff0000) | (R2[disp] & 0xffff)
            elif rA in RULES[rtn]:
                m = RULES[rtn][rA]
                if disp in m: w = (w & 0xffff0000) | (m[disp] & 0xffff)
                elif op != 14 and rA >= 27: raise SystemExit('foxyobj: unmapped %s r%d+%d at %08x' % (rtn, rA, disp, a))
        out.append(w)
    return out

HIT_TABLE, HIT_END = 0x8033c15c, 0x8008bf90
H0, H1, HEXIT = 0x8011f374, 0x8011f434, 0x8011f464
COLL16 = 0x800904f8
HABS = {(0x8011f414, 0x8011f41c): 0x803259f8}
HMAP = {31: O, 30: {8: 8}, 29: {4: 4}}

def port_hit(jp, base):
    J = _Dol(bytearray(open(jp, 'rb').read()))
    pro = [0x9421ffc0, 0x7c0802a6, 0x90010044, 0xbf810030, 0x7c7f1b78, 0x7c9d2378]
    epi = [0xbb810030, 0x80010044, 0x7c0803a6, 0x38210040, 0x4e800020]
    n0 = len(pro); exit_ = base + 4 * (n0 + (H1 - H0) // 4)
    his = {h: v for (h, l), v in HABS.items()}; los = {l: v for (h, l), v in HABS.items()}
    out = list(pro)
    for a in range(H0, H1, 4):
        w = J.u32(a); n = base + 4 * len(out); op = w >> 26
        if op == 18:
            li = w & 0x3fffffc; li -= (1 << 26) if li & 0x2000000 else 0; t = (a + li) & 0xffffffff
            if t == HEXIT: w = _br(n, exit_, w & 1)
            elif t in FMAP: w = _br(n, FMAP[t], w & 1)
            else: raise SystemExit('foxyobj: unmapped call %08x at %08x' % (t, a))
        elif op == 16:
            t = (a + _s16(w & 0xfffc)) & 0xffffffff
            assert t == HEXIT, hex(a); w = (w & 0xffff0003) | ((exit_ - n) & 0xfffc)
        elif a in his: w = (w & 0xffff0000) | _hl(his[a])[0]
        elif a in los: w = (w & 0xffff0000) | _hl(los[a])[1]
        elif op == 14 or 32 <= op <= 55:
            rA = (w >> 16) & 31; disp = _s16(w & 0xffff)
            if rA == 2:
                if disp not in R2: raise SystemExit('foxyobj: unmapped r2 %d at %08x' % (disp, a))
                w = (w & 0xffff0000) | (R2[disp] & 0xffff)
            elif rA in HMAP:
                if disp in HMAP[rA]: w = (w & 0xffff0000) | (HMAP[rA][disp] & 0xffff)
                elif rA != 1: raise SystemExit('foxyobj: unmapped hit r%d+%d at %08x' % (rA, disp, a))
        out.append(w)
    assert base + 4 * len(out) == exit_
    return out + epi

def apply(d, jp=r'GB_JP\sys\main.dol'):
    D = _Dol(d)
    code = port(jp)
    t14, t15 = NEW + (JT14 - JP0), NEW + (JT15 - JP0)
    st = NEW + 4 * len(code)
    for i, t in enumerate((t14, t15)):
        s = st + 12 * i
        code += [0x7fe3fb78, _br(s + 4, t, 1), _br(s + 8, DEFAULT, 0)]
    hit = NEW + 4 * len(code); code += port_hit(jp, hit)
    hst = NEW + 4 * len(code); code += [0x7fe4fb78, _br(hst + 4, hit, 1), _br(hst + 8, HIT_END, 0)]
    size = (4 * len(code) + 31) & ~31; arena = NEW + size
    off, addr, sz = D.hdr()
    slot = next(i for i in range(7) if sz[i] == 0)
    fo = (len(d) + 31) & ~31; d.extend(b'\0' * (fo - len(d)))
    d.extend(b''.join(struct.pack('>I', w) for w in code)); d.extend(b'\0' * (fo + size - len(d)))
    off[slot], addr[slot], sz[slot] = fo, NEW, size
    d[0:72] = struct.pack('>18I', *off); d[72:144] = struct.pack('>18I', *addr); d[144:216] = struct.pack('>18I', *sz)
    h, l = _hl(arena)
    for la, aa, ow in ((0x801f57f0, 0x801f57f4, (0x3c608041, 0x386304a0)), (0x801f5828, 0x801f582c, (0x3c608041, 0x3863e490))):
        if (D.u32(la), D.u32(aa)) != ow: raise SystemExit('foxyobj: OSInit arena code differs at %08x (wrong DOL?)' % la)
        D.put(la, 0x3c600000 | h); D.put(aa, 0x38630000 | l)
    for i, s in ((14, st), (15, st + 12)):
        if D.u32(TABLE + 4 * i) != DEFAULT: raise SystemExit('foxyobj: object table entry %d is not the default case' % i)
        D.put(TABLE + 4 * i, s)
    if D.u32(HIT_TABLE + 16) != 0x8008bf60: raise SystemExit('foxyobj: hit table entry 14 is not the empty case')
    D.put(HIT_TABLE + 16, hst)
    for a, old in ((0x800904ec, 0x41820420), (0x80090574, 0x41820398)):
        if D.u32(a) != old: raise SystemExit('foxyobj: collision setup branch at %08x differs' % a)
        D.put(a, 0x41820000 | ((COLL16 - a) & 0xfffc))
    print('foxyobj: Foxy Dummy/Trap code at %08x (+%d bytes, section %d), types 14/15 -> %08x/%08x, cutout hit case -> %08x, arena %08x'
          % (NEW, size, slot, st, st + 12, hst, arena))
    return d

if __name__ == '__main__':
    d = bytearray(open(sys.argv[1], 'rb').read())
    d = apply(d, *(sys.argv[3:4] or ['']))
    open(sys.argv[2], 'wb').write(d); print('wrote', sys.argv[2])
