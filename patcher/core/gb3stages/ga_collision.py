import struct
import numpy as np
U = struct.unpack_from
NOFLOOR = -3.4028234663852886e38
WATER = (17, 18)
class Block:
    """one HitStage at offset at"""
    def __init__(s, h, at):
        s.at = at; arr = lambda o: U('>HxxI', h, at + o)
        n, o = arr(0); s.ov = o; s.V = np.frombuffer(h, '>f4', n * 3, o).reshape(-1, 3).astype(float)
        n, o = arr(0x28); s.on = o; s.N = np.frombuffer(h, '>f4', n * 3, o).reshape(-1, 3).astype(float)
        n, s.op = arr(0x30); s.P = [bytes(h[s.op + 56 * k:s.op + 56 * k + 56]) for k in range(n)]
        s.idx = [list(U('>%dH' % (r[3] & 15), r, 4)) for r in s.P]; s.kind = [r[14] for r in s.P]; s.surf = [r[15] for r in s.P]
        s.w, s.type = U('>HH', h, at + 0x80); s.d, = U('>I', h, at + 0x108); s.half = U('>2f', h, at + 0x8c); s.size = U('>2f', h, at + 0x94)
        n, s.oh = arr(0x38); s.H = np.frombuffer(h, '>f4', n, s.oh).astype(float).reshape(s.d + 1, s.w + 1)
        n, s.oc = arr(0x48); s.om, = U('>I', h, at + 0x84); s.map = np.frombuffer(h, '>u2', s.w * s.d, s.om).reshape(s.d, s.w).astype(int)
        s.cells = []; s.end = s.oc + 48 * n
        for k in range(n):
            c = bytes(h[s.oc + 48 * k:s.oc + 48 * k + 48]); a, pa = c[0x20], U('>I', c, 0x24)[0]; b, pb = c[0x28], U('>I', c, 0x2c)[0]
            s.cells.append((c, U('>%dH' % a, h, pa), U('>%dH' % b, h, pb))); s.end = max(s.end, pa + 2 * a, pb + 2 * b)

    def corners(s, k): return s.V[s.idx[k]]
    def solid(s, k): return s.kind[k] != 5 and s.surf[k] not in WATER and s.type not in (1, 2)
def blocks(h):
    n, o = U('>HxxI', h, 0x30)
    if n and h[o]: raise ValueError('an old collision file (Grand Battle layout), which the game does not read right')
    k, t = U('>II', h, 0xa4); return [Block(h, a) for a in [0] + [U('>I', h, t + 4 * i)[0] for i in range(k)]]
def _covers(q, b):
    """bool (deep, across): the cells whose box, 1/20 larger on every side, the polygon with corners q reaches"""
    (hx, hz), (sx, sz) = b.half, b.size; gx, gz = np.meshgrid(np.arange(b.w) * sx - hx, np.arange(b.d) * sz - hz)
    x0, x1, z0, z1 = gx - .05 * sx, gx + 1.05 * sx, gz - .05 * sz, gz + 1.05 * sz; p = q[:, [0, 2]]
    ok = (p[:, 0].max() > x0) & (p[:, 0].min() < x1) & (p[:, 1].max() > z0) & (p[:, 1].min() < z1)
    for i in range(len(p)):
        u, v = p[i], p[(i + 1) % len(p)]; nx, nz = v[1] - u[1], u[0] - v[0]; l = np.hypot(nx, nz)
        if l < 1e-6: continue
        nx, nz = nx / l, nz / l; d = p[:, 0] * nx + p[:, 1] * nz
        ok &= (d.max() > np.minimum(x0 * nx, x1 * nx) + np.minimum(z0 * nz, z1 * nz)) & (d.min() < np.maximum(x0 * nx, x1 * nx) + np.maximum(z0 * nz, z1 * nz))
    return ok
def _height(q, x, z, e=1e-3):
    """height of the polygon at the points (x, z) inside it, elsewhere nan"""
    out = np.full(np.shape(x), np.nan)
    for t in ([0, 1, 2], [0, 2, 3])[:len(q) - 2]:
        a, b, c = q[t]; d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(d) < 1e-9: continue
        u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d; v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d
        out = np.fmax(out, np.where((u >= -e) & (v >= -e) & (u + v <= 1 + e), u * a[1] + v * b[1] + (1 - u - v) * c[1], np.nan))
    return out
