import os
"""Merge single-motion JP ultimate GAFs (OBJ_E2xx.GAF) into one EN-style GAF (OBJ.GAF) whose table has 26 slots, slot = shot - 0x200.
The EN scene player loads GAF '<actor>' and plays slot (shot - 0x200) (0x8014fdd0: sscanf '%x' of the shot name + 5, minus 0x200).
Layout: header 0x18 | table nslots*12 | all tracks (108 B) | all keys (12 B) | each source's data pool (values, tangents, strings).
Pointers (table name/motion, track +0x04/+0x20/+0x64, key value/tangent) are file offsets and are relocated."""
import struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import gaf_transplant as G

NSLOTS = 26

def merge(slots, nslots=NSLOTS):
    """slots: {slot: single-motion GAF bytes}"""
    srcs = []
    for s in sorted(slots):
        g = slots[s]
        to, n, ntr, nk, t0, k0, d0 = G.layout(g)
        assert n == 1, ('source has %d motions' % n)
        A, B, c, z = G.entry(g, 0)
        assert B == t0 and c == ntr, ('unexpected source layout', s)
        srcs.append(dict(slot=s, g=g, t0=t0, k0=k0, d0=d0, ntr=ntr, nk=nk, name=A, cnt=c))
    T = 0x18 + 12 * nslots
    K = T + 108 * sum(x['ntr'] for x in srcs)
    D = K + 12 * sum(x['nk'] for x in srcs)
    tpos, kpos, dpos = T, K, D
    for x in srcs:
        x['T'], x['K'] = tpos, kpos
        tpos += 108 * x['ntr']; kpos += 12 * x['nk']
        while dpos % 32 != x['d0'] % 32: dpos += 1
        x['D'] = dpos; dpos += len(x['g']) - x['d0']
    out = bytearray(dpos)
    struct.pack_into('>IIHHHHII', out, 0, 0x02403146, 0x18, 0, nslots, (K - T) // 108, (D - K) // 12, 0, 0)

    def rel(x, p):
        if p == 0: return 0
        if x['t0'] <= p < x['k0']: return x['T'] + p - x['t0']
        if x['k0'] <= p < x['d0']: return x['K'] + p - x['k0']
        if x['d0'] <= p < len(x['g']): return x['D'] + p - x['d0']
        raise ValueError('pointer %#x outside the source GAF' % p)

    for x in srcs:
        g = x['g']
        struct.pack_into('>IIHH', out, 0x18 + 12 * x['slot'], rel(x, x['name']), x['T'], x['cnt'], 0)
        for k in range(x['ntr']):
            r = bytearray(g[x['t0'] + 108 * k:x['t0'] + 108 * k + 108])
            for f in (0x04, 0x20, 0x64):
                struct.pack_into('>I', r, f, rel(x, struct.unpack('>I', r[f:f + 4])[0]))
            out[x['T'] + 108 * k:x['T'] + 108 * k + 108] = r
        for k in range(x['nk']):
            fr, p1, p2 = struct.unpack('>fII', g[x['k0'] + 12 * k:x['k0'] + 12 * k + 12])
            struct.pack_into('>fII', out, x['K'] + 12 * k, fr, rel(x, p1), rel(x, p2))
        out[x['D']:x['D'] + len(g) - x['d0']] = g[x['d0']:]
    out += bytes(-len(out) % 4)
    res = bytes(out)
    G.check(res)
    for x in srcs: verify(res, x['slot'], x['g'])
    return res

def canon(g, s, win=12):
    """motion s with every pointer replaced by the bytes it points at (first `win` bytes)"""
    A, B, c, z = G.entry(g, s)
    out = [g[A:A + 32].split(b'\0')[0], c]
    for k in range(c):
        r = g[B + 108 * k:B + 108 * k + 108]
        kp, kc = struct.unpack('>IH', r[4:10])
        p20, p64 = struct.unpack('>I', r[0x20:0x24])[0], struct.unpack('>I', r[0x64:0x68])[0]
        assert not p20 or (p20 - B) % 108 == 0, 'track +0x20 does not point at a track record'
        out.append((r[0:4], r[8:0x1c], r[0x24:0x64], r[0x68:], (p20 - B) // 108 if p20 else None, g[p64:p64 + 64].split(b'\0')[0] if p64 else b''))
        for j in range(kc):
            fr, p1, p2 = struct.unpack('>fII', g[kp + 12 * j:kp + 12 * j + 12])
            out.append((fr, g[p1:p1 + win] if p1 else b'', g[p2:p2 + win] if p2 else b''))
    return out

def verify(merged, slot, src):
    assert canon(merged, slot) == canon(src, 0), ('merged motion differs from its source', slot)
