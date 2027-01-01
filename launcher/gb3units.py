"""gb3model.py - research helpers for GB3 (GOGJB2) -> GA model/motion conversion (2026-12-01, Wyper/Hina phase 0).

GB3 names every node / mesh / texture with a Maya namespace prefix ('smk:Body_Pelvis', 'tsg:...', 'arm:...'). GA's engine
looks bones up by exact name (main.dol 0x802e3860 table: Body_Pelvis, Head_Face, LHand_Plam, ...) and GAF tracks bind to
nodes by name, so the prefixes have to go. strip_gmf / strip_gaf remove a leading '<ns>:' from every NUL-terminated name
in place (string moved left, tail zero-filled), so no pointer or size changes.

usage: py gb3model.py in.gmf out.gmf      (or .gaf)"""
import re, struct, sys

NS = re.compile(rb'([a-z][a-z0-9]{1,7}):(?=[A-Za-z_])')

def _strip_runs(b, lo=0, hi=None, only=None):
    """strip '<ns>:' at the start of every printable NUL-terminated run inside b[lo:hi]; returns count"""
    hi = len(b) if hi is None else hi; n = 0
    for m in list(re.finditer(rb'[\x21-\x7e]{3,}\x00', bytes(b[lo:hi]))):
        s = lo + m.start(); e = lo + m.end() - 1          # e = NUL
        if s > 0 and 0x21 <= b[s - 1] <= 0x7e: continue    # not a run start
        k = NS.match(bytes(b[s:e]))
        if not k or (only and k.group(1) not in only): continue
        cut = len(k.group(0)); b[s:e + 1] = b[s + cut:e + 1] + bytes(cut); n += 1
    return n

def main_ns(g):
    """the character's own namespace = prefix of the first node name ('hna' for 'hna:origin')"""
    m = re.search(rb'\x00([a-z][a-z0-9]{1,7}):origin\x00', g); return m.group(1) if m else None

def strip_gmf(g, only='main'):
    """only='main': strip the character's own namespace only. Other namespaces stay: Hina's model also holds a full second
    skeleton 'flb:Body_Pelvis'... (and 'jng:' shapes); stripping those makes duplicate node names that GB3 motions animate."""
    if only == 'main': only = {main_ns(g)}
    b = bytearray(g); n = _strip_runs(b, only=only); return bytes(b), n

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
RAD = math.pi / 180   # GB3 motion rotations are degrees, GA's radians (Body_Belly idle: GB3 8.08, GA 0.141)
# material colour (gpl2 blob word 1): GA RGBA8 7f7f7f = x1.0; GB3's 16-bit 'ffff' reads as x2 (washed-out white skin).
# The 4th byte is alpha with GB3's mesh flags (0x18 made Wyper see-through), so opaque.
MAT_RGBA = bytes([0x7f, 0x7f, 0x7f, 0xff])
GA_POS = 0x3b     # GA / Rush position arrays: s16 with 11 fraction bits, metres. GB3: 0x35 / 0x36 (5 / 6 bits), centimetres.

