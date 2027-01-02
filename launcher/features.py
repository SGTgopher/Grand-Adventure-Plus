"""features.py: characters, stages, costumes and options of an installed Grand Adventure+ as switches.  
What is off is taken OUT of the full edition; its number stays reserved, so saves and the other features do not move.

compose(key, off) -> Mix: the same main.dol and the same changed packs serve the PC (disc list) and the console (ISO).
  python features.py ace_jp --off foxy,jaya [--on hina-buffs] [--iso OUT.iso [--anime]]     make one, say what it takes
  python features.py --list

How each switch works
  characters   the bottom row of the grid holds those that are on, then password cells, DATA1 on from the left.  A cell's number stays (24 to 27), so a
               password cell keeps its own password.  Random never picks one that is off; their pictures in the menus become specks
  stages       their place in the second page's list is empty, Random does not pick them, their pictures become specks
  costumes     the count per character goes down, the portraits become specks
  options      the game's own instructions come back where the option hooked in
  Hina Buffs   the other way round: off in the game as it comes, on = her two tables are changed (hinabuffs.py)
  names        the English disc's own pictures of the names come back (old_names)
All decisions are numbers in a small table (the switchboard) that one fixed piece of code reads, so the PC needs no new game code for a
new mix; the options are the exception, each has a small library (switchlib.py)."""
import hashlib, json, os, re, struct, sys
import contextlib, io
import gamesetup, library
HERE = gamesetup.HERE
if not gamesetup.FROZEN:                                     # the patcher's own modules; inside Grand Adventure+.exe they are packed in (build_exe.py)
    CORE = next((os.path.abspath(p) for p in (os.path.join(HERE, *w, 'core') for w in (('patcher', 'source'), ('..', 'patcher'), ('..', '..', 'Patcher_source', 'patcher')))
                 if os.path.isfile(os.path.join(p, 'stagesel.py'))), HERE)             # the release zip, the public source, the workshop
    sys.path += [p for p in (CORE, os.path.join(CORE, 'gb3stages'), os.path.dirname(CORE)) if p not in sys.path]
import extra8, fsmlib, hinabuffs, kijstub, smkcigar_tpl as small, smkmodel, stagesel, tplbuild, trainstage, widescreen
from dolread import Dol, side_table
from stagesel import Asm, _hl

W = lambda *a: struct.pack('>%dI' % len(a), *(x & 0xffffffff for x in a))
RUSH, GB3 = 'Grand Battle! Rush', 'Grand Battle! 3'


class Feature:
    def __init__(s, key, name, group, about, needs=RUSH, stages=(), wants=(), editions=('two', 'ace'), asked=False):
        s.key, s.name, s.group, s.about, s.needs, s.stages, s.wants, s.editions = key, name, group, about, needs, stages, wants, editions
        s.asked = asked                                   # not part of the game as it comes: only there when it is asked for.  ON + key among 'off' says so


# stages: the ids of the stage select (stagesel.py): 23..35 = stage id + 3, 36 and 37 the Japanese ones, 38 and 39 slots.py
FEATURES = [
    Feature('aokiji', 'Aokiji', 'Characters', 'With his bicycle'),
    Feature('foxy', 'Foxy', 'Characters', 'With Porche and Hamburg'),
    Feature('hina', 'Hina', 'Characters', 'With her cages; her support is Jango', GB3, editions=('ace',)),
    Feature('mary-geoise', 'Mary Geoise', 'Stages', '', stages=(36,)),
    Feature('foxys-ship', "Foxy's Ship", 'Stages', '', stages=(37,)),
    Feature('jaya', 'Jaya', 'Stages', '', GB3, (38,), editions=('ace',)),
    Feature('skypiea', 'Skypiea', 'Stages', '', GB3, (39,), editions=('ace',)),
    Feature('storeroom', 'Storeroom', 'Stages', '', None, (23,)),
    Feature('groggy-ring', 'Groggy Ring', 'Stages', '', None, (25,)),
    Feature('port-town', 'Port Town', 'Stages', 'Afternoon, At dusk', None, (30, 31)),
    Feature('ship-deck', 'Ship Deck', 'Stages', 'Calm seas, Moonlit duel', None, (28, 29)),
    Feature('desert-ruins', 'Desert Ruins', 'Stages', 'Under the sun, Cold night', None, (26, 27)),
    Feature('merry-sea', 'Going Merry at sea', 'Stages', 'Clear skies, Night watch', None, (32, 33)),
    Feature('merry-sky', 'Going Merry in the sky', 'Stages', 'The Cloud Sea, Under the stars', None, (34, 35)),
    Feature('costume-6', 'Sixth costumes', 'Costumes', 'The original fifth costumes of Luffy, Nami, Usopp, Sanji, Chopper and Robin', None),
    Feature('costume-7', "Luffy's seventh costume", 'Costumes', 'By Remote_Performer2021', None, wants=('costume-6',)),
    Feature('widescreen', 'Widescreen', 'Options', 'In Options: Off, 3D, 3D + 2D', None),
    Feature('training-stage', 'Stage select in Training', 'Options', '', None),
    Feature('items', 'Item setting', 'Options', 'Items in the Versus and Tournament rules: On, Coins Only, No Buffs, Off', None),
    Feature('names', 'Original character names', 'Options', 'Zoro, Smoker, Ace and others. Off: Zolo, Chaser, Trace, as on the English disc', None),
    Feature('hina-buffs', 'Hina Buffs', 'Options', 'Stronger than in Grand Battle! 3: longer stun, her cage breaks guards, faster recovery', GB3, wants=('hina',), editions=('ace',), asked=True),
    Feature('secret', '???', 'Options', '', None),           # patcher core extra8.py
]
BY = {f.key: f for f in FEATURES}
ON = '+'                                                  # see Feature.asked: so 'nothing off' stays the game as it comes, for old settings and releases too
PEOPLE6 = {'LUF': 0, 'NAM': 2, 'USO': 3, 'SNJ': 4, 'CHO': 5, 'NIC': 10}
CELLS = {'aokiji': 24, 'foxy': 26, 'hina': 27}            # of the character grid, in the order of its bottom row; 24 to 27 are the password cells of the original game
SLOT = {24: 0, 27: 1, 26: 2, 28: 3}                       # with Hina (1.2): which password cell a character's place becomes; 28 is the one that always is one
PICTURE = {24: 25, 27: 28, 26: 27, 28: 26}                # and the picture each draws in CHAR_SEL.TPL
STAGE_BIT = {23: 33, 38: 34, 39: 35}                      # Random's bits of the stages that share a number (ids\\gb3ids.py 5h)
EMPTY = 99
APF = 'oga2.apf'
MIX = os.path.join(library.ROOT, 'mix')                      # the game as chosen, for the PC
RECIPE = 6                                                   # raise it when the code of switchboard() or of an option's removal changes: switchlib.py makes its libraries again


