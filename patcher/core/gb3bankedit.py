import struct, zlib, sys
import bankalign
from smkmodel import _dir, _put_dir
u32 = lambda b, o: struct.unpack('>I', b[o:o + 4])[0]; u16 = lambda b, o: struct.unpack('>H', b[o:o + 2])[0]

def comb(hd):
    assert hd[:8] == b'FileComb'; n = u32(hd, 8); o = 0x20; out = []
    for i in range(n):
        size = u32(hd, o + 0x40); out.append([hd[o:o + 0x60], hd[o + 0x60:o + 0x60 + size]]); o += 0x60 + size
    assert o == len(hd), (o, len(hd)); return hd[:0x20], out
def uncomb(head, files):
    out = bytearray(head)
    for h, d in files:
        d = bytes(d) + b'\xfd' * (-len(d) % 0x20); out += h[:0x40] + struct.pack('>I', len(d)) + h[0x44:] + d
    return bytes(out)
def strip(d):
    d = bytes(d)
    while d.endswith(b'\xfd'): d = d[:-1]
    return d
def lists(proj):
    offs = struct.unpack('>6I', proj[8:32]); nxt = u32(proj, 0); L = [proj[offs[i]:offs[i + 1]] for i in range(5)]; sfx = proj[offs[5]:nxt]
    return L, sfx
def ids(lst):
    o = 0; s = []
    while u16(lst, o) != 0xffff:
        h = u16(lst, o)
        if h & 0x8000: s += list(range(h & 0x7fff, u16(lst, o + 2) + 1)); o += 4
        else: s.append(h); o += 2
    return s
def used_ids(hd):
    head, F = comb(hd); L, sfx = lists(F[0][1]); return ids(L[0]), ids(L[1])

def add_slot_hd(hd, cue, new_m, new_s):
    head, F = comb(hd); proj, sdir, pool = strip(F[0][1]), strip(F[1][1]), strip(F[2][1])
    names = [f[0][:0x40].split(b'\0')[0] for f in F]; assert names[0].endswith(b'.proj') and names[1].endswith(b'.sdir') and names[2].endswith(b'.pool'), names
    L, sfx = lists(proj); assert u32(proj, u32(proj, 0)) == 0xffffffff
    def add(lst, v):
        o = 0
        while u16(lst, o) != 0xffff: o += 4 if u16(lst, o) & 0x8000 else 2
        return lst[:o] + struct.pack('>H', v) + b'\xff\xff'
    L =[bytes(x) for x in L]; A = add(L[0], new_m); B = add(L[1], new_s)
    def end(lst):
        o = 0
        while u16(lst, o) != 0xffff: o += 4 if u16(lst, o) & 0x8000 else 2
        return lst[:o + 2]
    parts = [A, B, end(L[2]), end(L[3]), end(L[4])]
    n = u16(sfx, 0); ent = bytearray(sfx[:4 + 10 * n]); old_m = u16(ent, 4 + 10 * cue + 2); struct.pack_into('>H', ent, 4 + 10 * cue + 2, new_m)
    body = bytearray(proj[:0x28]); offs = []
    for p in parts: offs.append(len(body)); body += p
    body += bytes(-len(body) % 4); offs.append(len(body)); body += ent; body += bytes(-len(body) % 4)
    struct.pack_into('>I', body, 0, len(body)); struct.pack_into('>6I', body, 8, *offs); body += b'\xff\xff\xff\xff'
    mo, ao = u32(pool, 0), u32(pool, 4); o = mo; src = None
    while u32(pool, o) != 0xffffffff:
        sz = u32(pool, o)
        if u16(pool, o + 4) == old_m: src = pool[o:o + sz]
        assert u16(pool, o + 4) != new_m; o += sz
    assert src is not None and ao in (0, o + 4), (hex(ao), hex(o))
    mac = bytearray(src); struct.pack_into('>H', mac, 4, new_m); hit = [k for k in range(8, len(mac), 8) if mac[k + 3] == 0x10]; assert len(hit) == 1
    old_s = u16(mac, hit[0] + 1); struct.pack_into('>H', mac, hit[0] + 1, new_s)
    npool = bytearray(pool[:o] + bytes(mac) + pool[o:])
    for k in (4, 8, 12):
        if u32(pool, k): struct.pack_into('>I', npool, k, u32(pool, k) + len(mac))
    o = 0; e = None
    while u32(sdir, o) != 0xffffffff:
        if u16(sdir, o) == old_s: e = sdir[o:o + 32]
        assert u16(sdir, o) != new_s; o += 32
    assert e is not None; nent = bytearray(e); struct.pack_into('>H', nent, 0, new_s)
    ns = bytearray(sdir[:o] + bytes(32) + sdir[o:])
    for k in range(0, o, 32): struct.pack_into('>I', ns, k + 28, u32(sdir, k + 28) + 32)
    info = sdir[u32(e, 28):u32(e, 28) + 40]; struct.pack_into('>I', nent, 28, len(ns)); ns[o:o + 32] = nent; ns += info
    return uncomb(head, [[F[0][0], bytes(body)], [F[1][0], bytes(ns)], [F[2][0], bytes(npool)]]), old_m, old_s