def _cells(b, Q, kind, surf, touched):
    """lists, heights and cells anew. Q: corners per polygon; touched: bool (deep, across), the cells something entered or left.
    -> (heights, map, [(48 bytes without its two offsets, floors, others)])"""
    A = np.empty((b.d, b.w), object)
    for j in range(b.d):
        for i in range(b.w): A[j, i] = ([], [])
    for k, q in enumerate(Q):
        if kind[k] is None: continue
        for j, i in np.argwhere(_covers(q, b)): A[j, i][kind[k] in (2, 5)].append(k)
    floor = [k for k in range(len(Q)) if kind[k] not in (2, 5, None) and surf[k] not in WATER]; fs = set(floor)
    pt = np.zeros((b.d + 1, b.w + 1), bool)
    for dj in (0, 1):
        for di in (0, 1): pt[dj:dj + b.d, di:di + b.w] |= touched
    H = b.H.copy(); jj, ii = np.nonzero(pt); need = {}
    if len(jj):
        x, z = ii * b.size[0] - b.half[0], jj * b.size[1] - b.half[1]; y = np.full(len(x), np.nan)
        ex, ez = .05 * b.size[0], .05 * b.size[1]
        for k in floor:
            for u in (-ex, 0, ex):
                for v in (-ez, 0, ez): y = np.fmax(y, _height(Q[k], x + u, z + v))
            for p in Q[k]: y = np.where((np.abs(x - p[0]) <= ex) & (np.abs(z - p[2]) <= ez), np.fmax(y, p[1]), y)
        H[jj, ii] = np.where(np.isnan(y), NOFLOOR, y)
        for j, i in zip(jj[np.isnan(y)], ii[np.isnan(y)]):
            L = [k for a in (j - 1, j) for c in (i - 1, i) if 0 <= a < b.d and 0 <= c < b.w for k in A[a, c][0] if k in fs]
            if L: need[j, i] = L
        while need:
            got = {}
            for j, i in need:
                n = [(abs(a) + abs(c), H[j + a, i + c]) for a in (-1, 0, 1) for c in (-1, 0, 1) if 0 <= j + a <= b.d and 0 <= i + c <= b.w and H[j + a, i + c] > -1e38]
                if n: m = min(n)[0]; got[j, i] = max(v for d, v in n if d == m)
            if not got: got = {p: max(float(Q[k][:, 1].max()) for k in L) for p, L in need.items()}
            for (j, i), v in got.items(): H[j, i] = v; del need[j, i]
    M = np.full((b.d, b.w), 0xffff); C = []; f4 = lambda v: float(np.float32(v))
    for j in range(b.d):
        for i in range(b.w):
            a, o = A[j, i]
            if not a and not o: continue
            M[j, i] = len(C); old = b.cells[b.map[j, i]] if b.map[j, i] != 0xffff else None
            if old and not touched[j, i] and list(old[1]) == a and list(old[2]) == o and np.array_equal(H[j:j + 2, i:i + 2], b.H[j:j + 2, i:i + 2]): C.append(old); continue
            q = H[j:j + 2, i:i + 2].ravel(); full = any(k in fs for k in a); wall = any(kind[k] == 2 for k in o); y = np.concatenate([Q[k][:, 1] for k in a + o])
            step = max(abs(q[u] - q[v]) for u in range(4) for v in range(u)) if full else 0
            cost = 0 if not full else (2 if step < 1 else 3 if step < 2 else 4 if step < 3 else 5) if wall else 1 if step < 1 else 2
            how = 5 if full and o else 6 if o else 3 if not full or step < 1e-3 else 2
            flags = 1 | (2 if o else 0) | (0 if full else 0x14) | (8 if any(surf[k] in WATER for k in a) else 0); g = j * (b.w + 1) + i
            C.append((struct.pack('>4BI2f4H2f', int(np.argmax(q)), int(np.argmin(q)), cost, how, flags, f4(y.max()), f4(y.min()), g, g + 1, g + b.w + 1, g + b.w + 2,
                                  f4(i * b.size[0] - b.half[0]), f4(j * b.size[1] - b.half[1])) + bytes([len(a), 0, 0, 0]) + bytes(4) + bytes([len(o), 0, 0, 0]) + bytes(4), tuple(a), tuple(o)))
            if max(len(a), len(o)) > 255: raise ValueError('too many collision pieces in one spot')
    return H, M, C
