import os, re, struct
import numpy as np
import ga_build, ga_collision, ga_stage
ROOT = 'games/GB3_JP'
GROUND = {0x10a: 13, 0x15a: 3}
SCENERY = ('model', 'spectator', 'spec_act', 'spec_set_act', 'spec_set', 'spec_move', 'spec_act_move', 'spec_set_hit_move', 'spec_act_move_set', 'spec_set_act_end')
class Files:
    """the files of a stage's packs by name; read(name) -> bytes as GB3 has them"""
    def __init__(s, base, root=ROOT):
        s.base = base; s.code = base.split('_')[0].upper(); s.at = {}
        for p in (base.upper().replace('_ELSE', '_BASE'), base.upper().replace('_BASE', '_ELSE')):
            d = os.path.join(ga_build.WS, *root.split('/'), 'apf', p)
            for f in os.listdir(d) if os.path.isdir(d) else (): s.at.setdefault(f.upper(), (p, f, os.path.join(d, f)))
    def read(s, name): return open(s.at[name.upper()][2], 'rb').read()
    def script(s): return s.read(next(n for n in s.at if n.startswith('MAP_SCENE'))).decode('cp932', 'replace')
    def collision(s): n = next((n for n in s.at if re.match(r'_\w+\.MHD$', n)), None); return s.read(n) if n else None
def _num(x): m = re.match(r'\s*[-+]?\d*\.?\d*', x).group().strip(); return float(m) if m.strip('+-.') else 0.0
def parse(text):
    """the script -> (settings {word: [arguments]}, [scenery: dict(word, files, pos, rot (radians), scale, motion line)])"""
    sets, out = {}, []
    for line in text.splitlines():
        line = line.split('#')[0].strip(); m = re.match(r'(\w+)', line)
        if not m: continue
        w = m.group(1); a = {k: [x.strip() for x in v.split(',')] for k, v in re.findall(r'(\w+)\s*\{([^}]*)\}', line)}; q = re.search(r'"([^"]*)"', line)
        if w not in SCENERY or not q: sets.setdefault(w, []).append(a or (q.group(1) if q else True)); continue
        f = [x.rsplit('/', 1)[-1].upper() for x in q.group(1).split(':')]
        T, r, z = np.zeros(3), np.zeros(3), np.ones(3)
        for k, L in a.items():
            if re.fullmatch('[trs]x?y?z?', k) and len(k) > 1:
                for c, v in zip(k[1:], L): {'t': T, 'r': r, 's': z}[k[0]]['xyz'.index(c)] = _num(v)
        out.append(dict(word=w, gmf=f[0], gaf=next((x for x in f[1:] if x.endswith('.GAF')), None), pos=T, rot=np.radians(r), scale=z, path=next((x for x in f[1:] if x.endswith('.MMV')), None) if 'txyz' not in a else None, shadow='shadow_t' in line, args=a))
    return sets, out
def first(m):
    """where a path (.MMV, 'SIMPV1.0') begins: +0x10 offset and three counts of keys for x, y, z; a key is 28 bytes, its value at +4"""
    o, *n = struct.unpack_from('>4I', m, 0x10); return np.array([struct.unpack_from('>f', m, o + 4 + 28 * sum(n[:i]))[0] if n[i] else 0.0 for i in range(3)])
def objects(F):
    """StageObjects of a GB3 stage, in the script's order"""
    out = []; seen = {}
    for x in parse(F.script())[1]:
        if x['gmf'] not in F.at: continue
        if x['path'] in F.at: x['pos'] = first(F.read(x['path']))
        b = x['gmf'].rsplit('.', 1)[0]; seen[b] = seen.get(b, 0) + 1
        o = ga_stage.StageObject(b if seen[b] == 1 else '%s #%d' % (b, seen[b]), 0, x['gmf'], x['gaf'] if x['gaf'] in F.at else None, x['pos'], x['rot'], x['scale'], 0, None); o.word, o.shadow = x['word'], x['shadow']; out.append(o)
    return out
def hides(names, sm):
    """are most of a model's meshes among them?"""
    M = [m['name'].lower() for x in sm for m in x.meshes]; return bool(M) and 2 * sum(m in names or m.removesuffix('shape') in names for m in M) >= len(M)
HIT = {'JYY': {'SPE.GMF': (.55, 1.9), 'JY1.GMF': (1.1, 2.6), 'JY2.GMF': (.55, 1.9), 'SYJ.GMF': (.8, 1.8), 'BLM_BASE.GMF': (.6, 1.9)}}
EXTRA = {'JYY': (('BLM_E_HOP.GMF', 'BLM_E_HOP.GAF', 7), ('BLM_E_BANE.GMF', 'BLM_E_BANE.GAF', 3), ('BLM_MARK0.GMF', None, 1), ('BLM_MARK1.GMF', None, 1)),
         'SKY': (*((n + '.GMF', None, 1) for n in ('SKY_EFC00', 'SKY_EFC01', 'SKY_EFC02')), *(('SKY_EFC0%dB.GMF' % i, 'SKY_BURST%d.GAF' % i, 1) for i in range(3)))}
WALLS = {'JYY': ((('wal00a', 'pln06'), (-8.17, 5.32), (-8.17, -8.65), -.04, 7.82), (('hus02a', 'hus02b', 'hus02c'), (-8.19, -7.5), (-3.09, -11.91), -.31, 15.67),
                 (('hus00a', 'hus00b'), (-2.28, -8.7), (14.74, -8.7), .27, 16.19))}
