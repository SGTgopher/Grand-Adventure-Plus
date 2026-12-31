import struct, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
MAXDB = 8.0; KNEE = 24000

def adpcm(data, coef, n):
    out = []; h1 = h2 = 0
    for f in range(0, len(data) - 7, 8):
        ps = data[f]; c1, c2 = coef[2 * ((ps >> 4) & 7)], coef[2 * ((ps >> 4) & 7) + 1]; sc = 1 << (ps & 15)
        for i in range(14):
            v = data[f + 1 + i // 2]; v = (v >> 4) if i % 2 == 0 else (v & 15); v -= 16 if v >= 8 else 0
            v = (((sc * v) << 11) + 1024 + c1 * h1 + c2 * h2) >> 11; v = -32768 if v < -32768 else 32767 if v > 32767 else v
            out.append(v); h2, h1 = h1, v
            if len(out) >= n: return out
    return out

def encode(pcm, coef, first_ps=None):
    out = bytearray(); h1 = h2 = 0
    for f in range(0, len(pcm), 14):
        x = list(pcm[f:f + 14]); x += [0] * (14 - len(x)); best = None
        for p in (range(8) if f or first_ps is None else (first_ps >> 4,)):
            c1, c2 = coef[2 * p], coef[2 * p + 1]
            r = max(abs(x[i] - ((c1 * (x[i - 1] if i else h1) + c2 * (x[i - 2] if i > 1 else (h1 if i == 1 else h2)) + 1024) >> 11)) for i in range(14))
            s0 = 0
            while s0 < 12 and (1 << s0) * 7 < r: s0 += 1
            for s in (range(max(0, s0 - 1), min(12, s0 + 1) + 1) if f or first_ps is None else (first_ps & 15,)):
                sc = 1 << s; a1, a2 = h1, h2; err = 0; nb = []
                for i in range(14):
                    pr = (1024 + c1 * a1 + c2 * a2) >> 11
                    n = int(round((x[i] - pr) / sc)); n = -8 if n < -8 else 7 if n > 7 else n
                    v = sc * n + pr; v = -32768 if v < -32768 else 32767 if v > 32767 else v
                    err += (x[i] - v) ** 2; nb.append(n); a2, a1 = a1, v
                    if best is not None and err >= best[0]: break
                else:
                    if best is None or err < best[0]: best = (err, p, s, nb, a1, a2)
        _, p, s, nb, h1, h2 = best
        out.append((p << 4) | s)
        for i in range(0, 14, 2): out.append(((nb[i] & 15) << 4) | (nb[i + 1] & 15))
    return bytes(out)

def louder(pcm, db):
    g = 10 ** (db / 20.0); top = 32767 - KNEE; out = []
    for v in pcm:
        y = v * g; a = abs(y)
        if a > KNEE: a = KNEE + top * math.tanh((a - KNEE) / top); y = a if y > 0 else -a
        out.append(int(round(y)))
    return out

def level(x):
    fr = [x[i:i + 480] for i in range(0, len(x), 480)]
    e = [sum(v * v for v in f) / len(f) for f in fr if f]; a = [q for q in e if q > 327.68 ** 2]
    return 10 * math.log10(sum(a) / len(a) / 32768 ** 2) if a else None

def coefs(s): return struct.unpack('>16h', s['coef'][8:40])
def voice(s): return s['rate'] == 48000 and s['flag'] == 0x3c00 and s['ns'] > 0

def boost(pre_bank, en_bank, samples):
    """samples: bankalign.samples (bank parser of the project, shipped with the patcher as bankalign.py)"""
    pk = bytearray(pre_bank)
    hd, _, st, cur, m = samples(bytes(pk)); _, _, _, en, _ = samples(en_bank)
    endata = {s['data'] for s in en}
    jp = [s for s in cur if voice(s) and s['data'] not in endata]
    lv = lambda L: [l for l in (level(adpcm(s['data'], coefs(s), s['ns'])) for s in L) if l is not None]
    le, lj = lv([s for s in en if voice(s)]), lv(jp)
    db = max(0.0, min(MAXDB, sum(le) / len(le) - sum(lj) / len(lj)))
    X, sz, _ = m['BD']; bd0 = 0x1000 + X * 0x800 + 0x20; done = set()
    for s in jp:
        if s['off'] in done: continue
        done.add(s['off'])
        src = adpcm(s['data'], coefs(s), s['ns'])
        new = encode(louder(src, db), coefs(s), first_ps=s['data'][0])[:len(s['data'])]
        assert new[0] == s['data'][0] == s['coef'][2]
        pk[bd0 + s['off']:bd0 + s['off'] + len(new)] = new
    return bytes(pk), db