def _normal(q): n = np.cross(q[1] - q[0], q[2] - q[0]); l = np.linalg.norm(n); return n / l if l > 1e-12 else np.array([0, 1.0, 0])
def write(h, moves, fill=True, log=None, drop=(), extra=()):
    """the file with pieces moved: moves {(block, polygon): 4x4}. fill: close the holes left in the floor. log: a list that takes notes.
    drop: pieces taken off (they stay in the file, but no cell lists them any more); extra: new ones [(corners (3 or 4, 3), kind, surface)]"""
    B = blocks(h); out = bytearray(h); note = log.append if log is not None else lambda t: None

    free = []

    def give(a, b):
        """space an old table no longer needs"""
        a = (a + 15) // 16 * 16
        for f in list(free):
            if f[0] <= b + 15 and a <= f[1] + 15: a, b = min(a, f[0]), max(b, f[1]); free.remove(f)
        free.append((a, b))

    def room(size):
        f = min((f for f in free if f[1] - f[0] >= size), key=lambda f: f[1] - f[0], default=None)
        if f:
            free.remove(f); a = (f[0] + size + 15) // 16 * 16
            if a < f[1]: free.append((a, f[1]))
            return f[0]
        out.extend(bytes(-len(out) % 32)); o = len(out); out.extend(bytes(size)); return o
    for bi, b in enumerate(B):
        mv = {k: np.asarray(M, float) for (i, k), M in moves.items() if i == bi and not np.allclose(M, np.eye(4), atol=1e-7)}
        gone = {k for i, k in drop if i == bi}; mv = {k: M for k, M in mv.items() if k not in gone}; ext = [] if bi else [(np.asarray(q, float), k, x) for q, k, x in extra]
        if not mv and not gone and not ext: continue
        Q = [b.corners(k) for k in range(len(b.P))]; was = list(Q); P = [bytearray(r) for r in b.P]; kind, surf = list(b.kind), list(b.surf); touched = np.zeros((b.d, b.w), bool)
        V = [v for v in b.V]; N = [n for n in b.N]; users = {}; nusers = {}
        for k, ix in enumerate(b.idx):
            for v in ix: users.setdefault(v, set()).add(mv[k].tobytes() if k in mv else None)
            nusers.setdefault(U('>H', P[k], 12)[0], set()).add(k)
        floors = [b.surf[k] for k in range(len(b.P)) if b.kind[k] == 1 and b.surf[k] not in WATER]; new = {}; common = max(set(floors), key=floors.count) if floors else 3

        def normal(k, n):
            i = U('>H', P[k], 12)[0]
            if i < len(b.N) and nusers.get(i) == {k}: N[i] = n
            else: N.append(n); struct.pack_into('>H', P[k], 12, len(N) - 1)
        for k, M in mv.items():
            Q[k] = q = was[k] @ M[:3, :3].T + M[:3, 3]; tag = M.tobytes(); ix = []
            for v, p in zip(b.idx[k], q):
                if users[v] == {tag}: V[v] = p; ix.append(v)
                else:
                    if (v, tag) not in new: new[v, tag] = len(V); V.append(p)
                    ix.append(new[v, tag])
            struct.pack_into('>%dH' % len(ix), P[k], 4, *ix); a, c = _normal(was[k]), _normal(q); normal(k, c); struct.pack_into('>3f', P[k], 32, *q.mean(0))
            if kind[k] == 1 and a[1] > .5 and abs(c[1]) < .3: kind[k] = 2
            elif kind[k] == 2 and abs(a[1]) < .5 and c[1] > .7: kind[k], surf[k] = 1, common
            P[k][14], P[k][15] = kind[k], surf[k]
        if fill and not b.type:
            flush = _flush(b, set(mv) | gone); F, left = _holes(b, set(mv) | gone, flush); now = [Q[k] for k in mv if kind[k] == 1]
            F += [(was[k][t], b.surf[k]) for k in flush for t in ([0, 1, 2], [0, 2, 3])[:len(was[k]) - 2]]
            w = np.array([(i, j, 6 - i - j) for i in range(7) for j in range(7 - i)]) / 6

            def sunk(q):
                S = w @ q; y = np.full(len(S), np.nan)
                for x in now: y = np.fmax(y, _height(x, S[:, 0], S[:, 2]))
                return (y < S[:, 1] - .02).mean() >= .5
            F = [x for x in F if not sunk(x[0])]
            for q, s in F:
                n = _normal(q); r = bytearray(56); struct.pack_into('>I3H', r, 0, 3, len(V), len(V) + 1, len(V) + 2); struct.pack_into('>H', r, 12, len(N)); r[14], r[15] = 1, s
                struct.pack_into('>3f', r, 32, *q.mean(0)); V += list(q); N.append(n); P.append(r); Q.append(q); kind.append(1); surf.append(s); touched |= _covers(q, b)
            if F: note('%d new floor piece%s where it stood' % (len(F), '' if len(F) == 1 else 's'))
            if left: note('%d opening%s in the floor may be left where it stood' % (left, '' if left == 1 else 's'))
        for k in gone: kind[k] = None; touched |= _covers(was[k], b)
        for q, kd, x in ext:
            r = bytearray(56); struct.pack_into('>I', r, 0, len(q)); struct.pack_into('>%dH' % len(q), r, 4, *range(len(V), len(V) + len(q))); struct.pack_into('>H', r, 12, len(N)); c = _normal(q)
            kd = 2 if kd == 1 and abs(c[1]) < .3 else kd; r[14], r[15] = kd, x; struct.pack_into('>3f', r, 32, *q.mean(0)); V += list(q); N.append(c); P.append(r); Q.append(q); kind.append(kd); surf.append(x); touched |= _covers(q, b)
        for k in mv: touched |= _covers(was[k], b) | _covers(Q[k], b)
        if max(len(V), len(N), len(P)) > 0xfffe: raise ValueError('too many collision pieces')
        H, Mp, C = _cells(b, Q, kind, surf, touched)
        size = 48 * len(C) + 2 * sum(len(a) + len(o) for _, a, o in C); T = []
        for o, d, had, at in ((0, np.array(V, '>f4').tobytes(), 12 * len(b.V), b.ov), (0x28, np.array(N, '>f4').tobytes(), 12 * len(b.N), b.on), (0x30, b''.join(P), 56 * len(b.P), b.op)):
            if len(d) != had: give(at, at + had); at = None
            T.append((o, d, at))
        oc = b.oc if size <= b.end - b.oc else None
        if oc is None: give(b.oc, b.end)
        for o, d, at in sorted(T, key=lambda t: -len(t[1])):
            if at is None: at = room(len(d))
            out[at:at + len(d)] = d; struct.pack_into('>HxxI', out, b.at + o, len(d) // (56 if o == 0x30 else 12), at)
        V = np.array(V); struct.pack_into('>6f', out, b.at + 0x10, *V.max(0), *V.min(0)); out[b.oh:b.oh + 4 * H.size] = H.astype('>f4').tobytes()
        if (H > -1e38).any(): struct.pack_into('>2f', out, b.at + 0x40, H[H > -1e38].max(), H[H > -1e38].min())
        out[b.om:b.om + 2 * Mp.size] = Mp.astype('>u2').tobytes(); at = room(size) if oc is None else oc; L = at + 48 * len(C)
        if at == b.oc: out[at:b.end] = bytes(b.end - at)
        for n, (c, a, o) in enumerate(C):
            c = bytearray(c); struct.pack_into('>I', c, 0x24, L); struct.pack_into('>%dH' % len(a), out, L, *a); L += 2 * len(a)
            struct.pack_into('>I', c, 0x2c, L); struct.pack_into('>%dH' % len(o), out, L, *o); L += 2 * len(o); out[at + 48 * n:at + 48 * n + 48] = c
        struct.pack_into('>HxxI', out, b.at + 0x48, len(C), at); n7, o7 = U('>HxxI', h, b.at + 0x78)
        if n7 == len(b.V) and o7 + 28 * n7 <= len(h) and all(np.allclose(U('>3f', h, o7 + 28 * i), b.V[i], atol=1e-4) for i in range(n7)):
            for i in range(n7): struct.pack_into('>3f', out, o7 + 28 * i, *V[i])
    out.extend(bytes(-len(out) % 32)) if len(out) != len(h) else None
    return bytes(out)
def problems(h):
    """what would make the game trip over a collision file: [] when sound"""
    out = []
    for n, b in enumerate(blocks(h)):
        w = 'part %d: ' % n if n else ''
        if any(max(i) >= len(b.V) for i in b.idx): out.append(w + 'a polygon names a point that is not there')
        if any(U('>H', p, 12)[0] >= len(b.N) for p in b.P): out.append(w + 'a polygon names a normal that is not there')
        if any(k >= len(b.P) for _, a, o in b.cells for k in a + o): out.append(w + 'a cell lists a polygon that is not there')
        if (b.map[b.map != 0xffff] >= len(b.cells)).any(): out.append(w + 'the map names a cell that is not there')
        if not np.isfinite(b.V).all(): out.append(w + 'a point that is not a number')
        if out: continue
        for j, i in np.argwhere(b.map != 0xffff):
            c = b.cells[b.map[j, i]][0]; g = j * (b.w + 1) + i
            if U('>4H', c, 16) != (g, g + 1, g + b.w + 1, g + b.w + 2): out.append(w + 'a cell stands in the wrong place'); break
    return out