def wall(code, sm):
    """the wall of a model, as ga_objects.write takes it: middle, turn, half its size; None: it always stays"""
    for names, a, b, lo, hi in WALLS.get(code, ()):
        if hides(names, sm): return [(a[0] + b[0]) / 2, (lo + hi) / 2, (a[1] + b[1]) / 2, 0.0, float(np.arctan2(b[0] - a[0], b[1] - a[1])), 0.0, 0.0, (hi - lo) / 2, float(np.hypot(b[0] - a[0], b[1] - a[1])) / 2]
def bare(g):
    """a model or motion without the prefix GB3 puts before the names of bones and meshes ('spe:Body_Pelvis'); Grand Adventure's have none, and its
    motions only find bones without one. Model and motion of a pair have the same prefix"""
    import gb3model
    L = re.findall(rb'(?<![\x21-\x7e])([a-z][a-z0-9]{1,7}):(?=[A-Za-z_])', g)
    if not L: return bytes(g)
    ns = max(set(L), key=L.count); return (gb3model.strip_gaf(g, {ns}) if g[:4] == b'\x02\x40\x31\x46' else (lambda b: (gb3model._strip_runs(b, only={ns}), (bytes(b),))[1])(bytearray(g)))[0]
def _reach(b, at):
    """the furthest number in the skinned position arrays of a .gpl2"""
    n, tab = struct.unpack_from('>II', b, at + 12); m = 0.0
    for i in range(n):
        o = at + struct.unpack_from('>I', b, at + tab + 8 * i)[0]; w, = struct.unpack_from('>I', b, o)
        if not w: continue
        off, cnt, f, c = struct.unpack_from('>IHBB', b, o + w)
        if c == 6 and cnt and 0x30 <= f < 0x40: m = max(m, float(np.abs(np.frombuffer(bytes(b[o + off:o + off + 12 * cnt]), '>i2').reshape(-1, 6)[:, :3].astype(float)).max()) / 2 ** (f - 0x30))
    return m
def model(g):
    """a GB3 stage model as GA reads it. As gb3model.convert_gmf, but for things of any size: the numbers stay in their 16 bits and get six more
    fraction bits instead (x 0.64 / 64 = / 100). Colours become half as bright (GA doubles them), the mesh flag 0x200 goes (GA's stages do not use it).
    The prefix of the bone names goes (bare)"""
    import gb3model
    b = bytearray(bare(g)); u4 = lambda o: struct.unpack_from('>I', b, o)[0]
    far = max([_reach(b, at) for nm, at, _ in gb3model.subfiles(b) if nm.endswith('.gpl2')] or [0]) * .01; skin_f = 0x3b if far < 15.9 else 0x39 if far < 63 else 0x37
    for nm, at, sz in gb3model.subfiles(b):
        if nm.endswith('.act2'): gb3model._scale_act2(b, at, .01)
        elif nm.endswith('.skn2'):
            was = gb3model.GA_POS
            try: gb3model.GA_POS = skin_f; gb3model._scale_skn2(b, at, .01)
            finally: gb3model.GA_POS = was
        if not nm.endswith('.gpl2'): continue
        n, tab = struct.unpack_from('>II', b, at + 12); done = set(); skin = any(x[0] == nm[:-5] + '.skn2' and x[2] > 0x30 for x in gb3model.subfiles(b))
        for i in range(n):
            o = at + u4(at + tab + 8 * i); w = struct.unpack_from('>4I', b, o)
            for j in (0, 3):
                if not w[j]: continue
                off, cnt, f, c = struct.unpack_from('>IHBB', b, o + w[j])
                if j == 0 and f == 0x40 and o + off not in done:
                    v = np.frombuffer(bytes(b[o + off:o + off + 4 * c * cnt]), '>f4').reshape(-1, c) * ([.01] * 3 + [1] * (c - 3)); b[o + off:o + off + 4 * c * cnt] = v.astype('>f4').tobytes(); done.add(o + off)
                if j == 3 and c != 6 or not 0x30 <= f < 0x40: continue
                to = skin_f if c == 6 else min(f + 6, 0x3e)
                if j == 0 and o + off not in done:
                    v = np.frombuffer(bytes(b[o + off:o + off + 2 * c * cnt]), '>i2').astype(float).reshape(-1, c); k = np.ones(c); k[:3] = .01; v = np.round(v * k * 2.0 ** (to - f))
                    b[o + off:o + off + 2 * c * cnt] = np.clip(v, -32768, 32767).astype('>i2').tobytes(); done.add(o + off)
                b[o + w[j] + 6] = to
            if w[1]:
                off, cnt, f, c = struct.unpack_from('>IHBB', b, o + w[1])
                if o + off not in done and f in (0x00, 0x30):
                    done.add(o + off); v = np.frombuffer(bytes(b[o + off:o + off + 2 * cnt]), '>u2').astype(int)
                    v = (v >> 11 & 31) // 2 << 11 | (v >> 5 & 63) // 2 << 5 | (v & 31) // 2 if f == 0 else (v >> 12 & 15) // 2 << 12 | (v >> 8 & 15) // 2 << 8 | (v >> 4 & 15) // 2 << 4 | v & 15
                    b[o + off:o + off + 2 * cnt] = v.astype('>u2').tobytes()
            fl, = struct.unpack_from('>H', b, o + 0x16); struct.pack_into('>H', b, o + 0x16, fl & ~0x200)
    return bytes(b)
def motion(g, scroll_duration=1):
    """a GB3 stage motion (.GAF) for its converted model"""
    import gb3model
    g = bare(g); return scrolls(opacity(g, gb3model.scale_gaf(g, .01, log=lambda *a: None)), scroll_duration)
