import struct

MAXV, MAXT = 64, 128

def layout(g):
    to = struct.unpack('>I', g[4:8])[0]
    n, ntr, nk = struct.unpack('>HHH', g[0x0a:0x10])
    t0 = to + 12 * n
    k0 = t0 + 108 * ntr
    d0 = k0 + 12 * nk
    return to, n, ntr, nk, t0, k0, d0

def entry(g, s):
    to = layout(g)[0]
    return struct.unpack('>IIHH', g[to + 12 * s:to + 12 * s + 12])

def tracks(g, s):
    A, B, cnt, z = entry(g, s)
    return [g[B + 108 * k:B + 108 * k + 108] for k in range(cnt)]

def track_name(r):
    return r[0x24:0x44].split(b'\0')[0].decode('latin1')

def node_names(g):
    n = layout(g)[1]; out = set()
    for s in range(n):
        if entry(g, s)[2]:
            out.update(track_name(r) for r in tracks(g, s))
    return out

def check(g):
    """every motion lies in the counted track region, every key array in the counted key region, counts match"""
    to, n, ntr, nk, t0, k0, d0 = layout(g)
    uniq = {}
    for s in range(n):
        A, B, c, z = entry(g, s)
        if c:
            assert t0 <= B and B + 108 * c <= k0, ('motion outside track region', s, hex(B))
            uniq[B] = c
    assert sum(uniq.values()) <= ntr, ('track count', sum(uniq.values()), ntr)
    keys = 0
    for k in range(ntr):
        r = g[t0 + 108 * k:t0 + 108 * k + 108]
        kp, kc = struct.unpack('>IH', r[4:10])
        if kc:
            assert k0 <= kp and kp + 12 * kc <= d0, ('keys outside key region', k, hex(kp))
        keys += kc
        for j in range(kc):
            t, p1, p2 = struct.unpack('>fII', g[kp + 12 * j:kp + 12 * j + 12])
            assert p1 < len(g) and p2 < len(g)
    assert keys == nk, ('key count', keys, nk)
    return True

