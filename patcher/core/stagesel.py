import struct

T0 = 0x80318360
PAGE2 = [30, 31, 28, 29, 26, 27, 32, 33, 34, 35,  36, 37, 23, 25, 99, 99, 99, 99, 99, 99]
EMPTY = 99
NEWFR = {'icon': 67, 'plate': 80, 'help': 93}
JPFR = {'icon': 106, 'plate': 108, 'help': 110}
JPNAMES = (b'jp_mrj', b'jp_sfx')
NHELP = 38

class _Dol:
    def __init__(s, d): s.d = d
    def hdr(s):
        return (list(struct.unpack('>18I', s.d[0:72])), list(struct.unpack('>18I', s.d[72:144])), list(struct.unpack('>18I', s.d[144:216])))
    def fo(s, a):
        off, addr, sz = s.hdr()
        for i in range(18):
            if sz[i] and addr[i] <= a < addr[i] + sz[i]: return off[i] + a - addr[i]
        raise SystemExit('stagesel: %08x not in DOL' % a)
    def u32(s, a): o = s.fo(a); return struct.unpack('>I', s.d[o:o + 4])[0]
    def put(s, a, w): o = s.fo(a); s.d[o:o + 4] = struct.pack('>I', w & 0xffffffff)

def _hl(v): return ((v + 0x8000) >> 16) & 0xffff, v & 0xffff

class Asm:
    """tiny PPC assembler with labels; absolute targets are ints, labels are strings"""
    def __init__(s, base): s.base = base; s.w = []; s.L = {}; s.fix = []
    def pc(s): return s.base + 4 * len(s.w)
    def lab(s, n): s.L[n] = s.pc()
    def raw(s, x): s.w.append(x & 0xffffffff)
    def D(s, op, a, b, imm): s.raw((op << 26) | (a << 21) | (b << 16) | (imm & 0xffff))
    def addi(s, d, a, i): s.D(14, d, a, i)
    def li(s, d, i): s.D(14, d, 0, i)
    def lis(s, d, i): s.D(15, d, 0, i)
    def addis(s, d, a, i): s.D(15, d, a, i)
    def mulli(s, d, a, i): s.D(7, d, a, i)
    def cmpw(s, a, b): s.raw(0x7c000000 | (a << 16) | (b << 11))
    def lwz(s, d, o, a): s.D(32, d, a, o)
    def stw(s, d, o, a): s.D(36, d, a, o)
    def stb(s, d, o, a): s.D(38, d, a, o)
    def stwu(s, d, o, a): s.D(37, d, a, o)
    def stmw(s, d, o, a): s.D(47, d, a, o)
    def lmw(s, d, o, a): s.D(46, d, a, o)
    def xori(s, a, r, i): s.D(26, r, a, i)
    def cmpwi(s, a, i): s.D(11, 0, a, i)
    def cmplwi(s, a, i): s.D(10, 0, a, i)
    def cmplw(s, a, b): s.raw(0x7c000040 | (a << 16) | (b << 11))
    def subf(s, d, a, b): s.raw(0x7c000050 | (d << 21) | (a << 16) | (b << 11))
    def mr(s, a, r): s.raw(0x7c000378 | (r << 21) | (a << 16) | (r << 11))
    def X(s, base, a, b, c): s.raw(base | (a << 21) | (b << 16) | (c << 11))
    def add(s, d, a, b): s.X(0x7c000214, d, a, b)
    def mullw(s, d, a, b): s.X(0x7c0001d6, d, a, b)
    def divwu(s, d, a, b): s.X(0x7c000396, d, a, b)
    def slw(s, a, r, b): s.X(0x7c000030, r, a, b)
    def srw(s, a, r, b): s.X(0x7c000430, r, a, b)
    def and_(s, a, r, b): s.X(0x7c000038, r, a, b)
    def andc(s, a, r, b): s.X(0x7c000078, r, a, b)
    def or_(s, a, r, b): s.X(0x7c000378, r, a, b)
    def oris(s, a, r, i): s.D(25, r, a, i)
    def bnelr(s): s.raw(0x4c820020)
    def mflr(s): s.raw(0x7c0802a6)
    def mtlr(s): s.raw(0x7c0803a6)
    def blr(s): s.raw(0x4e800020)
    def beqlr(s): s.raw(0x4d820020)
    def _br(s, t, kind):
        s.fix.append((len(s.w), t, kind)); s.raw(0)
    def b(s, t): s._br(t, 'b')
    def bl(s, t): s._br(t, 'bl')
    def bc(s, bo, bi, t): s._br(t, ('bc', bo, bi))
    def blt(s, t): s.bc(12, 0, t)
    def bge(s, t): s.bc(4, 0, t)
    def bgt(s, t): s.bc(12, 1, t)
    def ble(s, t): s.bc(4, 1, t)
    def beq(s, t): s.bc(12, 2, t)
    def bne(s, t): s.bc(4, 2, t)
    def done(s):
        for i, t, k in s.fix:
            a = s.base + 4 * i; t = s.L[t] if isinstance(t, str) else t; dd = t - a
            if k in ('b', 'bl'):
                assert -0x2000000 <= dd < 0x2000000; s.w[i] = 0x48000000 | (dd & 0x03fffffc) | (k == 'bl')
            else:
                assert -0x8000 <= dd < 0x8000; s.w[i] = 0x40000000 | (k[1] << 21) | (k[2] << 16) | (dd & 0xfffc)
        return s.w