def known(key):
    """can this installed game be taken apart?  Not one from before 1.2: an update makes it possible"""
    return library.in_order(library.index()['games'][key]['number'])[:2] >= [1, 2]


SECRET = os.path.join(library.ROOT, 'secret')                # its packs, made from the player's own disc (Tools\\third_game_work\\mksecret.py for now, the patcher in the release)
def secret_packs(): return all(os.path.isfile(os.path.join(SECRET, n)) for n in extra8.PACKS)
def offered(key): return [f for f in FEATURES if key.split('_')[0] in f.editions and (f.key != 'secret' or secret_packs())]
def plain(key, off): return not settle(key, off) and not secret_on(key, off)      # nothing is changed: the game as it is installed
def secret_on(key, off): return BY['secret'] in offered(key) and 'secret' not in off


def settle(key, off):
    """the switches that are off, with those that cannot stand without them"""
    there = offered(key); asked = [f for f in there if f.asked and ON + f.key in off]; there = [f for f in there if not f.asked]
    off = {k for k in off if k in {f.key for f in there}}
    while True:
        more = {f.key for f in there if f.key not in off and set(f.wants) & off}
        if not more: return off | {ON + f.key for f in asked if not set(f.wants) & off}
        off |= more


def is_on(f, off): return ON + f.key in off if f.asked else f.key not in off
def flipped(f, off, on): off = set(off) - {f.key, ON + f.key}; return off | ({ON + f.key} if f.asked and on else {f.key} if not f.asked and not on else set())


class Apf:
    """the installed archive, read where its pieces lie; changes are kept beside it"""
    def __init__(s, key):
        s.content = library.index(); s.name, s.size, _ = s.content['games'][key]['files']['oga2.apf']
        s.runs, at = [], 0
        for f, start, n in library.parts(s.content, s.name, s.size): s.runs.append((at, n, os.path.join(library.ROOT, f), start)); at += n
        s.files, s.edits, s.at = {}, {}, 0
    def read_at(s, at, n):
        out = bytearray()
        for a, size, path, start in s.runs:
            if a < at + n and at < a + size:
                b = max(a, at); e = min(a + size, at + n); f = s.files.get(path) or s.files.setdefault(path, open(path, 'rb')); f.seek(start + b - a); out += f.read(e - b)
        if len(out) != n: raise ValueError('the installed game is incomplete')
        return bytes(out)
    def seek(s, at, how=0): s.at = at if how == 0 else s.size + at; return s.at          # as much of a file as smkmodel.locate needs
    def read(s, n): b = s.read_at(s.at, n); s.at += n; return b
    def close(s): [f.close() for f in s.files.values()]; s.files = {}


class Mix: pass


def speck(im):
    """the same kind of picture, as small as the format allows and clear"""
    w, h, _ = tplbuild.BLK[im['fmt']]; out = dict(im, w=w, h=h, data=bytes(tplbuild.data_size(im['fmt'], w, h)))
    if im['pal']: out['pal'] = dict(im['pal'], n=16, data=bytes(32))
    return out


def spared(raw, which):
    t = tplbuild.read(raw); part = lambda im: len(im['data']) + (len(im['pal']['data']) if im['pal'] else 0)
    return sum(part(t[i]) - part(speck(t[i])) for i in which)


def only(d, pat, what):
    k = d.find(pat)
    if k < 0 or d.find(pat, k + 1) >= 0: raise ValueError('not found once in main.dol: ' + what)
    return k


def address(D, k): return next(D.addr[i] + k - D.off[i] for i in range(18) if D.sz[i] and D.off[i] <= k < D.off[i] + D.sz[i])


def unhook(D, build, what):
    """put back the game's own instruction at every place an option's code hooked in"""
    want = {site: orig for site, orig, *_ in build(0x80418000)[1]}
    sites = sorted(want)
    if not sites: raise ValueError(what)
    for s in sites:
        w = D.u32(s)
        if w >> 26 != 18: raise ValueError(f'{what}: no hook at {s:08x}')
        D.put(s, want[s])
    return sites


def grow(D, code):
    """more code and data at the end of the last section: no new section place, and the game's memory starts behind it"""
    i = max((i for i in range(18) if D.sz[i]), key=lambda i: D.addr[i]); end = D.addr[i] + D.sz[i]
    arena = D.lisaddi(0x801f57f0, 0x801f57f4); assert end <= arena < end + 64 and D.off[i] + D.sz[i] == len(D.d), 'the last section is not the end of the program'
    base = arena + 31 & ~31; blob = code(base); blob += bytes(-len(blob) % 32)
    D.d += bytes(base - end) + blob; D.sz[i] = base + len(blob) - D.addr[i]; D.d[144:216] = W(*D.sz); D.hdr()
    h, l = _hl(base + len(blob))
    for a, b in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)): D.put(a, 0x3c600000 | h); D.put(b, 0x38630000 | l)
    return base


