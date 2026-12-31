import struct, zlib

def _wv(out, v):
    while v >= 0x80: out.append((v & 0x7f) | 0x80); v >>= 7
    out.append(v)
def _rv(d, p):
    v = s = 0
    while True:
        b = d[p]; p += 1; v |= (b & 0x7f) << s; s += 7
        if b < 0x80: return v, p

def pack(ops, lits, tlen):
    o = bytearray()
    for k, a, b in ops: _wv(o, k); _wv(o, a); _wv(o, b)
    z = zlib.compress(bytes(o) + b'\xff\xff\xff\xff' + bytes(lits), 9)
    return b'PDL1' + struct.pack('<III', len(ops), tlen, len(z)) + z

def apply(delta, refs):
    """refs: list of bytes-like objects (bytes / mmap)"""
    assert delta[:4] == b'PDL1'
    n, tlen, zl = struct.unpack('<III', delta[4:16]); z = zlib.decompress(delta[16:16 + zl])
    p = 0; ops = []
    for _ in range(n):
        k, p = _rv(z, p); a, p = _rv(z, p); b, p = _rv(z, p); ops.append((k, a, b))
    assert z[p:p + 4] == b'\xff\xff\xff\xff'; lp = p + 4
    out = bytearray()
    for k, a, b in ops:
        if k == 0: out += z[lp:lp + a]; lp += a
        else: out += refs[k - 1][a:a + b]
    assert len(out) == tlen, (len(out), tlen)
    return bytes(out)

def _win(buf, lo, hi):
    import numpy as np
    return np.ndarray(shape=(hi - lo - 7,), dtype='<u8', buffer=buf, offset=lo, strides=(1,))
K = 0x9E3779B97F4A7C15
MASK = 31; MINM = 24

def _anchors(buf, chunk=1 << 23):
    import numpy as np
    n = len(buf); pos = []; hs = []
    for lo in range(0, n - 7, chunk):
        hi = min(n, lo + chunk + 7); w = _win(buf, lo, hi)
        h = (w * np.uint64(K)) >> np.uint64(32)
        sel = np.nonzero(((h & np.uint64(MASK)) == 0) & (w != 0))[0]
        pos.append(sel.astype(np.int64) + lo); hs.append((h[sel]).astype(np.uint32))
    return (np.concatenate(pos) if pos else np.zeros(0, np.int64)), (np.concatenate(hs) if hs else np.zeros(0, np.uint32))

class Index:
    def __init__(self, refs):
        import numpy as np
        self.refs = refs; P = []; H = []; R = []
        for i, r in enumerate(refs):
            p, h = _anchors(r); P.append(p); H.append(h); R.append(np.full(len(p), i, np.int32))
        P = np.concatenate(P); H = np.concatenate(H); R = np.concatenate(R)
        o = np.argsort(H, kind='stable'); self.H = H[o]; self.P = P[o]; self.R = R[o]

def _ext(a, ai, b, bi, fwd, limit):
    """length of the equal run starting at a[ai] / b[bi], forward (or backward when fwd is False), up to limit"""
    import numpy as np
    n = 0; step = 4096
    while n < limit:
        m = min(step, limit - n)
        if fwd: x = np.frombuffer(a, np.uint8, m, ai + n); y = np.frombuffer(b, np.uint8, m, bi + n)
        else:   x = np.frombuffer(a, np.uint8, m, ai - n - m); y = np.frombuffer(b, np.uint8, m, bi - n - m)
        ne = np.nonzero(x != y)[0]
        if len(ne): return n + ((int(ne[0])) if fwd else (m - 1 - int(ne[-1])))
        n += m
    return n

def make(target, idx, maxcand=6):
    import numpy as np
    t = bytes(target); tp, th = _anchors(t); ops = []; lits = bytearray(); cur = 0
    for q, h in zip(tp.tolist(), th.tolist()):
        if q < cur: continue
        hk = np.uint32(h); lo = int(np.searchsorted(idx.H, hk, 'left')); hi = int(np.searchsorted(idx.H, hk, 'right'))
        if hi == lo or hi - lo > 64: continue
        best = (0, 0, 0, 0)
        for c in range(lo, min(hi, lo + maxcand)):
            r = int(idx.R[c]); rp = int(idx.P[c]); R = idx.refs[r]
            f = _ext(t, q, R, rp, True, min(len(t) - q, len(R) - rp, 1 << 20))
            if f < 8: continue
            bk = _ext(t, q, R, rp, False, min(q - cur, rp, 1 << 20))
            L = f + bk
            if L > best[0]: best = (L, r, rp - bk, q - bk)
        if best[0] >= MINM:
            L, r, rs, ts = best
            if ts > cur: lits += t[cur:ts]; ops.append((0, ts - cur, 0))
            ops.append((r + 1, rs, L)); cur = ts + L
    if cur < len(t): lits += t[cur:]; ops.append((0, len(t) - cur, 0))
    return pack(ops, lits, len(t)), sum(a for k, a, b in ops if k == 0)
