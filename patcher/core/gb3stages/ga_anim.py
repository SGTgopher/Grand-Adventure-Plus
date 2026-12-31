import struct
import numpy as np
import ga_model as G
u32 = lambda b, o: struct.unpack('>I', b[o:o + 4])[0]
class Skeleton:
    def __init__(s, g, at):
        nn, nt = u32(g, at + 8), u32(g, at + 16); s.names, s.par, s.t, s.r, s.sc = [], [], [], [], []
        for i in range(nn):
            e = at + nt + 0x24 * i; xf = at + u32(g, e); p = u32(g, e + 0xc)
            s.par.append(p // 0x24 - 1 if p else -1)
            s.names.append(g[at + u32(g, e + 0x18):at + u32(g, e + 0x18) + 64].split(b'\0')[0].decode(errors='replace'))
            f = struct.unpack('>12f', g[xf + 0x10:xf + 0x40]); sc = np.array(f[7:10])
            if not np.all(np.isfinite(sc)) or not sc.any(): sc = np.ones(3)
            s.t.append(np.array(f[0:3])); s.r.append(np.array(f[4:7])); s.sc.append(sc)
        s.index = {n: i for i, n in enumerate(s.names)}
        s.Wbind = s.world({}); s.inv = np.linalg.inv(s.Wbind) if len(s.Wbind) else s.Wbind

    def world(s, over):
        """over: node index -> (t, r, sc) overrides -> world matrices (n,4,4)"""
        W = np.zeros((len(s.names), 4, 4))
        for i in range(len(s.names)):
            t, r, sc = over.get(i, (s.t[i], s.r[i], s.sc[i]))
            M = np.eye(4); M[:3, :3] = G._rot(*r) @ np.diag(sc); M[:3, 3] = t
            W[i] = W[s.par[i]] @ M if 0 <= s.par[i] < i else M
        return W
class Motion:
    def __init__(s, name, length, xf, vis, uv=None):
        s.name, s.length, s.xf, s.vis = name, length, xf, vis
        s.uv = uv or {}
        s.flip = {}
        s.shape = {}
        s.alpha = {}
def motions(g):
    """every motion of a GAF -> [Motion] (empty slots skipped)"""
    if g[:4] != b'\x02\x40\x31\x46': raise ValueError('not a GAF')
    to = u32(g, 4); n = struct.unpack('>H', g[0x0a:0x0c])[0]; out = []
    for sl in range(n):
        A, B, cnt, _ = struct.unpack('>IIHH', g[to + 12 * sl:to + 12 * sl + 12])
        if not cnt or not A or A >= len(g): continue
        name = g[A:A + 32].split(b'\0')[0].decode('latin1', 'replace'); xf = {}; vis = {}; uv = {}; flip = {}; shp = {}; alpha = {}; length = 0.0
        for k in range(cnt):
            r = g[B + 108 * k:B + 108 * k + 108]
            ln, kp, kc = struct.unpack('>fIH', r[:10]); ty, mask = struct.unpack('>II', r[0x10:0x18])
            node = r[0x24:0x44].split(b'\0')[0].decode('latin1'); length = max(length, ln)
            keys = [struct.unpack('>fII', g[kp + 12 * j:kp + 12 * j + 12]) for j in range(kc)]
            if not keys: continue
            fr = np.array([q[0] for q in keys], np.float32)
            if 0x30 <= ty <= 0x3f and mask == 0x1000:
                if node not in flip:
                    flip[node] = (fr, np.array([struct.unpack('>h', g[q[1]:q[1] + 2])[0] >> (ty & 15) for q in keys]))
            elif 0x30 <= ty <= 0x3f and mask == 0x200:
                tp = u32(r, 0x64); tn = g[tp:tp + 96].split(b'\0')[0].decode('latin1') if 0 < tp < len(g) else ''
                tn = tn.split(':')[-1] or '#%d' % u32(r, 0x0c)
                if tn == 'unitless': continue
                shp.setdefault(node, {})[tn] = (fr, np.array([struct.unpack('>h', g[q[1]:q[1] + 2])[0] for q in keys],
                                                             np.float32) / float(1 << (ty & 15)))
            elif 0x30 <= ty <= 0x3f and mask & 0xc67:
                parts = [(c, nc) for c, bit, nc in (('t', 1, 3), ('r', 4, 3), ('s', 2, 3), ('uv', 0x400, 2), ('w', 0x800, 1), ('a', 0x40, 1))
                         if mask & bit]
                nv = sum(nc for _, nc in parts); div = float(1 << (ty & 15))
                V = np.array([struct.unpack('>%dh' % nv, g[q[1]:q[1] + 2 * nv]) for q in keys], np.float32).reshape(len(keys), nv) / div
                d = xf.setdefault(node, {}) if mask & 7 else {}; o = 0
                for c, nc in parts:
                    if c in 'trs': d[c] = (fr, V[:, o:o + nc])
                    elif c == 'uv': uv[node] = (fr, V[:, o:o + nc])
                    elif c == 'a': alpha[node] = (fr, V[:, o])
                    o += nc
                if mask & 0x20: vis.setdefault(node, (fr, np.array([g[q[1] + 2 * nv] for q in keys])))
            elif ty == 0x40 and mask == 0x20:
                vis[node] = (fr, np.array([g[q[1]] for q in keys]))
        mo = Motion(name, length, xf, vis, uv); mo.flip = flip; mo.shape = shp; mo.alpha = alpha; mo.slot = sl; out.append(mo)
    return out
def _at(fr, V, f):
    """linear key interpolation, clamped"""
    if f <= fr[0]: return V[0]
    if f >= fr[-1]: return V[-1]
    j = int(np.searchsorted(fr, f, 'right')) - 1; a = (f - fr[j]) / max(fr[j + 1] - fr[j], 1e-6)
    return V[j] * (1 - a) + V[j + 1] * a
def pose(skel, mo, f):
    """world matrices of every node at frame f"""
    over = {}
    for node, d in mo.xf.items():
        i = skel.index.get(node)
        if i is None: continue
        t, r, sc = tuple(_at(*d[c], f) if c in d else dflt for c, dflt in (('t', skel.t[i]), ('r', skel.r[i]), ('s', skel.sc[i])))
        if 's5' in d: sc = sc * _at(*d['s5'], f)
        over[i] = (t, r, sc)
    return skel.world(over)
