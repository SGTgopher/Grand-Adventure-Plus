import struct, zlib
import fsmlib

FLAGS = (0x3c00, 0x4800)

def pack_dir(pk):
    for at in (0x20, 0x800):
        h = pk[at:at + 4]
        if h[0] == 0 and h[1] in (3, 7) and h[3] == 0:
            raw, comp = struct.unpack('<II', pk[at + 4:at + 12]); d = pk[at + 0x20:at + 0x20 + comp]
            return (zlib.decompress(d) if h[1] == 7 else fsmlib.lz_decompress(d, raw)), at
    raise ValueError('no directory')

def hd_of(pk):
    raw, comp = struct.unpack('<II', pk[0x1004:0x100c]); s = bytes(pk[0x1020:0x1020 + comp])
    if pk[0x1000:0x1004] == bytes([0, 7, 0x42, 0]): return zlib.decompress(s)
    assert pk[0x1000:0x1004] == bytes([0, 3, 0x12, 0]), pk[0x1000:0x1004].hex()
    return fsmlib.lz_decompress(s, raw)

def parse(hd):
    r = 0x80; h16 = lambda o: struct.unpack('>H', hd[o:o + 2])[0]
    def lst(fo):
        o = r + struct.unpack('>I', hd[r + fo:r + fo + 4])[0]; s = []
        while h16(o) != 0xffff:
            h = h16(o)
            if h & 0x8000: s += list(range(h & 0x7fff, h16(o + 2) + 1)); o += 4
            else: s.append(h); o += 2
        return s
    A, B = lst(8), lst(0xc)
    co = r + struct.unpack('>I', hd[r + 0x1c:r + 0x20])[0]; n = h16(co); c0 = co + 4
    cues = [(h16(c0 + 10 * i), h16(c0 + 10 * i + 2)) for i in range(n)]
    return dict(group=h16(0x84), A=A, B=B, cues=cues)

def members(pk):
    dd, at = pack_dir(pk); out = {}
    for i in range(0, len(dd) - 32, 4):
        if dd[i + 8] in (0x6e, 0x78, 0x7a) and dd[i + 9:i + 12] == b'\0\0\0':
            nm = dd[i + 28:i + 60].split(b'\0')[0]
            if nm and b'.' in nm and all(32 <= c < 127 for c in nm):
                X, sz = struct.unpack('>II', dd[i:i + 8]); out[nm.decode().split('.')[-1]] = (X, sz, i)
    return out

def samples(pk):
    hd = hd_of(pk); p = parse(hd); setB = set(p['B']); h16 = lambda o: struct.unpack('>H', hd[o:o + 2])[0]
    st = [o for o in range(0x100, len(hd) - 96, 2) if all(h16(o + 32 * i) in setB and h16(o + 32 * i + 12) == 0x3c00 for i in range(3))][0]
    ok = lambda o: o >= 0 and h16(o) in setB and h16(o + 12) in FLAGS and h16(o + 2) == 0
    while ok(st - 32): st -= 32
    m = members(pk); X, sz, _ = m['BD']; bd = pk[0x1000 + X * 0x800 + 0x20: 0x1000 + X * 0x800 + sz]
    out = []
    for k in range(len(setB)):
        e = st + 32 * k
        if h16(e) == 0xffff or h16(e + 12) not in FLAGS: break
        num = h16(e); off = struct.unpack('>I', hd[e + 4:e + 8])[0]; rate = h16(e + 14)
        ns = struct.unpack('>I', hd[e + 16:e + 20])[0]; cp = struct.unpack('>I', hd[e + 28:e + 32])[0]
        nb = (ns + 13) // 14 * 8
        out.append(dict(k=k, num=num, entry=e, flag=h16(e + 12), off=off, rate=rate, ns=ns, cp=cp, data=bd[off:off + nb], coef=hd[st + cp:st + cp + 40]))
    return hd, p, st, out, m