def _scale_positions(b, at, size, k, log):
    """gpl2 at b[at:at+size]: every blob's position array (header word 0 -> [u32 data off][u16 count][u8 fmt][u8 comps])"""
    nm, tab = struct.unpack('>II', b[at + 12:at + 20]); n = 0; seen = set()
    hdrs = []
    for i in range(nm):
        d = struct.unpack('>I', b[at + tab + 8 * i:at + tab + 8 * i + 4])[0]; blob = at + d
        # word 0 = positions (comps 3) or position+normal (6, skinned); a skinned blob's word 3 is a second pos+normal
        # array (skinning output) in the same format - both converted
        ws = struct.unpack('>4I', b[blob:blob + 16])
        hdrs += [(blob, blob + w, wi) for wi, w in enumerate(ws) if w and (wi == 0 or (wi == 3 and b[blob + w + 7] == 6))]
    for blob, h, wi in hdrs:
        off, cnt, fmt, comps = struct.unpack('>IHBB', b[h:h + 8])
        if wi == 3:                     # = the normal view (+6 bytes) of word 0's interleaved array: format byte only
            if 0x30 <= fmt < 0x3e: b[h + 6] = GA_POS
            continue
        if (blob + off) in seen: continue
        if comps not in (3, 6) or not 0x30 <= fmt < 0x3e or fmt == GA_POS: continue   # 6 = position + normal (skinned)
        seen.add(blob + off)
        f = fmt - 48; r = (1 << (GA_POS - 48)) / (1 << f); p = blob + off; nc = comps * cnt
        vals = struct.unpack('>%dh' % nc, b[p:p + 2 * nc])
        nv = [max(-32768, min(32767, round(v * (r * k if j % comps < 3 else r)))) for j, v in enumerate(vals)]
        b[p:p + 2 * nc] = struct.pack('>%dh' % nc, *nv); b[h + 6] = GA_POS; n += 1
    return n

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
    nskin = struct.unpack('>I', b[at + 4:at + 8])[0]; s = 0x20; n = 0      # +4 = number of skins; skins follow each other
    for _ in range(nskin):
        while s > 0x20 and at + s + 0x10 <= len(b) and not (b[at + s + 4:at + s + 6] == b'\0\0' and b[at + s + 7] == 0 and b[at + s + 8:at + s + 12] in (b'\0\0\0\x30', b'\0' * 4)):
            s += 0x20                                   # a skin can have trailing padding: find the next header
        nA, nB, fr, oA, oB = struct.unpack('>HHIII', b[at + s:at + s + 0x10]); f = (fr >> 8) & 0xff; end = s + 0x10
        r = (1 << (GA_POS - 48)) / (1 << f)
        recs = [(s + oA + 0x50 * i + 0x40, 0) for i in range(nA)] + [(s + oB + 0xa0 * i + 0x80, 1) for i in range(nB)]
        for d, two in recs:
            src = struct.unpack('>I', b[at + d:at + d + 4])[0]; cnt = struct.unpack('>H', b[at + d + (16 if two else 10):at + d + (18 if two else 12)])[0]
            src += b[at + d + (18 if two else 12)]     # flag byte = phase: src/dst are 32-aligned, the vertices start 0/4/8 bytes in
            end = max(end, d + 20, s + src + 12 * cnt)
            if two: end = max(end, s + struct.unpack('>I', b[at + d + 4:at + d + 8])[0] + 2 * cnt)
            if f == GA_POS - 48: continue
            p = at + s + src; nc = 6 * cnt; vals = struct.unpack('>%dh' % nc, b[p:p + 2 * nc])
            nv = [max(-32768, min(32767, round(v * (r * k if j % 6 < 3 else r)))) for j, v in enumerate(vals)]
            b[p:p + 2 * nc] = struct.pack('>%dh' % nc, *nv); n += 1
        b[at + s + 6] = GA_POS - 48; s = (end + 0x1f) // 0x20 * 0x20
    return n

def scale_gmf(g, k=0.01, log=print):
    """GB3 centimetres -> GA metres: node translations x k, position arrays requantized to GA's 11-bit format (x k)"""
    b = bytearray(g); np = nn = ns = 0
    for nm, at, sz in subfiles(g):
        if nm.endswith('.gpl2'): np += _scale_positions(b, at, sz, k, log)
        elif nm.endswith('.act2'): nn += _scale_act2(b, at, k)
        elif nm.endswith('.skn2'): ns += _scale_skn2(b, at, k)
    log('scale_gmf: %d position arrays, %d node transforms, %d skin blocks' % (np, nn, ns)); return bytes(b)

