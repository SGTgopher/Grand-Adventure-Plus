import os
import struct, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import fsmlib

def load_dir(apf):
    f = open(apf, 'rb'); h = f.read(0x20000)
    i = h.find(bytes([0, 3, 0x12, 0]), 0x800)
    raw, comp = struct.unpack('<II', h[i+4:i+12])
    d = fsmlib.lz_decompress(h[i+0x20:i+0x20+comp], raw)
    global BASE
    BASE = (i + 0x20 + comp + 0x7ff) // 0x800 * 0x800
    return d

BASE = 0x5800

def folder(d, name):
    """records after a folder name record: [u32 sector][u32 size][char16 name] until the next folder marker"""
    i = d.find(name.encode() + b'\0')
    p = i + 16
    out = []
    while p + 12 <= len(d):
        sec, sz = struct.unpack('>II', d[p:p+8])
        nm = d[p+8:p+40].split(b'\0')[0]
        if not nm or not re.fullmatch(rb'[A-Z0-9_.]+', nm) or sec == 0 or sec > 0x40000:
            break
        out.append((nm.decode(), BASE + sec * 0x800, sz))
        p += 8 + ((len(nm) + 1 + 3) // 4) * 4 + 4
    return out

if __name__ == '__main__':
    d = load_dir(sys.argv[1])
    for nm, off, sz in folder(d, sys.argv[2]):
        print('%-24s off %#010x size %d' % (nm, off, sz))
