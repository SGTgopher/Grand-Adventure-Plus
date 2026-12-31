import struct, zlib, hashlib, mmap, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
import pdelta

class Refs:
    """archives: [EN oga2.apf path, JP oga.apf path]; members decompressed on demand and cached"""
    def __init__(self, paths):
        self.f = [open(p, 'rb') for p in paths]; self.m = [mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) for f in self.f]; self.cache = {}
    def member(self, arch, off):
        k = (arch, off)
        if k not in self.cache:
            m = self.m[arch]; kind = m[off + 1]; raw, comp = struct.unpack('<II', m[off + 4:off + 12]); s = m[off + 0x20:off + 0x20 + comp]
            if kind == 7: d = zlib.decompress(s)
            else:
                import fsmlib
                d = fsmlib.lz_decompress(bytes(s), raw)
            assert len(d) == raw, (arch, off); self.cache[k] = bytes(d)
        return self.cache[k]
    def close(self):
        for m in self.m: m.close()
        for f in self.f: f.close()

class _View:
    """pdelta.apply's refs list: 0/1 raw archives, 2+i decompressed members"""
    def __init__(self, R, table): self.R, self.t = R, table
    def __getitem__(self, i): return self.R.m[i] if i < 2 else self.R.member(*self.t[i - 2])

def apply(blob, R):
    assert blob[:4] == b'PRC1'; plen = struct.unpack('<I', blob[4:8])[0]; md5 = blob[8:24]; p = 24
    nm = struct.unpack('<I', blob[p:p + 4])[0]; p += 4; table = []
    for _ in range(nm): a, o = struct.unpack('<BI', blob[p:p + 5]); table.append((a, o)); p += 5
    V = _View(R, table); ns = struct.unpack('<I', blob[p:p + 4])[0]; p += 4; out = bytearray()
    for _ in range(ns):
        t = blob[p:p + 1]; n = struct.unpack('<I', blob[p + 1:p + 5])[0]; d = blob[p + 5:p + 5 + n]; p += 5 + n
        if t == b'D': out += pdelta.apply(d, V)
        elif t == b'L': out += d
        elif t in (b'Z', b'Y', b'C', b'X', b'Q'):
            hdr = d[:0x20]; content = pdelta.apply(d[0x20:], V); raw, comp = struct.unpack('<II', hdr[4:12]); assert len(content) == raw
            if t == b'Y':
                import fsmlib
                z = fsmlib.lz_compress(content, False)
            else:
                import zcodecs
                z = zcodecs.BY_TYPE[t](content)
            assert len(z) == comp, ('recompressed member size differs', t, len(z), comp)
            out += hdr + z
        else: raise ValueError(t)
    out = bytes(out); assert len(out) == plen and hashlib.md5(out).digest() == md5, 'rebuilt part differs from the original'
    return out

def pack(part, table, segs):
    b = bytearray(b'PRC1' + struct.pack('<I', len(part)) + hashlib.md5(part).digest() + struct.pack('<I', len(table)))
    for a, o in table: b += struct.pack('<BI', a, o)
    b += struct.pack('<I', len(segs))
    for t, d in segs: b += t + struct.pack('<I', len(d)) + d
    return bytes(b)
