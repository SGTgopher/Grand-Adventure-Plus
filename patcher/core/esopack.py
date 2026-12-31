import os
import struct, sys, zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import fsmlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apfdir import load_dir, folder
EN = os.environ.get('GA_EN_APF', '')
JP = os.environ.get('GA_JP_APF', '')
_dirs = {}

def getpack(apf, folder_name, name):
    import apfdir
    if apf not in _dirs:
        d = load_dir(apf); _dirs[apf] = (d, apfdir.BASE)
    d, base = _dirs[apf]; apfdir.BASE = base
    for nm, off, sz in folder(d, folder_name):
        if nm == name:
            f = open(apf, 'rb'); f.seek(off); return f.read(sz)
    raise KeyError(name)

def pack_dir(pk):
    """returns (dir_bytes, dir_offset). Directory member is the first LZ/zlib member at 0x20 or 0x800."""
    for at in (0x20, 0x800):
        h = pk[at:at+4]
        if h[0] == 0 and h[1] in (3, 7) and h[3] == 0:
            raw, comp = struct.unpack('<II', pk[at+4:at+12])
            d = pk[at+0x20:at+0x20+comp]
            return (zlib.decompress(d) if h[1] == 7 else fsmlib.lz_decompress(d, raw)), at
    raise ValueError('no directory')

def records(d, le=False):
    """EN (GA) directories are big endian, JP (Grand Battle Rush) ones little endian (the marker bytes 78 00 00 00 read the same way)"""
    out = []
    for i in range(0, len(d) - 32, 4):
        if d[i+8] in (0x78, 0x7a, 0x79, 0x7b) and d[i+9:i+12] == b'\0\0\0':
            nm = d[i+28:i+28+48].split(b'\0')[0]
            if nm and all(32 <= c < 127 for c in nm) and b'.' in nm:
                X, sz, mk, z, typ, grp, slot = struct.unpack(('<' if le else '>') + 'IIIIIII', d[i:i+28])
                out.append(dict(name=nm.decode(), X=X, size=sz, mark=d[i+8], type=typ, grp=grp, slot=slot, rec=i, le=le))
    return out

def is_le(pk):
    return pk[0:4] == b'\0\0\x20\0'

def members(pk):
    """(offset, type, raw, comp, data) for every LZ/zlib member after the directory"""
    out = []; p = 0x1000 if pk[0x800+1] in (3, 7) else 0x800
    while p + 0x20 <= len(pk):
        h = pk[p:p+4]
        if h[0] == 0 and h[1] in (3, 7) and h[3] == 0:
            raw, comp = struct.unpack('<II', pk[p+4:p+12])
            d = pk[p+0x20:p+0x20+comp]
            try: g = zlib.decompress(d) if h[1] == 7 else fsmlib.lz_decompress(d, raw)
            except Exception: g = b''
            out.append((p, h[1], raw, comp, g)); p = (p + 0x20 + comp + 0x7ff) // 0x800 * 0x800
        else: p += 0x800
    return out

if __name__ == '__main__':
    for apf, lab in ((EN, 'EN'), (JP, 'JP')):
        for name in sys.argv[1:]:
            try: pk = getpack(apf, 'ESOTERIC', name)
            except KeyError: print(lab, name, 'missing'); continue
            d, at = pack_dir(pk)
            print('==', lab, name, len(pk), 'header', pk[:0x20].hex(' '))
            for r in records(d):
                print('   %-28s X=%-6x size=%-7x mark=%02x type=%#x grp=%d slot=%d' % (r['name'], r['X'], r['size'], r['mark'], r['type'], r['grp'], r['slot']))
