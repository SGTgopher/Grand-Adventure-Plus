import struct, sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dolread import Dol, side_table
from stagesel import Asm, _hl
import kijstub

COUNT = {0: 7, 2: 6, 3: 6, 4: 6, 5: 6, 10: 6}
MAXC = 16; ISZ = 44; STEPS = 3; PEEK = 48
CGRP_PAIRS = [(0x80095b0c, 0x80095b18), (0x80098324, 0x80098334), (0x800983ec, 0x800983f8), (0x800984f8, 0x80098504),
              (0x800985c4, 0x800985d0), (0x8009867c, 0x80098680)]
CGRP_MULLI = [0x80095b28, 0x80098330, 0x80098408, 0x800984f4, 0x800985c0, 0x80098678]
LABEL0 = 1111; EXTRA0 = 1121; OBJBASE = 552; OBJSZ = 180
LY0, LYSTEP, IYOFF = 0.30, 0.08, 0.03

def f32(x): return struct.unpack('>I', struct.pack('>f', x))[0]
def lbz(A, d, o, a): A.D(34, d, a, o)
def lhz(A, d, o, a): A.D(40, d, a, o)
def cmpwi7(A, a, i): A.D(11, 7 << 2, a, i)
def beq7(A, t): A.bc(12, 30, t)
def bne7(A, t): A.bc(4, 30, t)
def blt7(A, t): A.bc(12, 28, t)
def slwi(A, a, s, n): A.raw(0x54000000 | (s << 21) | (a << 16) | (n << 11) | ((31 - n) << 1))
def srawi(A, a, s, n): A.raw(0x7c000670 | (s << 21) | (a << 16) | (n << 11))
def lfs(A, d, o, a): A.D(48, d, a, o)
def lwzx(A, d, a, b): A.X(0x7c00002e, d, a, b)
def stwx(A, d, a, b): A.X(0x7c00012e, d, a, b)
def slw0(A, b): A.X(0x7c000030, 0, 0, b)

CREW_ITEMS, CREW_LAB, CREW_PTRS, CREW_DRAW, CREW_FREE = 0x187dc, 0x1896c, 0x18cf0, 0x8017d714, 0x80181b38
CREW_FRM6 = int(os.environ.get('COS6_CREW_FRM6', '227'))

