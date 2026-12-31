import os, re, struct, zlib
import fsmlib
def _lz_dir(buf, at):
    raw, comp = struct.unpack('<II', buf[at + 4:at + 12])
    return fsmlib.lz_decompress(bytes(buf[at + 0x20:at + 0x20 + comp]), raw)
def _unpack_member(st):
    raw, c = struct.unpack('<II', st[4:12]); body = bytes(st[0x20:0x20 + c])
    return zlib.decompress(body) if st[1] == 7 else fsmlib.lz_decompress(body, raw)
class Pack:
    """members of one pack: list of (name, offset in pack, unpacked size). Header u16 at +2 = member unit: little-endian 0x20
    ('20 00', LE records, e.g. TOP_MAIN.PAC) or big-endian 0x20 / 0x800 (BE records [X][size] with the 0x78 marker, e.g. stage
    packs / LUF_1P_A.PAC). Directory (LZ) at 0x20 or 0x800; members at dir + ceil(0x20 + dir stream, unit) + X * unit."""
    def __init__(s, buf):
        s.buf = buf; s.members = []; s.layout = 'raw'
        at = 0x20 if buf[0x20:0x24] == bytes([0, 3, 0x12, 0]) else 0x800 if buf[0x800:0x804] == bytes([0, 3, 0x12, 0]) else None
        if at is None: return
        le = buf[2:4] == b' \0'; unit = 32 if le else struct.unpack('>H', buf[2:4])[0] or 32
        comp = struct.unpack('<I', buf[at + 8:at + 12])[0]; d = _lz_dir(buf, at)
        base = at + (0x20 + comp + unit - 1) // unit * unit
        s.layout = '%s/%s/%#x' % ('LE' if le else 'BE', hex(at), unit)
        for i in range(0, len(d) - 32, 4):
            mk = struct.unpack('<I', d[i + 8:i + 12])[0] if le else None
            if (le and mk == 0x78) or (not le and d[i + 8] in (0x6e, 0x78, 0x79, 0x7a, 0x7b) and d[i + 9:i + 12] == b'\0\0\0'):
                nm = bytes(d[i + 28:i + 76]).split(b'\0')[0]
                if not (nm and b'.' in nm and all(32 <= c < 127 for c in nm)): continue
                X, sz = struct.unpack('<II' if le else '>II', d[i:i + 8]); off = base + X * unit
                if off + 12 > len(buf): continue
                if buf[off] == 0 and buf[off + 1] in (3, 7): s.members.append((nm.decode(), off, struct.unpack('<I', buf[off + 4:off + 8])[0], True))
                else: s.members.append((nm.decode(), off, sz, False))
        s.members.sort(key=lambda m: m[1])

    def read(s, name):
        for nm, off, sz, packed in s.members:
            if nm == name:
                if packed: return _unpack_member(s.buf[off:off + 0x20 + struct.unpack('<I', s.buf[off + 8:off + 12])[0]])
                return bytes(s.buf[off:off + sz])
        raise KeyError(name)
class Window:
    """read-only view of a byte range of a file (an archive inside a disc image, or a whole file)"""
    def __init__(s, path, offset=0, size=None):
        s.f = open(path, 'rb'); s.o = offset; s.size = size if size is not None else os.path.getsize(path) - offset; s.p = 0
    def seek(s, p): s.p = p
    def read(s, n):
        n = max(0, min(n, s.size - s.p)); s.f.seek(s.o + s.p); d = s.f.read(n); s.p += len(d); return d
class Archive:
    """APF archive (GA oga2.apf, Rush / Grand Battle oga.apf, GB3 og3.apf): directory member (LZ, header 00 03 12 00 from 0x800)
    of [sector BE][size BE][name] records; data from the first 0x800 boundary after the directory (GA: 0x5800).
    path = a file, or a disc image with offset / size of the archive inside it, or an open Window / ga_play.Rope."""
    def __init__(s, path, offset=0, size=None, dol=None):
        s.path = path; s.f = path if hasattr(path, 'read') else Window(path, offset, size); head = s.f.read(0x40000)
        at = head.find(bytes([0, 3, 0x12, 0]), 0x800)
        d = _lz_dir(head, at); comp = struct.unpack('<I', head[at + 8:at + 12])[0]
        s.base = (at + 0x20 + comp + 0x7ff) // 0x800 * 0x800; seen = set(); s.packs = []
        for m in re.finditer(rb'(?<![A-Z0-9_])[A-Z0-9_]+\.[A-Z0-9]{2,4}\0', d):
            k = (m.start() + 3) // 4 * 4
            if k < 8 or k >= m.end() - 2: continue
            sec, sz = struct.unpack('>II', d[k - 8:k]); nm = d[k:m.end() - 1].decode()
            if (nm, sec) in seen or sz == 0: continue
            seen.add((nm, sec)); s.packs.append((nm, s.base + sec * 0x800, sz))
        if dol: s.packs += side_packs(dol, s.f.size)
        s.packs.sort(); s._cache = {}

    def raw(s, name, off=None):
        nm, o, sz = next(p for p in s.packs if p[0] == name and (off is None or p[1] == off))
        s.f.seek(o); return s.f.read((sz + 0x7ff) // 0x800 * 0x800 + 0x800)

    def pack(s, name, off=None):
        key = (name, off)
        if key not in s._cache: s._cache = {key: Pack(s.raw(name, off))}
        return s._cache[key]