def build(base):
    A = Asm(base); P = []
    def hook(site, orig, lab_, kind='b'): P.append((site, orig, kind, lab_))
    A.lab('PAGE'); A.raw(0)
    A.lab('T1')
    for v in PAGE2: A.raw(v)
    A.lab('BAG'); A.raw(0); A.raw(0)
    A.lab('LASTSEL'); A.raw(0)
    A.lab('LRPREV'); A.raw(0)
    A.lab('JPN')
    for nm in JPNAMES:
        b = nm.ljust(8, b'\0')
        for q in (0, 4): A.raw(struct.unpack('>I', b[q:q + 4])[0])
    PAGE = A.L['PAGE']; T1 = A.L['T1']; ph, pl = _hl(PAGE); th, tl = _hl(T1); bh, bl_ = _hl(A.L['BAG'])
    A.lab('GETTAB')
    A.lis(4, ph); A.lwz(4, pl, 4); A.cmpwi(4, 0); A.lis(4, 0x8032); A.addi(4, 4, -31904); A.beqlr()
    A.lis(4, th); A.addi(4, 4, tl); A.blr()
    hook(0x801c95d4, 0x3c808032, 'GETTAB', 'bl'); P.append((0x801c95dc, 0x38848360, 'w', 0x60000000))
    A.lab('FIXEMPTY')
    A.addi(5, 29, 6244 - 968); A.li(6, 22); A.raw(0x7cc903a6)
    A.lab('FE1'); A.lwz(0, 0, 5); A.cmpwi(0, EMPTY); A.bne('FE2')
    A.li(0, -1); A.stw(0, 0, 5); A.li(0, -3); A.stw(0, 4, 5); A.li(0, 0); A.stw(0, 8, 5)
    A.lab('FE2'); A.addi(5, 5, 44); A.raw(0x42000000 | ((A.L['FE1'] - A.pc()) & 0xfffc))
    A.lmw(27, 92, 1); A.b(0x801c96b0)
    hook(0x801c96ac, 0xbb61005c, 'FIXEMPTY')
    A.lab('ICON'); A.cmpwi(4, 23); A.addi(4, 4, 26); A.blt('IC1'); A.addi(4, 4, NEWFR['icon'] - 23 - 26)
    A.cmpwi(4, NEWFR['icon'] + 13); A.blt('IC1'); A.addi(4, 4, JPFR['icon'] - NEWFR['icon'] - 13)
    A.lab('IC1'); A.b(0x801ca3cc)
    hook(0x801ca3c8, 0x3884001a, 'ICON')
    for site, r, nx in ((0x801c9de4, 30, 0x801c9de8), (0x801c9f64, 29, 0x801c9f68)):
        n = 'PL%x' % site
        A.lab(n); A.cmpwi(r, 23); A.addi(0, r, 47); A.blt(n + 'x'); A.addi(0, r, NEWFR['plate'] - 23)
        A.cmpwi(r, 36); A.blt(n + 'x'); A.addi(0, r, JPFR['plate'] - 36)
        A.lab(n + 'x'); A.b(nx)
        hook(site, 0x3800002f | (r << 16), n)
    P.append((0x801ca790, 0x38a00017, 'w', 0x38a00000 | NHELP))
    A.lab('HELPFR'); A.raw(0x7c1ae214)
    A.cmpwi(24, NHELP); A.blt('HF1')
    A.cmpwi(28, 23); A.blt('HF1'); A.addi(0, 28, NEWFR['help'] - 23); A.raw(0x7c00d214)
    A.cmpwi(28, 36); A.blt('HF1'); A.addi(0, 28, JPFR['help'] - 36); A.raw(0x7c00d214)
    A.lab('HF1'); A.b(0x801c4d64)
    hook(0x801c4d60, 0x7c1ae214, 'HELPFR')
    A.lab('UNLOCK'); A.cmpwi(3, 23); A.bge('UN1'); A.b(0x801936bc)
    A.lab('UN1'); A.li(3, 0); A.blr()
    for site in (0x801c9648, 0x801c9e08, 0x801c9f88): hook(site, None, 'UNLOCK', 'bl')
    A.lab('NAME'); A.cmpwi(3, 36); A.bge('NM2'); A.cmpwi(3, 23); A.blt('NM1'); A.addi(3, 3, -3)
    A.lab('NM1'); A.b(0x80073710)
    A.lab('NM2'); A.addi(3, 3, -36); A.mulli(3, 3, 8); h, l = _hl(A.L['JPN']); A.addis(3, 3, h); A.addi(3, 3, l); A.blr()
    for site in (0x801c90c0, 0x801c9180): hook(site, None, 'NAME', 'bl')
    lh, ll = _hl(A.L['LASTSEL'])
    A.lab('SEL'); A.lis(12, lh); A.stw(26, ll, 12); A.mr(0, 26); A.cmpwi(26, 23); A.blt('SE1'); A.addi(0, 26, -3)
    A.cmpwi(26, 36); A.blt('SE1'); A.addi(0, 26, -16)
    A.lab('SE1'); A.stw(0, 228, 3); A.b(0x801c98e4)
    hook(0x801c98e0, 0x934300e4, 'SEL')
    A.lab('INITPAGE')
    A.lwz(4, 8972, 3); A.li(6, 0); A.cmplwi(4, 0); A.beq('IP1'); A.lwz(5, 232, 4); A.cmpwi(5, 0); A.bne('IP1')
    A.lwz(5, 228, 4); A.cmpwi(5, 20); A.blt('IP1'); A.cmpwi(5, 32); A.bgt('IP1'); A.li(6, 1)
    A.lab('IP1'); A.lis(5, ph); A.stw(6, pl, 5); A.b(0x801c95cc)
    hook(0x801ca2dc, None, 'INITPAGE', 'bl')
    A.lab('RESTORE'); A.cmpwi(28, 20); A.blt('RS1'); A.cmpwi(28, 32); A.bgt('RS1'); A.addi(28, 28, 3)
    A.cmpwi(28, 24); A.bgt('RS1'); A.lis(12, lh); A.lwz(12, ll, 12); A.addi(0, 28, 13); A.cmpw(12, 0); A.bne('RS1'); A.mr(28, 0)
    A.lab('RS1'); A.mr(5, 28); A.b(0x801ca094)
    hook(0x801ca090, 0x7f85e378, 'RESTORE')
    P.append((0x801ca09c, 0x2c1c0014, 'w', 0x2c1c0026))
    A.lab('WRAPR'); A.subf(0, 3, 4); A.stw(0, 112, 30); A.bl('FLIP')
    A.lwz(3, 44, 30); A.lwz(4, 124, 30); A.bl(0x801c4bbc); A.b(0x801c3c48)
    hook(0x801c3c40, 0x7c032050, 'WRAPR')
    A.lab('WRAPL'); A.subf(0, 3, 4); A.stw(0, 112, 30); A.bl('FLIP')
    A.lwz(3, 44, 30); A.lwz(4, 124, 30); A.bl(0x801c4bbc)
    A.lwz(4, 112, 30); A.add(4, 4, 3); A.lwz(0, 120, 30); A.subf(0, 0, 4); A.stw(0, 112, 30); A.b(0x801c3c48)
    hook(0x801c3c10, 0x801e0078, 'WRAPL')
    A.lab('RNDSTG')
    A.li(31, 0); A.li(28, 0)
    A.lab('RS_1'); A.mr(3, 28); A.bl(0x800758fc); A.bl(0x80076f0c); A.cmpwi(3, 0); A.beq('RS_2')
    A.li(0, 1); A.slw(0, 0, 28); A.or_(31, 31, 0)
    A.lab('RS_2'); A.addi(28, 28, 1); A.cmpwi(28, 20); A.blt('RS_1')
    A.oris(31, 31, 0xfff0); A.li(30, 1)
    A.lis(5, bh); A.addi(5, 5, bl_); A.lwz(6, 0, 5); A.lwz(7, 4, 5); A.and_(6, 6, 31); A.and_(7, 7, 30)
    A.or_(0, 6, 7); A.cmpwi(0, 0); A.beq('RS_3'); A.mr(31, 6); A.mr(30, 7)
    A.lab('RS_3')
    def bit():
        A.srw(0, 31, 28); A.addi(4, 28, -32); A.srw(4, 30, 4); A.or_(0, 0, 4); A.D(28, 0, 0, 1)
    A.li(27, 0); A.li(28, 0)
    A.lab('RS_4'); bit(); A.add(27, 27, 0); A.addi(28, 28, 1); A.cmpwi(28, 33); A.blt('RS_4')
    A.bl(0x80226d54); A.divwu(0, 3, 27); A.mullw(0, 0, 27); A.subf(27, 0, 3)
    A.li(28, 0)
    A.lab('RS_5'); bit(); A.cmpwi(0, 0); A.beq('RS_6'); A.cmpwi(27, 0); A.beq('RS_7'); A.addi(27, 27, -1)
    A.lab('RS_6'); A.addi(28, 28, 1); A.cmpwi(28, 33); A.blt('RS_5'); A.li(28, 0)
    A.lab('RS_7'); A.li(0, 1); A.slw(4, 0, 28); A.andc(31, 31, 4); A.addi(4, 28, -32); A.slw(4, 0, 4); A.andc(30, 30, 4)
    A.lis(5, bh); A.addi(5, 5, bl_); A.stw(31, 0, 5); A.stw(30, 4, 5); A.mr(3, 28); A.b(0x80071c54)
    hook(0x800719c8, 0x3be00000, 'RNDSTG')
    for site, r in ((0x801b7a00, 31), (0x801be710, 28)):
        n = 'CR%x' % site
        A.lab(n); A.li(0, 26); A.divwu(r, 3, 0); A.mullw(r, r, 0); A.subf(r, r, 3); A.cmpwi(r, 25); A.bnelr(); A.li(r, 26); A.blr()
        hook(site, 0x7c001850 | (r << 21), n, 'bl')
    rh, rl = _hl(A.L['LRPREV'])
    A.lab('LRSW'); A.stwu(1, -32, 1); A.mflr(); A.stw(0, 36, 1); A.stw(3, 8, 1); A.stw(4, 12, 1); A.stw(31, 16, 1)
    A.li(31, 0)
    for k in range(4):
        A.li(3, k); A.bl(0x801523c8); A.raw(0x7c000378 | 31 << 21 | 31 << 16 | 3 << 11)
    A.D(29, 31, 31, 0x30)
    A.lis(5, rh); A.lwz(6, rl, 5); A.stw(31, rl, 5); A.raw(0x7c000078 | 31 << 21 | 31 << 16 | 6 << 11)
    A.lwz(3, 8, 1); A.lwz(4, 12, 1); A.lwz(0, 36, 1); A.mtlr(); A.cmpwi(31, 0); A.lwz(31, 16, 1); A.addi(1, 1, 32)
    A.bne('LR1'); A.b(0x801c320c)
    A.lab('LR1');A.stwu(1, -32, 1); A.mflr(); A.stw(0, 36, 1); A.stw(30, 8, 1); A.stw(29, 12, 1)
    A.mr(30, 3); A.lwz(29, 112, 30)
    A.addi(5, 30, -8784); A.D(48, 1, 2, -17760 & 0xffff); A.D(48, 0, 2, -17796 & 0xffff)
    A.D(52, 1, 5, 6156); A.D(52, 1, 5, 6152); A.lwz(3, 8896, 5); A.mulli(3, 3, 180); A.add(3, 5, 3)
    A.D(52, 0, 3, 2020); A.li(0, 1); A.stw(0, 12, 5)
    A.bl('FLIP')
    A.lwz(4, 44, 30); A.mulli(0, 29, 44); A.add(4, 4, 0); A.lwz(0, 8, 4); A.cmpwi(0, 0); A.bne('LR2'); A.li(29, 10)
    A.lab('LR2'); A.stw(29, 112, 30); A.mr(3, 30); A.li(4, 0); A.bl('CURSET')
    A.li(3, 0); A.li(4, 2); A.bl(0x80231a20)
    A.lwz(30, 8, 1); A.lwz(29, 12, 1); A.lwz(0, 36, 1); A.mtlr(); A.addi(1, 1, 32); A.blr()
    A.lab('CURSET')
    A.stwu(1, -48, 1); A.mflr(); A.stw(0, 52, 1); A.raw(0xdbe10020); A.raw(0xf3e10028)
    A.stw(31, 28, 1); A.stw(30, 24, 1); A.stw(29, 20, 1); A.mr(30, 3); A.mr(31, 4); A.b(0x801c3c48)
    hook(0x801c995c, None, 'LRSW', 'bl')
    A.lab('FLIP')
    A.stwu(1, -144, 1); A.mflr(); A.stw(0, 148, 1); A.stmw(3, 12, 1)
    A.lwz(4, 44, 30); A.addi(5, 30, -2540); A.cmplw(4, 5); A.bne('FLX')
    A.addi(31, 30, -8784)
    A.lis(5, ph); A.lwz(6, pl, 5); A.xori(6, 6, 1); A.stw(6, pl, 5)
    A.mr(3, 31); A.bl(0x801c95cc)
    A.addi(29, 31, 6244); A.addi(28, 31, 1916); A.li(27, 22)
    A.lab('FL1'); A.lwz(4, 0, 29); A.li(26, 127)
    A.cmpwi(4, 20); A.bne('FLa'); A.li(4, 24); A.b('FLs')
    A.lab('FLa'); A.cmpwi(4, 21); A.bne('FLb'); A.li(4, 25); A.b('FLs')
    A.lab('FLb'); A.cmpwi(4, -1); A.bne('FLc'); A.li(26, 25); A.lwz(0, 8, 29); A.cmpwi(0, 3); A.li(4, 23); A.beq('FLs')
    A.lwz(4, 4, 29); A.addi(4, 4, 26); A.b('FLs')
    A.lab('FLc'); A.cmpwi(4, 23); A.addi(4, 4, 26); A.blt('FLs'); A.addi(4, 4, NEWFR['icon'] - 23 - 26)
    A.cmpwi(4, NEWFR['icon'] + 13); A.blt('FLs'); A.addi(4, 4, JPFR['icon'] - NEWFR['icon'] - 13)
    A.lab('FLs'); A.stw(4, 16, 28); A.stb(26, 52, 28); A.stb(26, 53, 28); A.stb(26, 54, 28); A.li(0, 0); A.stb(0, 55, 28)
    A.lwz(3, 36, 28); A.cmplwi(3, 0); A.beq('FLn'); A.bl(0x802c820c)
    A.lab('FLn'); A.addi(29, 29, 44); A.addi(28, 28, 180); A.addi(27, 27, -1); A.cmpwi(27, 0); A.bgt('FL1')
    A.lab('FLX'); A.lmw(3, 12, 1); A.lwz(0, 148, 1); A.mtlr(); A.addi(1, 1, 144); A.blr()
    return A.done(), P, A.L

