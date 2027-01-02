"""additions.py: what a release adds to the game its patcher makes, as a layer on an installed 1.0 (library.install does it last, one step for each game).

additions\\index.json   for each installed game (two_jp ...): what it has to be before, how the new files are put together, what they have to be after
additions\\*.gad        the files themselves as differences to the player's own (adddelta.py); no game data

A new file is a list of stretches: of the installed file, of a disc, or of the new packs; only the packs are written (installed\\files\\added_*.bin), the rest stays
where it is.  Everything is compared with its fingerprint before it counts as installed.
Where the differences start from: 'B' = the installed 1.0 archive, 'J' = Grand Battle! Rush, 'G' = Grand Battle! 3, each as PACK|FILE; '|model' and '|moves|NAME' are
Hina's files turned into Grand Adventure's units first (gb3units.py); '|drawing|...' and '|poster' are pictures drawn from the player's files below."""
import hashlib, json, os, struct, sys, zlib
import adddelta, gamesetup, library, pieces

HERE = gamesetup.HERE
HOME = os.path.join(HERE, 'additions')
ARCHIVE = {'B': 'oga2.apf', 'J': 'oga.apf', 'G': 'og3.apf'}
DISC = {'J': 'jp', 'G': 'gb3'}


def notes():
    try:
        with open(os.path.join(HOME, 'index.json'), encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError): return {}


def number(): return notes().get('number', '')
def needs(key): return [DISC[x] for x in notes().get('games', {}).get(key, {}).get('discs', '')]


class Window:
    """a stretch of a file as a file of its own, or a list of pieces of several"""
    def __init__(s, runs): s.runs, s.at = [], 0; s.files = {}; s.size = 0; [s._add(*r) for r in runs]
    def _add(s, path, start, n): s.runs.append((s.size, n, path, start)); s.size += n
    def read_at(s, at, n):
        out = []
        for a, size, path, start in s.runs:
            if a < at + n and at < a + size:
                b, e = max(a, at), min(a + size, at + n); f = s.files.get(path) or s.files.setdefault(path, open(path, 'rb')); f.seek(start + b - a); out.append(f.read(e - b))
        out = b''.join(out)
        if len(out) != n: raise ValueError('a file is incomplete')
        return out
    def seek(s, at, how=0): s.at = at if how == 0 else s.at + at if how == 1 else s.size + at; return s.at
    def read(s, n=-1): n = s.size - s.at if n < 0 else min(n, s.size - s.at); b = s.read_at(s.at, n); s.at += n; return b
    def close(s): [f.close() for f in s.files.values()]; s.files = {}


