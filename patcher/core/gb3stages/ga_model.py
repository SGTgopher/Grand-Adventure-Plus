import struct, re
import numpy as np
u32 = lambda b, o: struct.unpack('>I', b[o:o + 4])[0]
def subfiles(g):
    """(name, offset, size) of every file in every FileComb sub-model of a GMF"""
    out = []
    for m in re.finditer(b'FileComb', g):
        a = m.start(); n = u32(g, a + 8); p = a + 0x20
        for i in range(n):
            nm = g[p:p + 0x40].split(b'\0')[0].decode(errors='replace'); sz = u32(g, p + 0x40)
            out.append((nm, p + 0x60, sz)); p += 0x60 + sz
    return out
def _rot(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]); Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X
def nodes(g, at):
    """world bind matrices (n,4,4), parent list and names of an act2 skeleton (entry +0x18 = name offset)"""
    nn, nt = u32(g, at + 8), u32(g, at + 16); par, L = [], []; names = []
    for i in range(nn):
        e = at + nt + 0x24 * i; xf = at + u32(g, e); p = u32(g, e + 0xc)
        par.append(p // 0x24 - 1 if p else -1); names.append(g[at + u32(g, e + 0x18):at + u32(g, e + 0x18) + 64].split(b'\0')[0].decode(errors='replace'))
        f = struct.unpack('>12f', g[xf + 0x10:xf + 0x40])
        t, r, s = np.array(f[0:3]), f[4:7], np.array(f[7:10])
        if not np.all(np.isfinite(s)) or not s.any(): s = np.ones(3)
        M = np.eye(4); M[:3, :3] = _rot(*r) @ np.diag(s); M[:3, 3] = t; L.append(M)
    W = []
    for i in range(nn): W.append(W[par[i]] @ L[i] if 0 <= par[i] < i else L[i])
    nodes.names = names
    return np.array(W) if W else np.zeros((0, 4, 4)), par
def arr(g, b, w):
    if not w: return None
    off, cnt, fmt, comps = struct.unpack('>IHBB', g[b + w:b + w + 8]); ty, fr = fmt >> 4, fmt & 15
    if not cnt or not comps: return None
    if ty == 3: v = np.frombuffer(g, '>i2', cnt * comps, b + off).astype(float) / (1 << fr)
    elif ty == 2: v = np.frombuffer(g, '>u2', cnt * comps, b + off).astype(float) / (1 << fr)
    elif ty == 1: v = np.frombuffer(g, 'i1', cnt * comps, b + off).astype(float) / (1 << fr)
    elif ty == 0: v = np.frombuffer(g, 'u1', cnt * comps, b + off).astype(float) / (1 << fr)
    elif ty == 4: v = np.frombuffer(g, '>f4', cnt * comps, b + off).astype(float)
    elif ty == 5: v = np.frombuffer(g, 'u1', cnt * comps, b + off).astype(float) / 255
    else: raise ValueError('array format %#x' % fmt)
    return v.reshape(cnt, comps)
def dl(g, p, size, vcd):
    """GX display list -> triangles of (mtx, pos, nrm, clr, uv, uv1) index tuples. VCD bits: 0 matrix byte, 3 pos, 5 normal,
    7 colour (seen on the world-map sea), 9 colour 1, 11 uv, 13 second uv index (only switches the eye pupil pass on; the game reads uv set 1 through the TEX0 index), 15.. more uvs
    (read past); the bit below each = 16-bit index. (Before 2026-12-09 bit 13 was not read: eye meshes came out scrambled.)"""
    end = p + size
    fl = [(0, 1)] + [(b, 2 if vcd & (1 << (b - 1)) else 1) for b in range(3, 27, 2)]
    fl = [(bit, sz) for bit, sz in fl if (vcd >> bit) & 1]
    tris = []
    while p < end and g[p] in (0x80, 0x90, 0x98, 0xa0):
        op = g[p]; c = struct.unpack('>H', g[p + 1:p + 3])[0]; q = p + 3; V = []
        for _ in range(c):
            v = {0: 0, 3: 0, 5: 0, 7: -1, 9: -1, 11: 0, 13: -1}
            for bit, sz in fl: v[bit] = g[q] if sz == 1 else struct.unpack('>H', g[q:q + 2])[0]; q += sz
            V.append((v[0], v[3], v[5], v[7], v[11], v[13] if v[13] >= 0 else v[11]))
        if op == 0x90: tris += [V[i:i + 3] for i in range(0, c - 2, 3)]
        elif op == 0x80:
            for i in range(0, c - 3, 4): tris += [V[i:i + 3], [V[i], V[i + 2], V[i + 3]]]
        elif op == 0x98: tris += [V[i:i + 3] if i % 2 == 0 else [V[i + 1], V[i], V[i + 2]] for i in range(c - 2)]
        else: tris += [[V[0], V[i], V[i + 1]] for i in range(1, c - 1)]
        p = q
    return tris
def blobs(g, at):
    nm, tab = u32(g, at + 12), u32(g, at + 16); out = []
    for i in range(nm):
        d, xo = struct.unpack('>II', g[at + tab + 8 * i:at + tab + 8 * i + 8]); b = at + d
        name = g[at + xo:at + xo + 64].split(b'\0')[0].decode(errors='replace')
        ws = struct.unpack('>5I', g[b:b + 20])
        P = arr(g, b, ws[0])
        if P is None: continue
        UV = arr(g, b, ws[2]); skinned = P.shape[1] == 6
        nuv = g[b + 0x14]
        UV1 = arr(g, b, ws[2] + 16) if ws[2] and nuv >= 2 else None
        if skinned: N = P[:, 3:6]; P = P[:, :3]
        else: N = arr(g, b, ws[3])
        col = arr(g, b, ws[1])
        flags = (g[b + 0x15] << 16) | struct.unpack('>H', g[b + 0x16:b + 0x18])[0]
        oid = int(round(col[0, 3] * 255)) if col is not None and col.shape[1] == 4 else 0
        o = ws[4]
        if not o: continue
        n = struct.unpack('>H', g[b + o + 8:b + o + 10])[0]
        mat = 0; mat2 = -1; vcd = 0; slots = {}; tris = []; vcds = []; mats2 = []
        for r in range(n):
            rec = g[b + o + 12 + 16 * r:b + o + 28 + 16 * r]; k = rec[0]
            if k == 1:
                v = struct.unpack('>H', rec[6:8])[0]
                if v & 0x2000: mat2 = v & 0xfff
                else: mat = v; mat2 = -1
            elif k == 2: vcd = u32(rec, 4); vcds.append(vcd)
            elif k == 4: nd, sl = struct.unpack('>HH', rec[4:8]); slots[sl] = nd
            do, ds = struct.unpack('>II', rec[8:16])
            if k in (1, 2, 4) and ds: tt = dl(g, b + do, ds, vcd); tris += [(t, mat) for t in tt]; mats2 += [mat2] * len(tt)
        if tris: out.append(dict(name=name, P=P, N=N, UV=UV, col=col, skinned=skinned, slots=slots, tris=tris, mat2=mats2, UV1=UV1, flags=flags, oid=oid,
                                 mtx_index=any(v & 1 for v in vcds), p_off=b + struct.unpack('>I', g[b + ws[0]:b + ws[0] + 4])[0] - at))
    return out
class SubModel:
    """one FileComb sub-model: meshes [dict(name, pos (n,3,3), nrm (n,3,3), uv (n,3,2), mat (n,))] and the raw tpl2 bytes"""
    def __init__(s, name, meshes, tpl, nodes):
        s.name, s.meshes, s.tpl, s.nodes = name, meshes, tpl, nodes
        s.ntris = sum(len(m['mat']) for m in meshes)
def load_sub(g, sf, sub):
    """GA and converted GB3 models store rigid and skinned vertices in model space (bind pose), so no node transform is applied"""
    W = np.zeros((0, 4, 4)); names = []
    if sub + '.act2' in sf:
        W, _ = nodes(g, sf[sub + '.act2'][0]); names = nodes.names
    byname = {n: W[i] for i, n in enumerate(names)}; nn = len(W)
    meshes = []
    for b in blobs(g, sf[sub + '.gpl2'][0]):
        if not b['skinned'] and not b['mtx_index'] and b['name'] in byname:
            M = byname[b['name']]; b['P'] = b['P'] @ M[:3, :3].T + M[:3, 3]
            if b['N'] is not None: b['N'] = b['N'] @ M[:3, :3].T
        P, N, U, C, Mt, VI, MB, U1, M2 = [], [], [], [], [], [], [], [], []
        nP = len(b['P']); nN = len(b['N']) if b['N'] is not None else 0; nU = len(b['UV']) if b['UV'] is not None else 0
        col = np.clip(b['col'] * 2, 0, 1) if b['col'] is not None and b['col'].shape[1] == 4 else np.ones((1, 4))
        col = col.copy(); col[:, 3] = 1.0
        for (t, mat), mat2 in zip(b['tris'], b['mat2']):
            if any(v[1] >= nP for v in t): continue
            UV1 = b['UV1'] if b.get('UV1') is not None else b['UV']
            U1.append([UV1[v[4]] if v[4] < len(UV1) else (0, 0) for v in t]); M2.append(mat2)
            P.append([b['P'][v[1]] for v in t])
            N.append([b['N'][v[2]] if v[2] < nN else (0, 1, 0) for v in t])
            C.append([col[v[3]] if 0 <= v[3] < len(col) else col[0] for v in t])
            U.append([b['UV'][v[4]] if v[4] < nU else (0, 0) for v in t]); Mt.append(mat)
            VI.append([v[1] for v in t]); MB.append([v[0] for v in t])
        if P:
            meshes.append(dict(name=b['name'], pos=np.array(P, np.float32), nrm=np.array(N, np.float32), uv=np.array(U, np.float32),
                               col=np.array(C, np.float32), mat=np.array(Mt), skinned=b['skinned'],
                               uv1=np.array(U1, np.float32), mat2=np.array(M2),
                               flags=b['flags'], oid=b['oid'],
                               vi=np.array(VI, np.int32), mb=np.array(MB, np.int32), blob=b))
    tpl = g[sf[sub + '.tpl2'][0]:sf[sub + '.tpl2'][0] + sf[sub + '.tpl2'][1]] if sub + '.tpl2' in sf else None
    m = SubModel(sub, meshes, tpl, nn) if meshes else None
    if m: m.src = (g, sf)
    return m
def load_gmf(g):
    """{sub-model name: SubModel} for every sub-model that has drawable triangles"""
    sf = {n: (a, s) for n, a, s in subfiles(g)}
    out = {}
    for sub in sorted({n.rsplit('.', 1)[0] for n in sf if n.endswith('.gpl2')}):
        try:
            m = load_sub(g, sf, sub)
            if m is not None: out[sub] = m
        except Exception as e:
            out[sub] = e
    return out