def repack(pre, hd, bd=None):
    """pack with a new HD (and optionally BD); same member layout rebuild as bankfix157.fix"""
    old = bytearray(pre); src_d, d = _dir(old, 0x800); r = {}
    for i in range(0, len(d) - 32, 4):
        if d[i + 8] in (0x6e, 0x78, 0x79, 0x7a, 0x7b) and d[i + 9:i + 12] == b'\0\0\0':
            nm = d[i + 28:i + 60].split(b'\0')[0]
            if nm and b'.' in nm and all(32 <= c < 127 for c in nm): r[nm.decode().split('.')[-1]] = i
    hX, hsz = struct.unpack('>II', d[r['HD']:r['HD'] + 8]); bX, bsz = struct.unpack('>II', d[r['BD']:r['BD'] + 8]); aX, asz = struct.unpack('>II', d[r['ACX']:r['ACX'] + 8]); assert hX == 0
    hp, bp, ap = 0x1000, 0x1000 + bX * 0x800, 0x1000 + aX * 0x800
    z = zlib.compress(bytes(hd), 9); hmem = bytes(old[hp:hp + 4]) + struct.pack('<II', len(hd), len(z)) + bytes(old[hp + 12:hp + 0x20]) + z
    assert old[hp:hp + 4] == bytes([0, 7, 0x42, 0]) and old[bp:bp + 4] == bytes([0, 0, 0x42, 0])
    if bd is None: bd = bytes(old[bp + 0x20:bp + bsz])
    bmem = bytes(old[bp:bp + 4]) + struct.pack('<II', len(bd), len(bd)) + bytes(old[bp + 12:bp + 0x20]) + bytes(bd)
    amem = bytes(old[ap:ap + asz]); pad = lambda b: b + bytes(-len(b) % 0x800)
    nbX = len(pad(hmem)) // 0x800; naX = nbX + len(pad(bmem)) // 0x800
    out = bytearray(bytes(old[:0x1000]) + pad(hmem) + pad(bmem) + amem); nd = bytearray(d)
    struct.pack_into('>II', nd, r['HD'], 0, len(hmem)); struct.pack_into('>II', nd, r['BD'], nbX, len(bmem)); struct.pack_into('>II', nd, r['ACX'], naX, asz)
    _put_dir(out, 0x800, src_d, d, bytes(nd), 0x800 - 0x20, 24); return bytes(out)

def add_slot(pre, cue, new_m, new_s):
    hd = bankalign.hd_of(pre); nhd, old_m, old_s = add_slot_hd(hd, cue, new_m, new_s); out = repack(pre, nhd)
    a = bankalign.samples(pre); b = bankalign.samples(out)
    assert len(b[3]) == len(a[3]) + 1 and [s['data'] for s in b[3][:-1]] == [s['data'] for s in a[3]] and [s['coef'] for s in b[3][:-1]] == [s['coef'] for s in a[3]]
    assert b[3][-1]['num'] == new_s and b[1]['cues'][cue][1] == new_m and len(b[1]['cues']) == len(a[1]['cues'])
    assert [c for i, c in enumerate(b[1]['cues']) if i != cue] == [c for i, c in enumerate(a[1]['cues']) if i != cue]
    src = [s for s in a[3] if s['num'] == old_s][0]; assert b[3][-1]['data'] == src['data'] and b[3][-1]['coef'] == src['coef']
    return out, src['k'], len(a[3])