def opacity(was, g):
    """how see-through a mesh is (bit 0x40 of a track) stands behind turn, size and place in the same numbers; scale_gaf gives those another number of
    fraction bits when turns become radians and leaves this one as it was: Bellamy's rings were 1/32 as strong"""
    b = bytearray(g)
    for o in range(0x30, min(len(b), len(was)) - 24, 4):
        (f0, k0), (f1, k1) = struct.unpack_from('>2I', was, o), struct.unpack_from('>2I', b, o)
        if not (0x30 <= f0 < 0x40 and 0x30 <= f1 < 0x40 and f0 != f1 and k0 == k1 and 0 < k1 < 0x400 and k1 & 0x40 and struct.unpack_from('>I', b, o + 12)[0] == 1): continue
        at, = struct.unpack_from('>I', b, o - 12); n, = struct.unpack_from('>H', b, o - 8); i = 6 * bin(k1 & 7).count('1'); put = set()
        for k in range(n):
            for v in struct.unpack_from('>2I', b, at + 12 * k + 4):
                if v and v not in put: put.add(v); struct.pack_into('>h', b, v + i, int(np.clip(round(struct.unpack_from('>h', was, v + i)[0] * 2.0 ** (int(f1) - int(f0))), -32768, 32767)))
    return bytes(b)
def scrolls(g, duration=1):
    """textures that move (seas, waterfalls, wind; track 0x400): GB3 has their keys as curves (0x12000) with the first and the last one twice, which Grand
    Adventure's stage files never use and does not play. The same keys as straight lines (0x10000), each once. The number before the
    track (o - 2) says which of the mesh's tracks it is and must stay: a slot nobody fills holds a stray address, and the game follows it (Skypiea's snake)"""
    b = bytearray(g)
    for o in range(0x30, len(b) - 24, 4):
        fmt, what, how, n1 = struct.unpack_from('>4I', b, o)
        if not (0x30 <= fmt < 0x40 and what == 0x400 and how == 0x12000 and n1 == 1): continue
        at, = struct.unpack_from('>I', b, o - 12); n, = struct.unpack_from('>H', b, o - 8); K = [struct.unpack_from('>fII', b, at + 12 * i) for i in range(n)]; one = {}
        for t, v, x in K: one[t] = v, x
        if not one: continue
        if duration != 1:
            length, = struct.unpack_from('>f', b, o - 16)
            struct.pack_into('>f', b, o - 16, length * duration)
        for i, (t, (v, x)) in enumerate(sorted(one.items())): struct.pack_into('>fII', b, at + 12 * i, t * duration, v, x)
        struct.pack_into('>3H', b, o - 8, len(one), 0xffff, 0xffff); struct.pack_into('>I', b, o + 8, 0x10000)
    return bytes(b)