SWITCHES = ('AOKIJI', 'FOXY', 'HINA', 'RANDOM', 'RANDOM2', 'ONE_PAGE', 'NO_ITEMS')       # the first three: -1 = there, 1 = off
IS_DATA = ((0x801bd6f8, 3), (0x801b4248, 26), (0x801b5a28, 4), (0x801b70f0, 26), (0x801bd410, 5), (0x801be43c, 31), (0x801b307c, 4))     # addchars.py's crsite: below = a character, else a password cell; the register with the cell


def switchboard(D):
    """the table and the code that reads it; returns {name: address}.  Always the same for one edition"""
    av = D.btarget(0x80193908)                                       # addchars.py: 24 and 26 are always there
    hina = D.u32(0x801bd6f8) == 0x2c03001c                           # Hina can be picked: her build tests 'password cell?' without addchars.py's code, 28 is the only one
    assert [D.u32(av + 4 * i) for i in ((0, 2, 4, 6, 7) if hina else (0, 2, 4, 5, 6))] == ([0x2c030018, 0x2c030019, 0x2c03001c, 0x38600001, 0x4e800020] if hina else [0x2c030018, 0x2c03001a, 0x38600001, 0x4e800020, 0x9421fff0]), 'availability check'
    high = 15 if hina else 3; rnd = address(D, only(D.d, W(0x67fffff0, 0x3bc00000 | high), 'random stages'))
    flip = address(D, only(D.d, W(0x9421ff70, 0x7c0802a6, 0x90010094, 0xbc61000c, 0x809e002c), 'page flip'))
    sup = address(D, only(D.d, W(0x807a0000, 0x2c030031), 'support list')) + 36; assert D.u32(sup) == 0x38600001, 'support list'
    calls = [a for i in range(18) if D.sz[i] and D.addr[i] >= 0x80410000 for a in range(D.addr[i], D.addr[i] + D.sz[i], 4) if D.u32(a) >> 26 == 18 and D.u32(a) & 1 and D.btarget(a) == flip]; lr = D.btarget(0x801c995c)
    assert len(calls) == 3 and lr < calls[2], 'page flip'              # two from the cursor's wrap, one from L / R.  The PC asks only the game's own functions, so FLIP itself is left alone
    items = None                                                       # builds up to 1.0 set the items with Z on stage select; later ones have a rules row
    if D.u32(0x801c9760) != 0x54c003df: items = D.btarget(0x801c9760); assert D.u32(items) == 0x7f8beb78, 'item setting'
    for s, r in IS_DATA[:6]: assert D.u32(s if hina else D.btarget(s)) == (0x2c00001c if hina else 0x2c00001a) | r << 16, 'password cells'
    if hina: assert D.u32(0x801b30a0) == 0x38a4ffe7 and D.u32(0x801b5a34) == 0x3884ffe7, 'password slots'
    at, sites, links = {}, {}, {}
    def code(base):
        A = Asm(base)
        for n, v in zip(SWITCHES, (-1, -1, -1, 0xfff00000, high, 0, 0)): A.lab(n); A.raw(v)
        def get(r, n): h, l = _hl(A.L[n]); A.lis(r, h); A.lwz(r, l, r)
        A.lab('AV'); A.cmpwi(3, 24); A.beq('AK'); A.cmpwi(3, 26); A.beq('FX')
        if hina: A.cmpwi(3, 27); A.beq('HX')
        A.cmpwi(3, 24); A.b(av + 4)
        if hina: A.lab('HX'); get(3, 'HINA'); A.b('AV2')
        A.lab('AK'); get(3, 'AOKIJI'); A.b('AV2'); A.lab('FX'); get(3, 'FOXY')
        A.lab('AV2'); A.cmpwi(3, 0); A.li(3, 1); A.raw(0x4d800020); A.li(3, 4); A.blr()             # bltlr: 1 = there; 4 = not known yet
        A.lab('RN')
        h, l = _hl(A.L['RANDOM']); A.lis(30, h); A.lwz(0, l, 30); A.or_(31, 31, 0); A.lwz(30, l + 4, 30); A.b(rnd + 8)
        A.lab('FL'); get(12, 'ONE_PAGE'); A.cmpwi(12, 0); A.bnelr(); A.b(flip)
        A.lab('LR'); get(12, 'ONE_PAGE'); A.cmpwi(12, 0); A.beq('LR1'); A.b(0x801c320c); A.lab('LR1'); A.b(lr)            # L and R do nothing: the plain cursor input
        if items:
            A.lab('IT'); get(12, 'NO_ITEMS'); A.cmpwi(12, 0); A.beq('IT1'); A.raw(0x54c003df); A.b(0x801c9764); A.lab('IT1'); A.b(items)     # Z does nothing, the setting stays On
        A.lab('SP'); get(3, 'FOXY'); A.raw(0x54630ffe); A.b(sup + 4)            # the sign: 1 = there
        for s, r in IS_DATA:
            n = 'C%x' % s; A.lab(n)
            A.cmpwi(r, 24); A.bne(n + 'a'); get(12, 'AOKIJI'); A.b(n + 'b'); A.lab(n + 'a'); A.cmpwi(r, 26); A.bne(n + 'd'); get(12, 'FOXY'); A.b(n + 'b'); A.lab(n + 'd')
            if hina: A.cmpwi(r, 27); A.bne(n + 'c'); get(12, 'HINA')
            else: A.b(n + 'c')
            A.lab(n + 'b'); A.cmpwi(12, 0); A.b(s + 4); A.lab(n + 'c'); A.cmpwi(r, 28 if hina else 25); A.b(s + 4); sites[s] = n
        if hina:                                                       # which password a cell asks for: SLOT
            for s, d in ((0x801b30a0, 5), (0x801b5a34, 4)):
                n = 'P%x' % s; A.lab(n); sites[s] = n
                for v, k in SLOT.items(): A.cmpwi(4, v); A.bne(n + 'x%d' % v); A.li(d, k); A.b(s + 4); A.lab(n + 'x%d' % v)
                A.addi(d, 4, -25); A.b(s + 4)
        w = A.done(); at.update({n: A.L[n] for n in SWITCHES}); sites.update({av: 'AV', rnd: 'RN', sup: 'SP'}); sites.update({0x801c9760: 'IT'} if items else {}); links.update({calls[0]: 'FL', calls[1]: 'FL', 0x801c995c: 'LR'}); at['_'] = dict(A.L)
        return W(*w)
    grow(D, code); lab = at.pop('_')
    for s, n in sites.items(): D.put(s, 0x48000000 | lab[n] - s & 0x3fffffc)
    for s, n in links.items(): D.put(s, 0x48000001 | lab[n] - s & 0x3fffffc)
    return at, sorted([*sites, *links])