def crew(D, P, code, place, hilo, LY, AL, IY, QN, PRO, EPI, FR, VSAVE, VREST, bto):
    """Grand Adventure crew screen costume list (2026-12-10, user: 'any time costumes grow beyond six, that list should have
    the scroll behavior, in either grand battle, or grand adventure'). Same look as the GB list: 5 rows, the next row peeking
    faded, slides 3 steps per row, wraps snap. The crew list is a 801c1xxx list widget (not GB's 801c35f8 one):
      CW   (bl 801c2558 sites) count N + own item list (items 5.. = item 4, available); restores the 5 stock labels first
      SETC (bl 801c2358 sites) cols 0 (linear wrap) + label pointer list (costume k -> slot k % 7) + start offset
      PRE  (801c14ec entry, the widget's move) new offset + item y before the move (marker target)
      DRAWL (per frame, the crew screen's costume widget update) slide / fade / frames of the 7 slots + their redraw
            (crew labels only show what 801c5ce4 last put in their draw node)
      FREEL (crew screen teardown, after the stock labels) frees the 2 extra labels"""
    ST = place(bytes(48), 8); O_OBJ, O_W, O_CNT, O_OFF, O_POS, O_MAST, O_LAST, O_ACT, O_HOBJ = range(0, 36, 4)
    EXTC = place(bytes(MAXC * ISZ), 8); XOBJ = place(bytes(2 * OBJSZ), 8); PTRS = place(bytes(4 * MAXC), 4)
    RKC = place(bytes(4 * MAXC), 4); AVC = place(bytes(4), 4)
    sh, sl = _hl(ST)
    def ldst(A, r): A.lis(r, sh); A.addi(r, r, sl)
    def far(A, rd, ra, off): A.addis(rd, ra, (off + 0x8000) >> 16); A.addi(rd, rd, ((off + 0x8000) & 0xffff) - 0x8000)
    def slot(A, rd, s, lab0, xo):
        A.cmpwi(s, 5); A.bge('SX%d' % slot.n); A.mulli(rd, s, OBJSZ); A.add(rd, rd, lab0); A.b('SE%d' % slot.n)
        A.lab('SX%d' % slot.n); A.addi(rd, s, -5); A.mulli(rd, rd, OBJSZ); A.add(rd, rd, xo); A.lab('SE%d' % slot.n); slot.n += 1
    slot.n = 0
    def sync(A):
        PRO(A, FR); ldst(A, 31); A.lwz(29, O_CNT, 31); A.lwz(28, O_OFF, 31)
        A.lwz(3, O_W, 31); A.lwz(27, 20, 3); A.addis(27, 27, 1); A.addi(27, 27, -29324)
        hilo(A, 25, IY); A.li(24, 0)
        hilo(A, 22, RKC)
        A.lab('K'); A.cmpw(24, 29); A.bge('E')
        slwi(A, 23, 24, 2); lwzx(A, 23, 22, 23); A.cmpwi(23, 0); A.bge('R'); A.li(23, 6); A.b('B')
        A.lab('R'); A.subf(23, 28, 23)
        A.cmpwi(23, -1); A.bge('A'); A.li(23, -1); A.lab('A'); A.cmpwi(23, 6); A.ble('B'); A.li(23, 6); A.lab('B')
        A.addi(23, 23, 1); slwi(A, 23, 23, 2); lwzx(A, 0, 25, 23)
        A.stw(0, 32, 27); A.addi(27, 27, ISZ); A.addi(24, 24, 1); A.b('K')
        A.lab('E'); EPI(A, FR)
    SYNC = code(sync)
    def cw(A):
        PRO(A, FR); A.mr(29, 3); A.mr(28, 4); A.mr(27, 5)
        far(A, 26, 5, -CREW_ITEMS)
        far(A, 24, 26, CREW_LAB)
        A.addis(25, 26, (CREW_PTRS + 0x8000) >> 16); A.lwz(0, ((CREW_PTRS + 0x8000) & 0xffff) - 0x8000, 25)
        A.cmpw(0, 24); A.bne('STOCK')
        ldst(A, 31); A.li(0, 0); A.stw(0, O_CNT, 31); A.stw(0, O_ACT, 31)
        A.li(17, 0)
        A.lab('R'); A.mulli(15, 17, OBJSZ); A.add(15, 15, 24); A.stw(17, 16, 15)
        A.addi(17, 17, 1); A.cmpwi(17, 5); A.blt('R')
        A.lwz(3, 44, 26); A.bl(0x800737b8); A.cmpwi(3, 5); A.ble('STOCK')
        A.cmpwi(3, MAXC); A.ble('C'); A.li(3, MAXC); A.lab('C'); A.mr(22, 3)
        A.stw(26, O_OBJ, 31); A.stw(29, O_W, 31); A.stw(22, O_CNT, 31); A.li(0, 0); A.stw(0, O_OFF, 31); A.stw(0, O_POS, 31)
        hilo(A, 21, EXTC); A.li(20, 0)
        A.lab('C1'); lwzx(A, 0, 27, 20); stwx(A, 0, 21, 20); A.addi(20, 20, 4); A.cmpwi(20, 5 * ISZ); A.blt('C1')
        A.li(19, 5)
        A.lab('C2'); A.cmpw(19, 22); A.bge('C4'); A.mulli(18, 19, ISZ); A.add(18, 18, 21); A.li(20, 0)
        A.lab('C3'); A.addi(17, 21, 4 * ISZ); lwzx(A, 0, 17, 20); stwx(A, 0, 18, 20); A.addi(20, 20, 4); A.cmpwi(20, ISZ); A.blt('C3')
        A.li(0, 1); A.stw(0, 8, 18); A.addi(19, 19, 1); A.b('C2')
        A.lab('C4')
        hilo(A, 18, RKC); A.li(20, 0); A.li(19, 0)
        A.lab('RK'); A.cmpw(20, 22); A.bge('RE'); A.mulli(17, 20, ISZ); A.add(17, 17, 21); A.lwz(0, 8, 17); slwi(A, 16, 20, 2)
        A.cmpwi(0, 0); A.beq('RL'); stwx(A, 19, 18, 16); A.addi(19, 19, 1); A.b('RN')
        A.lab('RL'); A.li(0, -1); stwx(A, 0, 18, 16)
        A.lab('RN'); A.addi(20, 20, 1); A.b('RK')
        A.lab('RE'); hilo(A, 18, AVC); A.stw(19, 0, 18)
        hilo(A, 23, XOBJ); A.lwz(0, O_HOBJ, 31); A.cmpw(0, 26); A.beq('HK')
        A.li(0, 0); A.stw(0, 40, 23); A.stw(0, 40 + OBJSZ, 23); A.stw(26, O_HOBJ, 31); A.lab('HK')
        for e in (0, 1):
            A.addi(15, 23, e * OBJSZ); A.lwz(16, 40, 15); A.li(20, 0)
            A.lab('XC%d' % e); lwzx(A, 0, 24, 20); stwx(A, 0, 15, 20); A.addi(20, 20, 4); A.cmpwi(20, OBJSZ); A.blt('XC%d' % e)
            A.li(0, 0); A.stw(0, 36, 15); A.stw(16, 40, 15); A.cmpwi(16, 0); A.bne('XH%d' % e)
            A.mr(3, 15); A.lwz(4, 64, 26); A.bl(0x801c50b4)
            A.lab('XH%d' % e); A.lwz(0, 72, 26); A.stw(0, 24, 15); A.addi(3, 15, 52); A.bl(0x801c4f14)
        lbz(A, 0, 55, 24); A.stw(0, O_MAST, 31); A.li(0, -1); A.stw(0, O_LAST, 31); A.li(0, 1); A.stw(0, O_ACT, 31)
        A.mr(3, 29); A.mr(4, 22); A.mr(5, 21); A.bl(0x801c2558); A.b('X')
        A.lab('STOCK'); A.mr(3, 29); A.mr(4, 28); A.mr(5, 27); A.bl(0x801c2558)
        A.lab('X'); EPI(A, FR)
    CW = code(cw)
    def setc(A):
        PRO(A, FR); A.mr(29, 3); A.mr(28, 4); ldst(A, 31)
        A.lwz(27, 20, 3); A.addis(26, 27, 1)
        A.lwz(0, O_CNT, 31); A.cmpwi(0, 0); A.beq('IN'); A.lwz(0, O_W, 31); A.cmpw(0, 29); A.bne('IN')
        A.li(0, 0); A.stw(0, -20520, 26)
        hilo(A, 25, PTRS); A.stw(25, -29328, 26)
        A.lwz(24, O_OBJ, 31); far(A, 24, 24, CREW_LAB); hilo(A, 23, XOBJ); A.lwz(22, O_CNT, 31); A.li(21, 0); A.li(20, 0)
        A.lab('L'); A.cmpw(21, 22); A.bge('PF'); slot(A, 0, 20, 24, 23); slwi(A, 19, 21, 2); stwx(A, 0, 25, 19)
        A.addi(21, 21, 1); A.addi(20, 20, 1); A.cmpwi(20, 7); A.blt('L'); A.li(20, 0); A.b('L')
        A.lab('PF'); hilo(A, 17, RKC); slwi(A, 18, 28, 2); lwzx(A, 18, 17, 18)
        A.addi(18, 18, -4); A.cmpwi(18, 0); A.bge('P'); A.li(18, 0); A.lab('P')
        hilo(A, 17, AVC); A.lwz(17, 0, 17); A.addi(17, 17, -5); A.cmpw(18, 17); A.ble('Q'); A.mr(18, 17); A.lab('Q')
        A.cmpwi(18, 0); A.bge('Q2'); A.li(18, 0); A.lab('Q2')
        A.stw(18, O_OFF, 31); A.mulli(0, 18, STEPS); A.stw(0, O_POS, 31); A.bl(SYNC); A.b('GO')
        A.lab('IN'); A.li(0, 5); A.stw(0, -20520, 26)
        A.lab('GO'); A.mr(3, 29); A.mr(4, 28); A.bl(0x801c2358); EPI(A, FR)
    SETC = code(setc)
    def key(A):
        PRO(A, FR); ldst(A, 31); A.lwz(29, O_CNT, 31); A.cmpwi(29, 0); A.beq('X')
        A.lwz(30, O_W, 31); A.lwz(30, 20, 30); A.cmpw(30, 3); A.bne('X')
        A.addis(26, 3, 1); A.lwz(28, -20512, 26); A.li(23, 0); A.mr(27, 28); A.li(25, 0)
        A.lab('L'); A.add(27, 27, 4)
        A.cmpw(27, 29); A.blt('A1'); A.li(27, 0); A.li(23, 1); A.lab('A1')
        A.cmpwi(27, 0); A.bge('A2'); A.addi(27, 29, -1); A.li(23, 1); A.lab('A2')
        A.mulli(24, 27, ISZ); A.add(24, 24, 26); A.lwz(0, -29316, 24)
        A.cmpwi(0, 0); A.beq('SK'); A.cmpwi(0, 4); A.bne('MV')
        A.lab('SK'); A.addi(25, 25, 1); A.cmpw(25, 29); A.blt('L'); A.mr(27, 28)
        A.lab('MV'); hilo(A, 21, RKC); slwi(A, 0, 27, 2); lwzx(A, 27, 21, 0)
        A.cmpwi(27, 0); A.bge('MR'); A.li(27, 0); A.lab('MR'); A.lwz(22, O_OFF, 31)
        A.addi(0, 22, 4); A.cmpw(27, 0); A.ble('M1'); A.addi(22, 27, -4); A.lab('M1')
        A.cmpw(27, 22); A.bge('M2'); A.mr(22, 27); A.lab('M2')
        A.stw(22, O_OFF, 31)
        A.cmpwi(23, 0); A.beq('M3'); A.mulli(0, 22, STEPS); A.stw(0, O_POS, 31)
        A.lab('M3'); A.bl(SYNC)
        A.lab('X'); EPI(A, FR)
    KEY = code(key)
    def drawl(A):
        PRO(A, FR); A.mr(30, 31); A.bl(0x801c5ce4)
        ldst(A, 31); far(A, 24, 30, CREW_LAB); hilo(A, 23, XOBJ); A.li(14, 1)
        A.lwz(29, O_CNT, 31); A.cmpwi(29, 0); A.beq('X'); A.lwz(0, O_OBJ, 31); A.cmpw(0, 30); A.bne('X')
        far(A, 12, 30, 0x19090); A.lwz(0, 0, 12); hilo(A, 12, 0x80180214); A.li(14, 1); A.cmpw(0, 12); A.bne('XU')
        A.li(14, 0)
        A.lwz(0, 0, 24); A.raw(0x540007fe); A.cmpwi(0, 0); A.bne('XU')
        A.lwz(0, O_ACT, 31); A.cmpwi(0, 0); A.beq('XU')
        A.lab('I')
        A.li(0, 0x7f); A.stw(0, O_MAST, 31)
        A.lwz(28, O_POS, 31); A.lwz(0, O_OFF, 31); A.mulli(27, 0, STEPS)
        A.mr(28, 27); A.stw(28, O_POS, 31)
        hilo(A, 27, RKC)
        A.li(26, 0); A.li(25, 0); A.li(19, 0)
        hilo(A, 21, LY); hilo(A, 22, AL); A.lwz(20, O_MAST, 31)
        A.lab('K'); A.cmpw(26, 29); A.bge('H')
        slwi(A, 17, 26, 2); lwzx(A, 17, 27, 17); A.cmpwi(17, 0); A.blt('NX')
        A.mulli(17, 17, STEPS); A.subf(17, 28, 17); A.addi(17, 17, STEPS)
        A.cmpwi(17, 0); A.ble('NX'); A.cmpwi(17, QN - 1); A.bge('NX')
        slot(A, 15, 25, 24, 23)
        A.mr(0, 26); A.cmpwi(26, 5); A.blt('F'); A.addi(0, 26, CREW_FRM6 - 5); A.lab('F'); A.stw(0, 16, 15)
        slwi(A, 16, 17, 2); lwzx(A, 0, 21, 16); A.stw(0, 76, 15)
        lwzx(A, 0, 22, 16); A.mullw(0, 0, 20); srawi(A, 0, 0, 7); A.stb(0, 55, 15)
        A.cmpwi(25, 0); A.bne('U'); A.stw(0, O_LAST, 31); A.lab('U')
        A.li(0, 1); slw0(A, 25); A.or_(19, 19, 0)
        A.lab('NX'); A.addi(26, 26, 1); A.addi(25, 25, 1); A.cmpwi(25, 7); A.blt('K'); A.li(25, 0); A.b('K')
        A.lab('H'); A.li(25, 0)
        A.lab('H1'); A.li(0, 1); slw0(A, 25); A.and_(0, 0, 19); A.cmpwi(0, 0); A.bne('H2')
        slot(A, 15, 25, 24, 23); A.li(0, 0); A.stb(0, 55, 15)
        A.cmpwi(25, 0); A.bne('H2'); A.stw(0, O_LAST, 31)
        A.lab('H2'); A.addi(25, 25, 1); A.cmpwi(25, 7); A.blt('H1')
        A.li(17, 0)
        A.lab('DL'); A.mulli(16, 17, OBJSZ); A.add(16, 16, 24); A.mr(3, 16); A.bl(0x801c5a00); A.mr(3, 16); A.bl(0x801c5ce4)
        A.addi(17, 17, 1); A.cmpwi(17, 5); A.blt('DL')
        A.lab('XU'); A.lwz(0, O_HOBJ, 31); A.cmpw(0, 30); A.bne('X')
        for e in (0, 1):
            A.addi(16, 23, e * OBJSZ); A.lwz(0, 0, 24); A.or_(0, 0, 14); A.stw(0, 0, 16); A.lwz(0, 72, 24); A.stw(0, 72, 16)
            for m in range(132, 180, 4):
                A.lwz(0, 4 * OBJSZ + m, 24); A.stw(0, m, 16)
            A.mr(3, 16); A.bl(0x801c5a00); A.mr(3, 16); A.bl(0x801c5ce4)
        A.lab('X'); EPI(A, FR)
    DRAWL = code(drawl)
    for s_ in (0x8017eec4, 0x8017ef20, 0x8017fcb0, 0x8017fd0c, 0x80180dd4, 0x80180e30):
        assert D.u32(s_) == bto(s_, 0x801c2558, True), hex(s_); P.append((s_, D.u32(s_), bto(s_, CW, True)))
    for s_ in (0x8017ef30, 0x8017fd1c, 0x80180e40):
        assert D.u32(s_) == bto(s_, 0x801c2358, True), hex(s_); P.append((s_, D.u32(s_), bto(s_, SETC, True)))
    assert D.u32(0x801c25fc) == 0x388000c8; P.append((0x801c25fc, 0x388000c8, 0x38800000 | 200 * ISZ))
    assert D.u32(0x801c14ec) == 0x9421ff90
    a = code(lambda A: (VSAVE(A), A.bl(KEY), VREST(A), A.stwu(1, -112, 1), A.b(0x801c14f0)))
    P.append((0x801c14ec, 0x9421ff90, bto(0x801c14ec, a)))
    P.append((CREW_DRAW, bto(CREW_DRAW, 0x801c5ce4, True), bto(CREW_DRAW, DRAWL, True)))
    def freel(A):
        PRO(A, FR); A.mr(30, 3); far(A, 24, 30, CREW_LAB); A.li(17, 0)
        A.lab('L'); A.mulli(3, 17, OBJSZ); A.add(3, 3, 24); A.bl(0x801c5754); A.addi(17, 17, 1); A.cmpwi(17, 5); A.blt('L')
        ldst(A, 31); A.lwz(0, O_HOBJ, 31); A.cmpw(0, 30); A.bne('X')
        hilo(A, 23, XOBJ); A.mr(3, 23); A.bl(0x801c5754); A.addi(3, 23, OBJSZ); A.bl(0x801c5754)
        A.li(0, 0); A.stw(0, O_HOBJ, 31); A.stw(0, O_CNT, 31); A.stw(0, O_ACT, 31); A.stw(0, O_W, 31); A.stw(0, 40, 23); A.stw(0, 40 + OBJSZ, 23)
        A.lab('X'); EPI(A, FR)
    FREEL = code(freel)
    ART4 = 0x18d04 + 4 * OBJSZ
    def artc(A):
        ldst(A, 12); A.stw(3, 36, 12); A.mr(31, 3); A.cmpwi(3, 4); A.blt('X')
        far(A, 12, 30, ART4); A.stw(3, 16, 12); A.li(31, 4); A.lab('X'); A.blr()
    def artp(A):
        A.mr(28, 3); A.cmpwi(3, 4); A.blt('X'); A.li(28, 4); A.lab('X'); A.blr()
    def artk(A):
        ldst(A, 12); A.lwz(0, 36, 12); A.stw(0, -30768, 3); A.blr()
    def artd(A):
        A.lwz(4, -30768, 3); A.cmpwi(4, 4); A.blt('X'); A.addi(12, 3, ART4 - 0x20000); A.stw(4, 16, 12); A.li(4, 4); A.lab('X'); A.blr()
    def artb(A):
        A.mr(30, 3); A.cmpwi(3, 4); A.blt('X'); A.li(30, 4); A.lab('X'); A.blr()
    for s_, w, f in ((0x8018023c, 0x7c7f1b78, artc), (0x8018024c, 0x7c7c1b78, artp), (0x80180264, 0x93e387d0, artk),
                     (0x80180b6c, 0x808387d0, artd), (0x80180750, 0x7c7e1b78, artb)):
        assert D.u32(s_) == w, hex(s_); P.append((s_, w, bto(s_, code(f), True)))
    for s_, w, new in ((CREW_FREE, 0x3bc00000, 0x7fe3fb78), (CREW_FREE + 4, 0x7ffdfb78, bto(CREW_FREE + 4, FREEL, True)),
                       (CREW_FREE + 8, 0x3c7d0002, bto(CREW_FREE + 8, 0x80181b5c))):
        P.append((s_, w, new))
    print('  crew ST %08x CW %08x SETC %08x KEY %08x DRAWL %08x FREEL %08x XOBJ %08x (6P = sheet 10 frame %d)' % (ST, CW, SETC, KEY, DRAWL, FREEL, XOBJ, CREW_FRM6))

