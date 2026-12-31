import struct
from stagesel import Asm, _hl, _Dol

ACCESSORS = (0x80074b54, 0x80074b68, 0x80074ba0, 0x80074bb4, 0x80074c8c, 0x80074cd4, 0x80074dc4, 0x80074ef8)
FIRST = (0x1c630048, 0x1c630048, 0x1c630048, 0x1c630048, 0x1ca30048, 0x1ca30048, 0x9421fff0, 0x9421fff0)

def build(base):
    A = Asm(base); P = []
    A.lab('RET0'); A.li(3, 0); A.blr()
    for k, (site, first) in enumerate(zip(ACCESSORS, FIRST)):
        A.lab('G%d' % k); A.cmplwi(3, 24); A.bge('RET0'); A.raw(first); A.b(site + 4)
        P.append((site, first, 'G%d' % k))
    return A.done(), P, A.L

def apply(d):
    D = _Dol(d)
    lw, aw = D.u32(0x801f57f0), D.u32(0x801f57f4)
    assert lw >> 16 == 0x3c60 and aw >> 16 == 0x3863, 'savefix: OSInit arena code differs'
    base = (((lw & 0xffff) << 16) + ((aw & 0xffff) - 0x10000 if aw & 0x8000 else aw & 0xffff) + 31) & ~31
    code, P, L = build(base)
    for site, orig, t in P:
        cur = D.u32(site)
        if cur != orig: raise SystemExit('savefix: %08x has %08x, expected %08x (wrong DOL?)' % (site, cur, orig))
        D.put(site, 0x48000000 | ((L[t] - site) & 0x03fffffc))
    blob = b''.join(struct.pack('>I', w) for w in code); size = (len(blob) + 31) & ~31; arena = base + size
    off, addr, sz = D.hdr(); slot = next(i for i in range(7) if sz[i] == 0)
    fo = (len(d) + 31) & ~31; d.extend(b'\0' * (fo - len(d))); d.extend(blob); d.extend(b'\0' * (fo + size - len(d)))
    off[slot], addr[slot], sz[slot] = fo, base, size
    d[0:72] = struct.pack('>18I', *off); d[72:144] = struct.pack('>18I', *addr); d[144:216] = struct.pack('>18I', *sz)
    h, l = _hl(arena)
    for la_, aa_ in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)): D.put(la_, 0x3c600000 | h); D.put(aa_, 0x38630000 | l)
    print('savefix: code at %08x (+%d bytes, section %d), %d record accessors guarded (ids >= 24), arena %08x' % (base, size, slot, len(P), arena))
    return d