class Sources:
    """the player's own files the differences start from; what was unpacked is kept for a moment"""
    def __init__(s, base, discs):
        """base: Window of the installed archive, or a file; discs: {'jp': path, 'gb3': path}"""
        s.open = {'B': base}; s.discs, s.dirs, s.kept, s.size = discs, {}, {}, 0
    def archive(s, k):
        if k not in s.open:
            path = s.discs[DISC[k]]; at, n = next(v for name, v in library.read_disc(path)['files'].items() if name.lower() == ARCHIVE[k]); s.open[k] = Window([(path, at, n)])
        return s.open[k]
    def lines(s):
        if 'F' not in s.open: path = s.discs['gb3']; s.open['F'] = Window([(path, *library.read_disc(path)['files']['game.afs'])])
        return s.open['F']
    def pack(s, k, name):
        import smkmodel, kijstub
        from dolread import Dol, side_table
        if (k, name) in s.dirs: return s.archive(k).read_at(*s.dirs[k, name])
        if name.islower():                                       # the installed game keeps the added packs in a table of main.dol
            if 'side' not in s.dirs:
                D = Dol(s.dol); s.dirs['side'] = {h: (o, z) for h, o, z in side_table(D, D.btarget(0x80252f98))[1]}
            at = s.dirs['side'][kijstub.hsh(name)]
        else:
            if (k, 'dir') not in s.dirs:                          # each game's archive has a list of another length
                h = s.archive(k).read_at(0, 0x20000); i = h.find(b'\0\3\x12\0', 0x800); n = struct.unpack_from('<I', h, i + 8)[0]; s.dirs[k, 'dir'] = smkmodel._dir(h, i)[1], (i + 0x20 + n + 0x7ff) // 0x800 * 0x800 if k != 'B' else 0x5800
            d, first = s.dirs[k, 'dir']; w = name.encode() + b'\0'; i = d.find(w)
            while i >= 0 and (i % 4 or i < 8): i = d.find(w, i + 1)
            if i < 0: raise KeyError(name)
            at, n = struct.unpack_from('>II', d, i - 8); at = first + at * 0x800, n
        s.dirs[k, name] = at; return s.archive(k).read_at(*at)
    def members(s, k, name):
        """{file: bytes} of a pack, unpacked"""
        key = k, name, 'all'
        if key not in s.kept:
            import texlayer
            b = s.pack(k, name); R = texlayer.records(b); out = {}
            if R:
                for i, x, size, nm, packed in R[6]: o = R[3] + x * R[2]; out[nm] = texlayer.unpack(b[o:]) if packed else bytes(b[o:o + size])
            s.keep(key, out, sum(map(len, out.values())))
        return s.kept[key]
    def keep(s, key, value, n):
        if s.size > 96 << 20: s.kept.clear(); s.size = 0
        s.kept[key] = value; s.size += n
    def get(s, spec):
        """'B|LUF_E_1P_A.PAC|LUF_1P.GMF', 'G|HNA_1P_A.PAC|HNA_1P_BASE.GMF|model', 'B|LUF_1P_A.PAC|' = the pack as it lies there, 'dol', 'dol0'"""
        if spec in ('dol', 'dol0', 'banner'): return getattr(s, spec)
        p = spec.split('|')
        if p[0] == 'F': return s.lines().read_at(int(p[1]), int(p[2]))                    # Grand Battle! 3's voice lines, game.afs
        if len(p) == 3: return s.members(p[0], p[1])[p[2]] if p[2] else s.pack(p[0], p[1])
        if spec not in s.kept:
            if p[3] == 'poster': made = poster(s.members(p[0], p[1])[p[2]], *(s.members('B', 'SFX_A_0.PAC')[f'STG_SFX{c}.TPL'] for c in ('TSG', 'KUI'))); s.keep(spec, made, len(made)); return made
            if p[3] == 'drawing':
                made = drawing(s.members(p[0], p[1])[p[2]], *map(int, p[4:7]), *map(float, p[7:11]), int(p[11]), p[12]); s.keep(spec, made, len(made)); return made
            import contextlib, io, gb3units
            with contextlib.redirect_stdout(io.StringIO()):
                raw = s.members(p[0], p[1])[p[2]]
                made = gb3units.convert_gmf(raw) if p[3] == 'model' else gb3units.convert_gaf(raw, p[4].encode())
            s.keep(spec, made, len(made))
        return s.kept[spec]
    def close(s): [x.close() for x in s.open.values()]