def apply(d, side):
    D = Dol(d); P = []
    def setpair(a1, a2, new):
        h, l = _hl(new); P.append((a1, D.u32(a1), (D.u32(a1) & 0xffff0000) | h)); P.append((a2, D.u32(a2), (D.u32(a2) & 0xffff0000) | l))
    off, addr, sz = D.off, D.addr, D.sz
    last = max(range(7), key=lambda i: addr[i]); assert off[last] + sz[last] == len(d), 'last text section is not at the end of the file'
    arena = D.lisaddi(0x801f57f0, 0x801f57f4); base = (addr[last] + sz[last] + 31) & ~31; assert base >= arena - 32
    blob = bytearray(); cur = [base]
    def place(b, al=4):
        pad = (-cur[0]) % al; blob.extend(bytes(pad)); cur[0] += pad
        a = cur[0]; blob.extend(b); cur[0] += len(b); pad = (-cur[0]) % 4; blob.extend(bytes(pad)); cur[0] += pad; return a
    def code(fn):
        A = Asm(cur[0]); fn(A); return place(b''.join(struct.pack('>I', w) for w in A.done()))
    def bto(site, tgt, link=False): return 0x48000000 | ((tgt - site) & 0x03fffffc) | int(link)
    def hilo(A, r, v): A.lis(r, (v >> 16) & 0xffff); A.raw(0x60000000 | (r << 21) | (r << 16) | (v & 0xffff))
    cost = D.lisaddi(0x800737b8, 0x800737c0); assert D.lisaddi(0x80073798, 0x800737a0) == cost
    codes = D.lisaddi(0x80073784, 0x8007378c); nrow = 0
    while D.rd(codes + 4 * nrow, 4)[:3].isalpha() and D.rd(codes + 4 * nrow, 4)[3] == 0: nrow += 1
    for i, n in COUNT.items(): assert D.rd(cost + 2 * i, 1) == b'\x05', i; D.wr(cost + 2 * i, bytes([n]))
    olds = {D.lisaddi(a, b) for a, b in CGRP_PAIRS}; assert len(olds) == 1; old = olds.pop()
    rows = []
    for i in range(nrow):
        r = D.rd(old + 5 * i, 5); n = COUNT.get(i, 5); rows.append(r + b'\x05' * (n - 5) + b'\x01' * (8 - n))
    CG = place(b''.join(rows), 8)
    for a1, a2 in CGRP_PAIRS: setpair(a1, a2, CG)
    for s in CGRP_MULLI:
        w = D.u32(s); assert w >> 26 == 7 and w & 0xffff == 5, hex(s); P.append((s, w, (w & 0xffff0000) | 8))
    print('  cgrp %08x -> %08x (%d rows x 8)' % (old, CG, nrow))
    def namehook(site, creg, nreg, back):
        assert D.u32(site) == 0x38030001 | (nreg << 21), hex(site)
        a = code(lambda A: (cmpwi7(A, creg, 5), blt7(A, 'L'), cmpwi7(A, 3, 4), bne7(A, 'L'), A.addi(nreg, creg, 1), A.b(back),
                            A.lab('L'), A.addi(nreg, 3, 1), A.b(back)))
        P.append((site, D.u32(site), bto(site, a)))
    namehook(0x8003fdc4, 28, 28, 0x8003fdc8)
    assert D.u32(0x8003fe8c) == 0x7cc43378
    a = code(lambda A: (A.mr(4, 6), A.mr(29, 6), A.b(0x8003fe90))); P.append((0x8003fe8c, 0x7cc43378, bto(0x8003fe8c, a)))
    namehook(0x8003fe98, 29, 29, 0x8003fe9c)
    namehook(0x80040080, 25, 25, 0x80040084)
    for site, creg in ((0x80148730, 26), (0x801488c8, 26), (0x80148998, 25)):
        assert D.u32(site) == 0x38c60001, hex(site)
        a = code(lambda A, creg=creg, site=site: (cmpwi7(A, creg, 5), blt7(A, 'L'), cmpwi7(A, 6, 4), bne7(A, 'L'), A.addi(6, creg, 1),
                                                   A.b(site + 4), A.lab('L'), A.addi(6, 6, 1), A.b(site + 4)))
        P.append((site, 0x38c60001, bto(site, a)))
    assert D.u32(0x800adce0) == 0x907c000c
    def vsf(A):
        A.cmpwi(3, 4); A.bne('L'); A.stwu(1, -16, 1); A.mflr(); A.stw(0, 20, 1); A.stw(3, 8, 1)
        A.mr(3, 29); A.bl(0x8005a418); A.cmpwi(3, 5); A.mr(0, 3); A.lwz(3, 8, 1); A.blt('N'); A.mr(3, 0)
        A.lab('N'); A.lwz(0, 20, 1); A.mtlr(); A.addi(1, 1, 16)
        A.lab('L'); A.stw(3, 12, 28); A.b(0x800adce4)
    a = code(vsf); P.append((0x800adce0, 0x907c000c, bto(0x800adce0, a)))
    assert MAXC <= 0x7fff and D.u32(0x801ba2bc) == 0x38800005; P.append((0x801ba2bc, 0x38800005, 0x38800000 | MAXC))
    ST = place(bytes(64), 8)
    S_REC, S_CNT, S_OBJ, S_OFF, S_POS, S_MAST, S_LAST, S_ACT = 0, 8, 16, 20, 28, 36, 44, 52
    EXT = place(bytes(2 * MAXC * ISZ), 8)
    RK = place(bytes(2 * MAXC * 4), 4); AV = place(bytes(8), 4)
    def rkp(A, rd, side, t): A.mulli(rd, side, MAXC * 4); hilo(A, t, RK); A.add(rd, rd, t)
    qs = range(-STEPS, 6 * STEPS + 1)
    def alpha(q):
        r = q / STEPS
        if r <= -1 or r >= 6: return 0
        if r < 0: return round(127 * (r + 1))
        if r <= 4: return 127
        if r <= 5: return round(127 - (127 - PEEK) * (r - 4))
        return round(PEEK * (6 - r))
    LY = place(b''.join(struct.pack('>I', f32(LY0 + LYSTEP * q / STEPS)) for q in qs))
    AL = place(b''.join(struct.pack('>I', alpha(q)) for q in qs))
    IY = place(b''.join(struct.pack('>I', f32(LY0 + IYOFF + LYSTEP * r)) for r in range(-1, 7)))
    QN = len(qs)
    sh, sl = _hl(ST)
    def ldst(A, r): A.lis(r, sh); A.addi(r, r, sl)
    PRO = lambda A, n: (A.stwu(1, -n, 1), A.mflr(), A.stw(0, n + 4, 1), A.stmw(14, 8, 1))
    EPI = lambda A, n: (A.lmw(14, 8, 1), A.lwz(0, n + 4, 1), A.mtlr(), A.addi(1, 1, n), A.blr())
    FR = 0x60
    def sync(A):
        PRO(A, FR); ldst(A, 31); slwi(A, 30, 3, 2); A.add(30, 30, 31)
        A.lwz(29, S_CNT, 30); A.lwz(28, S_OFF, 30)
        A.mulli(27, 3, MAXC * ISZ); hilo(A, 26, EXT); A.add(27, 27, 26)
        hilo(A, 25, IY); A.li(24, 0); rkp(A, 22, 3, 21)
        A.lab('K'); A.cmpw(24, 29); A.bge('E')
        slwi(A, 23, 24, 2); lwzx(A, 23, 22, 23); A.cmpwi(23, 0); A.bge('R'); A.li(23, 6); A.b('B')
        A.lab('R'); A.subf(23, 28, 23)
        A.cmpwi(23, -1); A.bge('A'); A.li(23, -1); A.lab('A'); A.cmpwi(23, 6); A.ble('B'); A.li(23, 6); A.lab('B')
        A.addi(23, 23, 1); slwi(A, 23, 23, 2); lwzx(A, 0, 25, 23)
        A.stw(0, 32, 27); A.addi(27, 27, ISZ); A.addi(24, 24, 1); A.b('K')
        A.lab('E'); EPI(A, FR)
    SYNC = code(sync)
    def opn(A):
        PRO(A, FR); A.lwz(20, 44, 3); A.cmplwi(20, 1); A.bgt('X')
        ldst(A, 31); slwi(A, 30, 20, 2); A.add(30, 30, 31)
        A.lwz(0, S_OBJ, 31); A.cmpw(0, 5); A.beq('SAME'); A.li(0, 0)
        for o in range(0, 64, 4): A.stw(0, o, 31)
        A.lab('SAME')
        A.stw(5, S_OBJ, 31); A.stw(3, S_REC, 30); A.cmpwi(4, MAXC); A.ble('C'); A.li(4, MAXC); A.lab('C'); A.stw(4, S_CNT, 30)
        A.cmpwi(4, 5); A.ble('X')
        A.mulli(29, 20, MAXC * ISZ); hilo(A, 28, EXT); A.add(29, 29, 28)
        A.lwz(27, 112, 3); A.li(26, 0)
        A.lab('C1'); lwzx(A, 0, 27, 26); stwx(A, 0, 29, 26); A.addi(26, 26, 4); A.cmpwi(26, 5 * ISZ); A.blt('C1')
        A.li(25, 5)
        A.lab('C2'); A.cmpw(25, 4); A.bge('C4'); A.mulli(24, 25, ISZ); A.add(24, 24, 29); A.li(26, 0)
        A.lab('C3'); A.addi(23, 29, 4 * ISZ); lwzx(A, 0, 23, 26); stwx(A, 0, 24, 26); A.addi(26, 26, 4); A.cmpwi(26, ISZ); A.blt('C3')
        A.li(0, 1); A.stw(0, 8, 24); A.addi(25, 25, 1); A.b('C2')
        A.lab('C4'); A.stw(29, 112, 3); A.li(0, 0); A.stw(0, S_OFF, 30); A.stw(0, S_POS, 30)
        rkp(A, 19, 20, 18); A.li(17, 0); A.li(16, 0)
        A.lab('RK'); A.cmpw(17, 4); A.bge('RE'); A.mulli(15, 17, ISZ); A.add(15, 15, 29); A.lwz(0, 8, 15); slwi(A, 14, 17, 2)
        A.cmpwi(0, 0); A.beq('RL'); stwx(A, 16, 19, 14); A.addi(16, 16, 1); A.b('RN')
        A.lab('RL'); A.li(0, -1); stwx(A, 0, 19, 14)
        A.lab('RN'); A.addi(17, 17, 1); A.b('RK')
        A.lab('RE'); hilo(A, 18, AV); slwi(A, 14, 20, 2); stwx(A, 16, 18, 14)
        A.mr(3, 20); A.bl(SYNC)
        A.lab('X'); EPI(A, FR)
    OPEN = code(opn)
    def curf(A):
        PRO(A, FR); A.lwz(20, 44, 3); A.cmplwi(20, 1); A.bgt('X')
        ldst(A, 31); slwi(A, 30, 20, 2); A.add(30, 30, 31)
        A.lwz(0, S_REC, 30); A.cmpw(0, 3); A.bne('X'); A.lwz(29, S_CNT, 30); A.cmpwi(29, 5); A.ble('X')
        rkp(A, 19, 20, 18); slwi(A, 28, 4, 2); lwzx(A, 28, 19, 28)
        A.addi(28, 28, -4); A.cmpwi(28, 0); A.bge('P'); A.li(28, 0); A.lab('P')
        hilo(A, 18, AV); slwi(A, 17, 20, 2); lwzx(A, 27, 18, 17)
        A.addi(27, 27, -5); A.cmpw(28, 27); A.ble('Q'); A.mr(28, 27); A.lab('Q')
        A.cmpwi(28, 0); A.bge('Q2'); A.li(28, 0); A.lab('Q2')
        A.stw(28, S_OFF, 30); A.mulli(0, 28, STEPS); A.stw(0, S_POS, 30); A.mr(3, 20); A.bl(SYNC)
        A.lab('X'); EPI(A, FR)
    CUR = code(curf)
    def keyf(A):
        PRO(A, FR); A.addi(21, 3, -68); A.li(22, 0)
        A.lwz(20, 44, 21); A.cmplwi(20, 1); A.bgt('X')
        ldst(A, 31); slwi(A, 30, 20, 2); A.add(30, 30, 31)
        A.lwz(0, S_REC, 30); A.cmpw(0, 21); A.bne('X'); A.lwz(29, S_CNT, 30); A.cmpwi(29, 5); A.ble('X')
        rkp(A, 19, 20, 18)
        A.lwz(28, 180, 21); A.li(23, 0); A.mr(27, 28); A.li(25, 0)
        A.lab('L'); A.cmpwi(4, 0); A.beq('DN')
        A.addi(27, 27, -1); A.cmpwi(27, 0); A.bge('CK'); A.addi(27, 29, -1); A.li(23, 1); A.b('CK')
        A.lab('DN'); A.addi(27, 27, 1); A.cmpw(27, 29); A.blt('CK'); A.li(27, 0); A.li(23, 1)
        A.lab('CK'); slwi(A, 24, 27, 2); lwzx(A, 24, 19, 24); A.cmpwi(24, 0); A.bge('MV')
        A.addi(25, 25, 1); A.cmpw(25, 29); A.blt('L')
        slwi(A, 24, 28, 2); lwzx(A, 24, 19, 24); A.li(23, 0)
        A.cmpwi(24, 0); A.bge('MV'); A.li(24, 0)
        A.lab('MV'); A.mr(27, 24); A.lwz(26, S_OFF, 30)
        A.addi(0, 26, 4); A.cmpw(27, 0); A.ble('M1'); A.addi(26, 27, -4); A.lab('M1')
        A.cmpw(27, 26); A.bge('M2'); A.mr(26, 27); A.lab('M2')
        A.stw(26, S_OFF, 30)
        A.cmpwi(23, 0); A.beq('M3'); A.mulli(0, 26, STEPS); A.stw(0, S_POS, 30)
        A.lab('M3'); A.mr(3, 20); A.bl(SYNC)
        A.lab('X'); A.mr(3, 22); EPI(A, FR)
    KEY = code(keyf)
    def objaddr(A, rd, idx_reg):
        A.mulli(rd, idx_reg, OBJSZ); A.addi(rd, rd, OBJBASE); A.lwz(0, S_OBJ, 31); A.add(rd, rd, 0)
    def extra(A, rd, slot_reg):
        A.addi(16, slot_reg, -5); A.add(16, 16, 18); objaddr(A, rd, 16)
    def frm(A):
        PRO(A, FR); ldst(A, 31); A.lwz(0, S_OBJ, 31); A.cmpw(0, 3); A.bne('Z'); A.li(20, 0)
        A.lab('S'); slwi(A, 30, 20, 2); A.add(30, 30, 31)
        A.lwz(21, S_REC, 30); A.cmpwi(21, 0); A.beq('N')
        A.lwz(29, S_CNT, 30)
        A.mulli(19, 20, 5); A.addi(19, 19, LABEL0)
        A.mulli(18, 20, 3); A.addi(18, 18, EXTRA0)
        A.cmpwi(29, 5); A.ble('OFF')
        A.lwz(0, 24, 21); A.cmpwi(0, 2); A.bne('OFF'); A.lwz(0, 68, 21); A.cmpwi(0, 7); A.beq('ON')
        A.lab('OFF'); A.lwz(0, S_ACT, 30); A.cmpwi(0, 0); A.beq('N')
        hilo(A, 23, LY); A.li(17, 0)
        A.lab('R1'); A.add(16, 19, 17); objaddr(A, 15, 16); A.addi(0, 17, 1); A.stw(0, 16, 15)
        A.mulli(16, 17, STEPS * 4); A.addi(16, 16, STEPS * 4); lwzx(A, 0, 23, 16); A.stw(0, 76, 15)
        A.addi(17, 17, 1); A.cmpwi(17, 5); A.blt('R1')
        for e in (0, 1):
            A.addi(16, 18, e); objaddr(A, 15, 16)
            A.lwz(0, 16, 15); A.cmplwi(0, 16); A.bgt('RX%d' % e)
            A.li(0, 0); A.stb(0, 55, 15); A.lwz(0, 0, 15); A.raw(0x60000001); A.stw(0, 0, 15)
            A.lab('RX%d' % e)
        A.li(0, 0); A.stw(0, S_ACT, 30); A.b('N')
        A.lab('ON')
        A.lwz(0, S_ACT, 30); A.cmpwi(0, 0); A.bne('I')
        objaddr(A, 14, 19)
        for e in (0, 1):
            A.addi(16, 18, e); objaddr(A, 15, 16)
            A.mr(3, 15); A.li(4, 5); A.li(5, 6 + e); A.li(6, 0x961); lfs(A, 1, 72, 14); lfs(A, 2, 76, 14); A.bl(0x80193b80)
            A.addi(3, 15, 52); A.bl(0x801c4f14)
            A.lwz(0, 52, 14); A.stw(0, 52, 15); A.li(0, 0); A.stb(0, 55, 15); A.li(0, 0x960); A.stw(0, 0, 15)
        lbz(A, 0, 55, 14); A.stw(0, S_MAST, 30); A.li(0, -1); A.stw(0, S_LAST, 30); A.li(0, 1); A.stw(0, S_ACT, 30)
        A.lab('I')
        objaddr(A, 14, 19)
        lbz(A, 0, 55, 14); A.lwz(17, S_LAST, 30); A.cmpw(0, 17); A.beq('M'); A.stw(0, S_MAST, 30); A.lab('M')
        A.lwz(28, S_POS, 30); A.lwz(0, S_OFF, 30); A.mulli(27, 0, STEPS)
        A.cmpw(28, 27); A.beq('P2'); A.blt('P1'); A.addi(28, 28, -1); A.b('P2'); A.lab('P1'); A.addi(28, 28, 1); A.lab('P2'); A.stw(28, S_POS, 30)
        rkp(A, 27, 20, 16)
        A.li(26, 0); A.li(25, 0); A.li(24, 0)
        hilo(A, 23, LY); hilo(A, 22, AL); A.lwz(21, S_MAST, 30)
        A.lab('K'); A.cmpw(26, 29); A.bge('H')
        slwi(A, 17, 26, 2); lwzx(A, 17, 27, 17); A.cmpwi(17, 0); A.blt('NX')
        A.mulli(17, 17, STEPS); A.subf(17, 28, 17); A.addi(17, 17, STEPS)
        A.cmpwi(17, 0); A.ble('NX'); A.cmpwi(17, QN - 1); A.bge('NX')
        A.cmpwi(25, 5); A.bge('XE'); A.add(16, 19, 25); objaddr(A, 15, 16); A.b('OB'); A.lab('XE'); extra(A, 15, 25); A.lab('OB')
        A.addi(0, 26, 1); A.stw(0, 16, 15)
        slwi(A, 16, 17, 2); lwzx(A, 0, 23, 16); A.stw(0, 76, 15)
        lwzx(A, 0, 22, 16); A.mullw(0, 0, 21); srawi(A, 0, 0, 7); A.stb(0, 55, 15)
        A.cmpwi(25, 0); A.bne('U'); A.stw(0, S_LAST, 30); A.lab('U')
        A.li(0, 1); slw0(A, 25); A.or_(24, 24, 0)
        A.lab('NX'); A.addi(26, 26, 1); A.addi(25, 25, 1); A.cmpwi(25, 7); A.blt('K'); A.li(25, 0); A.b('K')
        A.lab('H'); A.li(25, 0)
        A.lab('H1'); A.li(0, 1); slw0(A, 25); A.and_(0, 0, 24); A.cmpwi(0, 0); A.bne('H2')
        A.cmpwi(25, 5); A.bge('HE'); A.add(16, 19, 25); objaddr(A, 15, 16); A.b('HO'); A.lab('HE'); extra(A, 15, 25); A.lab('HO')
        A.li(0, 0); A.stb(0, 55, 15)
        A.cmpwi(25, 0); A.bne('H2'); A.stw(0, S_LAST, 30)
        A.lab('H2'); A.addi(25, 25, 1); A.cmpwi(25, 7); A.blt('H1')
        A.lab('N'); A.addi(20, 20, 1); A.cmpwi(20, 2); A.blt('S')
        A.lab('Z'); EPI(A, FR)
    FRAME = code(frm)
    def VSAVE(A):
        A.stwu(1, -0x40, 1); A.stw(0, 8, 1)
        for r in range(3, 13): A.stw(r, 12 + 4 * (r - 3), 1)
        A.mflr(); A.stw(0, 52, 1); A.raw(0x7c000026); A.stw(0, 56, 1)
    def VREST(A):
        A.lwz(0, 56, 1); A.raw(0x7c0ff120); A.lwz(0, 52, 1); A.mtlr()
        for r in range(3, 13): A.lwz(r, 12 + 4 * (r - 3), 1)
        A.lwz(0, 8, 1); A.addi(1, 1, 0x40)
    assert D.u32(0x801b4054) == 0x93fe00c0
    a = code(lambda A: (A.stw(31, 192, 30), VSAVE(A), A.mr(3, 30), A.mr(4, 31), A.mr(5, 29), A.bl(OPEN), VREST(A), A.b(0x801b4058)))
    P.append((0x801b4054, 0x93fe00c0, bto(0x801b4054, a)))
    for s_, w in ((0x801b4128, 0x3c840003), (0x801b412c, 0x3884274c), (0x801b4130, 0x7c9d2214)): assert D.u32(s_) == w, hex(s_)
    a = code(lambda A: (VSAVE(A), A.mr(3, 30), A.mr(4, 5), A.bl(CUR), VREST(A),
                        A.lwz(4, 112, 30), A.add(4, 4, 0), A.addi(4, 4, 28), A.b(0x801b4134)))
    P.append((0x801b4128, 0x3c840003, bto(0x801b4128, a)))
    assert D.u32(0x801c35f8) == 0x9421ffd0
    def mv(A):
        VSAVE(A); A.bl(KEY); A.stw(3, 60, 1); VREST(A); A.lwz(12, 60 - 0x40, 1)
        A.cmpwi(12, 0); A.beq('GO'); A.li(3, 0); A.blr(); A.lab('GO'); A.stwu(1, -48, 1); A.b(0x801c35fc)
    a = code(mv)
    P.append((0x801c35f8, 0x9421ffd0, bto(0x801c35f8, a)))
    assert D.u32(0x801bec38) == 0x4e800020
    P.append((0x801bec38, 0x4e800020, bto(0x801bec38, FRAME)))
    crew(D, P, code, place, hilo, LY, AL, IY, QN, PRO, EPI, FR, VSAVE, VREST, bto)
    KT, ents, _ = side_table(D); H = {kijstub.hsh(n.lower()): (o, s) for n, (o, s) in side.items()}
    rows_ = [(h, *H.pop(h)) if h in H else (h, o, s) for h, o, s in ents] + [(h, o, s) for h, (o, s) in H.items()]
    KT2 = place(b''.join(struct.pack('>III', *r) for r in rows_) + bytes(12), 8)
    KC2 = cur[0]; kc, _ = kijstub.build(KC2, KT2, [], ('kjx', 'fxx')); assert place(kc) == KC2
    oldb = D.u32(0x80252f98); assert oldb >> 26 == 18
    P.append((0x80252f98, oldb, bto(0x80252f98, KC2)))
    seen = set()
    for site, exp, new in P:
        assert site not in seen, hex(site); seen.add(site)
        if exp is not None and D.u32(site) != exp: raise SystemExit('cos6dol: %08x has %08x, expected %08x' % (site, D.u32(site), exp))
        D.put(site, new)
    size = (len(blob) + 31) & ~31; blob.extend(bytes(size - len(blob)))
    D.d.extend(bytes(base - addr[last] - sz[last])); D.d.extend(blob); sz[last] += (base - addr[last] - sz[last]) + size
    D.d[0:72] = struct.pack('>18I', *off); D.d[72:144] = struct.pack('>18I', *addr); D.d[144:216] = struct.pack('>18I', *sz)
    new_arena = base + size; h, l = _hl(new_arena)
    for la_, aa_ in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)): D.put(la_, 0x3c600000 | h); D.put(aa_, 0x38630000 | l)
    print('cos6dol: %d patches, %d bytes at %08x, side table %d rows, arena %08x' % (len(P), size, base, len(rows_), new_arena))
    print('  ST %08x EXT %08x FRAME %08x KEY %08x OPEN %08x CUR %08x SYNC %08x' % (ST, EXT, FRAME, KEY, OPEN, CUR, SYNC))
    return bytes(D.d)

if __name__ == '__main__':
    src, dst, sj = sys.argv[1:4]
    open(dst, 'wb').write(apply(open(src, 'rb').read(), {k: tuple(v) for k, v in json.load(open(sj)).items()}))
