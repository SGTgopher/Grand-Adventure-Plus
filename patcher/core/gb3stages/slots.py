import base64, json, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
import ga_gb3stage as G, ga_build, ga_assets, ga_objects, ga_places, ga_collision, ga_stage
from stagesel import _hl, _Dol
from widescreen import A2
import smkcigar_tpl as T, smkmodel, tplbuild, kijstub, jaya_bank, folk, sky, hina_preview
ID, FR = 38, 46 + 72
STAGES = [dict(code='JYY', pack=b'jyy_j_0.pac', prev=b'jp_jyy', art='jaya', approved=True, music=None, stock='FSM_A'),
          dict(code='SKY', pack=b'sky_j_0.pac', prev=b'jp_gsk', art='skypiea', approved=True, music=14, stock='SKY_A')]
LAST = ID + len(STAGES) - 1
ANKLE = 0.2
WADE_SPEED = 0.65
ARLONG_SPEED = 1.10
ARLONG_LAUNCH = 2.4
TAB = [30, 31, 28, 29, 26, 27, 32, 33, 34, 35, 36, 37, 23, 25] + [99] * 6
W = lambda *a: struct.pack('>%dI' % len(a), *a)
INTRO = {}
PEOPLE = {}
def packs(apf, code):
    A = ga_assets.Archive(apf); nm, off, sz = next(p for p in A.packs if p[0].upper() == G.HOST)
    with open(apf, 'rb') as f: f.seek(off); buf = f.read(sz)
    P = ga_assets.Pack(buf); find = lambda e: next(m[0] for m in P.members if m[0].upper().endswith(e))
    reg, hit, typ = find('.OBJ_REG'), find('_HIT.HSD'), find('.OBJ_TYP'); L, H = G.onto(code + '_BASE.PAC', P.read(reg), P.read(hit)); assert not ga_collision.problems(H)
    INTRO[code] = G.intros(code + '_BASE.PAC'); L, v = ga_places.split(L); L, made = ga_objects.split(L)
    if not made or v is None: raise SystemExit(code + ': layout came without objects or starts')
    PEOPLE[code] = {**{m['gmf']: m['type'] for m in made if 'type' in m}, **{(m['gmf'], m.get('gaf')): m['type'] for m in made if 'type' in m}}
    want = len({m['gmf'] for m in made} | {m['gaf'] for m in made if m.get('gaf')})
    buf, ty = ga_objects.put_in(buf, P.read(typ), made, lambda p: ga_build.read_source(p)); rep = {reg: L, hit: H, typ: ty}
    if code in G.WATER_Y:
        n2, o2, s2 = next(p for p in A.packs if p[0].upper() == 'FSM_A_0.PAC')
        with open(apf, 'rb') as f: f.seek(o2); W2 = ga_assets.Pack(f.read(s2))
        reac = find('_REAC.BIN'); r = bytearray(P.read(reac)); w = bytes(W2.read('FSM_A_REAC.BIN')); assert len(r) == len(w)
        for o in range(0x10, len(r) - 15, 0x150): r[o:o + 16] = w[o:o + 16]
        for o in range(0, len(r) - 1, 2):
            sid = struct.unpack_from('>H', r, o)[0]
            if o % 0x150 in (0x10, 0x12) and sid in jaya_bank.SOUNDS: struct.pack_into('>H', r, o, jaya_bank.SOUNDS[sid])
        a, b = 30 * 0x150 + 0x120, 45 * 0x150 + 0x120; what, = struct.unpack_from('>I', r, a + 4); assert what == 0x12; struct.pack_into('>I', r, a + 4, what & ~0x10)
        r[b:b + 16] = w[b:b + 16]; struct.pack_into('>H', r, b, jaya_bank.SOUNDS[struct.unpack_from('>H', r, b)[0]])
        rep[reac] = bytes(r)
        buf = ga_objects.add_models(buf, [('FSM2_EFC.PTC', 1, 0, bytes(W2.read('FSM2_EFC.PTC')), 0x2f)])
    mine = [(m[0], len(P.read(m[0]))) for m in P.members if m[0].upper().endswith('.GMF')]; stub = P.read(min(mine, key=lambda m: m[1])[0])
    dirs = ga_stage._dir_records(bytes(P.buf)); items = {n for n, v in dirs.items() if v[0] == 0x21 and v[2] >= 0x1000}
    rep.update({n: stub for n, z in mine if z > 2 * len(stub) and n not in items})
    new = ga_build.rebuild_pack(buf, rep); ga_build.check_pack(new, rep); n = sum(m[0].startswith('X') for m in ga_assets.Pack(new).members); assert n >= want, 'only %d of its %d models and motions came along' % (n, want)
    print('%s: %d models and motions, pack %d bytes, starts %s' % (code, n, len(new), [round(x, 2) for x in v])); return new, v
