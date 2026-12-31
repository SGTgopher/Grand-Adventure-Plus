import struct, zlib, json, os, math, hashlib, sys
import fsmlib, smkmodel, bankalign, voiceboost, gb3bankedit

HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, 'gb3layer_const.json')))
GB3_ID = 'GOGJB2'; GB3_BASE = 0x5000; AL = 0x800
K = 0.429; SEL_ELL = (108 * K + 68.25, 112 * K + 40.31, 172 * K + 68.25, 156 * K + 40.31)

class Img:
    def __init__(s, w, h, px=None): s.w, s.h = w, h; s.px = px if px is not None else [[0, 0, 0, 0] for _ in range(w * h)]
    def get(s, x, y): return s.px[y * s.w + x]
    def copy(s): return Img(s.w, s.h, [list(p) for p in s.px])

def _5a3(v):
    if v & 0x8000: return [((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, (v & 31) * 255 // 31, 255]
    return [((v >> 8) & 15) * 17, ((v >> 4) & 15) * 17, (v & 15) * 17, ((v >> 12) & 7) * 255 // 7]
def _565(v): return [((v >> 11) & 31) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31, 255]
def _ia8(v): return [v & 255, v & 255, v & 255, v >> 8]

def decode(raw, t):
    """TPL texture -> Img (formats 5 RGB5A3, 9 C8, 8 C4, 14 CMPR, 4 RGB565)"""
    w, h, f, p = t['w'], t['h'], t['fmt'], t['dp']; im = Img(w, h); px = im.px
    def put(x, y, c):
        if x < w and y < h: px[y * w + x] = c
    if f in (8, 9):
        pal = [(_ia8 if t['pf'] == 0 else _565 if t['pf'] == 1 else _5a3)(struct.unpack('>H', raw[t['pd'] + 2 * i:t['pd'] + 2 * i + 2])[0]) for i in range(t['n'])]
        bw, bh = (8, 4) if f == 9 else (8, 8)
        for ty in range(0, (h + bh - 1) // bh * bh, bh):
            for tx in range(0, (w + 7) // 8 * 8, 8):
                for y in range(bh):
                    for x in range(8):
                        if f == 9: v = raw[p]; p += 1
                        else: v = raw[p + x // 2 + y * 4]; v = (v >> 4) if x % 2 == 0 else v & 15
                        put(tx + x, ty + y, list(pal[v]))
                if f == 8: p += 32
    elif f in (4, 5):
        for ty in range(0, (h + 3) // 4 * 4, 4):
            for tx in range(0, (w + 3) // 4 * 4, 4):
                for y in range(4):
                    for x in range(4):
                        v = struct.unpack('>H', raw[p:p + 2])[0]; p += 2; put(tx + x, ty + y, _565(v) if f == 4 else _5a3(v))
    elif f == 14:
        for ty in range(0, (h + 7) // 8 * 8, 8):
            for tx in range(0, (w + 7) // 8 * 8, 8):
                for sub in range(4):
                    c0, c1 = struct.unpack('>HH', raw[p:p + 4]); bits = raw[p + 4:p + 8]; p += 8; a, b = _565(c0), _565(c1)
                    if c0 > c1: cols = [a, b, [(2 * a[i] + b[i]) // 3 for i in range(3)] + [255], [(a[i] + 2 * b[i]) // 3 for i in range(3)] + [255]]
                    else: cols = [a, b, [(a[i] + b[i]) // 2 for i in range(3)] + [255], [0, 0, 0, 0]]
                    sx, sy = (sub % 2) * 4, (sub // 2) * 4
                    for y in range(4):
                        for x in range(4): put(tx + sx + x, ty + sy + y, list(cols[(bits[y] >> (6 - 2 * x)) & 3]))
    else: raise ValueError('texture format %d' % f)
    return im

def _inv(M):
    a, b, c = M[0]; d, e, f = M[1]; det = a * e - b * d
    return [[e / det, -b / det, (b * f - c * e) / det], [-d / det, a / det, (c * d - a * f) / det]]

def bilinear(im, x, y):
    x0 = math.floor(x); y0 = math.floor(y); fx = x - x0; fy = y - y0; out = [0.0, 0.0, 0.0, 0.0]
    for yy, wy in ((y0, 1 - fy), (y0 + 1, fy)):
        if wy == 0: continue
        yc = min(max(yy, 0), im.h - 1)
        for xx, wx in ((x0, 1 - fx), (x0 + 1, fx)):
            if wx == 0: continue
            c = im.px[yc * im.w + min(max(xx, 0), im.w - 1)]; ww = wx * wy
            out[0] += c[0] * ww; out[1] += c[1] * ww; out[2] += c[2] * ww; out[3] += c[3] * ww
    return out

def warp(src, M, w, h, S=4, box=None, cubic=False):
    """dst(X, Y) = mean over S x S sub-positions (X + i/S, Y + j/S) of src(M^-1 .), bilinear or (cubic) bicubic samples; M maps
    src -> dst. Same as cv2.warpAffine at S x size followed by INTER_AREA down to size. box = (x0, y0, x1, y1) limits the work."""
    Mi = _inv(M); out = Img(w, h); x0, y0, x1, y1 = box or (0, 0, w, h); n = S * S; samp = bicubic if cubic else bilinear
    for Y in range(max(0, y0), min(h, y1)):
        for X in range(max(0, x0), min(w, x1)):
            acc = [0.0, 0.0, 0.0, 0.0]
            for j in range(S):
                v = Y + j / S
                for i in range(S):
                    u = X + i / S; c = samp(src, Mi[0][0] * u + Mi[0][1] * v + Mi[0][2], Mi[1][0] * u + Mi[1][1] * v + Mi[1][2])
                    acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]; acc[3] += c[3]
            out.px[Y * w + X] = [a / n for a in acc]
    return out


def _cw(t, a=-0.75):
    t = abs(t)
    if t <= 1: return ((a + 2) * t - (a + 3)) * t * t + 1
    if t < 2: return ((a * t - 5 * a) * t + 8 * a) * t - 4 * a
    return 0.0

def bicubic(im, x, y):
    """cv2-style bicubic (a = -0.75), edges clamped"""
    x0 = math.floor(x); y0 = math.floor(y); fx = x - x0; fy = y - y0; out = [0.0, 0.0, 0.0, 0.0]
    wx = [_cw(fx + 1), _cw(fx), _cw(1 - fx), _cw(2 - fx)]; wy = [_cw(fy + 1), _cw(fy), _cw(1 - fy), _cw(2 - fy)]
    for j in range(4):
        yc = min(max(y0 - 1 + j, 0), im.h - 1); row = yc * im.w
        for i in range(4):
            ww = wx[i] * wy[j]
            if ww == 0: continue
            c = im.px[row + min(max(x0 - 1 + i, 0), im.w - 1)]
            out[0] += c[0] * ww; out[1] += c[1] * ww; out[2] += c[2] * ww; out[3] += c[3] * ww
    return [min(max(v, 0), 255) for v in out]

def warp_sharp(src, M, w, h, box=None):
    """one bicubic sample per destination pixel, like cv2.warpAffine INTER_CUBIC"""
    Mi = _inv(M); out = Img(w, h); x0, y0, x1, y1 = box or (0, 0, w, h)
    for Y in range(max(0, y0), min(h, y1)):
        for X in range(max(0, x0), min(w, x1)):
            out.px[Y * w + X] = bicubic(src, Mi[0][0] * X + Mi[0][1] * Y + Mi[0][2], Mi[1][0] * X + Mi[1][1] * Y + Mi[1][2])
    return out


def warp_ink(ink, M, w, h, S, box):
    """the approved ink pipeline: cv2.resize(ink, S x, NEAREST) -> warpAffine LINEAR at S x -> INTER_AREA down.
    ink: Img whose channel 0 holds the value. Returns Img (channel 0)."""
    Mi = _inv(M); out = Img(w, h); x0, y0, x1, y1 = box; n = S * S; iw, ih = ink.w, ink.h
    g = lambda qx, qy: ink.px[min(max(qy // S, 0), ih - 1) * iw + min(max(qx // S, 0), iw - 1)][0]
    for Y in range(max(0, y0), min(h, y1)):
        for X in range(max(0, x0), min(w, x1)):
            acc = 0.0
            for j in range(S):
                v = Y + j / S
                for i in range(S):
                    u = X + i / S; qx = S * (Mi[0][0] * u + Mi[0][1] * v + Mi[0][2]); qy = S * (Mi[1][0] * u + Mi[1][1] * v + Mi[1][2])
                    ax = math.floor(qx); ay = math.floor(qy); fx = qx - ax; fy = qy - ay
                    acc += (g(ax, ay) * (1 - fx) + g(ax + 1, ay) * fx) * (1 - fy) + (g(ax, ay + 1) * (1 - fx) + g(ax + 1, ay + 1) * fx) * fy
            out.px[Y * w + X] = [acc / n, 0, 0, 0]
    return out

def _lanczos(x):
    if x == 0: return 1.0
    if -3 < x < 3: return 3 * math.sin(math.pi * x) * math.sin(math.pi * x / 3) / (math.pi * math.pi * x * x)
    return 0.0

def _coeffs(insize, outsize):
    scale = insize / outsize; fs = max(scale, 1.0); support = 3 * fs; out = []
    for X in range(outsize):
        c = (X + 0.5) * scale; a = max(int(c - support + 0.5), 0); b = min(int(c + support + 0.5), insize)
        ws = [_lanczos((x - c + 0.5) / fs) for x in range(a, b)]; t = sum(ws); out.append((a, [v / t for v in ws]))
    return out

def resize_lanczos(im, box, fw, fh):
    """PIL Image.crop(box).resize((fw, fh), LANCZOS): horizontal pass then vertical, 8-bit rounding after each pass"""
    x0, y0, x1, y1 = box; bw, bh = x1 - x0, y1 - y0; cr = lambda v: min(max(int(math.floor(v + 0.5)), 0), 255)
    ch = _coeffs(bw, fw); cv = _coeffs(bh, fh); tmp = [[0] * 4 for _ in range(fw * bh)]
    for y in range(bh):
        for X, (a, ws) in enumerate(ch):
            acc = [0.0] * 4
            for k, wv in enumerate(ws):
                p = im.px[(y0 + y) * im.w + x0 + a + k]
                for c in range(4): acc[c] += p[c] * wv
            tmp[y * fw + X] = [cr(v) for v in acc]
    out = Img(fw, fh)
    for Y, (a, ws) in enumerate(cv):
        for X in range(fw):
            acc = [0.0] * 4
            for k, wv in enumerate(ws):
                p = tmp[(a + k) * fw + X]
                for c in range(4): acc[c] += p[c] * wv
            out.px[Y * fw + X] = [cr(v) for v in acc]
    return out

def ellipse(w, h, b):
    x0, y0, x1, y1 = b; cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2; m = [0.0] * (w * h)
    for y in range(h):
        for x in range(w):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1: m[y * w + x] = 255.0
    return m

def gauss(m, w, h, sigma):
    r = int(math.ceil(3 * sigma)); k = [math.exp(-(i * i) / (2 * sigma * sigma)) for i in range(-r, r + 1)]; s = sum(k); k = [v / s for v in k]
    t = [0.0] * (w * h); o = [0.0] * (w * h)
    for y in range(h):
        for x in range(w): t[y * w + x] = sum(k[i + r] * m[y * w + min(max(x + i, 0), w - 1)] for i in range(-r, r + 1))
    for y in range(h):
        for x in range(w): o[y * w + x] = sum(k[i + r] * t[min(max(y + i, 0), h - 1) * w + x] for i in range(-r, r + 1))
    return o

def dilate(m, w, h, offs):
    return [max((m[(y + dy) * w + x + dx] for dx, dy in offs if 0 <= x + dx < w and 0 <= y + dy < h), default=0) for y in range(h) for x in range(w)]
def erode(m, w, h, offs):
    return [min((m[(y + dy) * w + x + dx] if 0 <= x + dx < w and 0 <= y + dy < h else m[y * w + x]) for dx, dy in offs) for y in range(h) for x in range(w)]
SQ = lambda r0, r1: [(dx, dy) for dy in range(r0, r1 + 1) for dx in range(r0, r1 + 1)]

def components(m, w, h, minsize):
    """keep 8-connected components of the binary mask m with >= minsize pixels"""
    lab = [0] * (w * h); keep = [0] * (w * h)
    for s0 in range(w * h):
        if not m[s0] or lab[s0]: continue
        st = [s0]; lab[s0] = 1; comp = []
        while st:
            p = st.pop(); comp.append(p); x, y = p % w, p // w
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < w and 0 <= yy < h:
                        q = yy * w + xx
                        if m[q] and not lab[q]: lab[q] = 1; st.append(q)
        if len(comp) >= minsize:
            for p in comp: keep[p] = 1
    return keep

def paste(old, new, m):
    """PIL-style paste of new over old with an 8-bit mask"""
    out = old.copy()
    for i, a in enumerate(m):
        a = int(round(min(max(a, 0), 255)))
        if a:
            o, n = out.px[i], new.px[i]; out.px[i] = [(n[c] * a + o[c] * (255 - a) + 127) // 255 for c in range(4)] if a < 255 else [int(round(v)) for v in n]
    return out

def inpaint(im, runs, grow=1):
    """fill the pixels of `runs` ([y, x0, x1] row runs, our own r160 cigar footprint, grown by `grow`) from the outside in:
    each pass sets every unknown pixel that has known 8-neighbours to their mean (deterministic onion peel)"""
    out = im.copy(); w, h = im.w, im.h; unk = set()
    for y, x0, x1 in runs:
        for x in range(x0 - grow, x1 + grow + 1):
            for yy in range(y - grow, y + grow + 1):
                if 0 <= x < w and 0 <= yy < h: unk.add(yy * w + x)
    while unk:
        upd = {}
        for p in sorted(unk):
            x, y = p % w, p // w; ks = []
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (y + dy) * w + x + dx
                    if (dx or dy) and 0 <= x + dx < w and 0 <= y + dy < h and q not in unk: ks.append(out.px[q])
            if ks: upd[p] = [sum(k[c] for k in ks) / len(ks) for c in range(3)] + [out.px[p][3]]
        if not upd: break
        for p, v in upd.items(): out.px[p] = [int(round(c)) for c in v]; unk.discard(p)
    return out

def enc5a3(r, g, b, a):
    r, g, b, a = [int(min(max(round(v), 0), 255)) for v in (r, g, b, a)]
    if a >= 224: return 0x8000 | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
    return ((a >> 5) << 12) | ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)

def median_cut(cols, k):
    boxes = [list(cols)]
    while len(boxes) < k:
        best = None
        for bi, bx in enumerate(boxes):
            if len(bx) < 2: continue
            rng = [max(c[i] for c in bx) - min(c[i] for c in bx) for i in range(3)]; ch = rng.index(max(rng))
            if max(rng) > 0 and (best is None or max(rng) > best[0]): best = (max(rng), bi, ch)
        if best is None: break
        _, bi, ch = best; bx = sorted(boxes.pop(bi), key=lambda c: (c[ch], c[0], c[1], c[2])); mid = len(bx) // 2
        boxes += [bx[:mid], bx[mid:]]
    return [tuple(int(round(sum(c[i] for c in bx) / len(bx))) for i in range(3)) for bx in boxes if bx]

def _idx_at(t, x, y): return t['dp'] + ((y // 4) * ((t['w'] + 7) // 8) + x // 8) * 32 + (y % 4) * 8 + x % 8
def _dist(a, b): return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
def _dist4(a, b):
    """palette distance with alpha (2026-12-01 fix: RGB-only distance merged Ace's opaque black hair/lines into see-through black)"""
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2 + (2 * (a[3] - b[3])) ** 2) ** 0.5

def patch_c8_free(raw, t, new, k=16):
    """re-index only the pixels that changed (smkpal.patch_c8_free rules: free k palette slots - unused ones, else merge the
    closest used pair - and fill them farthest-first with the changed pixels' colours)"""
    assert t['fmt'] == 9 and t['pf'] == 2 and t['n'] == 256
    raw = bytearray(raw); w, h = t['w'], t['h']; old = decode(bytes(raw), t)
    pal = [tuple(_5a3(struct.unpack('>H', raw[t['pd'] + 2 * i:t['pd'] + 2 * i + 2])[0])) for i in range(256)]
    newpx = [[int(round(c)) for c in p] for p in new.px]
    diff = [i for i in range(w * h) if newpx[i] != old.px[i]]; dset = set(diff)
    idx = {i: raw[_idx_at(t, i % w, i // w)] for i in range(w * h) if i not in dset}; count = [0] * 256
    for v in idx.values(): count[v] += 1
    free = [i for i in range(256) if count[i] == 0]
    while len(free) < k:
        used = [i for i in range(256) if count[i] and i not in free]
        d, a, b = min(((_dist4(pal[a], pal[b]), a, b) for ai, a in enumerate(used) for b in used[ai + 1:]), key=lambda r: r[0])
        keep, drop = (a, b) if count[a] >= count[b] else (b, a)
        for p, v in idx.items():
            if v == drop: idx[p] = keep
        count[keep] += count[drop]; count[drop] = 0; free.append(drop)
    live = [pal[i] for i in range(256) if count[i]]; cols = [tuple(newpx[p]) for p in diff]
    for slot in free[:k]:
        if not cols: break
        c = max(cols, key=lambda c: min(_dist4(c, q) for q in live))
        if min(_dist4(c, q) for q in live) < 4: break
        struct.pack_into('>H', raw, t['pd'] + 2 * slot, enc5a3(*c)); pal[slot] = tuple(_5a3(enc5a3(*c))); live.append(pal[slot])
    for p, v in idx.items(): raw[_idx_at(t, p % w, p // w)] = v
    for p in diff:
        c = newpx[p]; raw[_idx_at(t, p % w, p // w)] = min(range(256), key=lambda j: _dist4(pal[j], c) + (0 if (pal[j][3] >= 224) == (c[3] >= 224) else 1000))
    return bytes(raw)

def enc_c8(raw, t, im):
    """full re-quantize (icons): 240 opaque colours by median cut + 16 slots for the partly transparent edge"""
    assert t['fmt'] == 9 and t['n'] == 256 and t['pf'] == 2
    raw = bytearray(raw); w, h = t['w'], t['h']; px = [[int(round(c)) for c in p] for p in im.px]
    pal = median_cut([tuple(p[:3]) for p in px], 240); levels = [0, 36, 73, 109, 146, 182, 219]; extra = {}; idx = [0] * (w * h)
    near = {}
    for i, p in enumerate(px):
        if p[3] >= 224:
            key = tuple(p[:3])
            if key not in near: near[key] = min(range(len(pal)), key=lambda j: _dist(pal[j], key))
            idx[i] = near[key]
        else:
            q = min(range(7), key=lambda k: abs(levels[k] - p[3])); key = (q,) + tuple(v >> 4 for v in p[:3])
            if key not in extra and len(extra) < 16: extra[key] = 240 + len(extra)
            k2 = min(extra, key=lambda k: (k[0] != q) * 999 + sum(abs(u - v) for u, v in zip(k[1:], key[1:]))); idx[i] = extra[k2]
    for i in range(256):
        if i < len(pal): r, g, b = pal[i]; a = 255
        else:
            ks = [k for k, v in extra.items() if v == i]
            if ks: q, r4, g4, b4 = ks[0]; r, g, b, a = r4 * 17, g4 * 17, b4 * 17, levels[q]
            else: r = g = b = a = 0
        struct.pack_into('>H', raw, t['pd'] + 2 * i, enc5a3(r, g, b, a))
    for i in range(w * h): raw[_idx_at(t, i % w, i // w)] = idx[i]
    return bytes(raw)

class GB3:
    def __init__(s, iso, apf_path):
        import gcm
        s.g = gcm.GCM(iso)
        if s.g.game_id != GB3_ID: raise ValueError('The Grand Battle! 3 disc is %s (%s); it must be One Piece Grand Battle! 3 (%s).' % (s.g.game_id, s.g.title, GB3_ID))
        s.files = {x['path'].lower(): x for x in s.g.files()}; s.apf = apf_path
    def extract_apf(s, log):
        e = s.files['og3.apf']; m = hashlib.md5(); s.g.f.seek(e['off']); left = e['size']
        log('  extracting og3.apf from Grand Battle! 3 (%.0f MB)' % (e['size'] / 1e6))
        with open(s.apf, 'wb') as o:
            while left:
                b = s.g.f.read(min(1 << 22, left)); o.write(b); m.update(b); left -= len(b)
        if m.hexdigest() != C['gb3']['files']['og3.apf']: raise ValueError('Grand Battle! 3: og3.apf does not match the expected dump (md5 %s). Use an unmodified dump.' % m.hexdigest())
        with open(s.apf, 'rb') as f:
            h = f.read(0x20000); i = h.find(bytes([0, 3, 0x12, 0]), 0x800); raw, comp = struct.unpack('<II', h[i + 4:i + 12])
            d = fsmlib.lz_decompress(h[i + 0x20:i + 0x20 + comp], raw)
        s.dir = {}
        import re
        for mm in re.finditer(rb'(?<=[\x00-\xff]{8})([A-Z0-9_]+\.(PAC|MHD|TXT|BIN|TPL|AFS))\x00', d):
            p = mm.start(1); p += (-p) % 4; sec, sz = struct.unpack('>II', d[p - 8:p]); nm = d[p:mm.end(1)].decode()
            if sz and nm not in s.dir: s.dir[nm] = (sec, sz)
    def pack(s, name):
        sec, sz = s.dir[name]
        with open(s.apf, 'rb') as f: f.seek(GB3_BASE + sec * 0x800); return f.read(sz)
    def members(s, pk):
        out = []; p = 0x20
        while p + 0x20 <= len(pk):
            h = pk[p:p + 4]
            if not (h[0] == 0 and h[1] in (0, 3, 7) and h[3] == 0): break
            raw, comp = struct.unpack('<II', pk[p + 4:p + 12]); n = comp if h[1] else raw; d = pk[p + 0x20:p + 0x20 + n]
            d = fsmlib.lz_decompress(d, raw) if h[1] == 3 else zlib.decompress(d) if h[1] == 7 else d
            out.append((h[1], d)); p = (p + 0x20 + n + 31) // 32 * 32
        return out
    def image(s, name, want=None):
        for t_, d in s.members(s.pack(name)):
            j = d.find(b'\x00\x20\xaf\x30')
            if j < 0: continue
            for t in fsmlib.tpl_parse(d[j:]):
                if want is None or (t['w'], t['h'], t['fmt']) == want: return decode(d[j:], t)
        raise KeyError(name)
    def afs(s):
        e = s.files['game.afs']; f = s.g.f; f.seek(e['off']); h = f.read(8); n = struct.unpack('<I', h[4:])[0]
        t = f.read(8 * n + 8); ents = [struct.unpack('<II', t[8 * i:8 * i + 8]) for i in range(n)]; nto, ntl = struct.unpack('<II', t[8 * n:8 * n + 8])
        f.seek(e['off'] + nto); nt = f.read(ntl)
        return {nt[48 * i:48 * i + 32].split(b'\0')[0].decode('latin1').lower(): (e['off'] + o, sz) for i, (o, sz) in enumerate(ents)}
    def read(s, off, n): return s.g.read(off, n)

def lum(c): return (c[0] + c[1] + c[2]) / 3

def smk_graft(old, src, M, ell, sigma, cigbox, foot, vs):
    """our r160 cigars filled in (foot), then GB3's mouth + cigars: soft ellipse + the cigars' own pixels (hard edge)"""
    w, h = old.w, old.h; base = inpaint(old, foot) if foot else old
    x0, y0, x1, y1 = ell; pad = 3 * sigma + 2; bx = (int(x0 - pad), int(y0 - pad), int(x1 + pad) + 1, int(y1 + pad) + 1)
    by0, by1, bx0, bx1 = cigbox
    box = (min(bx[0], bx0 - 3), min(bx[1], by0 - 3), max(bx[2], bx1 + 3), max(bx[3], by1 + 3))
    g = warp_sharp(src, M, w, h, box=box) if vs else warp(src, M, w, h, S=4, box=box, cubic=True)
    m = gauss(ellipse(w, h, ell), w, h, sigma)
    diff = [0] * (w * h)
    for y in range(by0, by1):
        for x in range(bx0, bx1):
            i = y * w + x; a, b = base.px[i], g.px[i]
            if sum(abs(a[c] - b[c]) for c in range(3)) > 90 and lum(b) <= 200: diff[i] = 1
    if vs:
        cl = erode(dilate(diff, w, h, SQ(-1, 1)), w, h, SQ(-1, 1)); keep = components(cl, w, h, 12)
        hard = gauss([255.0 * v for v in dilate(keep, w, h, SQ(-1, 1))], w, h, 0.6)
    else:
        hard = [255.0 * v for v in dilate(diff, w, h, SQ(-1, 0))]
    mm = [max(a, b) for a, b in zip(m, hard)]
    return paste(base, g, mm)

def ace_ink(old, src, M, strength, skin_min, S):
    """GB3 'ASCE' letters (dark pixels inside Ace's arm in GB3's VS art, box x232-276 y172-210) blended onto GA skin"""
    W, H = src.w, src.h; X0, Y0, X1, Y1 = 232, 172, 276, 210; pad = 6
    sub = [(x, y) for y in range(Y0 - pad, Y1 + pad) for x in range(X0 - pad, X1 + pad)]
    sw, sh = X1 - X0 + 2 * pad, Y1 - Y0 + 2 * pad
    sk = [1 if lum(src.get(x, y)) > 140 and src.get(x, y)[0] > src.get(x, y)[2] + 25 else 0 for x, y in sub]
    inside = erode(erode(dilate(sk, sw, sh, SQ(-4, 4)), sw, sh, SQ(-4, 4)), sw, sh, SQ(-1, 1))
    ink = Img(W, H)
    for k, (x, y) in enumerate(sub):
        if X0 <= x < X1 and Y0 <= y < Y1:
            v = min(max((150 - lum(src.get(x, y))) / 80, 0), 1) * inside[k]; ink.px[y * W + x] = [v * 255, 0, 0, 0]
    corners = [(M[0][0] * x + M[0][1] * y + M[0][2], M[1][0] * x + M[1][1] * y + M[1][2]) for x in (X0, X1) for y in (Y0, Y1)]
    box = (int(min(c[0] for c in corners)) - 2, int(min(c[1] for c in corners)) - 2, int(max(c[0] for c in corners)) + 3, int(max(c[1] for c in corners)) + 3)
    al = warp_ink(ink, M, old.w, old.h, S, box); out = old.copy(); w = old.w
    for y in range(max(0, box[1]), min(old.h, box[3])):
        for x in range(max(0, box[0]), min(w, box[2])):
            a = min(al.px[y * w + x][0] / 255 * strength, 1)
            if a <= 0: continue
            ok = False
            for dy in (-1, 0):
                for dx in (-1, 0):
                    if 0 <= x + dx < w and 0 <= y + dy < old.h:
                        c = old.get(x + dx, y + dy)
                        if lum(c) > skin_min and c[0] > c[2] + (30 if skin_min == 120 else 25): ok = True
            if not ok: continue
            c = out.px[y * w + x]; ink_c = (38, 24, 22)
            out.px[y * w + x] = [int(c[i] * (1 - a) + ink_c[i] * a) for i in range(3)] + [c[3]]
    return out

def runs_of(key): return C['footprints'][key]

def vs_edit(vsfile, fn):
    P = 128; rn, cn = struct.unpack('<II', vsfile[P + 4:P + 12]); r = zlib.decompress(vsfile[P + 0x20:P + 0x20 + cn])
    t = fsmlib.tpl_parse(r)[0]; assert (t['w'], t['h'], t['fmt'], t['n']) == (296, 344, 9, 256)
    r2 = patch_c8_free(r, t, fn(decode(r, t))); o = bytes(vsfile[:P]) + fsmlib.zmember(r2)
    assert len(o) <= len(vsfile), 'VS portrait no longer fits its slot'
    return o + bytes(len(vsfile) - len(o))

def tpl_edit(raw, i, fn):
    t = fsmlib.tpl_parse(raw)[i]; return patch_c8_free(raw, t, fn(decode(raw, t))), t

def repack_one(pk, member, raw):
    f = fsmlib.Fsm(pk); out = fsmlib.fsm_build(pk, f.dir, {member: fsmlib.zmember(raw)})
    if len(out) > len(pk):
        c = zlib.compressobj(9, zlib.DEFLATED, 13, 5); z = c.compress(raw) + c.flush()
        out = fsmlib.fsm_build(pk, f.dir, {member: fsmlib.zhdr(len(raw), len(z)) + z})
    return out

def icon_from(portrait, stock_icon, box=(114, 68, 153, 114), rim=2, S=4):
    w, h = stock_icon.w, stock_icon.h; vis = [1 if p[3] > 0 else 0 for p in stock_icon.px]
    xs = [i % w for i in range(w * h) if vis[i]]; ys = [i // w for i in range(w * h) if vis[i]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2; iw, ih = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
    bw, bh = box[2] - box[0], box[3] - box[1]; k = max(iw / bw, ih / bh); fw, fh = round(bw * k), round(bh * k)
    ox, oy = round(cx - fw / 2), round(cy - fh / 2)
    f = resize_lanczos(portrait, box, fw, fh); face = Img(w, h)
    for y in range(fh):
        for x in range(fw):
            if 0 <= ox + x < w and 0 <= oy + y < h: face.px[(oy + y) * w + ox + x] = f.px[y * fw + x]
    inner = list(vis)
    for _ in range(rim): inner = erode(inner, w, h, [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)])
    out = Img(w, h)
    for i in range(w * h):
        if inner[i]:
            f = face.px[i]; bg = (26, 32, 60); a = f[3] / 255
            out.px[i] = [f[c] * a + bg[c] * (1 - a) for c in range(3)] + [stock_icon.px[i][3]]
        else: out.px[i] = list(stock_icon.px[i])
    return out

def hud_from(portrait, r160, M, S=4):
    g = warp(portrait, M, r160.w, r160.h, S=4, cubic=True); out = r160.copy()
    for i, p in enumerate(r160.px):
        if p[3] > 0: out.px[i] = [g.px[i][0], g.px[i][1], g.px[i][2], p[3]]
    return out

def _to565(c): r, g, b = [int(min(max(round(v), 0), 255)) for v in c[:3]]; return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
def _enc_block(p):
    l = [0.3 * q[0] + 0.59 * q[1] + 0.11 * q[2] for q in p]
    a, b = p[l.index(max(l))], p[l.index(min(l))]; c0, c1 = _to565(a), _to565(b)
    if c0 == c1: return struct.pack('>HH', c0 or 1, 0) + bytes(4) if not c0 else struct.pack('>HH', c0, c1) + bytes(4)
    if c0 < c1: c0, c1 = c1, c0
    A, B = _565(c0)[:3], _565(c1)[:3]; pal = [A, B, [(2 * A[i] + B[i]) / 3 for i in range(3)], [(A[i] + 2 * B[i]) / 3 for i in range(3)]]
    idx = [min(range(4), key=lambda k: sum((q[i] - pal[k][i]) ** 2 for i in range(3))) for q in p]
    return struct.pack('>HH', c0, c1) + bytes(sum(idx[4 * y + x] << (6 - 2 * x) for x in range(4)) for y in range(4))

def ace_model_tattoo(gb3, pk, gmf):
    raw = smkmodel.member(pk, gmf); j = raw.find(b'\x00\x20\xaf\x30'); tpl = bytearray(raw[j:]); t = fsmlib.tpl_parse(bytes(tpl))[3]
    assert (t['w'], t['h'], t['fmt']) == (256, 256, 14)
    body = gb3.image('ACE_1P_A.PAC', (512, 512, 14)); old = decode(bytes(tpl), t)
    X0, Y0, X1, Y1 = 288, 18, 318, 124; SX, SY = 0.5, 0.46; CX, BOTTOM = 221.0, 56.0; cx0 = (X0 + X1) / 2
    M = [[SX, 0, CX - SX * cx0], [0, SY, BOTTOM - SY * Y1]]
    ink = Img(512, 512)
    for y in range(Y0, Y1):
        for x in range(X0, X1): ink.px[y * 512 + x] = [min(max((150 - lum(body.get(x, y))) / 90, 0), 1) * 255, 0, 0, 0]
    box = (int(M[0][2] + SX * X0) - 2, int(M[1][2] + SY * Y0) - 2, int(M[0][2] + SX * X1) + 3, int(M[1][2] + SY * Y1) + 3)
    al = warp_ink(ink, M, 256, 256, 8, box); new = old.copy(); ch = set()
    for y in range(max(0, box[1]), box[3]):
        for x in range(max(0, box[0]), box[2]):
            a = min(al.px[y * 256 + x][0] / 255 * 1.25, 1)
            if a > 0.02:
                c = old.get(x, y); new.px[y * 256 + x] = [c[i] * (1 - a) + (34, 26, 26)[i] * a for i in range(3)] + [255]; ch.add((y // 4, x // 4))
    tw = 256 // 8
    for by, bx in sorted(ch):
        ty, tx = by // 2, bx // 2; sub = (by % 2) * 2 + (bx % 2); off = t['dp'] + (ty * tw + tx) * 32 + sub * 8
        tpl[off:off + 8] = _enc_block([new.get(bx * 4 + x, by * 4 + y) for y in range(4) for x in range(4)])
    return smkmodel.replace_grow(pk, gmf, raw[:j] + bytes(tpl)), len(ch)

def _macro_samples(hd):
    head, files = gb3bankedit.comb(hd); pool = [d for h, d in files if h[:0x40].split(b'\0')[0].lower().endswith(b'.pool')][0]
    offs = struct.unpack('>4I', pool[0:16]); mo = offs[0]; ao = min([x for x in offs[1:] if x > mo] or [len(pool)]); o = mo; out = {}
    while o < ao and struct.unpack('>I', pool[o:o + 4])[0] != 0xffffffff:
        size = struct.unpack('>I', pool[o:o + 4])[0]; mid = struct.unpack('>H', pool[o + 4:o + 6])[0]
        out[mid] = [struct.unpack('>H', pool[c + 1:c + 3])[0] for c in range(o + 8, o + size, 8) if pool[c + 3] == 0x10]; o += size
    return out

def _gb3_bank(gb3, name):
    m = gb3.members(gb3.pack(name)); hd = [d for t, d in m if d[:8] == b'FileComb'][0]; bd = [d for t, d in m if t == 0][0]
    p = bankalign.parse(hd); setB = set(p['B']); h16 = lambda o: struct.unpack('>H', hd[o:o + 2])[0]
    st = [o for o in range(0x100, len(hd) - 96, 2) if all(h16(o + 32 * i) in setB and h16(o + 32 * i + 12) in bankalign.FLAGS for i in range(3))][0]
    while st >= 32 and h16(st - 32) in setB and h16(st - 32 + 12) in bankalign.FLAGS and h16(st - 30) == 0: st -= 32
    sm = []
    for k in range(len(setB)):
        e = st + 32 * k
        if h16(e) == 0xffff or h16(e + 12) not in bankalign.FLAGS: break
        off = struct.unpack('>I', hd[e + 4:e + 8])[0]; ns = struct.unpack('>I', hd[e + 16:e + 20])[0]; cp = struct.unpack('>I', hd[e + 28:e + 32])[0]
        sm.append(dict(num=h16(e), entry=e, rate=h16(e + 14), ns=ns, data=bd[off:off + (ns + 13) // 14 * 8], coef=hd[st + cp:st + cp + 40]))
    return hd, p, sm

def voice_bank(gb3, pre, who):
    hd, p, st, ga, m = bankalign.samples(pre); hd3, p3, gb = _gb3_bank(gb3, who + '_VCE.PAC')
    msa, msb = _macro_samples(hd), _macro_samples(hd3); sa = {s['num']: s for s in ga}; sb = {s['num']: s for s in gb}
    assign = {}
    for a_cue, b_cue in C['voice_map'][who]:
        a = [x for x in msa.get(p['cues'][a_cue][1], []) if x in sa]; b = [x for x in msb.get(p3['cues'][b_cue][1], []) if x in sb]
        if a and b and a[0] not in assign: assign[a[0]] = b[0]
    nhd = bytearray(hd); bd = bytearray()
    for s in sorted(ga, key=lambda s: s['k']):
        e = s['entry']
        if s['num'] in assign:
            t = sb[assign[s['num']]]; data = t['data']; te = t['entry']
            struct.pack_into('>H', nhd, e + 14, t['rate']); nhd[e + 16:e + 28] = hd3[te + 16:te + 28]; nhd[st + s['cp']:st + s['cp'] + 40] = t['coef']
        else: data = s['data']
        while len(bd) % 32: bd.append(0)
        struct.pack_into('>I', nhd, e + 4, len(bd)); bd += data
    while len(bd) % 32: bd.append(0)
    out = gb3bankedit.repack(pre, bytes(nhd), bytes(bd))
    boosted, db = voiceboost.boost(out, pre, bankalign.samples)
    return boosted, len(assign)

STREAM_ALIAS = {'wm_ace_1.adx': 'ws_ace_1.adx', 'wm_ace_2.adx': 'we_ace_2.adx', 'bm_ace_1.adx': 'bt_ace_1.adx', 'bm_ace_2.adx': 'tw_ace_5.adx'}
def streams(gb3, src, dst, log):
    al = lambda x: (x + AL - 1) // AL * AL; G = gb3.afs()
    with open(src, 'rb') as S:
        h = S.read(8); n = struct.unpack('<I', h[4:])[0]; t = S.read(8 * n + 8)
        ents = [struct.unpack('<II', t[8 * i:8 * i + 8]) for i in range(n)]; nto, ntl = struct.unpack('<II', t[8 * n:8 * n + 8])
        S.seek(nto); names = bytearray(S.read(ntl)); first = ents[0][0]
        nm = lambda i: names[48 * i:48 * i + 32].split(b'\0')[0].decode('latin1').lower(); rep = {}
        for i in range(n):
            parts = nm(i).split('_')
            g3 = STREAM_ALIAS.get(nm(i), nm(i))
            if len(parts) >= 3 and parts[1] in ('ace', 'orm') and g3 in G:
                o, s = G[g3]; d = gb3.read(o, s); assert d[:2] == b'\x80\x00'; rep[i] = d
        newents = []; pos = first
        for i, (o, s) in enumerate(ents): s2 = len(rep[i]) if i in rep else s; newents.append((pos, s2)); pos = al(pos + s2)
        for i in rep: struct.pack_into('<I', names, 48 * i + 44, len(rep[i]))
        with open(dst, 'wb') as O:
            O.write(b'AFS\0' + struct.pack('<I', n) + b''.join(struct.pack('<II', o, s) for o, s in newents) + struct.pack('<II', pos, len(names)))
            O.write(bytes(first - O.tell()))
            for i, ((o, s), (no, ns)) in enumerate(zip(ents, newents)):
                if i in rep: d = rep[i]
                else: S.seek(o); d = S.read(s)
                O.write(d); O.write(bytes(al(no + ns) - (no + ns)))
            O.write(names); O.write(bytes(al(len(names)) - len(names)))
    log('  %d Ace/Ohm streamed lines Japanese' % len(rep))

def apply(r160_apf, r160_bgm, gb3_iso, out_apf, out_bgm, workdir, log=print, voice='jp', dol=None, before_stages=None):
    """dol = the build's main.dol, changed in place: Jaya and Skypiea as stages of their own (0.170, gb3stages); None = without them.
    voice = 'jp' (Ace / Ohm get GB3's Japanese voices) or 'en' (their English banks and streamed lines are kept)"""
    import shutil
    gb3 = GB3(gb3_iso, os.path.join(workdir, 'og3.apf')); gb3.extract_apf(log)
    rd = lambda F, n: (lambda o: (F.seek(o[0]), F.read(o[1]))[1])(smkmodel.locate(F, n))
    log('  copying the r160 archive'); shutil.copyfile(r160_apf, out_apf)
    with open(r160_apf, 'rb') as R:
        side = {n: (R.seek(o), R.read(s))[1] for n, (o, s) in C['r160_side'].items()}
        packs = {}
        log('  Smoker and Ace VS portraits')
        for c in (1, 2):
            src = gb3.image('FACE_SMK_%d.PAC' % c)
            packs['ENG_SMK_%dP.PAC' % c] = vs_edit(rd(R, 'ENG_SMK_%dP.PAC' % c), lambda im: smk_graft(im, src, C['vs_affine']['smk'], (108, 112, 172, 156), 3, (124, 153, 146, 179), runs_of('VS%d' % c), True))
            asrc = gb3.image('VS_CHR_ACE%d.PAC' % (c - 1))
            packs['ENG_ACE_%dP.PAC' % c] = vs_edit(rd(R, 'ENG_ACE_%dP.PAC' % c), lambda im: ace_ink(im, asrc, C['vs_affine']['ace'], 1.35, 120, 4))
        log('  select portraits')
        sb = lambda v, a, b: int(v * K + a)
        selbox = (int(124 * K + 40.31), int(math.ceil(153 * K + 40.31)), int(146 * K + 68.25), int(math.ceil(179 * K + 68.25)))
        pk = rd(R, 'CHAR_SEL_SMK.PAC'); raw, _ = fsmlib.member(pk, fsmlib.Fsm(pk), 'CHAR_SEL_SMK.TPL'); sel = {}
        for i in (0, 1):
            src = gb3.image('FACE_SMK_%d.PAC' % (i + 1))
            raw, t = tpl_edit(raw, i, lambda im: smk_graft(im, src, C['sel_affine']['smk_sel%d' % i], SEL_ELL, 1.3, selbox, runs_of('SEL%d' % i), False))
            sel[i + 1] = decode(raw, t)
        packs['CHAR_SEL_SMK.PAC'] = repack_one(pk, 'CHAR_SEL_SMK.TPL', raw)
        pk = rd(R, 'CHAR_SEL_ACE.PAC'); raw, _ = fsmlib.member(pk, fsmlib.Fsm(pk), 'CHAR_SEL_ACE.TPL')
        for i in (0, 1):
            asrc = gb3.image('VS_CHR_ACE%d.PAC' % i)
            raw, t = tpl_edit(raw, i, lambda im: ace_ink(im, asrc, C['sel_affine']['ace_sel%d' % i], 1.6, 110, 8))
        packs['CHAR_SEL_ACE.PAC'] = repack_one(pk, 'CHAR_SEL_ACE.TPL', raw)
        pk = side['char_sel_cos_dx2.pac']; raw, _ = fsmlib.member(pk, fsmlib.Fsm(pk), 'CHAR_SEL_COS_DEF.TPL')
        src = gb3.image('FACE_SMK_1.PAC'); asrc = gb3.image('VS_CHR_ACE0.PAC')
        raw, _ = tpl_edit(raw, 6, lambda im: smk_graft(im, src, C['sel_affine']['smk_def'], SEL_ELL, 1.3, selbox, runs_of('DEF6'), False))
        raw, _ = tpl_edit(raw, 17, lambda im: ace_ink(im, asrc, C['sel_affine']['ace_def'], 1.6, 110, 8))
        out = repack_one(pk, 'CHAR_SEL_COS_DEF.TPL', raw); assert len(out) <= len(pk); side['char_sel_cos_dx2.pac'] = out + bytes(len(pk) - len(out))
        log('  Smoker grid and HP icons')
        pk = side['char_sel_mai2.pac']; raw, _ = fsmlib.member(pk, fsmlib.Fsm(pk), 'CHAR_SEL.TPL'); t = fsmlib.tpl_parse(raw)[6]
        raw = enc_c8(raw, t, icon_from(sel[1], decode(raw, t)))
        out = repack_one(pk, 'CHAR_SEL.TPL', raw); assert len(out) <= len(pk); side['char_sel_mai2.pac'] = out + bytes(len(pk) - len(out))
        for c in (1, 2):
            pk = rd(R, 'SMK_%dP_A.PAC' % c)
            for sd in ('FL', 'FR'):
                n = 'CMN_SMK_%dP_%s.TPL' % (c, sd); raw = smkmodel.member(pk, n); t = fsmlib.tpl_parse(raw)[0]
                raw = enc_c8(raw, t, hud_from(sel[c], decode(raw, t), C['hud_affine']['%d%s' % (c, sd)])); pk = smkmodel.replace_grow(pk, n, raw)
            packs['SMK_%dP_A.PAC' % c] = pk
        log('  Ace\'s arm tattoo on his battle model')
        for c in (1, 2):
            packs['ACE_%dP_A.PAC' % c], nb = ace_model_tattoo(gb3, rd(R, 'ACE_%dP_A.PAC' % c), 'ACE_%dP.GMF' % c)
        if voice == 'jp': log('  Japanese Ace and Ohm voice banks')
        else: log('  English voices: Ace and Ohm keep their English banks and lines')
        for who in (('ACE', 'ORM') if voice == 'jp' else ()):
            packs['%s_1P_C.PAC' % who], n = voice_bank(gb3, rd(R, '%s_1P_C.PAC' % who), who); log('    %s: %d samples' % (who, n))
    with open(out_apf, 'r+b') as O:
        nxt = (os.path.getsize(out_apf) + 2047) // 2048 * 2048
        for n in sorted(packs): nxt = smkmodel.put(O, n, packs[n], nxt)
        for n, (o, s) in C['r160_side'].items(): assert len(side[n]) == s; O.seek(o); O.write(side[n])
    with open(out_apf, 'rb') as O:
        for n, d in packs.items():
            o, s = smkmodel.locate(O, n); O.seek(o); assert O.read(len(d)) == d, n
    log('  %d packs and 2 select files replaced' % len(packs))
    if voice == 'jp':
        streams(gb3, r160_bgm, out_bgm, log)
        import voiceadd
        log('  Japanese voice additions (Grand Battle! 3 lines)')
        tmp = out_bgm + '.va'; voiceadd.apply(out_apf, out_bgm, tmp, 'gb3', gb3=gb3, log=log); os.replace(tmp, out_bgm)
    else: shutil.copyfile(r160_bgm, out_bgm)
    if before_stages:
        before_stages(out_apf, out_bgm)
    if dol:
        log('  Jaya and Skypiea from Grand Battle! 3')
        sys.path.insert(0, os.path.join(HERE, 'gb3stages')); import stages
        stages.apply(out_apf, dol, os.path.join(workdir, 'og3.apf'), workdir, log)
    import vertag
    vertag.apply_apf(out_apf, '1.00.10', log)
    gb3.g.close()
    try: os.remove(os.path.join(workdir, 'og3.apf'))
    except OSError: pass

if __name__ == '__main__':
    apply(*sys.argv[1:7])