def option_sites(D, k):
    if k == 'widescreen': return unhook(D, widescreen.build, 'widescreen')
    if k == 'training-stage': return unhook(D, trainstage.build, 'stage select in Training')


def item_words(D):
    """stagemenu.py's six numbers: place of the item label, of the page number"""
    return address(D, only(D.d, struct.pack('>6f', .64, .052, .76, .875, .851, .58), 'item label'))


def pc_dol(key):
    """the program of an installed edition as the PC version keeps it (lift.py turns the Widescreen setting into the PC's own)"""
    return gamesetup.dol(library.index()['games'][key]['code'])


# ---- what it takes on a console
# The tightest moment is the stage select opening on top of the character select.  Measured with mods\memory-meter (the game's heap 15, Luffy
# against Crocodile, 2026-12-31): bytes left.  Two-Game and Saving Ace with everything on; the original game for comparison
LEFT = {'stock': 2625952, 'two': 1517152, 'ace': 1166144}       # 1.2: 1.0's numbers less what the program (1,440 / 21,440 bytes) and the pictures (Hina's: 191,840) grew
LUFFY, CROCODILE = {'stock': 561600, 'two': 717528, 'ace': 717528}, 292832        # their select portraits, unpacked, in those runs
STOCK_PAIR = 583232 + 561600                                                       # the two biggest of the original game: Zoro and Luffy
SPARE = 256 << 10                                                                  # kept free: the calculation was up to 60 KB off, and not every menu was measured
FREE = LEFT['stock'] - (STOCK_PAIR - LUFFY['stock'] - CROCODILE)                   # what the original game leaves
ROOM = FREE - SPARE                                                                # what the extras may take


