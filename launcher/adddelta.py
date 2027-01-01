"""adddelta.py: a file as the player's own bytes plus differences.  apply() is all the player's program needs (standard library only); the maker is
Tools\\Build\\additions\\mkdelta.py.

  b'GAD1' | u32 length | u32 ops | then lzma( ops, differences, new bytes ):
  an op = three numbers (7 bits a byte, low first): reference + 1, place in it, length: those bytes of the reference XOR as many bytes of the differences;
                                                    0, 0, length: as many of the new bytes"""
import lzma, struct
FILTER = [{'id': lzma.FILTER_LZMA2, 'preset': 9 | lzma.PRESET_EXTREME, 'dict_size': 1 << 24}]


def put(out, v):
    while v >= 128: out.append(v & 127 | 128); v >>= 7
    out.append(v)


def pack(ops, differences, new, length):
    o = bytearray()
    for op in ops:
        for v in op: put(o, v)
    body = struct.pack('<2I', len(o), len(differences)) + o + differences + new
    return b'GAD1' + struct.pack('<2I', length, len(ops)) + lzma.compress(bytes(body), format=lzma.FORMAT_RAW, filters=FILTER)


def apply(blob, references):
    """references[n] -> bytes of reference n"""
    if blob[:4] != b'GAD1': raise ValueError('not a difference file')
    length, count = struct.unpack_from('<2I', blob, 4); z = lzma.decompress(blob[12:], format=lzma.FORMAT_RAW, filters=FILTER)
    n, d = struct.unpack_from('<2I', z); p, diff, new = 8, 8 + n, 8 + n + d; out = []
    for _ in range(count):
        v = []
        for _ in range(3):
            x = s = 0
            while True:
                b = z[p]; p += 1; x |= (b & 127) << s; s += 7
                if b < 128: break
            v.append(x)
        r, at, size = v
        if not r: out.append(z[new:new + size]); new += size; continue
        a, b = references[r - 1][at:at + size], z[diff:diff + size]; diff += size
        if len(a) != size: raise ValueError('a reference is too short')
        out.append((int.from_bytes(a, 'little') ^ int.from_bytes(b, 'little')).to_bytes(size, 'little') if b.count(0) != size else bytes(a))
    out = b''.join(out)
    if len(out) != length: raise ValueError('wrong length')
    return out
