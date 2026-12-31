import re, struct
NS = re.compile(rb'([a-z][a-z0-9]{1,7}):(?=[A-Za-z_])')
def _strip_runs(b, lo=0, hi=None, only=None):
    """strip '<ns>:' at the start of every printable NUL-terminated run inside b[lo:hi]; returns count"""
    hi = len(b) if hi is None else hi; n = 0
    for m in list(re.finditer(rb'[\x21-\x7e]{3,}\x00', bytes(b[lo:hi]))):
        s = lo + m.start(); e = lo + m.end() - 1
        if s > 0 and 0x21 <= b[s - 1] <= 0x7e: continue
        k = NS.match(bytes(b[s:e]))
        if not k or (only and k.group(1) not in only): continue
        cut = len(k.group(0)); b[s:e + 1] = b[s + cut:e + 1] + bytes(cut); n += 1
    return n
def strip_gaf(g, only=None):
    """GAF: inline char[32] node names at track +0x24 / +0x44, and the string pool (+0x64 targets, motion names)"""
    b = bytearray(g); to = struct.unpack('>I', b[4:8])[0]; n, ntr, nk = struct.unpack('>HHH', b[0x0a:0x10])
    t0 = to + 12 * n; c = 0
    for i in range(ntr):
        for f in (0x24, 0x44):
            a = t0 + 108 * i + f; k = NS.match(bytes(b[a:a + 32]))
            if k and (not only or k.group(1) in only): cut = len(k.group(0)); b[a:a + 32] = b[a + cut:a + 32] + bytes(cut); c += 1
    c += _strip_runs(b, t0 + 108 * ntr, only=only); return bytes(b), c
def subfiles(g):
    """(name, offset, size) of every file in every FileComb sub-model of a GMF"""
    out = []
    for m in re.finditer(b'FileComb', g):
        a = m.start(); n = struct.unpack('>I', g[a + 8:a + 12])[0]; p = a + 0x20
        for i in range(n):
            nm = g[p:p + 0x40].split(b'\0')[0].decode(); sz = struct.unpack('>I', g[p + 0x40:p + 0x44])[0]
            out.append((nm, p + 0x60, sz)); p += 0x60 + sz
    return out
import math
RAD = math.pi / 180
GA_POS = 0x3b
def _scale_act2(b, at, k):
    """act2 node transforms (record 0x44, 8-byte head + 15 floats): +0x10 translation (x k), +0x20 rest rotation (GB3 degrees,
    GA radians)"""
    nn, nt = struct.unpack('>I', b[at + 8:at + 12])[0], struct.unpack('>I', b[at + 16:at + 20])[0]
    for i in range(nn):
        xf = at + struct.unpack('>I', b[at + nt + 0x24 * i:at + nt + 0x24 * i + 4])[0]
        t = struct.unpack('>3f', b[xf + 0x10:xf + 0x1c]); b[xf + 0x10:xf + 0x1c] = struct.pack('>3f', *(v * k for v in t))
        r = struct.unpack('>3f', b[xf + 0x20:xf + 0x2c]); b[xf + 0x20:xf + 0x2c] = struct.pack('>3f', *(v * RAD for v in r))
    return nn