def drawing(raw, first, w, h, x0, y0, step, high, flip, palette):
    """a big drawing of Grand Battle! 3 (4 x 4 tiles of 256 x 448, CMPR) at another size, in the colours of a given palette (RGB5A3): 8-bit picture data as it lies in a TPL"""
    import base64
    import fsmlib
    at = [t['dp'] for t in fsmlib.tpl_parse(raw)[first:first + 16]]; pal = []; blocks = {}; near = {}
    for v in struct.unpack('>256H', base64.b64decode(palette)):
        if v & 0x8000: pal.append(((v >> 10 & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v & 31) * 255 // 31))
        else: pal.append(((v >> 8 & 15) * 17, (v >> 4 & 15) * 17, (v & 15) * 17) if v >> 12 else (-999, -999, -999))
    def colour(x, y):
        x = min(max(x, 0), 1023); y = min(max(y, 0), 1791); k = (y >> 2) << 8 | x >> 2; b = blocks.get(k)
        if b is None:
            u, v = x & 255, y % 448; o = at[y // 448 * 4 + (x >> 8)] + ((v >> 3) * 32 + (u >> 3)) * 32 + ((v >> 2 & 1) * 2 + (u >> 2 & 1)) * 8; a, c, bits = struct.unpack_from('>2HI', raw, o)
            p, q = [((z >> 11) * 255 // 31, (z >> 5 & 63) * 255 // 63, (z & 31) * 255 // 31) for z in (a, c)]
            m = [tuple((2 * i + j) // 3 for i, j in zip(p, q)), tuple((i + 2 * j) // 3 for i, j in zip(p, q))] if a > c else [tuple((i + j) // 2 for i, j in zip(p, q)), (0, 0, 0)]
            b = blocks[k] = [p, q, *m], bits
        return b[0][b[1] >> (30 - 2 * ((y & 3) * 4 + (x & 3))) & 3]
    n = 3 if step > 2 else 2; out = bytearray((w + 7) // 8 * 8 * ((h + 3) // 4 * 4)); row = (w + 7) // 8 * 32
    for y in range(h):
        ys = [int(y0 + (y + (i + .5) / n) * high) for i in range(n)]
        for x in range(w):
            u = w - 1 - x if flip else x; r = g = b = 0
            for i in range(n):
                X = int(x0 + (u + (i + .5) / n) * step)
                for Y in ys: c = colour(X, Y); r += c[0]; g += c[1]; b += c[2]
            k = (r // (n * n * 4), g // (n * n * 4), b // (n * n * 4)); v = near.get(k)
            if v is None: R, G, B = k[0] * 4 + 2, k[1] * 4 + 2, k[2] * 4 + 2; v = near[k] = min(range(256), key=lambda i: (pal[i][0] - R) ** 2 + (pal[i][1] - G) ** 2 + (pal[i][2] - B) ** 2)
            out[y // 4 * row + x // 8 * 32 + (y & 3) * 8 + (x & 7)] = v
    return bytes(out)


def cmpr(raw, at, w, h):
    """rows of (r, g, b) of a CMPR picture"""
    out = [[None] * w for _ in range(h)]
    for n in range(w * h // 16):
        o = at + n * 8; X = (n >> 2) % (w >> 3) * 8 + (n & 1) * 4; Y = (n >> 2) // (w >> 3) * 8 + (n >> 1 & 1) * 4; a, c, bits = struct.unpack_from('>2HI', raw, o)
        p, q = [((z >> 11) * 255 // 31, (z >> 5 & 63) * 255 // 63, (z & 31) * 255 // 31) for z in (a, c)]
        m = [p, q] + ([tuple((2 * i + j) // 3 for i, j in zip(p, q)), tuple((i + 2 * j) // 3 for i, j in zip(p, q))] if a > c else [tuple((i + j) // 2 for i, j in zip(p, q)), (0, 0, 0)])
        for k in range(16): out[Y + (k >> 2)][X + (k & 3)] = m[bits >> (30 - 2 * k) & 3]
    return out


def cmpr_block(px):
    """16 colours as 8 bytes, the two ends from the darkest and the lightest"""
    lum = lambda c: 299 * c[0] + 587 * c[1] + 114 * c[2]; lo, hi = min(px, key=lum), max(px, key=lum); inset = [(i - j) // 16 for i, j in zip(hi, lo)]
    a, b = [(c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255 for c in ([i - d for i, d in zip(hi, inset)], [i + d for i, d in zip(lo, inset)])]
    a, b = max(a, b), min(a, b)
    if a == b: a, b = (a, b - 1) if b else (1, 0)
    p, q = [((z >> 11) * 255 // 31, (z >> 5 & 63) * 255 // 63, (z & 31) * 255 // 31) for z in (a, b)]; m = [p, q, [(2 * i + j) // 3 for i, j in zip(p, q)], [(i + 2 * j) // 3 for i, j in zip(p, q)]]; bits = 0
    for c in px: bits = bits << 2 | min(range(4), key=lambda k: sum((i - j) ** 2 for i, j in zip(c, m[k])))
    return struct.pack('>2HI', a, b, bits)


def poster(big, tsg, kui):
    """Hina's wanted poster for the pirate ships, drawn from the player's own files: Tashigi's poster as the frame, Grand Battle! 3's drawing of Hina in
    its green ink, the name from letters of Tashigi's and Kuina's.  Whole numbers only: the same bytes on every computer.  Approved by the owner 2027-01-02"""
    import fsmlib
    t, = fsmlib.tpl_parse(tsg); assert (t['w'], t['h'], t['fmt']) == (256, 256, 14); dp = t['dp']; T = cmpr(tsg, dp, 256, 256); K = cmpr(kui, fsmlib.tpl_parse(kui)[0]['dp'], 256, 256); O = [list(r) for r in T]
    lum = lambda c: (299 * c[0] + 587 * c[1] + 114 * c[2]) // 1000
    have = []; by = [[] for _ in range(256)]                     # the ink: what colour Tashigi's poster has at each brightness
    for r in T:
        for c in r: by[lum(c)].append(c)
    for v in range(40, 256, 6):
        k = [c for b in by[max(0, v - 4):v + 5] for c in b]
        if len(k) > 30: have.append((v, [sum(c[i] for c in k) // len(k) for i in range(3)]))
    def ink(v):
        v = min(max(v, have[0][0]), have[-1][0])
        for (a, p), (b, q) in zip(have, have[1:]):
            if v <= b: return tuple((i * (b - v) + j * (v - a)) // (b - a) for i, j in zip(p, q))
    lo, hi = have[0][0], have[-1][0] - 4; x0, y0, w, h = 22, 60, 212, 126; left, top, wide, high = 340, 42, 356, 211
    at = [x['dp'] for x in fsmlib.tpl_parse(big)[:16]]; tiles = {}
    def dot(x, y):
        k = y // 448 * 4 + (x >> 8)
        if k not in tiles: tiles[k] = cmpr(big, at[k], 256, 448)
        return lum(tiles[k][y % 448][x & 255])
    def spans(n, size): return [[(i, min((k + 1) * size, (i + 1) * n) - max(k * size, i * n)) for i in range(k * size // n, -(-(k + 1) * size // n))] for k in range(n)]
    across, down = spans(w, wide), spans(h, high); grey = [[lum(T[4 + y][4 + x]) for x in range(44)] for y in range(46)]; mean = sum(map(sum, grey)) // (44 * 46); fold = lambda i, n: min(i % (2 * n), 2 * n - 1 - i % (2 * n))
    bright = [round(255 * (i / 255) ** .85) for i in range(256)]
    for y in range(h):
        for x in range(w):
            g = bright[sum(dot(left + i, top + j) * m * n for i, m in across[x] for j, n in down[y]) // (wide * high)]
            O[y0 + y][x0 + x] = ink(lo + g * (hi - lo) // 255 + (grey[fold(y, 46)][fold(x, 44)] - mean) * 35 // 100)
    def lay(pic, y0, x0, e):                                    # with soft edges
        h, w = len(pic), len(pic[0]); edge = lambda i, n: min(i + 1, n - i, e)
        for y in range(h):
            for x in range(w): k = edge(y, h) * edge(x, w); O[y0 + y][x0 + x] = tuple((i * (e * e - k) + j * k) // (e * e) for i, j in zip(O[y0 + y][x0 + x], pic[y][x]))
    lay([[T[4 + y][4 + fold(x, 44)] for x in range(158)] for y in range(30)], 195, 52, 3)
    lay([r[127:154] for r in T[196:224]], 196, 85, 2); lay([r[125:188] for r in K[200:228]], 196, 113, 2)
    out = bytearray(tsg)
    for n in range(4096):
        X = (n >> 2) % 32 * 8 + (n & 1) * 4; Y = (n >> 2) // 32 * 8 + (n >> 1 & 1) * 4; px = [O[Y + (k >> 2)][X + (k & 3)] for k in range(16)]
        if px != [T[Y + (k >> 2)][X + (k & 3)] for k in range(16)]: out[dp + n * 8:dp + n * 8 + 8] = cmpr_block(px)
    return bytes(out)


def classic(raw):
    """zlib 1.3 level 9, as the patcher has it: the game's own unpacker does not finish every newer one's (2027-01-01), and the bytes are the same everywhere"""
    import zcodecs
    return zcodecs.classic9(raw)


def rebuild(recipe, blob, sources):
    """a pack from its recipe: stretches [kind, references, place in the blob, size]; kind 0 = as it is, 1 = a packed file (its 32-byte head is in front), + 2 = filled up to 32 bytes"""
    out = []
    for kind, refs, at, n in recipe:
        data = adddelta.apply(blob[at:at + n], [sources.get(r) for r in refs])
        if kind & 1: z = classic(data[32:]); data = data[:4] + struct.pack('<2I', len(data) - 32, len(z)) + data[12:32] + z
        out.append(data + bytes(-len(data) % 32 if kind & 2 else 0))
    return b''.join(out)


def apply(key, discs, say=print):
    """put the additions on an installed 1.0; returns its new entry for library.index()"""
    import features                                             # puts the patcher's modules within reach when the program runs from its source
    N = notes(); G = N['games'][key]; content = library.index(); base = content.get('bases', {}).get(key) or content['games'][key]; root = library.ROOT
    place = os.path.join(root, key, '1.0') if key in content.get('bases', {}) else os.path.join(root, key); read = lambda *n: open(os.path.join(*n), 'rb').read()
    if base['code'] != G['before']['main.dol'][:8] or any(base['files'][n][2] != G['before'][n] for n in ('oga2.apf', 'oga_bgm.afs')): raise ValueError('the installed game is not the 1.0 these additions are for')
    runs = lambda name: [(os.path.join(root, f), at, n) for f, at, n in library.parts(content, *base['files'][name][:2])]
    S = Sources(Window(runs('oga2.apf')), discs); S.dol, S.dol0, S.banner = read(place, 'main.dol'), read(root, 'stock', 'main.dol'), b''.join(pieces.read(root, library.parts(content, *base['files']['opening.bnr'][:2])))
    with open(os.path.join(HOME, 'packs.gad'), 'rb') as f: blob = f.read()
    made, new = {}, {}
    try:
        pool = f'files/added_{N["number"]}_{key}.bin'; at = 0
        with open(os.path.join(root, pool), 'wb') as f:
            for i, n in enumerate(G['packs']):
                P = N['packs'][n]; data = rebuild(P['recipe'], blob, S)
                if hashlib.md5(data).hexdigest() != P['md5']: raise ValueError(f'the added file {P["name"]} came out wrong')
                made[n] = at, len(data); f.write(data + bytes(-len(data) % 2048)); at += len(data) + -len(data) % 2048
                if i % 10 == 9: say(f'  {i + 1} of {len(G["packs"])} files')
            for name, what in G['files'].items():                   # an archive: stretches of the old one ('='), of a disc, of the pool, or new bytes
                out = []
                for kind, *a in what['runs']:
                    if kind == '=': out += [['=', *x] for x in cut(library.parts(content, *base['files'][name][:2]), *a)]
                    elif kind == 'pack': out.append([pool, made[a[0]][0], -(-a[1] // 2048) * 2048])
                    else:
                        data = S.archive('G').read_at(*a) if kind == 'G' else adddelta.apply(blob[a[0]:a[0] + a[1]], [S.get(r) if r != '=' else Window(runs(name)).read_at(0, a[3]) for r in a[2]])
                        f.write(data + bytes(-len(data) % 2048)); out.append([pool, at, len(data)]); at += len(data) + -len(data) % 2048
                out = [x[1:] if x[0] == '=' else x for x in out]; md5 = what['md5']
                new[name] = [f'files/{md5[:8]}_{os.path.basename(name)}', sum(x[2] for x in out), md5], out
        say('  comparing with the release...')
        for name, (entry, out) in new.items():
            if pieces.md5(root, out) != entry[2]: raise ValueError(f'{name} does not match the release, so it was not installed')
        D = G['dol']; dol = adddelta.apply(blob[D[0]:D[0] + D[1]], [S.get(r) for r in D[2]])
        if hashlib.md5(dol).hexdigest() != G['after']['main.dol']: raise ValueError('main.dol does not match the release, so it was not installed')
    finally: S.close()
    keep = os.path.join(root, key, '1.0')                           # the 1.0 program stays: the next release, and Grand Battle! 3's additions, are made from it
    if key not in content.get('bases', {}):
        os.makedirs(keep, exist_ok=True)
        for n in ('main.dol', 'head.bin', 'files.bin'):
            with open(os.path.join(keep, n), 'wb') as f: f.write(read(root, key, n))
    with open(os.path.join(root, key, 'main.dol.new'), 'wb') as f: f.write(dol)
    os.replace(os.path.join(root, key, 'main.dol.new'), os.path.join(root, key, 'main.dol'))
    content.setdefault('bases', {})[key] = base; p = content.setdefault('pieces', {})
    files = dict(base['files'])
    for name, (entry, out) in new.items(): files[name] = entry; p[entry[0]] = out
    entry = dict(base, files=files, code=G['after']['main.dol'][:8], number=N['number'], additions=N['mark']); entry.pop('direct', None); content['games'][key] = entry
    if G.get('extra'):                                               # packs the launcher itself uses (features.py)
        for folder, names in G['extra'].items():
            os.makedirs(os.path.join(root, folder), exist_ok=True)
            for name, n in names.items():
                with open(os.path.join(root, pool), 'rb') as f: f.seek(made[n][0]); data = f.read(made[n][1])
                with open(os.path.join(root, folder, name), 'wb') as f: f.write(data)
    library.save(content); return entry


def cut(runs, at, n):
    """the part [at, at + n) of a list of pieces"""
    out, a = [], 0
    for name, start, size in runs:
        b, e = max(a, at), min(a + size, at + n)
        if b < e: out.append([name, start + b - a, e - b])
        a += size
    return out