def scale_gaf(g, k=0.01, log=print):
    """GAF tracks: +0x10 type = s16 fraction bits + 48 (64 = float / event tracks, left alone), +0x14 mask (1 translate,
    4 rotate, 2 scale; values in that order), key = [f32 frame][value ptr][tangent ptr]; value = comps s16, tangent =
    2 x comps s16 ([in][out]). Translation x k, rotation degrees -> radians; each track's precision is raised as far as its values allow (max type 62).
    Value / tangent records are shared between keys, so each address is converted once."""
    b = bytearray(g); to = struct.unpack('>I', b[4:8])[0]; n, ntr, nk = struct.unpack('>HHH', b[0x0a:0x10]); t0 = to + 12 * n
    done = {}; nt = clash = 0
    for i in range(ntr):
        tr = t0 + 108 * i; ty, mask = struct.unpack('>II', b[tr + 0x10:tr + 0x18])
        if not 48 <= ty < 64 or not mask & 0x47: continue
        comps = 3 * bin(mask & 7).count('1') + (1 if mask & 0x40 else 0);            # 2026-12-31: 0x40 = transparency, one more value; 0x20 = shown (a byte, never rescaled)
        kp, kc = struct.unpack('>IH', b[tr + 4:tr + 10])
        recs = []
        for j in range(kc):
            f, v, t = struct.unpack('>fII', b[kp + 12 * j:kp + 12 * j + 12])
            if v: recs.append((v, comps, 1))
            if t: recs.append((t, comps, 2))
        order = [x for x, bit in (('t', 1), ('r', 4), ('s', 2)) if mask & bit]
        def mul(c):   # per-component factor before the precision shift: translate x k, rotate degrees -> radians
            if (c % comps) // 3 >= len(order): return 1.0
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

def convert_gaf(g, ns, log=print):
    """ns = the model's main namespace (main_ns of its GMF), e.g. b'hna'"""
    g, n = strip_gaf(g, {ns}); log('strip: %d names' % n); return scale_gaf(g, 0.01, log)

def convert_gmf(g, log=print):
    g, n = strip_gmf(g); log('strip: %d names' % n); g = scale_gmf(g, 0.01, log)
    return set_mesh_color(g, MAT_RGBA, log)     # GB3 'ffff' 16-bit white material colour = overbright in GA

if __name__ == '__main__':
    src = open(sys.argv[1], 'rb').read()
    out, n = (strip_gaf if src[:4] == b'\x02\x40\x31\x46' else strip_gmf)(src)
    open(sys.argv[2], 'wb').write(out); print('stripped', n, 'names')

def set_mesh_hdr(g, fn, log=print):
    """experiment helper: rewrite every gpl2 blob's header bytes +0x14..+0x17 with fn(old4) -> new4 (None = keep)"""
    b = bytearray(g); n = 0
    for nm, at, sz in subfiles(g):
        if not nm.endswith('.gpl2') or b[at:at + 4] != b'\x01\x40\x31\x11': continue
        nmz, tab = struct.unpack('>II', b[at + 12:at + 20])
        if tab != 0x14: continue
        for i in range(nmz):
            blob = at + struct.unpack('>I', b[at + tab + 8 * i:at + tab + 8 * i + 4])[0]
            if struct.unpack('>I', b[blob:blob + 4])[0] != 0x18: continue
            new = fn(bytes(b[blob + 0x14:blob + 0x18]))
            if new: b[blob + 0x14:blob + 0x18] = new; n += 1
    log('set_mesh_hdr: %d meshes' % n); return bytes(b)

def set_mesh_color(g, rgba=MAT_RGBA, log=print):
    """experiment / fix: every blob's one-entry colour array (header word 1: [off][count 1][fmt][comps]); GB3 = fmt 0x00 c3
    'ffff' (16-bit white), GA = fmt 0x50 c4 RGBA8 7f7f7f + per-mesh alpha. Rewritten in place (4 bytes)."""
    b = bytearray(g); n = 0
    for nm, at, sz in subfiles(g):
        if not nm.endswith('.gpl2') or b[at:at + 4] != b'\x01\x40\x31\x11': continue
        nmz, tab = struct.unpack('>II', b[at + 12:at + 20])
        for i in range(nmz):
            blob = at + struct.unpack('>I', b[at + tab + 8 * i:at + tab + 8 * i + 4])[0]
            if struct.unpack('>I', b[blob:blob + 4])[0] != 0x18: continue
            h = blob + struct.unpack('>I', b[blob + 4:blob + 8])[0]; off, cnt, fmt, c = struct.unpack('>IHBB', b[h:h + 8])
            if cnt != 1 or fmt != 0: continue
            b[blob + off:blob + off + 4] = rgba; b[h + 6] = 0x50; b[h + 7] = 4; n += 1
    log('set_mesh_color: %d meshes' % n); return bytes(b)