def _scale_skn2(b, at, k):
    """skn2 (CPU skinning): +0x20 [u16 nA][u16 nB][u8 0][u8 0][u8 frac][u8 0][u32 offA][u32 offB] (offsets from +0x20).
    A = single-bone records 0x50 (0x40 runtime matrix + [src][dst][u16 node][u16 count][u8 phase]); B = two-bone records 0xa0
    (0x80 + [src][weights u8 pairs][dst][u16 node1][u16 node2][u16 count][u8 phase]). phase = 0/4/8: the vertex data starts that
    many bytes after src (and dst), keeping 12-byte vertices on GA's 32-byte copy grid. src = count x (pos xyz, normal xyz) s16 in model
    space with 'frac' fraction bits (GA 11, GB3 5). Requantize to GA's 11 bits, positions x k."""
    if b[at:at + 4] != b'skn\0': return 0
    nskin = struct.unpack('>I', b[at + 4:at + 8])[0]; s = 0x20; n = 0
    for _ in range(nskin):
        while s > 0x20 and at + s + 0x10 <= len(b) and not (b[at + s + 4:at + s + 6] == b'\0\0' and b[at + s + 7] == 0 and b[at + s + 8:at + s + 12] in (b'\0\0\0\x30', b'\0' * 4)):
            s += 0x20
        nA, nB, fr, oA, oB = struct.unpack('>HHIII', b[at + s:at + s + 0x10]); f = (fr >> 8) & 0xff; end = s + 0x10
        r = (1 << (GA_POS - 48)) / (1 << f)
        recs = [(s + oA + 0x50 * i + 0x40, 0) for i in range(nA)] + [(s + oB + 0xa0 * i + 0x80, 1) for i in range(nB)]
        for d, two in recs:
            src = struct.unpack('>I', b[at + d:at + d + 4])[0]; cnt = struct.unpack('>H', b[at + d + (16 if two else 10):at + d + (18 if two else 12)])[0]
            src += b[at + d + (18 if two else 12)]
            end = max(end, d + 20, s + src + 12 * cnt)
            if two: end = max(end, s + struct.unpack('>I', b[at + d + 4:at + d + 8])[0] + 2 * cnt)
            if f == GA_POS - 48: continue
            p = at + s + src; nc = 6 * cnt; vals = struct.unpack('>%dh' % nc, b[p:p + 2 * nc])
            nv = [max(-32768, min(32767, round(v * (r * k if j % 6 < 3 else r)))) for j, v in enumerate(vals)]
            b[p:p + 2 * nc] = struct.pack('>%dh' % nc, *nv); n += 1
        b[at + s + 6] = GA_POS - 48; s = (end + 0x1f) // 0x20 * 0x20
    return n
def scale_gaf(g, k=0.01, log=print):
    """GAF tracks: +0x10 type = s16 fraction bits + 48 (64 = float / event tracks, left alone), +0x14 mask (1 translate,
    4 rotate, 2 scale; values in that order), key = [f32 frame][value ptr][tangent ptr]; value = comps s16, tangent =
    2 x comps s16 ([in][out]). Translation x k, rotation degrees -> radians; each track's precision is raised as far as its values allow (max type 62).
    Value / tangent records are shared between keys, so each address is converted once."""
    b = bytearray(g); to = struct.unpack('>I', b[4:8])[0]; n, ntr, nk = struct.unpack('>HHH', b[0x0a:0x10]); t0 = to + 12 * n
    done = {}; nt = clash = 0
    for i in range(ntr):
        tr = t0 + 108 * i; ty, mask = struct.unpack('>II', b[tr + 0x10:tr + 0x18])
        if not 48 <= ty < 64 or not mask & 7: continue
        comps = 3 * bin(mask & 7).count('1'); kp, kc = struct.unpack('>IH', b[tr + 4:tr + 10])
        recs = []
        for j in range(kc):
            f, v, t = struct.unpack('>fII', b[kp + 12 * j:kp + 12 * j + 12])
            if v: recs.append((v, comps, 1))
            if t: recs.append((t, comps, 2))
        order = [x for x, bit in (('t', 1), ('r', 4), ('s', 2)) if mask & bit]
        def mul(c):
            x = order[(c % comps) // 3]
            return k if x == 't' else RAD if x == 'r' else 1.0
        vals = {a: struct.unpack('>%dh' % (n_ * c_), b[a:a + 2 * n_ * c_]) for a, c_, n_ in recs}
        peak = max([abs(x * mul(j % comps)) for a, c_, n_ in recs for j, x in enumerate(vals[a])] + [1])
        d = 0
        while ty + d < 62 and peak * (1 << (d + 1)) < 32000: d += 1
        for a, c_, n_ in recs:
            if a in done:
                if done[a] != (ty, mask, d): clash += 1
                continue
            done[a] = (ty, mask, d)
            nv = [max(-32768, min(32767, round(x * mul(j % comps) * (1 << d)))) for j, x in enumerate(vals[a])]
            b[a:a + 2 * len(nv)] = struct.pack('>%dh' % len(nv), *nv)
        struct.pack_into('>I', b, tr + 0x10, ty + d); nt += 1
    log('scale_gaf: %d tracks, %d shared records with conflicting formats' % (nt, clash)); return bytes(b)
