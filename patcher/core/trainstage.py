import struct
from stagesel import Asm, _Dol, _hl

def build(base):
    A = Asm(base); P = []
    def hook(site, orig, lab_, kind='b'): P.append((site, orig, kind, lab_))
    A.lab('TSF'); A.raw(0); A.raw(0); A.raw(0)
    fh, fl = _hl(A.L['TSF'])
    def tsf(r): A.lis(r, fh); A.addi(r, r, fl)
    A.lab('CLR'); tsf(12); A.li(0, 0); A.stw(0, 0, 12); A.lwz(0, 2036, 31); A.blr()
    hook(0x801ae368, 0x801f07f4, 'CLR', 'bl')
    A.lab('TR3'); A.b(0x801ae39c)
    hook(0x801ae370, 0x4182005c, 'TR3')
    A.lab('STDONE')
    A.cmplwi(3, 0); A.bne('SD1'); A.li(4, 0); A.b('SD2')
    A.lab('SD1'); A.lwz(4, 20, 3)
    A.lab('SD2'); A.cmplwi(4, 0); A.beq('SDF')
    A.lwz(0, 2036, 4); A.cmpwi(0, 3); A.bne('SDF')
    tsf(12); A.li(0, 1); A.stw(0, 0, 12); A.lwz(0, 228, 4); A.stw(0, 4, 12); A.lwz(0, 232, 4); A.stw(0, 8, 12)
    A.lab('SDF'); A.li(0, 0); A.lis(3, 0x801b); A.stw(0, 2032, 4); A.addi(0, 3, -4652); A.stw(0, 2060, 4); A.blr()
    hook(0x801ae298, 0x28030000, 'STDONE')
    A.lab('TA'); A.lwz(3, 228, 31); tsf(12); A.lwz(11, 0, 12); A.cmpwi(11, 0); A.beqlr(); A.cmpwi(3, 12); A.bnelr()
    A.lwz(11, 232, 31); A.cmpwi(11, 0); A.bnelr(); A.lwz(3, 4, 12); A.blr()
    hook(0x80071514, 0x807f00e4, 'TA', 'bl')
    A.lab('TB'); A.lwz(4, 232, 31); tsf(12); A.lwz(11, 0, 12); A.cmpwi(11, 0); A.beqlr(); A.cmpwi(4, 0); A.bnelr()
    A.lwz(4, 8, 12); A.blr()
    hook(0x8007151c, 0x809f00e8, 'TB', 'bl')
    return A.done(), P, A.L

def apply(d):
    D = _Dol(d)
    la, aa = 0x801f57f0, 0x801f57f4
    lw, aw = D.u32(la), D.u32(aa)
    assert lw >> 16 == 0x3c60 and aw >> 16 == 0x3863, 'trainstage: OSInit arena code differs'
    base = (((lw & 0xffff) << 16) + ((aw & 0xffff) - 0x10000 if aw & 0x8000 else aw & 0xffff) + 31) & ~31
    code, P, L = build(base)
    for site, orig, kind, t in P:
        cur = D.u32(site)
        if cur != orig: raise SystemExit('trainstage: %08x has %08x, expected %08x' % (site, cur, orig))
        dd = L[t] - site; D.put(site, 0x48000000 | (dd & 0x03fffffc) | (kind == 'bl'))
    blob = b''.join(struct.pack('>I', w) for w in code); size = (len(blob) + 31) & ~31; arena = base + size
    off, addr, sz = D.hdr()
    slot = next(i for i in range(18) if sz[i] == 0)
    fo = (len(d) + 31) & ~31; d.extend(b'\0' * (fo - len(d))); d.extend(blob); d.extend(b'\0' * (fo + size - len(d)))
    off[slot], addr[slot], sz[slot] = fo, base, size
    d[0:72] = struct.pack('>18I', *off); d[72:144] = struct.pack('>18I', *addr); d[144:216] = struct.pack('>18I', *sz)
    h, l = _hl(arena)
    for la_, aa_ in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)):
        D.put(la_, 0x3c600000 | h); D.put(aa_, 0x38630000 | l)
    print('trainstage: Training stage select code at %08x (+%d bytes, section %d), %d patches, arena %08x' % (base, size, slot, len(P), arena))
    return d

if __name__ == '__main__':
    import sys
    d = bytearray(open(sys.argv[1], 'rb').read()); d = apply(d); open(sys.argv[2], 'wb').write(d); print('wrote', sys.argv[2])
