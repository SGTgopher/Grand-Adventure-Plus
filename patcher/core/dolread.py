import struct, sys
class Dol:
    def __init__(s, b): s.d = bytearray(b); s.hdr()
    def hdr(s):
        d = s.d; s.off = list(struct.unpack('>18I', d[0:72])); s.addr = list(struct.unpack('>18I', d[72:144])); s.sz = list(struct.unpack('>18I', d[144:216]))
    def fo(s, a, n=4):
        for i in range(18):
            if s.sz[i] and s.addr[i] <= a and a + n <= s.addr[i] + s.sz[i]: return s.off[i] + a - s.addr[i]
        raise KeyError(hex(a))
    def u32(s, a): return struct.unpack('>I', s.d[s.fo(a):s.fo(a) + 4])[0]
    def rd(s, a, n): o = s.fo(a, n); return bytes(s.d[o:o + n])
    def wr(s, a, b): o = s.fo(a, len(b)); s.d[o:o + len(b)] = b
    def put(s, a, w): s.wr(a, struct.pack('>I', w & 0xffffffff))
    def btarget(s, a):
        w = s.u32(a); assert w >> 26 == 18, (hex(a), hex(w)); o = w & 0x03fffffc
        if o & 0x02000000: o -= 0x04000000
        return a + o
    def lisaddi(s, a1, a2):
        l, a = s.u32(a1), s.u32(a2); lo = a & 0xffff; lo = lo - 0x10000 if (a >> 26) == 14 and lo & 0x8000 else lo
        return ((l & 0xffff) << 16) + lo
def side_table(D, KC=0x800048e0):
    """addchars' fallback stub at KC loads the table with addis r6 / ori r6: return (table address, [(hash, off, size)], code words)"""
    for k in range(0, 460, 4):
        w = D.u32(KC + k)
        if w >> 16 == 0x3cc0 and D.u32(KC + k + 4) >> 16 == 0x60c6:
            T = ((w & 0xffff) << 16) | (D.u32(KC + k + 4) & 0xffff); ents = []; p = T
            while D.u32(p): ents.append(struct.unpack('>III', D.rd(p, 12))); p += 12
            return T, ents, KC + k
    raise KeyError('side table')