def _portraits(key, A, D):
    """unpacked size of every character's select portraits"""
    import re, coslayer
    def size(b):
        f = fsmlib.Fsm(b); base = 0x20 + ((struct.unpack('<I', b[0x18:0x1c])[0] + 31) // 32) * 32
        return sum(struct.unpack('<I', b[base + 32 * struct.unpack('<I', f.dir[i:i + 4])[0] + 4:][:4])[0] for _, i in f.records())
    d = coslayer.directory(A); out = {}
    for n in coslayer.names(d):
        if re.fullmatch(r'CHAR_SEL_[A-Z]{3}\.PAC', n): at, z = smkmodel.locate(A, n); out[n[9:12]] = size(A.read_at(at, z))
    _, e, _ = side_table(D, D.btarget(0x80252f98)); side = {h: (o, z) for h, o, z in e}
    for c, n in (('aokiji', 'char_sel_kjx.pac'), ('foxy', 'char_sel_fxx.pac'), *([('hina', 'char_sel_hnx.pac')] if kijstub.hsh('char_sel_hnx.pac') in side else [])): out[c] = size(A.read_at(*side[kijstub.hsh(n)]))
    return out


_kept = {}
def _sizes(key):
    """{switch: what it gives back in the menus}, portraits, {switch: {person: what it gives back of theirs}}: counted from the pictures, nothing is made"""
    if key in _kept: return _kept[key]
    A = Apf(key); D = Dol(open(os.path.join(library.ROOT, key, 'main.dol'), 'rb').read()); gain, people = {}, {}
    for f in offered(key):
        m = Mix(); m.off, m.edits, m.saved = {f.key}, {}, {}
        pictures(m, D, A, set(f.stages), count=True)
        gain[f.key] = sum(v for n, v in m.saved.items() if not n.startswith('portraits ')); people[f.key] = {n[10:]: v for n, v in m.saved.items() if n.startswith('portraits ')}
    _kept[key] = gain, _portraits(key, A, D), people; A.close(); return _kept[key]


def memory(key, off=()):
    """bytes of console memory the extras take at the tightest moment, for the worst two characters.  Against ROOM"""
    off = settle(key, off); ed = key.split('_')[0]; gain, faces, people = _sizes(key)
    less = [k for k in off if k in gain]; left = LEFT[ed] + sum(gain[k] for k in less); faces = {c: n - sum(people[k].get(c, 0) for k in less) for c, n in faces.items() if c not in off}
    left -= sum(sorted(faces.values())[-2:]) - LUFFY[ed] - CROCODILE
    return FREE - left


def secret(D, key, off, size):
    """the secret's code, on or off, its packs behind an archive of that size; returns (the bytes to add, the places changed)"""
    made = {}
    if secret_on(key, off):
        for n in extra8.PACKS:
            with open(os.path.join(SECRET, n), 'rb') as f: made[n] = f.read()
    side, tail = extra8.place(made, size); return tail if made else b'', extra8.code(D, side, int(bool(made)))[1]


def compose(key, off=(), pc=False, dol=None, later=False):
    """pc: for the PC program; else for a disc.  Only the starting main.dol differs (dol: another one, from library.disc_dol).  later: iso() puts the secret in itself"""
    off = settle(key, off); m = Mix(); m.key, m.off, m.edits, m.saved, m.menu, m.tail = key, off, {}, {}, {}, b''
    D = Dol(dol or open(pc_dol(key) if pc else os.path.join(library.ROOT, key, 'main.dol'), 'rb').read()); A = Apf(key); m.sites = {}
    before = D.lisaddi(0x801f57f0, 0x801f57f4)
    if off or secret_on(key, off) and not later:
        at, m.sites['board'] = switchboard(D)
        all4 = [24, 27, 26, 28] if BY['hina'] in offered(key) else [24, 25, 26, 27]; m.data = data = [n for n in all4 if n not in {v for c, v in CELLS.items() if c not in off and BY[c] in offered(key)}]      # password cells, as the original orders them; it has all four
        for c in CELLS:
            if c in off: D.put(at[c.upper()], 1)
        row = [n for c, n in CELLS.items() if n not in data and BY[c] in offered(key)] + data; cells = [0x80318108 + 4 * i for i in (6, 13, 20, 27)]; assert sorted(D.u32(a) for a in cells) == sorted(all4), 'character grid'
        for a, n in zip(cells, row): D.put(a, n)
        gone = {x for f in FEATURES if f.key in off for x in f.stages}
        page = [x for x in (30, 31, 28, 29, 26, 27, 32, 33, 34, 35, 36, 37, 23, 25, 38, 39) if x < 38 or key.startswith('ace')]
        k = only(D.d, W(*(page + [EMPTY] * 20)[:20]), 'second page'); kept = [x for x in page if x not in gone]
        D.d[k:k + 80] = W(*(kept + [EMPTY] * 20)[:20])
        bits = 0xfff00000 | (15 if BY['hina'] in offered(key) else 3) << 32      # Random: bit = stage id; the two Japanese ones are 20 and 21
        for x in gone: bits &= ~(1 << (STAGE_BIT.get(x) or (x - 16 if x in (36, 37) else x - 3)))
        D.put(at['RANDOM'], bits); D.put(at['RANDOM2'], bits >> 32)
        pos = m.numbers = item_words(D)
        if not kept: D.put(at['ONE_PAGE'], 1); D.wr(pos + 12, struct.pack('>f', 9))      # no second page: no number either
        if 'items' in off and D.u32(0x801c9760) == 0x54c003df and D.u32(pos + 24) == 0x4954454d:
            assert D.u32(pos + 28) == 1, 'item row'; D.put(pos + 28, 0)                  # no Items row, every fight has every item
        elif 'items' in off: D.put(at['NO_ITEMS'], 1); D.wr(pos, struct.pack('>f', 9))
        for k in ('widescreen', 'training-stage'):
            if k in off: m.sites[k] = option_sites(D, k)
        cost = D.lisaddi(0x800737b8, 0x800737c0)
        for i in PEOPLE6.values():
            n = D.rd(cost + 2 * i, 1)[0]; assert n in (6, 7); D.wr(cost + 2 * i, bytes([5 if 'costume-6' in off else 6 if 'costume-7' in off else n]))
        pictures(m, D, A, gone)
        if 'names' in off: old_names(m, A, D)
        if ON + 'hina-buffs' in off: hina_buffs(m, D, A)
        if not later: m.tail, more = secret(D, key, off, A.size); m.sites['board'] += more      # always beside the board, so that the PC's library fits every mix
    A.close()
    m.dol = bytes(D.d); m.start = D.lisaddi(0x801f57f0, 0x801f57f4); m.program = m.start - before
    return m


def hina_buffs(m, D, A):
    """her two fighter packs with the changed tables, each where it lies"""
    _, ents, _ = side_table(D, D.btarget(0x80252f98)); side = {h: (o, z) for h, o, z in ents}
    for name in ('hnx_1p_a.pac', 'hnx_2p_a.pac'):
        at, z = side[kijstub.hsh(name)]; b = A.read_at(at, z); names = [t for *_, t in smkmodel._records(smkmodel._dir(b, 0x800)[1])]
        both = [next(t for t in names if t.endswith(e)) for e in ('_AP.BIN', '_PARAM.BIN')]; old = [smkmodel.member(b, t) for t in both]; new = hinabuffs.apply(*old)
        if [len(x) for x in new] != [len(x) for x in old]: raise ValueError('Hina Buffs changed a size')
        for t, x in zip(both, new): b = in_place(b, t, x)
        m.edits[at] = b


def in_place(pack, name, new):
    """a fighter's pack with a member replaced, in the whole 2 KB blocks the member has: nothing else moves"""
    b = bytearray(pack); src, d = smkmodel._dir(b, 0x800); i, x, size, _ = next(r for r in smkmodel._records(d) if r[3] == name); at = 0x1000 + x * 2048
    if b[at + 1] == 7: c = tight(new)
    else: c = fsmlib.lz_compress(new, True); assert fsmlib.lz_decompress(c, len(new)) == new
    room = -(-size // 2048) * 2048
    if 0x20 + len(c) > room: raise ValueError(f'{name} got bigger by {0x20 + len(c) - room}')
    whole = b[at:at + 4] + struct.pack('<II', len(new), len(c)) + b[at + 12:at + 0x20] + c; end = min(at + room, len(b))
    if at + len(whole) > len(b): raise ValueError(f'{name} got bigger than its pack')
    b[at:end] = whole + bytes(end - at - len(whole)); d2 = bytearray(d); struct.pack_into('>I', d2, i + 4, len(c) + 0x20); smkmodel._put_dir(b, 0x800, src, d, bytes(d2), 0x7e0, 24); smkmodel.check(b); return bytes(b)


def tight(raw):
    """the smaller of two: not libdeflate's, whose packs the game's unpacker may never finish (2027-01-01)"""
    import zcodecs, zlib
    best = [zcodecs.classic9(raw), zlib.compress(raw, 9)]
    c = min(best, key=len); assert zlib.decompress(c) == raw; return c


def pictures(m, D, A, gone, count=False):
    """make specks of the pictures nobody will see.  Every pack gets smaller, so it stays where it lies in the archive"""
    _, ents, _ = side_table(D, D.btarget(0x80252f98)); side = {h: (o, z) for h, o, z in ents}
    def pack(place, name, which, little=False, paste=None):
        """which: {TPL: pictures to shrink}; paste: {TPL: {picture: another of the same kind}}"""
        which = {t: w for t, w in which.items() if w}; paste = paste or {}
        if not which and not paste: return
        at, z = place; b = A.read_at(at, z); f = None if little else fsmlib.Fsm(b); read = lambda t: small.small_member(b, t) if little else fsmlib.member(b, f, t)[0]
        m.saved[name] = sum(spared(read(t), w) for t, w in which.items())
        if count: return
        new = {}
        for t in {*which, *paste}:
            im = tplbuild.read(read(t))
            for i, x in paste.get(t, {}).items(): assert [im[i][k] for k in ('w', 'h', 'fmt')] == [x[k] for k in ('w', 'h', 'fmt')] and im[i]['pal']['n'] == x['pal']['n'], 'password icons'; im[i] = x
            for i in which.get(t, ()): im[i] = speck(im[i])
            new[t] = tplbuild.write(im)
        if little: (t, raw), = new.items(); out = small.small_replace(b, t, raw)
        else:
            out = fsmlib.fsm_build(b, f.dir, {t: fsmlib.zmember(raw) for t, raw in new.items()})
            if len(out) > z: out = fsmlib.fsm_build(b, f.dir, {t: fsmlib.zhdr(len(raw), len(c)) + c for t, raw in new.items() for c in [tight(raw)]})
        room = -(-z // 2048) * 2048
        if z < len(out) <= room:                                     # the rest of its last 2 KB is its own too: only the table of the added packs has to say so
            row = next((struct.pack('>III', h, *v) for h, v in side.items() if v == (at, z)), None)
            if row: out += bytes(-len(out) % 32); D.d[:] = bytes(D.d).replace(row, row[:8] + struct.pack('>I', len(out))); z = len(out)
        if len(out) > room and name == 'names':                       # the English names and password pictures together: where the original big portraits lie, which no edition's program asks for
            s_ = Apf('stock'); to, free = smkmodel.locate(s_, 'CHAR_SEL_COS_DEF.PAC'); same = s_.read_at(to, free) == A.read_at(to, free); s_.close()
            row = struct.pack('>III', kijstub.hsh('char_sel_mai2.pac'), at, z); out += bytes(-len(out) % 32)
            if not same or len(out) > free or row not in D.d: raise ValueError('no room for the names')
            D.d[:] = bytes(D.d).replace(row, row[:4] + struct.pack('>II', to, len(out))); at, z = to, len(out)
        if len(out) > z: raise ValueError(f'{name} got bigger by {len(out) - z}')
        m.edits[at] = out + bytes(z - len(out))
    with contextlib.redirect_stdout(io.StringIO()):
        ak, fx, hi = ('aokiji' in m.off, 'foxy' in m.off, 'hina' in m.off)
        pack(side[kijstub.hsh('char_sel_cos_dx2.pac')], 'big portraits', {'CHAR_SEL_COS_DEF.TPL': [24] * ak + [27] * hi + [26] * fx})
        paste = {}
        if not count and m.off & {*CELLS}:                            # picture 25 + n belongs to cell 24 + n
            o = Apf('stock'); b = o.read_at(*smkmodel.locate(o, 'CHAR_SEL_MAIN.PAC')); o.close(); stock = tplbuild.read(fsmlib.member(b, fsmlib.Fsm(b), 'CHAR_SEL.TPL')[0])
            paste = {'CHAR_SEL.TPL': {PICTURE[n] if 28 in m.data else n + 1: stock[25 + i] for i, n in enumerate(m.data)}}
        if not count and 'names' in m.off: paste['C16.TPL'] = {i: english()[i] for i in SELECT_NAMES}
        pack(side[kijstub.hsh('char_sel_mai2.pac')], 'names', {'TOUR_ICON.TPL': [24, 27] * ak + [26, 28] * fx + [29, 31] * hi}, paste=paste)
        pack(side[kijstub.hsh('char_sel_suppor2.pac')], 'supports', {'SUPPORT.TPL': [48] * ak + [49, 51] * fx})
        which = []                                                    # frames of C16.TPL start at 46: icon, name, help line
        for x in gone:
            which += [118 + 3 * (x - 38) + i for i in range(3)] if x >= 38 else [b + x - 36 for b in (106, 108, 110)] if x >= 36 else [b + x - 23 for b in (67, 80, 93)]
        pack(smkmodel.locate(A, 'STAGE_SEL_MAIN.PAC'), 'stage select', {'C16.TPL': [x - 46 for x in which]}, True)
        for c in PEOPLE6: pack(smkmodel.locate(A, f'CHAR_SEL_{c}.PAC'), 'portraits ' + c, {f'CHAR_SEL_{c}.TPL': [5] * ('costume-6' in m.off) + [6] * (c == 'LUF' and 'costume-7' in m.off)})


# ---- the names as the English disc has them (Zolo, Chaser, Trace ...): its own pictures, from the installed original game
SELECT_NAMES = (1, 6, 17, 47, 64, 66, 67, 69, 82, 92)                                  # CHAR_SEL_MAIN.PAC, C16.TPL: characters and supports
WHOLE = ['ADV_PARTY_SEL', 'ADV_STATUS', 'CAP_SEL_MAIN', 'EVENT_WIN', 'ENG_ADV_BTL_MSG', 'ENG_SECRET_MSG', 'ENG_TREASURE', *(f'ENG_ZOR_{i}P' for i in range(1, 6)),
         *('ENG_PROF_' + c for c in 'ACE ARN BGY BON CHO CRC ENL KUI LUF NIC SMK WPO'.split())]      # nothing but names was changed in these packs
SEA_MAP = ('C16.TPL', 'ENG_BATTLE_SELECT.TPL', 'ENG_STR_MAP_SUB_ITEM_A.TPL')                # ADVMAP_MAIN.PAC; its fourth change is a picture of Aokiji
HEALTH_BAR = [('ZOR', i) for i in range(1, 6)] + [('ACE', 1), ('ACE', 2), ('SMK', 1), ('SMK', 2)]
RUMBLE = [(14254080, 20480), (14274560, 20480), *((a, 18432) for a in (14524416, 14542848, 14561280, 14579712, 14598144))]      # the health bar packs that lie by themselves


def english():
    o = Apf('stock')
    try: b = o.read_at(*smkmodel.locate(o, 'CHAR_SEL_MAIN.PAC'))
    finally: o.close()
    return tplbuild.read(fsmlib.member(b, fsmlib.Fsm(b), 'C16.TPL')[0])


def takers(d, rows, at, z, end):
    """what lies in this stretch of the archive: packs of its directory d, and added ones (rows of main.dol's table); end = the archive's size"""
    out = [f'added pack {h:08x}' for h, (o, n) in rows.items() if o < at + z and at < o + n] + ['the health bar names' for o, n in RUMBLE if o < at + z and at < o + n]
    for i in range(8, len(d) - 4, 4):                            # names start on 4 bytes, in front of each its place and size; the second half of a name (ACE_ 00.PAC) has letters there, far beyond the end
        k = re.match(rb'[A-Z0-9_]+\.[A-Z0-9]+\0', d[i:i + 40])
        if k: o, n = struct.unpack_from('>II', d, i - 8); o = 0x5800 + o * 2048; out += [k[0][:-1].decode()] * (o < at + z and at < o + n <= end)
    return out


def old_names(m, A, D):
    """every pack goes to the place it has on the original disc, which the additions left free; the archive's directory follows"""
    S = Apf('stock'); head = bytearray(A.read_at(0, 0x5800)); src, d = smkmodel._dir(head, 0x800); new = bytearray(d); _, rows, _ = side_table(D, D.btarget(0x80252f98)); rows = {h: (o, z) for h, o, z in rows}
    def put(name, data):
        at, z = smkmodel.locate(S, name); now = smkmodel.locate(A, name); room = -(-z // 2048) * 2048
        if len(data) > room: raise ValueError(f'{name} got bigger by {len(data) - room}')
        if now[0] != at and A.read_at(at, z) != S.read_at(at, z) and takers(d, rows, at, room, A.size): raise ValueError(f'the original place of {name} is in use')      # an older one of ours may lie there, used by nothing (1.3: the sea map)
        if A.read_at(at, len(data)) != data: m.edits[at] = data
        if now != (at, len(data)): struct.pack_into('>II', new, d.find(name.encode() + b'\0') - 8, (at - 0x5800) // 2048, len(data))
    try:
        for n in WHOLE: put(n + '.PAC', S.read_at(*smkmodel.locate(S, n + '.PAC')))
        for at, z in RUMBLE: m.edits[at] = S.read_at(at, z)
        n = 'ADVMAP_MAIN.PAC'; b, o = (X.read_at(*smkmodel.locate(X, n)) for X in (A, S)); f = fsmlib.Fsm(b)
        put(n, fsmlib.fsm_build(b, f.dir, {t: x for t, _, _, x in fsmlib.fsm_members(o, fsmlib.Fsm(o))[0] if t in SEA_MAP}))
        for c, i in (('ACE', 1), ('ACE', 2), ('SMK', 1), ('SMK', 2)):                     # picture 1 is the name, 0 the portrait, which may be ours
            n, t = f'ENG_{c}_{i}P.PAC', f'{c}_{i}P.TPL'; b, o = (X.read_at(*smkmodel.locate(X, n)) for X in (A, S)); im = tplbuild.read(small.small_member(b, t)); old = tplbuild.read(small.small_member(o, t))
            if im[0] == old[0]: put(n, o)
            else: put(n, small.small_replace(b, t, tplbuild.write([im[0], old[1]])))
        for c, i in HEALTH_BAR:                                                          # one member of a fighter's pack, in its own 2 KB
            n, t = f'{c}_{i}P_A.PAC', f'CMN_CHR_NAME_{c}.TPL'; (at, z), (so, sz) = smkmodel.locate(A, n), smkmodel.locate(S, n); b, o = bytearray(A.read_at(at, 0x1000)), S.read_at(so, 0x1000)
            (src1, d1), (_, d2) = smkmodel._dir(b, 0x800), smkmodel._dir(o, 0x800); (k, x, size, _), (_, x2, size2, _) = (next(r for r in smkmodel._records(q) if r[3] == t) for q in (d1, d2))
            if max(size, size2) > 2048: raise ValueError('the name of ' + n)
            d3 = bytearray(d1); struct.pack_into('>I', d3, k + 4, size2); smkmodel._put_dir(b, 0x800, src1, d1, bytes(d3), 0x7e0, 24)
            m.edits[at] = bytes(b); m.edits[at + 0x1000 + x * 2048] = S.read_at(so + 0x1000 + x2 * 2048, size2) + bytes(2048 - size2)
        smkmodel._put_dir(head, 0x800, src, d, bytes(new), 0x5800 - 0x820, 0x18); m.edits[0] = bytes(head)
    finally: S.close()


def disc(m, intro='gbr', folder=MIX):
    """a disc list of this mix for the PC program like library.compose's, and its main.dol; paths as seen from the program's folder: folder\\game.disc, main.dol, changes.bin"""
    os.makedirs(folder, exist_ok=True); c = library.index(); seen = lambda p: os.path.relpath(p, HERE).replace('\\', '/'); root = seen(library.ROOT); g = c['games'][m.key]; files = dict(g['files'])
    files[library.OPENING] = c['intros'][intro] if intro in c['intros'] else c['games']['stock']['files'][library.OPENING]
    apf = files[APF]; files[APF] = [apf[0], apf[1] + len(m.tail), apf[2]]
    open(folder + r'\main.dol', 'wb').write(m.dol); head = bytearray(open(os.path.join(library.ROOT, m.key, 'head.bin'), 'rb').read())
    fst, places = library.layout(m.key, files, 0x8000); struct.pack_into('>3I', head, 0x424, 0x8000, len(fst), len(fst)); d = seen(folder)
    open(folder + r'\head.bin', 'wb').write(head + fst); rows = [(0, len(head), 0, d + '/head.bin'), (0x8000, len(fst), len(head), d + '/head.bin')]; edits, start = [], 0
    with open(folder + r'\changes.bin', 'wb') as f:
        for at in sorted(m.edits): edits.append((at, len(m.edits[at]), start)); f.write(m.edits[at]); start += len(m.edits[at])
        f.write(m.tail)
    for at, size, name in places:
        apf = name == files[APF][0]; into = 0; size -= len(m.tail) if apf else 0
        for f, st, n in library.parts(c, name, size):
            now = into
            for a, z, s in edits if apf else ():
                if a + z <= now or a >= into + n: continue
                if a > now: rows.append((at + now, a - now, st + now - into, f'{root}/{f}')); now = a
                e = min(a + z, into + n); rows.append((at + now, e - now, s + now - a, d + '/changes.bin')); now = e
            if now < into + n: rows.append((at + now, into + n - now, st + now - into, f'{root}/{f}'))
            into += n
        if apf and m.tail: rows.append((at + size, len(m.tail), start, d + '/changes.bin'))
    open(folder + r'\game.disc', 'w', newline='\n').write('\n'.join(['GA+ disc 1', *('%d %d %d %s' % r for r in rows), '']))
    return d + '/game.disc'


def iso(key, off, out, intro='gbr', credits=False, textures=False, say=print, started=lambda process: None):
    """the same mix as a disc image.  library.image writes the installed game with our program; the changed packs go in, or with textures (Anime Colors)
    a whole archive, as the patcher recoloured it: same size and format of every picture, so the memory stays the same"""
    import shutil, subprocess
    if memory(key, off) > ROOM: raise ValueError('this selection needs more memory than a console has')
    if shutil.disk_usage(os.path.dirname(out)).free < library.FULL + (100 << 20): raise ValueError('there is not enough free space there for a disc image (1.4 GB)')
    c = library.index(); m = compose(key, off, dol=library.disc_dol(key, intro, credits), later=True); hidden = secret_on(key, off); part = out + '.part'; made = {}; W_ = library.WORK; os.makedirs(W_, exist_ok=True)
    over = {library.OPENING: c['intros'][intro] if intro in c['intros'] else c['games']['stock']['files'][library.OPENING]}
    try:
        if textures or hidden:
            apf, dol = W_ + r'\mix.apf', W_ + r'\mix.dol'; A = Apf(key); made[APF] = apf
            with open(apf, 'wb') as f:
                for at in range(0, A.size, 1 << 24): f.write(A.read_at(at, min(1 << 24, A.size - at)))
                for a, b in m.edits.items(): f.seek(a); f.write(b)
            A.close()
        if textures:
            say('Adding the Anime Colors textures...')
            with open(dol, 'wb') as f: f.write(m.dol)
            p = subprocess.Popen([library.patcher(), '--retexture', apf, dol], creationflags=gamesetup.NOWIN); started(p)
            if p.wait(): raise RuntimeError(f'the textures could not be added; see {W_}\\ga_patch_log.txt')
            with open(dol, 'rb') as f: m.dol = f.read()
        if hidden:                                           # last: the patcher has to find the files of the mix in main.dol
            D = Dol(m.dol); m.tail, _ = secret(D, key, off, os.path.getsize(apf)); m.dol = bytes(D.d)
            with open(apf, 'ab') as f: f.write(m.tail)
        say('Writing the disc image...'); library.image(key, part, over, m.dol, made)      # says so itself if it does not fit on a disc
        if APF not in made:
            with open(part, 'r+b') as f:
                at = library.read_disc(part)['files'][APF][0]
                for a, b in m.edits.items(): f.seek(at + a); f.write(b)
        os.replace(part, out)
        try:
            import extras
            if extras.cover(out): say(f'The cover is beside it: {extras.COVER_NAME}')
        except OSError as error: say(f'The cover could not be written: {error}')     # the image is good without it
    finally:
        for p in (part, *made.values(), W_ + r'\mix.dol'):
            if os.path.exists(p): os.remove(p)
    say(f'Disc image made: {out}'); return m


def main():
    a = sys.argv[1:]; opt = lambda n, d='': a[a.index(n) + 1] if n in a else d
    if '--list' in a: [print(f'{f.key:16} {f.group:11} {f.name}') for f in FEATURES]; return
    off = [x for x in opt('--off').split(',') if x]; on = [x for x in opt('--on').split(',') if x]; bad = [x for x in off if x not in BY] + [x for x in on if x not in BY or not BY[x].asked]; off += [ON + x for x in on]
    if bad: sys.exit('no such switch: ' + ', '.join(bad))
    m = compose(a[0], off); print('off:', ', '.join(sorted(m.off)) or 'nothing', '| program', m.program, 'bytes more | menu pictures smaller by', m.saved, '| main.dol', hashlib.md5(m.dol).hexdigest()[:8])
    print('console memory: %.2f of %.2f MB' % (memory(a[0], off) / 1e6, ROOM / 1e6))
    if '--iso' in a: iso(a[0], off, os.path.abspath(opt('--iso')), textures='--anime' in a)


if __name__ == '__main__': main()
