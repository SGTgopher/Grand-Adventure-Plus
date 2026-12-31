import os
import sys, struct, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from esopack import *

def member_bytes(pk, rec):
    """member data: header at base + 32*X where base = first 32-byte boundary after the directory member"""
    d, at = pack_dir(pk)
    raw, comp = struct.unpack('<II', pk[at+4:at+12])
    base = (at + 0x20 + comp + 31) // 32 * 32
    cands = [b + 32 * rec['X'] for b in (base, (at + 0x20 + comp + 0x7ff) // 0x800 * 0x800, 0x1000)]
    cands.append(0x1000 + 0x800 * rec['X'])
    for p in cands:
        h = pk[p:p+4]
        if len(h) == 4 and h[0] == 0 and h[1] in (3, 7) and h[3] == 0:
            raw, comp = struct.unpack('<II', pk[p+4:p+12])
            s = pk[p+0x20:p+0x20+comp]
            return zlib.decompress(s) if h[1] == 7 else fsmlib.lz_decompress(s, raw)
    raise ValueError('member header not found for %s' % rec['name'])

def get(apf, pack, member):
    pk = getpack(apf, 'ESOTERIC', pack); d, at = pack_dir(pk)
    for r in records(d, is_le(pk)):
        if r['name'] == member: return member_bytes(pk, r)
    raise KeyError(member)