def textures(g):
    """a converted model's meshes -> the names of their textures, in the order in which the mesh lays them on"""
    import gb3model
    b = bytes(g); out = {}
    for nm, at, sz in gb3model.subfiles(bytearray(b)):
        if not nm.endswith('.gpl2'): continue
        d = b[at:at + sz]; nt, n, tab = struct.unpack_from('>3I', d, 8); N = {d[nt + 8 + 36 * i]: d[nt + 12 + 36 * i:nt + 44 + 36 * i].split(b'\0')[0] for i in range(struct.unpack_from('>I', d, nt + 4)[0] // 36)}
        for i in range(n):
            o, name = struct.unpack_from('>2I', d, tab + 8 * i); k = o + struct.unpack_from('>I', d, o + 16)[0]; cnt, = struct.unpack_from('>H', d, k + 8); L = []
            for j in range(cnt):
                kind, x = d[k + 12 + 16 * j], struct.unpack_from('>I', d, k + 16 + 16 * j)[0] & 0x1fff
                if kind == 1 and x in N and N[x] not in L: L.append(N[x])
            out[d[name:name + 64].split(b'\0')[0]] = L
    return out
def named(g, model_):
    """a motion whose moving textures say which one they move, by its name at +0x64 of the track: every track of Grand Adventure's does, GB3's have none, and
    the game then moves nothing (the sea of Jaya, the clouds of Skypiea; the user, 2026-12-27). +0xe is the texture's place on the mesh"""
    b = bytearray(g); T = None; to, = struct.unpack_from('>I', b, 4); put = {}
    for s in range(struct.unpack_from('>H', b, 10)[0]):
        name, at, cnt = struct.unpack_from('>IIH', b, to + 12 * s)
        for o in range(at, at + 108 * cnt if name else at, 108):
            if not struct.unpack_from('>I', b, o + 0x14)[0] & 0xc00 or struct.unpack_from('>I', b, o + 0x64)[0]: continue
            if T is None: T = textures(model_)
            L = T.get(bytes(b[o + 0x24:o + 0x44]).split(b'\0')[0]); k, = struct.unpack_from('>H', b, o + 0xe)
            if not L: continue
            x = L[k] if k < len(L) else L[0]
            if x not in put: put[x] = len(b); b += x + bytes(4 - len(x) % 4)
            struct.pack_into('>I', b, o + 0x64, put[x])
    return bytes(b)
def polygons(h):
    """[(corners (3 or 4, 3), kind, surface, what GB3 calls it)] of a .MHD in GA's terms: 1 floor, 2 wall; 18 = falling out"""
    n, po, nv, vo = struct.unpack('>4I', h[4:20]); V = np.frombuffer(h, '>f4', nv * 4, vo).reshape(-1, 4)[:, :3].astype(float); out = []
    for k in range(n):
        r = h[po + 64 * k:po + 64 * k + 64]; c = struct.unpack('>H', r[8:10])[0]; what, = struct.unpack('>I', r[12:16]); q = V[list(struct.unpack('>%dH' % c, r[:2 * c]))]; up = ga_collision._normal(q)[1]
        if what >= 0x100: kind, surf = (1, GROUND.get(what, 3)) if up > .3 else (2, 3)
        elif what == 0: kind, surf = (1, 18) if up > .9 else (2, 8)
        else: kind, surf = 2, 3
        out.append((q, kind, surf, what))
    return out
def collision(P, like):
    """a GA collision file (_HIT.HSD) with nothing but the polygons P [(corners, kind, surface)]. like: a stage's own file, whose grid and head are used"""
    B = ga_collision.blocks(like); off = {(i, k) for i, b in enumerate(B) for k in range(len(b.P))}
    return ga_collision.write(like, {}, fill=False, drop=off, extra=P)
HOST = 'ARB_B_0.PAC'
PLAIN = 0x40000002
_done = {}
CLOUD_TIMING = {'CLD00.GAF': 18, 'CLD01.GAF': 3, 'CLD02.GAF': 8}
def retime_cloud(g, factor):
    """Stretch every track and its timestamps together, including the dome's
    rotation keys. Shared key lists only need to be moved once."""
    b = bytearray(g)
    table, = struct.unpack_from('>I', b, 4)
    slots, = struct.unpack_from('>H', b, 10)
    keys = set()
    for slot in range(slots):
        _, start, count = struct.unpack_from('>IIH', b, table + 12 * slot)
        for i in range(count):
            at = start + 108 * i
            duration, points, n = struct.unpack_from('>fIH', b, at)
            struct.pack_into('>f', b, at, duration * factor)
            keys.update(points + 12 * j for j in range(n))
    for at in keys:
        frame, = struct.unpack_from('>f', b, at)
        struct.pack_into('>f', b, at, frame * factor)
    return bytes(b)
def converted(root, pack, name):
    """a model or motion of a GB3 stage as Grand Adventure needs it"""
    k = root, pack, name
    if k not in _done:
        while len(_done) > 120: _done.pop(next(iter(_done)))
        F = Files(pack, root); d = F.read(MADE[name] if name in MADE else name)
        if name in MARKS: _done[k] = badge(model(d), MARKS[name])
        elif name in POOL: _done[k] = pool(model(d), POOL[name])
        elif F.code == 'JYY' and name == 'SEA01.GMF': _done[k] = separate_sea(model(d))
        elif name in BURST: _done[k] = burst(model(d))
        elif d[:4] == b'\x03\x40\x31\x46': _done[k] = model(d)
        else:
            _done[k] = motion(d)
            if F.code == 'SKY' and name in CLOUD_TIMING:
                _done[k] = retime_cloud(_done[k], CLOUD_TIMING[name])
            whose = next((x['gmf'] for x in parse(F.script())[1] if x['gaf'] == name.upper() and x['gmf'] in F.at), None)
            if whose: _done[k] = named(_done[k], model(F.read(whose)))
    return _done[k]
MARKS = {'BLM_MARK0.GMF': 0, 'BLM_MARK1.GMF': 1}
POOL = {'JYY_POOL.GMF': 'water', 'JYY_GLINT.GMF': 'glints'}
BURST = {'SKY_BURST%d.GAF' % i: 'SKY_EFC0%dB.GMF' % i for i in range(3)}
MADE = {**{n: 'SUN00.GMF' for n in MARKS}, **{n: 'SEA01.GMF' for n in POOL}, **BURST}
def badge(g, which):
    import gb3model
    b = bytearray(g); sub = {n: (a, z) for n, a, z in gb3model.subfiles(b)}; at = next(v[0] for n, v in sub.items() if n.endswith('.gpl2')); t = next(v[0] for n, v in sub.items() if n.endswith('.tpl2'))
    n, tab = struct.unpack_from('>II', b, at + 12)
    for i in range(n):
        o = at + struct.unpack_from('>I', b, at + tab + 8 * i)[0]; w, = struct.unpack_from('>I', b, o); off, cnt, f, c = struct.unpack_from('>IHBB', b, o + w); assert 0x30 <= f < 0x40 and c in (3, 6)
        v = np.frombuffer(bytes(b[o + off:o + off + 2 * c * cnt]), '>i2').reshape(-1, c).copy(); k = 2.0 ** (f - 0x30); big = np.abs(v[:, 0]).max()
        x, y = np.where(v[:, 0] < -big / 2, -1.0, 1.0), np.where(v[:, 1] > big / 2, 1.0, -1.0); q = np.stack([x, y, 0 * x - .2], 1) * (i == 0); v[:, :3] = np.round(q * k); b[o + off:o + off + 2 * c * cnt] = v.astype('>i2').tobytes()
        b[o + 0x17] &= ~0x40
    p = open(os.path.join(ga_build.WS, *ROOT.split('/'), 'apf', 'JYY_SND.PAC', 'JYY_EFC.PTCL'), 'rb').read(); base = next(x for x in range(0x1900, 0x1a00, 4) if struct.unpack_from('>2I', p, x) == (11, 0x40))
    e = base + struct.unpack_from('>I', p, base + 4 + 4 * 8)[0]; num, fmt, _, tw, th = struct.unpack_from('>5I', p, e); assert (num, fmt, tw, th) == (2, 5, 64, 64); src = base + struct.unpack_from('>I', p, e + 24 + 4 * which)[0]
    ih, = struct.unpack_from('>I', b, t + struct.unpack_from('>I', b, t + 8)[0]); h, w, fmt, dp = struct.unpack_from('>HHII', b, t + ih); assert (h, w, fmt) == (64, 64, 5)
    v = np.frombuffer(p, '>u2', 4096, src).astype(int)
    if not which:
        o = (v & 0x8000) != 0; r, g3, bl = (np.where(o, (v >> a & 31) * 255 // 31, (v >> e4 & 15) * 17) for a, e4 in ((10, 8), (5, 4), (0, 0))); m = np.maximum(np.maximum(r, g3), bl); k = np.maximum(m, 1)
        v = np.clip(np.round(m / 255 * 7), 0, 7).astype(int) << 12 | (r * 15 // k) << 8 | (g3 * 15 // k) << 4 | (bl * 15 // k)
    b[t + dp:t + dp + 8192] = v.astype('>u2').tobytes(); return bytes(b)
def separate_sea(g):
    """Keep both animated sea layers, with enough depth separation for distant cameras."""
    import gb3model
    b = bytearray(g)
    start = next(a for n, a, _ in gb3model.subfiles(b) if n.endswith('.gpl2'))
    table = start + struct.unpack_from('>I', b, start + 16)[0]
    mesh = start + struct.unpack_from('>I', b, table)[0]
    vertices = mesh + struct.unpack_from('>I', b, mesh)[0]
    offset, count, fmt, axes = struct.unpack_from('>IHBB', b, vertices)
    assert (fmt, axes) == (0x38, 3)
    for i in range(count):
        y = vertices + offset + 6 * i + 2
        struct.pack_into('>h', b, y, struct.unpack_from('>h', b, y)[0] - 20)
    return bytes(b)
POOL_X, POOL_Z = (-7.17, -5.05, -3.4, -1.7, 0.0, 1.43, 2.9, 4.3, 5.5, 6.7, 7.93), (-7.17, -5.8, -4.3, -2.9, -1.43, 0.0, 1.43, 2.9, 4.3, 5.8, 7.2, 8.52)
POOL_Y = -.75
SOLID = (32.5 / 64, 6.5 / 64)
BED_Y = -1.9
SEA_TINT, SEA_BODY = (40, 170, 188), 255
def pool(g, what):
    """Use the sea's texture for the pool glints and a solid tint below the bed."""
    import gb3model, ga_model
    b = bytes(g); L = [m for x in ga_model.load_gmf(b).values() if isinstance(x, ga_model.SubModel) for m in x.meshes]; new = []
    for n, m in enumerate(L):
        P, U = m['pos'].astype(float), m['uv'].astype(float); J = []
        for a, c in zip(P, U):
            E = (a[1:] - a[0])[:, [0, 2]]; det = E[0, 0] * E[1, 1] - E[0, 1] * E[1, 0]
            if abs(det) > .5: D = c[1:] - c[0]; J.append((np.array([[E[1, 1], -E[0, 1]], [-E[1, 0], E[0, 0]]]) @ D / det, a[0], c[0]))
        A = np.round(np.median(np.array([j[0] for j in J]), 0), 4); off = np.array([(c - a[[0, 2]] @ A) % 1 for d, a, c in J if np.abs(d - A).max() < .004]); base = np.round(np.median(off, 0), 3)
        y = BED_Y if what == 'water' else POOL_Y - .03
        V = [(x, y, z, 1) for z in POOL_Z for x in POOL_X]; w = len(POOL_X); T = []
        for j in range(len(POOL_Z) - 1):
            for i in range(w - 1): k = j * w + i; T += [(k, k + w, k + 1), (k + 1, k + w, k + w + 1)]
        for i, x in enumerate(POOL_X):
            if x < 0 or x > 4.3: V[-w + i] = (x, y, 8.8125, 1)
        for j in range(len(POOL_Z)):
            edge = (j + 1) * w - 1
            V[edge] = (7.92578125, y, V[edge][2], 1)
        uv = [np.array([x, z]) @ A + base for x, _, z, _ in V]; mid = np.floor(np.mean(uv, 0)); uv = [u - mid for u in uv]
        if n: T = T[:1]; V = [(x, y - 3, z, 0) for x, y, z, _ in V]
        if what == 'water': uv = [np.array(SOLID)] * len(V)
        new.append((V, [t[::-1] for t in T], uv))
    return _flat(b, new, what == 'water')
def _flat(b, M, plain):
    """a converted model of flat see-through meshes -> the same with other triangles: M = [(corners x y z how much 0..1, triangles, uv)]. plain: one colour, no
    picture, laid over what is behind it; else the picture's light is added to it"""
    import gb3model
    at, sz = next((a, z) for n, a, z in gb3model.subfiles(bytearray(b)) if n.endswith('.gpl2')); g = b[at:at + sz]; nt, n, tab = struct.unpack_from('>3I', g, 8); assert n == len(M)
    E = [struct.unpack_from('>2I', g, tab + 8 * i) for i in range(n)]; picture = g[E[0][0]:]; k, = struct.unpack_from('>I', picture, struct.unpack_from('>I', picture, 8)[0] + 8); picture = picture[k:k + 32].split(b'\0')[0] + b'\0'
    out = bytearray(g[:tab + 8 * n]); pad = lambda x, m: x + bytes(-len(x) % m)
    for i, (V, T, uv) in enumerate(M):
        out = bytearray(pad(out, 32)); o = len(out); q = lambda v, f: max(-32768, min(32767, int(np.round(v * 2.0 ** f))))
        P = pad(b''.join(struct.pack('>3h', *(q(x, 8) for x in v[:3])) for v in V), 4); UV = pad(b''.join(struct.pack('>2h', *(q(x, 12) for x in u)) for u in uv), 4)
        C = b''.join(bytes((SEA_TINT[0] // 2, SEA_TINT[1] // 2, SEA_TINT[2] // 2, int(SEA_BODY * a)) if plain else (112, 112, 112, int(255 * a))) for a in (0, 1)); assert len(V) < 256
        p = 0x18; c = p + 8 + len(P); u = c + 8 + len(C); s = u + 16 + len(UV); d = s + len(pad(picture, 4))
        body = struct.pack('>5I', p, c, u, 0, d) + bytes((1, 1)) + struct.pack('>H', 0x0824 if plain else 0x0864)
        body += struct.pack('>IHBB', p + 8, len(V), 0x38, 3) + P + struct.pack('>IHBB', c + 8, 2, 0x50, 4) + C + struct.pack('>IHBBII', u + 16, len(uv), 0x3c, 2, s, 0) + UV + pad(picture, 4)
        dl = b'\x90' + struct.pack('>H', 3 * len(T)) + b''.join(bytes((v, int(V[v][3]), v)) for t in T for v in t); dl = pad(dl, 32); go = d + 12 + 48; go += -(o + go) % 32
        body += struct.pack('>IIHH', go, d + 12, 3, 0) + struct.pack('>12I', 0x01000000, 0x11110000, 0, 0, 0x03000000, 1, 0, 0, 0x02000000, 0x888, go, len(dl)); body += bytes(go - len(body)) + dl
        struct.pack_into('>I', out, tab + 8 * i, o); out += body
    for i, (_, name) in enumerate(E): struct.pack_into('>I', out, tab + 8 * i + 4, len(out)); out += g[name:name + 64].split(b'\0')[0] + b'\0'
    out = bytearray(pad(out, 32)); struct.pack_into('>I', out, 8, len(out)); out += g[nt:nt + struct.unpack_from('>I', g, 4)[0]]; out = pad(out, 32)
    new = bytearray(b[:at]) + out + b[at + sz:]; struct.pack_into('>I', new, at - 0x20, len(out))
    if plain:
        t = next(a for x, a, _ in gb3model.subfiles(new) if x.endswith('.tpl2')); ih, = struct.unpack_from('>I', new, t + struct.unpack_from('>I', new, t + 8)[0]); h, w, f, dp = struct.unpack_from('>HHII', new, t + ih); assert f == 5; new[t + dp:t + dp + 2 * h * w] = b'\xff' * (2 * h * w)
    return bytes(new)
def burst(g, frames=56):
    """a motion in which a model's pieces (its meshes) fly from its middle, fall, bounce once or twice and lie still. Grand Battle! 3 works that out while it runs"""
    import ga_model
    b = bytes(g); L = [m for x in ga_model.load_gmf(b).values() if isinstance(x, ga_model.SubModel) for m in x.meshes]; at = next(a for n, a, _ in ga_model.subfiles(b) if n.endswith('.act2')); W, _ = ga_model.nodes(b, at); names = ga_model.nodes.names
    low = min(float(m['pos'][..., 1].min()) for m in L); keys, vals, tr = b'', b'', b''; n = frames // 2 + 1; head = 0x24 + 108 * len(L); vat = head + 12 * n * len(L); tan = vat + 12 * n * len(L); q = lambda v: max(-32768, min(32767, int(np.round(v * 1024))))
    for i, m in enumerate(L):
        t0 = W[names.index(m['name'])][:3, 3]; c = m['pos'].reshape(-1, 3).astype(float).mean(0); r = c - t0; size = float(np.abs(m['pos'].reshape(-1, 3) - c).max()); flat = np.hypot(c[0], c[2]); a = i * 2.4 if flat < .05 else 0.0
        d = np.array([np.cos(a), 0, np.sin(a)]) if flat < .05 else np.array([c[0], 0, c[2]]) / flat; v = d * (.055 + .012 * (i % 3)); v[1] = .11 + .03 * ((i * 2) % 3); s = np.array([.09, .05, -.07]) * (1 if i % 2 else -1); p, w = c.copy(), np.zeros(3)
        for f in range(frames + 1):
            if f % 2 == 0:
                C, S = np.cos(w), np.sin(w); R = np.array([[C[2], -S[2], 0], [S[2], C[2], 0], [0, 0, 1]]) @ np.array([[C[1], 0, S[1]], [0, 1, 0], [-S[1], 0, C[1]]]) @ np.array([[1, 0, 0], [0, C[0], -S[0]], [0, S[0], C[0]]])
                keys += struct.pack('>fII', f, vat + len(vals), tan); vals += struct.pack('>6h', *(q(x) for x in p - R @ r), *(q(x) for x in w))
            v[1] -= .012; p = p + v; w = w + s
            if p[1] < low + .3 * size and v[1] < 0: p[1] = low + .3 * size; v = v * (.55, -.3, .55); s = s * .45
        tr += struct.pack('>fIHHIIIIII', frames, head + 12 * n * i, n, i, 0xffff0000, 0x3a, 5, 0x22, 1, 0) + m['name'].encode().ljust(32, b'\0')[:32] + bytes(40)
    name = tan + 24; return struct.pack('>4sIIHH2I', b'\x02\x40\x31\x46', 0x18, 1, len(L), len(L) * n, 0, 0) + struct.pack('>IIHH', name, 0x24, len(L), 0) + tr + keys + vals + bytes(24) + b'burst\0\0\0'
def _kind(moves):
    """a type record (208 bytes) for something that just stands there; ga_objects.add_types fills in type, model and motion"""
    r = bytearray(208); struct.pack_into('>2I', r, 0x14, PLAIN if moves else 0, 1); r[0x20:0x50] = b'\xff' * 0x30; r[0x68:0x6c] = b'\xff' * 4; return bytes(r)
FLAGS = {'moves': (0x4000000, 0x40), 'stands': (0x2000000, 0x40), 'hides': (0, 0x40), 'shadows': (0x2000000, 0x80000050)}
def _record(how):
    """a layout record that only places something"""
    r = bytearray(ga_stage.REC); struct.pack_into('>4I', r, 0, 0, 2, *FLAGS[how]); r[0x38:0x3c] = b'\xff' * 4; r[0x50:0x64] = b'\xff' * 20; r[0x66:0x68] = b'\xff' * 2
    struct.pack_into('>5f', r, 0xc4, -.4, 0, -.4, .4, .8); struct.pack_into('>f', r, 0xd8, .4); return bytes(r)
STARTS = {'JYY': ((-3, 1), (-3, -2)), 'DRM': ((-2.6, 1.4), (2.6, 1.4)), 'ARB': ((-5.7, -1.1), (5.7, -1.1)), 'SKY': ((-3.5, 2), (4, 3.9)),
          'MXM': ((0, -1.5), (0, -5.3)), 'FSM': ((0, 5.8), (.4, 0)), 'MRJ': ((-2.2, -1.5), (2.2, -1.5)), 'PRC': ((-1.5, 3), (1.5, 3))}
TURNS = {'JYY': (3.1415, 0.0), 'SKY': (1.309, -1.815)}
LANDS = {'JYY': ((-6.3, 5.5, 2.391), (5.7, 3.5, -2.321), (7.3, -.9, -1.676)), 'DRM': ((7, 7, -2.356), (7, -7, -.785), (-7, 7, 2.356), (-7, -7, .785)),
         'ARB': ((-6.3, -2, 1.484), (-4.5, 3.5, 1.99), (6.9, 3.6, -2.88), (8, -4, -.681)), 'FSM': ((-5.9, -.1, 1.763), (-3.1, 2.4, 2.321), (-.1, 5.4, 3.1415)),
         'MXM': ((8.019, -4.187, -1.571), (-8.019, -4.187, 1.571), (5.957, 4.065, -1.571), (-5.957, 4.065, 1.571))}
def intros(base, root=ROOT):
    """[x, y, z, 0, turn, 0] of fighter 1, then of 2, for their opening scenes: Grand Battle! 3 plays them on its own start places (2027-01-01)"""
    F = Files(base, root); out = []
    fl = [q for q, k, s, _ in polygons(F.collision()) if k == 1 and s not in ga_collision.WATER]
    for (x, z), t in zip(STARTS[F.code], TURNS[F.code]):
        y = [float(ga_collision._height(q, np.array(float(x)), np.array(float(z)))) for q in fl]; out += [float(x), max(v for v in y if v == v and v < 3), float(z), 0.0, t, 0.0]
    return out
def starts(code, floor, apart=6.0, look=np.pi, turn=np.radians(10)):
    """[(x, y, z)] of fighters 1 and 2: GB3's own places, moved along their line to the 6 m Grand Adventure's stages have, unless the ground there is
    another height. look: the host's first camera direction (0x80301ae8 + 44 * stage, +4). When the fight begins the camera goes beside the line, to the
    side nearer to that; so fighter 1 gets the place that is on the left from there, and a line pointing at the camera (both sides as near) is turned
    a little towards the side from which GB3's fighter 1 is on the left: on Jaya the open one, not the hotel wall"""
    p, q = (np.array(x, float) for x in STARTS[code]); m, d = (p + q) / 2, q - p; own = [floor(*x) for x in (p, q)]
    if None in own: raise ValueError('no ground where the fighters start')
    side = np.arctan2(-d[1], d[0]); off = (look - side + np.pi) % (2 * np.pi) - np.pi
    if abs(off) > np.pi / 2 + turn: side += np.pi
    elif abs(off) > np.pi / 2 - turn: side += np.copysign(turn, off)
    u = np.array([np.cos(side), -np.sin(side)])
    for h in (apart / 2, np.linalg.norm(d) / 2):
        P = [m - u * h, m + u * h]; y = [floor(*x) for x in P]
        if None not in y and max(min(abs(a - b) for b in own) for a in y) <= .15: break
    else: raise ValueError('no level ground where the fighters start')
    return [(float(x[0]), h, float(x[1])) for x, h in zip(P, y)]
LATE = 0x1000
LAYERS = {'JYY': (('JYY_POOL.GMF', None), ('JYY_GLINT.GMF', 'SEA01.GAF'))}
WATER_Y = {'JYY': -.75}
WATER_AT = 0x128
SHALLOW = 1
NO_PLACEMENT = {'JYY': (0x1000, 0x1011), 'SKY': (0x1011,)}
def without_placements(R, kinds):
    """Reweight list 0 in each odds set, leaving both container loot lists intact."""
    R = bytearray(R)
    count, = struct.unpack_from('>H', R, 0x142)
    for index in range(count):
        start = 0x160 + 0x100 * index
        size, = struct.unpack_from('>H', R, start + 2)
        entries = start + 0x60
        items = [struct.unpack_from('>If', R, entries + 8 * i) for i in range(size)]
        kept = [(kind, weight) for kind, weight in items if kind not in kinds]
        if len(kept) == size or not kept:
            continue
        scale = sum(w for _, w in items) / sum(w for _, w in kept)
        struct.pack_into('>H', R, start + 2, len(kept))
        R[entries:entries + 8 * size] = bytes(8 * size)
        for i, (kind, weight) in enumerate(kept):
            struct.pack_into('>If', R, entries + 8 * i, kind, weight * scale)
    return bytes(R)
def onto(base, R, hit, root=ROOT):
    """a GB3 stage in the place of a GA one: (layout file, collision file) to swap in. R, hit: that stage's own OBJ_REG and _HIT.HSD.
    Its objects are left out, the GB3 ones come as objects of another stage (ga_objects.py), so the stage editor can go on from there"""
    import ga_model, ga_objects, ga_places
    F = Files(base, root); S = parse(F.script())[0]; O = objects(F); E = {}; made = {}; met = {}; n = ga_objects.count(R); P = polygons(F.collision())
    if F.code in WATER_Y: P = [(q, k, SHALLOW if k == 1 and f not in ga_collision.WATER and q[:, 1].mean() < WATER_Y[F.code] else f, w) for q, k, f, w in P]
    P = [p for p in P if p[1] != 1 or p[0][:, 1].mean() < 12]
    for k in range(n): x = ga_stage.records(R)[k]; E[k] = tuple(x[1]), tuple(x[2]), ga_objects.OFF
    for o in O:
        w = o.gmf, o.gaf
        if w not in met:
            try: sm = [x for x in ga_model.load_gmf(model(F.read(o.gmf))).values() if isinstance(x, ga_model.SubModel) and x.meshes]
            except Exception: sm = []
            see = wall(F.code, sm) if sm and not o.gaf else None
            met[w] = dict(root=root, pack=F.at[o.gmf][0], gmf=o.gmf, gaf=o.gaf, rec=len(met), name=o.key, record=_record('moves' if o.gaf else 'shadows' if o.shadow else 'hides' if see else 'stands').hex(), kind=_kind(o.gaf).hex(), solid=[], **({'wall': see} if see else {}), **({'hit': HIT[F.code][o.gmf]} if o.gmf in HIT.get(F.code, ()) else {})) if sm else None
        if met[w]: c = len(made); made[c] = dict(met[w]); E['copy', c] = o.state()
    for gmf, gaf, times in EXTRA.get(F.code, ()):
        x = dict(root=root, pack=F.at[MADE.get(gmf, gmf)][0], gmf=gmf, gaf=gaf, rec=len(met), name=gmf[:-4].lower(), record=_record('moves').hex(), kind=_kind(gaf).hex(), solid=[]); met[gmf, gaf] = x
        for _ in range(times): c = len(made); made[c] = dict(x); E['copy', c] = ((0.0, -60.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0))
    for gmf, gaf in LAYERS.get(F.code, ()):
        r = bytearray(_record('moves' if gaf else 'stands')); struct.pack_into('>I', r, 8, struct.unpack_from('>I', r, 8)[0] | (LATE if gaf else 0)); c = len(made)
        made[c] = dict(root=root, pack=F.at[MADE[gmf]][0], gmf=gmf, gaf=gaf, rec=len(met), name=gmf[:-4].lower(), record=bytes(r).hex(), kind=_kind(gaf).hex(), solid=[]); met[gmf, gaf] = made[c]; E['copy', c] = ((0.0,) * 3, (0.0,) * 3, (1.0,) * 3)
    ground = next(c for c in made if made[c]['gmf'].startswith('FLR')) if any(m['gmf'].startswith('FLR') for m in made.values()) else 0
    M = ga_stage.matrix(*np.array(E['copy', ground], np.float32).astype(float)); W = np.linalg.inv(M)
    c = S['bgcolor'][0]['c'] if 'bgcolor' in S else ('0',) * 3; c = bytes(max(0, min(255, int(_num(x)))) for x in c[:3]) + b'\xff' * 5
    made[ground] = dict(made[ground], alone=True, head={'0': c.hex(), '16': '%08x' % min(3, int(_num(S['objmax'][0]['n'][0])) if 'objmax' in S else 3)}, solid=[[[[round(float(v), 5) for v in p] for p in q @ W[:3, :3].T + W[:3, 3]], k, s] for q, k, s, _ in P])
    if F.code in WATER_Y: made[ground]['head'][str(WATER_AT)] = struct.pack('>f', WATER_Y[F.code]).hex()
    fl = [q for q, k, s, _ in P if k == 1 and s not in ga_collision.WATER]

    def floor(x, z):
        y = [float(ga_collision._height(q, np.array(float(x)), np.array(float(z)))) for q in fl]; y = [v for v in y if v == v and v < 3]; return max(y) if y else None
    L = [[_num(v) for v in a['txyz'][:3]] for w in ('objposs', 'objpos') for a in S.get(w, ())][:ga_places.ITEMS]
    L = [(x, y if floor(x, z) is None else floor(x, z), z) for x, y, z in L]
    for i in range(ga_places.ITEMS): E['item', i] = (tuple(L[i]), (0.0,) * 3, ga_places.ON) if i < len(L) else ((0.0,) * 3, (0.0,) * 3, ga_places.OFF)
    a, b = starts(F.code, floor)
    for i, (p, q) in enumerate(((a, b), (b, a))): E['start', i] = (tuple(map(float, p)), (0.0, float(np.clip(np.arctan2(q[0] - p[0], q[2] - p[2]), -3.1415, 3.1415)), 0.0), ga_places.ON)
    lands = [((x, floor(x, z), z), t) for x, z, t in LANDS.get(F.code, ())] or [(E['start', i][0], E['start', i][1][1]) for i in (0, 1)]
    if any(p[1] is None for p, _ in lands): raise ValueError('no ground where fallen fighters land')
    lands = [x for x in lands for _ in (0, 1)]
    for i in range(ga_places.BACK): E['land', i] = (tuple(map(float, lands[i][0])), (0.0, lands[i][1], 0.0), ga_places.ON) if i < len(lands) else ((0.0,) * 3, (0.0,) * 3, ga_places.OFF)
    new = without_placements(R, NO_PLACEMENT.get(F.code, ()))
    for at in range(0x160, ga_stage.HEAD - 0x100, 0x100):
        if new[at:at + 0x100] != R[at:at + 0x100]: made[ground]['head'][str(at)] = new[at:at + 0x100].hex()
    return ga_objects.write(R, E, made), collision([(np.array(q) @ M[:3, :3].T + M[:3, 3], k, s) for q, k, s in made[ground]['solid']], hit)
