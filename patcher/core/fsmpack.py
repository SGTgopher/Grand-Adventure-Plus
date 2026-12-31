import os
"""Write an EN (big-endian) FSM_v1.2 esoteric pack.

Layout (from the stock EN ESOTERIC packs):
  0x00  u8 1 (big-endian flag), u8 junk, u16 0x20 (directory member offset)
  0x04  u32 0   0x08 'FSM_v1.2'   0x10 u32 member count   0x14 u32 1   0x18 u32 dir comp + 0x20   0x1c u32 5
  0x20  directory member: [00 03 12 00][raw LE][comp LE][20 bytes tool junk] + LZ stream
  members: base = round32(0x40 + dircomp); member i at base + 32*X_i (X in 32-byte units), each [hdr 0x20 + LZ stream]
directory (raw, big endian):
  u16 table[n+1] = cumulative name-field sizes (0, nf0, nf0+nf1, ...), padded to 4, then u32 0,
  per record: u32 X, u32 size (= comp + 0x20), u32 marker 0x78, u32 handler type, u32 a, u32 b, u32 c,
              name NUL-padded to 4 (name field), u32 flag (0, 0x10000000 after the last record)
"""
import struct, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import fsmlib

JUNK = bytes.fromhex('fcdc41000400000000000000000000000094ef1200')[:20]

def namefield(nm):
    return (len(nm) + 1 + 3) // 4 * 4

def build_dir(recs):
    """recs: list of dict(name, X, size, handler, a, b, c)"""
    n = len(recs)
    tab = [0]
    for r in recs: tab.append(tab[-1] + namefield(r['name']))
    d = bytearray(struct.pack('>%dH' % (n + 1), *tab))
    d += bytes(-len(d) % 4)
    d += struct.pack('>I', 0)
    for i, r in enumerate(recs):
        d += struct.pack('>2I', r['X'], r['size']) + bytes([r.get('mark', 0x78), 0, 0, 0])
        d += struct.pack('>4I', r['handler'], r.get('a', 0), r.get('b', 0), r.get('c', 0))
        nm = r['name'].encode()
        d += nm + bytes(namefield(r['name']) - len(nm))
        d += struct.pack('>I', 0x10000000 if i == n - 1 else 0)
    return bytes(d)

def member(raw, fast=False):
    """stock EN esoteric packs store every member zlib-compressed: header 00 07 42 00 (the directory member is LZ, 00 03 12 00)"""
    import zlib
    z = zlib.compress(bytes(raw), 9)
    assert zlib.decompress(z) == bytes(raw)
    return bytes([0, 7, 0x42, 0]) + struct.pack('<II', len(raw), len(z)) + JUNK + z

def build(files, fast=False, tail_pad=12):
    """files: list of (name, handler, a, b, c, raw bytes). Returns the pack bytes."""
    mems = [member(raw, fast) for (_, _, _, _, _, raw) in files]
    X = []; x = 0
    for m in mems:
        X.append(x); x += (len(m) + 31) // 32
    recs = [dict(name=f[0], X=X[i], size=len(mems[i]), handler=f[1], a=f[2], b=f[3], c=f[4]) for i, f in enumerate(files)]
    draw = build_dir(recs) + bytes(tail_pad)
    dz = fsmlib.lz_compress(draw, False); assert fsmlib.lz_decompress(dz, len(draw)) == draw
    dmem = bytes([0, 3, 0x12, 0]) + struct.pack('<II', len(draw), len(dz)) + JUNK + dz
    hdr = bytes([1, 0x5a]) + struct.pack('>H', 0x20) + struct.pack('>I', 0) + b'FSM_v1.2' + struct.pack('>IIII', len(files), 1, len(dz) + 0x20, 5)
    out = bytearray(hdr + dmem)
    base = (len(out) + 31) // 32 * 32
    out += bytes(base - len(out))
    for i, m in enumerate(mems):
        p = base + 32 * X[i]
        out += bytes(p - len(out)); out += m
    out += bytes(-len(out) % 32)
    return bytes(out)
