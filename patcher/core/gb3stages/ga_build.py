import os, struct, zlib, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
import fsmlib, lzpatch
import ga_assets
md5 = lambda b: hashlib.md5(b).hexdigest()
def _pack_records(buf):
    """(at, le, unit, base, dir bytes, dir stream, [(rec offset, X, size, name, packed)])"""
    at = 0x20 if buf[0x20:0x24] == bytes([0, 3, 0x12, 0]) else 0x800 if buf[0x800:0x804] == bytes([0, 3, 0x12, 0]) else None
    if at is None: raise ValueError('not a pack with a directory')
    le = buf[2:4] == b' \0'; unit = 32 if le else struct.unpack('>H', buf[2:4])[0] or 32
    raw, comp = struct.unpack('<II', buf[at + 4:at + 12]); src = bytes(buf[at + 0x20:at + 0x20 + comp])
    d = fsmlib.lz_decompress(src, raw)
    base = at + (0x20 + comp + unit - 1) // unit * unit
    recs = []
    for i in range(0, len(d) - 32, 4):
        mk = struct.unpack('<I', d[i + 8:i + 12])[0] if le else None
        if (le and mk == 0x78) or (not le and d[i + 8] in (0x6e, 0x78, 0x79, 0x7a, 0x7b) and d[i + 9:i + 12] == b'\0\0\0'):
            nm = bytes(d[i + 28:i + 76]).split(b'\0')[0]
            if not (nm and b'.' in nm and all(32 <= c < 127 for c in nm)): continue
            X, sz = struct.unpack('<II' if le else '>II', d[i:i + 8]); off = base + X * unit
            packed = off + 12 <= len(buf) and buf[off] == 0 and buf[off + 1] in (3, 7) and buf[off + 2:off + 4] in (b'\x12\0', b'\x42\0')
            recs.append((i, X, sz, nm.decode(), packed))
    return at, le, unit, base, d, src, recs
def rebuild_pack(buf, repl, log=print):
    """pack bytes with members replaced (repl: {member name: unpacked bytes}); every member is laid out again"""
    at, le, unit, base, d, dsrc, recs = _pack_records(buf)
    names = {r[3] for r in recs}
    for n in repl:
        if n not in names: raise KeyError('%s has no member %s' % ('pack', n))
    recs.sort(key=lambda r: r[1]); streams = []
    for i, X, sz, nm, packed in recs:
        off = base + X * unit
        if packed:
            hdr = bytes(buf[off:off + 0x20]); c = struct.unpack('<I', hdr[8:12])[0]; st = bytes(buf[off:off + 0x20 + c])
            if nm in repl:
                new = bytes(repl[nm])
                z = zlib.compress(new, 9) if hdr[1] == 7 else fsmlib.lz_compress(new, True)
                st = hdr[:4] + struct.pack('<II', len(new), len(z)) + hdr[12:0x20] + z
        else:
            st = bytes(repl[nm]) if nm in repl else bytes(buf[off:off + sz])
        streams.append((i, nm, st))
    nd = bytearray(d); pos = 0; lay = []
    for i, nm, st in streams:
        struct.pack_into('<II' if le else '>II', nd, i, pos // unit, len(st)); lay.append(pos)
        pos = (pos + len(st) + unit - 1) // unit * unit
    nd = bytes(nd); dz = dsrc
    if nd != d:
        dz = lzpatch.patch(dsrc, d, nd, fsmlib.lz_decompress)
        full = fsmlib.lz_compress(nd, False)
        if len(full) < len(dz): dz = full
        assert fsmlib.lz_decompress(dz, len(nd)) == nd
    nbase = at + (0x20 + len(dz) + unit - 1) // unit * unit
    out = bytearray(buf[:at + 0x20]) + dz; out += bytes(nbase - len(out))
    struct.pack_into('<I', out, at + 8, len(dz))
    struct.pack_into('<I' if le else '>I', out, 0x18, len(dz) + 0x20)
    for (i, nm, st), p in zip(streams, lay):
        out += bytes(nbase + p - len(out)); out += st
    return bytes(out)
def check_pack(buf, want):
    """every member reads back; want = {name: bytes} must match"""
    P = ga_assets.Pack(buf)
    for nm, off, sz, packed in P.members:
        b = P.read(nm)
        if nm in want and b != bytes(want[nm]): raise AssertionError('%s reads back different' % nm)
    missing = set(want) - {m[0] for m in P.members}
    if missing: raise AssertionError('members lost: %s' % sorted(missing))

WS = None
def source_path(src): return src if os.path.isabs(src) else os.path.join(WS, src)

SOURCES = [('games/GB3_JP', 'Grand Battle! 3', 'gb3')]