def transplant_many(dst, jobs, keep=None, ptrs=False):
    """jobs: list of (src_bytes, src_slot, dst_slot, new_name). Returns (new dst bytes, report list).
    r160: ptrs=True keeps face-shape tracks: +0x20 links to the next shape track of the same node inside the same motion (re-pointed
    to its copy; the linked track must be kept too) and +0x64 points to the '<chr>_shape:<target>' string (copied into the tail)."""
    dst = bytes(dst)
    keep = node_names(dst) if keep is None else keep
    to, n, ntr, nk, t0, k0, d0 = layout(dst)
    new_tracks, new_keys, tail = bytearray(), bytearray(), bytearray()
    entries, report = [], []
    for src, ss, ds, name in jobs:
        recs, dropped = [], []
        src_B = entry(src, ss)[1]; src_idx = []
        for k, r in enumerate(tracks(src, ss)):
            p20 = struct.unpack('>I', r[0x20:0x24])[0]; p64 = struct.unpack('>I', r[0x64:0x68])[0]
            if track_name(r) in keep and (ptrs or (not p20 and not p64)):
                recs.append(r); src_idx.append(k)
            else:
                dropped.append(track_name(r))
        spans = []
        for r in recs:
            kp, kc = struct.unpack('>IH', r[4:10])
            for j in range(kc):
                t, p1, p2 = struct.unpack('>fII', src[kp + 12 * j:kp + 12 * j + 12])
                if p1: spans.append((p1, min(p1 + MAXV, len(src))))
                if p2: spans.append((p2, min(p2 + MAXT, len(src))))
        spans.sort(); merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], b)
            else: merged.append([a, b])
        where = {}
        for a, b in merged:
            while len(tail) % 4: tail.append(0)
            where[a] = len(tail); tail += src[a:b]
        def tail_off(p):
            for a, b in merged:
                if a <= p < b: return where[a] + (p - a)
            raise ValueError('pointer %#x outside copied spans' % p)
        first_track = len(new_tracks) // 108
        for r in recs:
            r = bytearray(r)
            if ptrs:
                p20 = struct.unpack('>I', r[0x20:0x24])[0]; p64 = struct.unpack('>I', r[0x64:0x68])[0]
                if p20:
                    j = (p20 - src_B) // 108; assert (p20 - src_B) % 108 == 0 and j in src_idx, 'shape link outside the motion'
                    struct.pack_into('>I', r, 0x20, 0x80000000 | (first_track + src_idx.index(j)))
                if p64:
                    while len(tail) % 4: tail.append(0)
                    so = len(tail); tail += src[p64:src.index(b'\0', p64) + 1]
                    struct.pack_into('>i', r, 0x64, -(so + 1))
            kp, kc = struct.unpack('>IH', r[4:10])
            key_idx = len(new_keys) // 12
            for j in range(kc):
                t, p1, p2 = struct.unpack('>fII', src[kp + 12 * j:kp + 12 * j + 12])
                new_keys += struct.pack('>fii', t, -(tail_off(p1) + 1) if p1 else 0, -(tail_off(p2) + 1) if p2 else 0)
            struct.pack_into('>I', r, 4, 0x80000000 | key_idx if kc else 0)
            new_tracks += r
        while len(tail) % 4: tail.append(0)
        name_off = len(tail); tail += name.encode() + b'\0'
        entries.append((ds, name_off, first_track, len(recs)))
        report.append(dict(dst_slot=ds, name=name, tracks=len(recs), dropped=dropped))
    dT, dK = len(new_tracks), len(new_keys)
    def shift(p):
        if p == 0: return 0
        return p + (dT if p >= k0 else 0) + (dK if p >= d0 else 0)
    out = bytearray(dst[:k0]) + new_tracks + bytearray(dst[k0:d0]) + new_keys + bytearray(dst[d0:])
    while len(out) % 32: out.append(0)
    tail_base = len(out); out += tail
    struct.pack_into('>HH', out, 0x0c, ntr + dT // 108, nk + dK // 12)
    for s in range(n):
        o = to + 12 * s
        A, B, c, z = struct.unpack('>IIHH', out[o:o + 12])
        struct.pack_into('>II', out, o, shift(A), shift(B))
    for k in range(ntr):
        o = t0 + 108 * k
        for f in (0x04, 0x20, 0x64):
            struct.pack_into('>I', out, o + f, shift(struct.unpack('>I', out[o + f:o + f + 4])[0]))
    kbase_old = k0 + dT
    for j in range(nk):
        o = kbase_old + 12 * j
        p1, p2 = struct.unpack('>II', out[o + 4:o + 12])
        struct.pack_into('>II', out, o + 4, shift(p1), shift(p2))
    new_t0 = k0
    new_k0 = d0 + dT
    for k in range(dT // 108):
        o = new_t0 + 108 * k
        v = struct.unpack('>I', out[o + 4:o + 8])[0]
        if v: struct.pack_into('>I', out, o + 4, new_k0 + 12 * (v & 0x7fffffff))
        if ptrs:
            v = struct.unpack('>I', out[o + 0x20:o + 0x24])[0]
            if v: struct.pack_into('>I', out, o + 0x20, new_t0 + 108 * (v & 0x7fffffff))
            v = struct.unpack('>i', out[o + 0x64:o + 0x68])[0]
            if v: struct.pack_into('>I', out, o + 0x64, tail_base + (-v - 1))
    for j in range(dK // 12):
        o = new_k0 + 12 * j
        a, b = struct.unpack('>ii', out[o + 4:o + 12])
        struct.pack_into('>II', out, o + 4, tail_base + (-a - 1) if a else 0, tail_base + (-b - 1) if b else 0)
    for ds, name_off, first, cnt in entries:
        assert ds < n
        struct.pack_into('>IIHH', out, to + 12 * ds, tail_base + name_off, new_t0 + 108 * first, cnt, 0)
    out = bytes(out)
    check(out)
    return out, report

def grow_table(g, new_n):
    """r126: enlarge the motion table to new_n entries (new ones empty). The table sits directly before the track region, so the
    track, key and data regions move by 12*(new_n-n) and every pointer into them (table, tracks +0x04/+0x20/+0x64, keys) is shifted."""
    to, n, ntr, nk, t0, k0, d0 = layout(g)
    if new_n <= n: return bytes(g)
    d = 12 * (new_n - n)
    sh = lambda p: p + d if p >= t0 else p
    out = bytearray(g[:t0]) + bytearray(d) + bytearray(g[t0:])
    struct.pack_into('>H', out, 0x0a, new_n)
    for s in range(n):
        o = to + 12 * s
        A, B = struct.unpack('>II', out[o:o + 8])
        struct.pack_into('>II', out, o, sh(A) if A else 0, sh(B) if B else 0)
    for k in range(ntr):
        o = t0 + d + 108 * k
        for f in (0x04, 0x20, 0x64):
            p = struct.unpack('>I', out[o + f:o + f + 4])[0]
            if p: struct.pack_into('>I', out, o + f, sh(p))
    for j in range(nk):
        o = k0 + d + 12 * j
        p1, p2 = struct.unpack('>II', out[o + 4:o + 12])
        struct.pack_into('>II', out, o + 4, sh(p1) if p1 else 0, sh(p2) if p2 else 0)
    while len(out) % 32: out.append(0)
    out = bytes(out); check(out)
    return out

def cutin_slots(g, n_en=198, slots={'f001': 188, 'f002': 189, 'f011': 190, 'f012': 191}):
    """r126: the EN super cut-in poses the fighter's own model with motions at fixed slots (0x80043070, table 0x803273e0:
    cut-in 1 = 188 (1P side) / 189 (2P side), cut-in 2 = 190 / 191). JP files keep the same poses ('<chr>_f001' ...) at 167..170
    in a 175-entry table: grow it to the EN size and point those slots at the JP motions (table entries only)."""
    g = grow_table(g, n_en)
    to, n = layout(g)[:2]; got = {}
    for s in range(n):
        A, B, c, z = entry(g, s)
        if c and A:
            nm = g[A:A + 24].split(b'\0')[0].decode('latin1')
            for suf, dst in slots.items():
                if nm.endswith('_' + suf) and dst != s: got[dst] = (s, nm)
    out = bytearray(g)
    for dst, (s, nm) in got.items(): out[to + 12 * dst:to + 12 * dst + 12] = g[to + 12 * s:to + 12 * s + 12]
    return bytes(out), got

def transplant_motion(dst, src, src_slot, dst_slot, new_name=None, keep=None):
    if new_name is None:
        A = entry(src, src_slot)[0]; new_name = src[A:A + 8].split(b'\0')[0].decode('latin1')
    out, rep = transplant_many(dst, [(src, src_slot, dst_slot, new_name)], keep)
    return out, rep[0]

def root_height(g, slot, node='Body_Pelvis'):
    """mean pelvis height (value component 1) over the keys of one motion"""
    for r in tracks(g, slot):
        if track_name(r) == node:
            kp, kc = struct.unpack('>IH', r[4:10])
            ys = [struct.unpack('>h', g[p1 + 2:p1 + 4])[0] for t, p1, p2 in (struct.unpack('>fII', g[kp + 12 * j:kp + 12 * j + 12]) for j in range(kc)) if p1]
            return sum(ys) / len(ys)
    raise KeyError(node)

def scale_root(g, slot, k, node='Body_Pelvis'):
    """r114e: motions copied from another character keep that character's hip height (Smoker's swing lifted Foxy off the ground).
    Pelvis keys: value = 6 x s16 (tx, ty, tz, rx, ry, rz), tangent = 6 x s16 (in tx,ty,tz, out tx,ty,tz: position slopes only).
    The value and tangent records of the node's keys are copied to fresh storage at the end of the file (no other track can share
    them), the position parts are scaled by k, and the keys are re-pointed (the loader relocates key pointers wherever they point)."""
    g = bytearray(g)
    n = 0
    for r in tracks(bytes(g), slot):
        if track_name(r) != node: continue
        kp, kc = struct.unpack('>IH', r[4:10])
        for j in range(kc):
            o = kp + 12 * j
            t, p1, p2 = struct.unpack('>fII', g[o:o + 12])
            np = [0, 0]
            for i, (p, comps) in enumerate(((p1, (0, 1, 2)), (p2, (0, 1, 2, 3, 4, 5)))):
                if not p: continue
                v = list(struct.unpack('>6h', g[p:p + 12]))
                for c in comps: v[c] = max(-32768, min(32767, int(round(v[c] * k))))
                while len(g) % 4: g.append(0)
                np[i] = len(g); g += struct.pack('>6h', *v)
            struct.pack_into('>II', g, o + 4, np[0], np[1]); n += 1
    while len(g) % 32: g.append(0)
    g = bytes(g); check(g)
    return g, n

def offset_root(g, slot, dy, node='Body_Pelvis'):
    """r128: raise a motion's pelvis height by dy (value component 1 only; slopes unchanged). Same storage handling as scale_root."""
    g = bytearray(g)
    n = 0
    for r in tracks(bytes(g), slot):
        if track_name(r) != node: continue
        kp, kc = struct.unpack('>IH', r[4:10])
        for j in range(kc):
            o = kp + 12 * j
            t, p1, p2 = struct.unpack('>fII', g[o:o + 12])
            if not p1: continue
            v = list(struct.unpack('>6h', g[p1:p1 + 12])); v[1] = max(-32768, min(32767, int(round(v[1] + dy))))
            while len(g) % 4: g.append(0)
            np1 = len(g); g += struct.pack('>6h', *v)
            struct.pack_into('>I', g, o + 4, np1); n += 1
    while len(g) % 32: g.append(0)
    g = bytes(g); check(g)
    return g, n

def verify(dst, dst_slot, src, src_slot):
    """every copied track has the same frames and value/tangent bytes as the source"""
    s = {}
    for r in tracks(src, src_slot): s.setdefault(track_name(r), r)
    for r in tracks(dst, dst_slot):
        q = s[track_name(r)]
        assert r[0:4] == q[0:4] and r[8:10] == q[8:10] and r[0x10:0x20] == q[0x10:0x20] and r[0x24:0x64] == q[0x24:0x64]
        kp, kc = struct.unpack('>IH', r[4:10]); kq = struct.unpack('>I', q[4:8])[0]
        for k in range(kc):
            a = struct.unpack('>fII', dst[kp + 12 * k:kp + 12 * k + 12]); b = struct.unpack('>fII', src[kq + 12 * k:kq + 12 * k + 12])
            assert a[0] == b[0]
            if b[1]: assert dst[a[1]:a[1] + 6] == src[b[1]:b[1] + 6]
            if b[2]: assert dst[a[2]:a[2] + 6] == src[b[2]:b[2] + 6]
    return True

def verify_untouched(old, new, skip_slots):
    """every other motion still has identical frames and key data after the rebuild"""
    n = layout(old)[1]
    for s in range(n):
        if s in skip_slots or not entry(old, s)[2]: continue
        a, b = tracks(old, s), tracks(new, s)
        assert len(a) == len(b)
        for ra, rb in zip(a, b):
            assert ra[0:4] == rb[0:4] and ra[8:0x20] == rb[8:0x20] and ra[0x24:0x64] == rb[0x24:0x64]
            ka, kc = struct.unpack('>IH', ra[4:10]); kb = struct.unpack('>I', rb[4:8])[0]
            for j in range(kc):
                x = struct.unpack('>fII', old[ka + 12 * j:ka + 12 * j + 12]); y = struct.unpack('>fII', new[kb + 12 * j:kb + 12 * j + 12])
                assert x[0] == y[0]
                if x[1]: assert old[x[1]:x[1] + 6] == new[y[1]:y[1] + 6]
                if x[2]: assert old[x[2]:x[2] + 6] == new[y[2]:y[2] + 6]
        A0 = entry(old, s)[0]; A1 = entry(new, s)[0]
        assert old[A0:A0 + 8] == new[A1:A1 + 8]
    return True

if __name__ == '__main__':
    import sys
    dstf, srcf, outf = sys.argv[1:4]
    d = open(dstf, 'rb').read(); s = open(srcf, 'rb').read()
    jobs = []
    for spec in sys.argv[4:]:
        a, b, nm = spec.split(':'); jobs.append((s, int(a), int(b), nm))
    check(d)
    nd, rep = transplant_many(d, jobs)
    for (src, ss, ds, nm) in jobs: verify(nd, ds, src, ss)
    verify_untouched(d, nd, {ds for _, _, ds, _ in jobs})
    open(outf, 'wb').write(nd)
    for r in rep: print(r)
    print('size %d -> %d (+%d); header tracks/keys %s' % (len(d), len(nd), len(nd) - len(d), struct.unpack('>HH', nd[0x0c:0x10])))