def code(D, base, starts, HN, old, T1):
    A = A2(base); P = []; at = lambda n: _hl(A.L[n]); N = len(STAGES)
    def text(n, L):
        A.lab(n)
        for s in L: assert len(s) < 32; [A.raw(w) for w in struct.unpack('>8I', s.ljust(32, b'\0'))]
    mulli = lambda d, a, i: A.raw(7 << 26 | d << 21 | a << 16 | i & 0xffff); add = lambda d, a, b: A.raw(31 << 26 | d << 21 | a << 16 | b << 11 | 266 << 1)
    addic = lambda d, a, i: A.raw(12 << 26 | d << 21 | a << 16 | i & 0xffff); lhz = lambda d, o, a: A.raw(40 << 26 | d << 21 | a << 16 | o)
    A.lab('JAY'); A.raw(0); jh, jl = at('JAY'); text('PK', [b'stage/' + x['pack'] for x in STAGES]); text('PV', [x['prev'] for x in STAGES]); text('PS', [b'stage/' + x['pack'].replace(b'_0.', b'_9.') for x in STAGES])
    A.lab('SP'); [A.raw(w) for v in starts for w in struct.unpack('>12I', struct.pack('>12f', *v))]
    A.lab('IP'); [A.raw(w) for x in STAGES for w in struct.unpack('>12I', struct.pack('>12f', *INTRO[x['code']]))]
    def go(site, n, link=0): P.append((site, 0x48000000 | ((A.L[n] - site) & 0x3fffffc) | link))
    def pick(r, k, step, n, less=0):
        h, l = _hl(A.L[n] - step * less); mulli(k, k, step); A.lis(r, h); A.addi(r, r, l); add(r, r, k)
    def ours(r, no): A.cmpwi(r, ID); A.blt(no); A.cmpwi(r, LAST); A.bgt(no)
    A.lab('SEL'); A.lis(12, jh); A.li(11, 0); ours(26, 'S0'); A.addi(11, 26, 1 - ID); A.stw(11, jl, 12); A.li(0, HN); A.stw(0, 228, 3); A.b(0x801c98e4)
    A.lab('S0'); A.stw(11, jl, 12); A.b(old[0x801c98e0]); go(0x801c98e0, 'SEL')
    A.lab('SETX'); A.lis(4, jh); A.li(0, 0); A.stw(0, jl, 4); A.b(old[0x80059ad4]); go(0x80059ad4, 'SETX')
    A.lab('PATH'); A.lis(5, jh); A.lwz(5, jl, 5); A.cmpwi(5, 0); A.beq('PA'); A.cmpwi(3, HN); A.bne('PA'); A.cmpwi(4, 3); A.bne('PS0')
    for k, x in enumerate(STAGES):
        A.cmpwi(5, k + 1); A.bne('PS%d' % (k + 1)); pick(3, 5, 32, 'PS', 1); A.blr(); A.lab('PS%d' % (k + 1))
    A.b('PA'); A.lab('PS0'); A.cmpwi(4, 0); A.bne('PA'); pick(3, 5, 32, 'PK', 1); A.blr()
    A.lab('PA'); A.b(old[0x801299f4]); go(0x801299f4, 'PATH')
    A.lab('STRT'); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, 0); A.beq('SA'); A.cmpwi(3, HN); A.bne('SA'); A.cmplwi(4, 1); A.bgt('SA'); A.mr(11, 12); pick(12, 11, 48, 'SP', 1)
    A.cmpwi(4, 0); A.beq('SB'); A.addi(12, 12, 24); A.lab('SB')
    for r, o in ((5, 0), (6, 12)):
        A.cmplwi(r, 0); A.beq('SC%d' % r)
        for q in range(3): A.lwz(0, o + 4 * q, 12); A.stw(0, 4 * q, r)
        A.lab('SC%d' % r)
    A.blr(); A.lab('SA'); A.b(old[0x800ad82c]); go(0x800ad82c, 'STRT')
    A.lab('INTR'); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, 0); A.beq('SNA'); A.cmpwi(3, HN); A.bne('SNA'); A.cmplwi(4, 1); A.bgt('SNA'); A.mr(11, 12); pick(12, 11, 48, 'IP', 1)
    A.cmpwi(4, 0); A.beq('SNB'); A.addi(12, 12, 24); A.lab('SNB')
    for r, o in ((5, 0), (6, 12)):
        A.cmplwi(r, 0); A.beq('SNC%d' % r)
        for q in range(3): A.lwz(0, o + 4 * q, 12); A.stw(0, 4 * q, r)
        A.lab('SNC%d' % r)
    A.blr(); A.lab('SNA'); A.raw(old['scene']); A.b(0x800ad710); go(0x800ad70c, 'INTR')
    A.lab('MUS'); A.raw(0x7fe32a2e); A.cmpwi(5, 2 * HN); A.bne('MZ'); A.lis(12, jh); A.lwz(12, jl, 12)
    for k, x in enumerate(STAGES):
        if x['music'] is not None: A.cmpwi(12, k + 1); A.bne('M%d' % k); lhz(31, 2 * x['music'], 3); A.lab('M%d' % k)
    A.lab('MZ'); A.b(0x8004e794); go(0x8004e790, 'MUS')
    A.lab('ICON'); ours(4, 'IA'); mulli(4, 4, 3); A.addi(4, 4, FR - 3 * ID); A.b(0x801ca3cc); A.lab('IA'); A.b(old[0x801ca3c8]); go(0x801ca3c8, 'ICON')
    for site, r in ((0x801c9de4, 30), (0x801c9f64, 29)):
        n = 'PL%d' % r; A.lab(n); ours(r, n + 'a'); mulli(0, r, 3); addic(0, 0, FR + 1 - 3 * ID); A.b(site + 4); A.lab(n + 'a'); A.b(old[site]); go(site, n)
    A.lab('HELP'); ours(28, 'HA'); mulli(12, 28, 3); add(12, 12, 26); A.addi(0, 12, FR + 2 - 3 * ID); A.b(0x801c4d64); A.lab('HA'); A.b(old[0x801c4d60]); go(0x801c4d60, 'HELP'); P.append((0x801ca790, 0x38a00000 | LAST + 1))
    A.lab('NAME'); ours(3, 'NA'); A.mr(12, 3); pick(3, 12, 32, 'PV', ID); A.blr(); A.lab('NA'); A.b(old[0x801c90c0]); go(0x801c90c0, 'NAME', 1); go(0x801c9180, 'NAME', 1)
    ph, pl = _hl(T1 - 4)
    A.lab('INIT'); A.lis(5, jh); A.lwz(5, jl, 5); A.cmpwi(5, 0); A.beq('IZ'); A.lwz(4, 8972, 3); A.cmplwi(4, 0); A.beq('IZ'); A.lwz(5, 232, 4); A.cmpwi(5, 0); A.bne('IZ'); A.lwz(5, 228, 4); A.cmpwi(5, HN); A.bne('IZ')
    A.li(6, 1); A.lis(5, ph); A.stw(6, pl, 5); A.b(0x801c95cc); A.lab('IZ'); A.b(old[0x801ca2dc]); go(0x801ca2dc, 'INIT', 1)
    A.lab('REST'); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, 0); A.beq('RA'); A.cmpwi(28, HN); A.bne('RA'); A.addi(28, 12, ID - 1); A.mr(5, 28); A.b(0x801ca094)
    A.lab('RA'); A.b(old[0x801ca090]); go(0x801ca090, 'REST'); P.append((0x801ca09c, 0x2c1c0000 | LAST + 1))
    fl = old['flip']; A.lab('FLP'); A.lwz(0, 0, 29); ours(0, 'FA'); mulli(4, 0, 3); A.addi(4, 4, FR - 3 * ID); A.lab('FA'); A.stw(4, 16, 28); A.b(fl + 4); go(fl, 'FLP')
    A.lab('TARU'); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, 0); A.bne('TZ'); A.b(0x800d34e4); A.lab('TZ'); jay = next(k + 1 for k, x in enumerate(STAGES) if x['code'] == 'JYY'); A.cmpwi(12, jay); A.beq('FKS'); sk = next(k + 1 for k, x in enumerate(STAGES) if x['code'] == 'SKY'); A.cmpwi(12, sk); A.bne('TW'); A.b('SKS'); A.lab('TW'); A.blr(); go(0x800b56a4, 'TARU', 1)
    while A.pc() % 32: A.raw(0)
    mc, fn = folk.code(); A.lab('FOLK'); [A.raw(w) for w in struct.unpack('>%dI' % (len(mc) // 4), mc)]; A.lab('FD'); fd = folk.data(PEOPLE['JYY'], jaya_bank.PEOPLE, 'JAYA_CHESTS' in os.environ); [A.raw(w) for w in struct.unpack('>%dI' % (len(fd) // 4), fd)]
    A.lab('FKS'); h, l = at('FD'); A.lis(3, h); A.addi(3, 3, l); A.b(A.L['FOLK'] + fn['folk_step'])
    A.lab('EVT'); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, jay); A.bne('EV0'); A.stwu(1, -0x20, 1); A.mflr(); A.stw(0, 0x24, 1); [A.stw(r, 8 + 4 * k, 1) for k, r in enumerate((3, 4, 5, 6))]
    A.mr(5, 4); A.mr(4, 3); h, l = at('FD'); A.lis(3, h); A.addi(3, 3, l); A.bl(A.L['FOLK'] + fn['folk_event']); [A.lwz(r, 8 + 4 * k, 1) for k, r in enumerate((3, 4, 5, 6))]; A.lwz(0, 0x24, 1); A.mtlr(); A.addi(1, 1, 0x20)
    A.lab('EV0'); A.raw(old['event']); A.b(0x801180e4); go(0x801180e0, 'EVT')
    A.lab('GRB'); A.cmplwi(30, 0); A.beq('GRZ'); A.lwz(0, 0xc, 30); A.cmplwi(0, 0); A.beq('GRZ'); A.b(0x80052e70); A.lab('GRZ'); A.b(0x80052ed8); go(0x80052e68, 'GRB')
    for k, (site, keep) in enumerate(((0x800b8384, 'place'), (0x800b81b4, 'placem'))):
        A.lab('PLC%d' % k); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, jay); A.bne('PL0%d' % k); A.stwu(1, -0x20, 1); A.mflr(); A.stw(0, 0x24, 1); A.stw(3, 8, 1); A.bl('PL0%d' % k)
        A.lwz(4, 8, 1); h, l = at('FD'); A.lis(3, h); A.addi(3, 3, l); A.bl(A.L['FOLK'] + fn['folk_place']); A.lwz(0, 0x24, 1); A.mtlr(); A.addi(1, 1, 0x20); A.blr()
        A.lab('PL0%d' % k); A.raw(old[keep]); A.b(site + 4); go(site, 'PLC%d' % k)
    A.lab('WADE'); A.stwu(1, -0x20, 1); A.mflr(); A.stw(0, 0x24, 1); A.stw(31, 0x1c, 1); A.bl(0x800b57c4); A.mr(31, 3); A.lis(12, jh); A.lwz(12, jl, 12)
    A.cmpwi(12, jay); A.beq('WD'); A.cmpwi(12, sk); A.bne('WZ'); A.bl('SKR'); A.b('WZ')
    A.lab('WD'); h, l = at('FD'); A.lis(3, h); A.addi(3, 3, l); A.bl(A.L['FOLK'] + fn['folk_reset'])
    A.lab('WZ'); A.mr(3, 31); A.lwz(31, 0x1c, 1); A.lwz(0, 0x24, 1); A.mtlr(); A.addi(1, 1, 0x20); A.blr()
    P.append((0x8032a438, A.L['WADE']))
    flt = lambda n, v: (A.lab(n), A.raw(struct.unpack('>I', struct.pack('>f', v))[0]))
    flt('WK', WADE_SPEED); flt('WH', G.WATER_Y['JYY'] - ANKLE); flt('WJ', 0.4); A.lab('WN'); A.raw(0); A.lab('WT'); [A.raw(0) for _ in range(32)]
    flt('WFISH', ARLONG_SPEED); flt('WLAUNCH', ARLONG_LAUNCH); flt('WRATE', .29)
    flt('WSTART', G.WATER_Y['JYY'] - .5)
    fsub = lambda d, a, c: A.raw(0xec000028 | d << 21 | a << 16 | c << 11); fabs = lambda d, c: A.raw(0xfc000210 | d << 21 | c << 11)
    def ld(f, n): h, l = at(n); A.lis(12, h); A.lfs(f, l, 12)
    A.lab('SLOW'); A.stwu(1, -0x20, 1); A.mflr(); A.stw(0, 0x24, 1); A.stw(31, 0x1c, 1); A.mr(31, 3); A.bl('SLC')
    A.lis(12, jh); A.lwz(12, jl, 12)
    for k, x in enumerate(STAGES):
        if x['code'] in G.WATER_Y: A.cmpwi(12, k + 1); A.beq('SL1')
    A.b('SLZ'); A.lab('SL1'); A.lwz(0, 8, 31); A.cmpwi(0, 2); A.beq('SL2'); h, l = at('FD'); A.lis(3, h); A.addi(3, 3, l); A.bl(A.L['FOLK'] + fn['folk_early']); A.b('SLZ'); A.lab('SL2'); h, l = at('WT'); A.lis(10, h); A.addi(10, 10, l); A.mr(8, 10); A.li(9, 8)
    A.lab('SLF'); A.lwz(0, 0, 8); A.cmplw(0, 31); A.beq('SLID'); A.addi(8, 8, 16); A.addi(9, 9, -1); A.cmpwi(9, 0); A.bgt('SLF')
    h, l = at('WN'); A.lis(12, h); A.lwz(9, l, 12); A.addi(0, 9, 1); A.andi_(0, 0, 7); A.stw(0, l, 12); A.mulli(9, 9, 16); A.add(8, 10, 9); A.stw(31, 0, 8); A.li(0, 0); A.stw(0, 12, 8); A.b('SLS')
    A.lab('SLID'); A.li(7, 0); A.lis(10, 0x803f)
    for offset in (0x7e18, 0x7e1c):
        A.lwz(9, offset, 10); A.addi(0, 9, 0x280); A.cmplw(0, 31); A.beq('SLPLAYER')
    A.b('SLH')
    A.lab('SLPLAYER'); A.lwz(0, 12, 9); A.cmpwi(0, 15); A.bne('SLH')
    A.li(7, 1)
    A.lwz(9, 0x1dc, 9); A.cmplwi(9, 0); A.beq('SLRESET')
    lhz(0, 0x58, 9); A.cmpwi(0, 0x12c); A.bne('SLRESET')
    A.lwz(0, 0x154, 31); A.andi_(0, 0, 0x8000); A.beq('SLRISE')
    A.lfs(1, 0x17c, 31); ld(2, 'WSTART'); A.fcmpu(1, 2); A.bgt('SLH')
    A.li(0, 14); A.stw(0, 12, 8); A.b('SLH')
    A.lab('SLRISE'); A.lwz(6, 12, 8); A.cmpwi(6, 0); A.beq('SLH')
    A.addi(6, 6, -1); A.stw(6, 12, 8)
    A.lfs(1, 0x17c, 31); ld(2, 'WRATE'); A.fadds(1, 1, 2)
    ld(2, 'WLAUNCH'); A.fcmpu(1, 2); A.bgt('SLCAP')
    A.stfs(1, 0x17c, 31); A.b('SLS')
    A.lab('SLCAP'); A.stfs(2, 0x17c, 31); A.b('SLS')
    A.lab('SLRESET'); A.li(0, 0); A.stw(0, 12, 8)
    A.lab('SLH'); A.lwz(0, 0x154, 31); A.andi_(0, 0, 4); A.beq('SLS'); A.lfs(1, 0x17c, 31); ld(2, 'WH'); A.fcmpu(1, 2); A.bgt('SLS')
    ld(3, 'WJ')
    for o, was in ((0x178, 4), (0x180, 8)): A.lfs(1, o, 31); A.lfs(2, was, 8); fsub(1, 1, 2); fabs(1, 1); A.fcmpu(1, 3); A.bgt('SLS')
    A.cmpwi(7, 0); A.beq('SLWADE')
    ld(3, 'WFISH'); A.b('SLSCALE')
    A.lab('SLWADE'); ld(3, 'WK')
    A.lab('SLSCALE')
    for o, was in ((0x178, 4), (0x180, 8)): A.lfs(1, o, 31); A.lfs(2, was, 8); fsub(1, 1, 2); A.fmuls(1, 1, 3); A.fadds(1, 1, 2); A.stfs(1, o, 31)
    A.lab('SLS'); A.lwz(0, 0x178, 31); A.stw(0, 4, 8); A.lwz(0, 0x180, 31); A.stw(0, 8, 8)
    A.lab('SLZ'); A.lwz(31, 0x1c, 1); A.lwz(0, 0x24, 1); A.mtlr(); A.addi(1, 1, 0x20); A.blr()
    A.lab('SLC'); A.raw(old['phys']); A.b(0x8006cbf0); go(0x8006cbec, 'SLOW')
    while A.pc() % 32: A.raw(0)
    mc, sf = folk.code('sky'); A.lab('SKYC'); [A.raw(w) for w in struct.unpack('>%dI' % (len(mc) // 4), mc)]; A.lab('SKD'); sd = sky.data(PEOPLE['SKY'], jaya_bank.SKYPIEA); [A.raw(w) for w in struct.unpack('>%dI' % (len(sd) // 4), sd)]
    A.lab('SKS'); h, l = at('SKD'); A.lis(3, h); A.addi(3, 3, l); A.b(A.L['SKYC'] + sf['sky_step'])
    A.lab('SKR'); A.lis(3, h); A.addi(3, 3, l); A.b(A.L['SKYC'] + sf['sky_reset'])
    A.lab('DAYLIGHT')
    A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, 0); A.bne('SUN')
    A.raw(old['tint']); A.b(0x8004c00c)
    A.lab('SUN'); A.b(0x8004bee0)
    go(0x8004c008, 'DAYLIGHT')
    hina_preview.install(A, D, go)
    return b''.join(W(w) for w in A.done()), P
def only(d, pat, what):
    k = d.find(pat); assert k > 0 and d.find(pat, k + 1) < 0, 'not found once: ' + what; return k
def dol(d, starts, files):
    D = _Dol(d); off, addr, sz = D.hdr(); va = lambda k: next(addr[i] + k - off[i] for i in range(18) if sz[i] and off[i] <= k < off[i] + sz[i])
    assert D.u32(0x801b4348) != 0x80030018 or D.u32(0x801b4330) != 0x808600f4 or D.u32(0x801b4368) != 0x80030018, 'stagemenu.py must come first'
    HN = ga_places.numbers(d, G.HOST); assert len(HN) == 1 and HN[0] < 20, HN; HN = HN[0]
    old = {}
    for s in (0x801c98e0, 0x80059ad4, 0x801299f4, 0x800ad82c, 0x801ca3c8, 0x801c9de4, 0x801c9f64, 0x801c4d60, 0x801c90c0, 0x801c9180, 0x801ca2dc, 0x801ca090):
        w = D.u32(s); assert w >> 26 == 18 and not w & 2 and (w & 1) == (s in (0x801c90c0, 0x801c9180, 0x801ca2dc)), hex(s); t = w & 0x3fffffc; old[s] = s + (t - 0x4000000 if t & 0x2000000 else t); assert old[s] >= 0x80410000, hex(s)
    assert D.u32(0x8004e790) == 0x7fe32a2e, 'music'; assert old[0x801c90c0] == old[0x801c9180] and D.u32(0x801ca790) == 0x38a00026 and D.u32(0x801ca09c) == 0x2c1c0026
    assert HN != 11 or D.u32(0x800b56a4) == 0x48000001 | 0x800d34e4 - 0x800b56a4 & 0x3fffffc, 'barrel call'
    assert D.u32(0x8032a438) == 0x800b57c4, 'Arabasta B start-up entry'
    old['tint'] = D.u32(0x8004c008); old['scene'] = D.u32(0x800ad70c); assert old['scene'] == 0x2c040001, 'scene places'
    assert HN == 11 and D.u32(0x80329c3c + 4 * HN) == 0x8004c008, 'Alabasta B colour'
    assert old['tint'] == 0x380000f0 and D.u32(0x8004bee0) == 0x380000ff, 'fighter colours'
    old['place'], old['placem'] = D.u32(0x800b8384), D.u32(0x800b81b4); assert old['place'] >> 16 == old['placem'] >> 16 == 0x9421, 'object place'
    old['event'] = D.u32(0x801180e0); assert old['event'] >> 16 == 0x9421, 'object events'
    assert D.u32(0x80052e68) == 0x281e0000 and D.u32(0x80052e70) == 0x7fa3eb78 and D.u32(0x80052ed8) == 0x38000000, 'link check'
    old['phys'] = D.u32(0x8006cbec); assert old['phys'] >> 16 == 0x9421, 'physics step'
    k = only(d, W(*TAB), 'page 2 slots'); T1 = va(k); d[k + 4 * 14:k + 4 * (14 + len(STAGES))] = W(*range(ID, LAST + 1))
    old['flip'] = va(only(d, W(0x909c0010, 0x9b5c0034), 'page flip icon'))
    w = D.u32(0x80252f98); assert w >> 26 == 18; t = w & 0x3fffffc; look = D.fo(0x80252f98 + (t - 0x4000000 if t & 0x2000000 else t))
    q = d.find(W(0x80060000, 0x2c000000), look, look + 460); assert q > 0, 'file lookup not recognised'; hi, lo = struct.unpack_from('>2I', d, q - 8); assert hi >> 16 == 0x3cc0 and lo >> 16 == 0x60c6; tb = D.fo((hi & 0xffff) << 16 | lo & 0xffff); e = tb
    while D.d[e:e + 4] != bytes(4): e += 12
    lw, aw = D.u32(0x801f57f0), D.u32(0x801f57f4); arena = ((lw & 0xffff) << 16) + (aw & 0xffff) - (0x10000 if aw & 0x8000 else 0); i = max((i for i in range(18) if sz[i]), key=lambda i: addr[i])
    end = addr[i] + sz[i]; assert end <= arena < end + 64 and max(off[j] + sz[j] for j in range(18)) == off[i] + sz[i], (hex(end), hex(arena))
    base = arena + 31 & ~31; blob, P = code(D, base, starts, HN, old, T1); have = {bytes(d[x:x + 4]) for x in range(tb, e, 12)}; add = b''
    for n, o, z in files:
        h = W(kijstub.hsh(n))
        if h in have:
            assert n in hina_preview.PACKS
            pos = d.index(h, tb, e)
            d[pos + 4:pos + 12] = W(o, z)
        else:
            add += h + W(o, z)
    ta = base + len(blob); blob += bytes(d[tb:e]) + add + bytes(12); blob += bytes(-len(blob) % 32); struct.pack_into('>2I', d, q - 8, 0x3cc00000 | ta >> 16, 0x60c60000 | ta & 0xffff)
    for s, w in P: D.put(s, w)
    fo = off[i] + sz[i]; del d[fo:]; d += bytes(base - end) + blob; sz[i] = base + len(blob) - addr[i]; d[144:216] = W(*sz); h, l = _hl(base + len(blob))
    for a, b in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)): D.put(a, 0x3c600000 | h); D.put(b, 0x38630000 | l)
    print('code at %08x (%d bytes), %d patches, host stage %d, table %d + %d files at %08x, memory starts %08x' % (base, len(blob), len(P), HN, (e - tb) // 12, len(files), ta, base + len(blob))); return d
def apply(apf, md, drafts=False):
    d = bytearray(open(md, 'rb').read())
    assert not any(b'stage/' + x['pack'] in d for x in STAGES), 'the stages are in this build already'
    assert os.stat(apf).st_nlink == 1 and os.stat(md).st_nlink == 1, 'files are shared with another folder'
    made = [packs(apf, x['code']) for x in STAGES]; st, pv = art(apf, drafts); files = []; nxt = os.path.getsize(apf) + 2047 & ~2047
    for x, (pk, _), p in zip(STAGES, made, pv):
        for n, y in ((x['pack'].decode(), pk), (x['prev'].decode() + '.pac', p)): y += bytes(-len(y) % 32); files.append((n, nxt, len(y), y)); nxt = nxt + len(y) + 2047 & ~2047
        if x['code'] in ('JYY', 'SKY'):
            A = ga_assets.Archive(apf); B = {}
            for q in ('ARB_B_9.PAC', 'FSM_A_9.PAC'):
                _, o, z = next(p for p in A.packs if p[0].upper() == q)
                with open(apf, 'rb') as f: f.seek(o); B[q] = f.read(z)
            g3 = lambda n: open(os.path.join(ga_build.WS, 'games', 'GB3_JP', 'apf', x['code'] + '_SND.PAC', n), 'rb').read(); y = jaya_bank.make(B['ARB_B_9.PAC'], B['FSM_A_9.PAC'], g3('OG3_%s.MSX' % x['code']), g3('OG3_%s.SAMP' % x['code']), **({} if x['code'] == 'JYY' else dict(VOICES=jaya_bank.SKY, first=0x6f3))); y += bytes(-len(y) % 32); files.append((x['pack'].decode().replace('_0.', '_9.'), nxt, len(y), y)); nxt = nxt + len(y) + 2047 & ~2047
    face = open(os.path.join(ga_build.WS, 'games', 'GB3_JP', 'apf', *hina_preview.FACE), 'rb').read()
    for name, data in hina_preview.packs(apf, d, face):
        files.append((name, nxt, len(data), data))
        nxt = (nxt + len(data) + 2047) & ~2047
    d2 = dol(d, [v for _, v in made], [f[:3] for f in files])
    with open(apf, 'r+b') as f:
        for n, o, z, x in files: f.seek(o); f.write(x); print('  %s at %#x, %d bytes' % (n, o, z))
        end = smkmodel.put(f, 'STAGE_SEL_MAIN.PAC', st, nxt); f.seek(0, 2); f.write(bytes(max(0, end - f.tell())))
    open(md, 'wb').write(d2)

def art(apf, drafts=False):
    """(STAGE_SEL_MAIN.PAC with the pictures, [preview pack])"""
    B = json.load(open(os.path.join(HERE, 'art.json'))); un = lambda d: {k: base64.b64decode(v[1:]) if isinstance(v, str) else un(v) if isinstance(v, dict) else v for k, v in d.items()}
    with open(apf, 'rb') as f:
        def pac(n): o, z = smkmodel.locate(f, n); f.seek(o); return f.read(z)
        st, pv = pac('STAGE_SEL_MAIN.PAC'), pac('FSM_A.PAC')
    c = tplbuild.read(T.small_member(st, 'C16.TPL')); assert len(c) == 72, 'C16.TPL has %d images' % len(c)
    t = tplbuild.write(c + [un(x) for x in B['c16']]); st = T.small_replace(st, 'C16.TPL', t); assert T.small_member(st, 'C16.TPL') == t
    return st, [T.small_replace(pv, 'FSM_A.TPL', tplbuild.write([un(y) for y in x])) for x in B['previews']]