def apply(d, extra=b''):
    """returns (d, address of `extra`): extra data (addchars' file side table) is placed after the code in the same section"""
    D = _Dol(d)
    la, aa = 0x801f57f0, 0x801f57f4
    lw, aw = D.u32(la), D.u32(aa)
    assert lw >> 16 == 0x3c60 and aw >> 16 == 0x3863, 'stagesel: OSInit arena code differs'
    base = (((lw & 0xffff) << 16) + ((aw & 0xffff) - 0x10000 if aw & 0x8000 else aw & 0xffff) + 31) & ~31
    code, P, L = build(base)
    for site, orig, kind, t in P:
        cur = D.u32(site)
        if kind == 'w': new = t; exp = orig
        else:
            tgt = L[t]; dd = tgt - site; new = 0x48000000 | (dd & 0x03fffffc) | (kind == 'bl'); exp = orig
            if exp is None: assert cur >> 26 == 18 and cur & 1, ('stagesel: %08x is not a bl' % site)
        if exp is not None and cur != exp:
            raise SystemExit('stagesel: %08x has %08x, expected %08x (wrong DOL?)' % (site, cur, exp))
        D.put(site, new)
    blob = b''.join(struct.pack('>I', w) for w in code); xa = base + len(blob); blob += bytes(extra)
    size = (len(blob) + 31) & ~31; arena = base + size
    off, addr, sz = D.hdr()
    slot = next(i for i in range(7) if sz[i] == 0)
    fo = (len(d) + 31) & ~31; d.extend(b'\0' * (fo - len(d)))
    d.extend(blob); d.extend(b'\0' * (fo + size - len(d)))
    off[slot], addr[slot], sz[slot] = fo, base, size
    d[0:72] = struct.pack('>18I', *off); d[72:144] = struct.pack('>18I', *addr); d[144:216] = struct.pack('>18I', *sz)
    h, l = _hl(arena)
    for la_, aa_ in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)):
        D.put(la_, 0x3c600000 | h); D.put(aa_, 0x38630000 | l)
    print('stagesel: stage-select page 2 code at %08x (+%d bytes, section %d), %d patches, arena %08x' % (base, size, slot, len(P), arena))
    return d, xa

if __name__ == '__main__':
    import sys
    d = bytearray(open(sys.argv[1], 'rb').read()); d, _ = apply(d); open(sys.argv[2], 'wb').write(d); print('wrote', sys.argv[2])
