import os
"""mkult.py - build EN ultimate packs kjx.pac (Aokiji) and fxx.pac (Foxy) from the JP ESOTERIC/KIJ.PAC and FOX.PAC.
usage: py mkult.py OUTDIR"""
import sys, os, struct, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ultconv, fsmpack, msd
from esoget import *
from esd2 import split

def jp_members(name):
    pk = getpack(JP, 'ESOTERIC', name); d, at = pack_dir(pk)
    return {r['name']: member_bytes(pk, r) for r in records(d, True)}

def readback(pk):
    """parse the built pack like the game does (BE directory, members at base + 32*X) and return {name: raw}"""
    assert pk[0] == 1 and pk[8:16] == b'FSM_v1.2'
    d, at = pack_dir(pk); rs = records(d, False)
    assert len(rs) == struct.unpack('>I', pk[16:20])[0]
    raw, comp = struct.unpack('<II', pk[at + 4:at + 12]); base = (at + 0x20 + comp + 31) // 32 * 32
    assert struct.unpack('>I', pk[0x18:0x1c])[0] == comp + 0x20
    out = {}
    for r in rs:
        p = base + 32 * r['X']; h = pk[p:p + 4]
        assert h == bytes([0, 7, 0x42, 0]), (r['name'], h.hex())
        rr, cc = struct.unpack('<II', pk[p + 4:p + 12]); assert cc + 0x20 == r['size']
        g = zlib.decompress(pk[p + 0x20:p + 0x20 + cc]); assert len(g) == rr
        out[r['name']] = g
    return out

if __name__ == '__main__':
    outdir = sys.argv[1]
    for src, dst in (('KIJ.PAC', 'kjx.pac'), ('FOX.PAC', 'fxx.pac')):
        print('==', src, '->', dst)
        files = ultconv.convert(jp_members(src))
        built = fsmpack.build([(n,) + ultconv.HANDLER[n.split('.')[-1]] + (raw,) for n, raw in files])
        back = readback(built)
        assert back == dict(files), 'read-back mismatch'
        for n, raw in files:
            if n.endswith('.MSD'): msd.parse(raw, 0)
            if n.endswith('.ESD'): assert split(raw, 0)[2] == len(raw)
        open(os.path.join(outdir, dst), 'wb').write(built)
        kinds = {}
        for n, _ in files: kinds[n.split('.')[-1]] = kinds.get(n.split('.')[-1], 0) + 1
        print('wrote %s: %d bytes, %d members %s' % (dst, len(built), len(files), kinds))
