import struct, zlib
import fsmlib, lzpatch

def _dir(pk, at):
    raw, comp = struct.unpack('<II', pk[at + 4:at + 12])
    src = bytes(pk[at + 0x20:at + 0x20 + comp]); d = fsmlib.lz_decompress(src, raw); assert len(d) == raw
    return src, d

def _put_dir(pk, at, src, old, new, limit, hdr_field):
    if new == old: return
    dz = lzpatch.patch(src, old, new, fsmlib.lz_decompress)
    if len(dz) > limit or sum(a != b for a, b in zip(old, new)) > 16:
        full = fsmlib.lz_compress(new, False)
        if len(full) < len(dz): dz = full
    assert fsmlib.lz_decompress(dz, len(new)) == new and len(dz) <= limit, (len(dz), limit)
    pk[at + 0x20:at + 0x20 + limit] = dz + bytes(limit - len(dz))
    struct.pack_into('<I', pk, at + 8, len(dz)); struct.pack_into('>I', pk, hdr_field, len(dz) + 0x20)

def _records(d):
    """(record offset, X, size, name) of every member record of a battle pack directory"""
    out = []
    for i in range(0, len(d) - 32, 4):
        if d[i + 8] in (0x78, 0x79, 0x7a, 0x7b) and d[i + 9:i + 12] == b'\0\0\0':
            nm = d[i + 28:i + 76].split(b'\0')[0]
            if nm and b'.' in nm and all(32 <= c < 127 for c in nm):
                X, sz = struct.unpack('>II', d[i:i + 8]); out.append((i, X, sz, nm.decode()))
    return out

def member(pk, name):
    src, d = _dir(pk, 0x800)
    for i, X, sz, nm in _records(d):
        if nm == name:
            p = 0x1000 + X * 0x800; raw, comp = struct.unpack('<II', pk[p + 4:p + 12])
            assert comp + 0x20 == sz and pk[p] == 0 and pk[p + 1] in (3, 7)
            s = bytes(pk[p + 0x20:p + 0x20 + comp])
            return zlib.decompress(s) if pk[p + 1] == 7 else fsmlib.lz_decompress(s, raw)
    raise KeyError(name)

def replace_grow(pk, name, newraw, fast=False):
    """replace member `name` by newraw; the member may grow: later members move down by whole sectors
    (r159: fast=True uses the fast LZ parse for LZ members - the HUD TPLs take ~2 min each with the optimal parse)"""
    pk = bytearray(pk); src, d = _dir(pk, 0x800); recs = _records(d)
    i, X, sz, _ = [r for r in recs if r[3] == name][0]
    p = 0x1000 + X * 0x800; assert pk[p:p + 4] in (bytes([0, 3, 0x12, 0]), bytes([0, 7, 0x42, 0]))
    oraw, ocomp = struct.unpack('<II', pk[p + 4:p + 12]); assert ocomp + 0x20 == sz
    if pk[p + 1] == 7: z = zlib.compress(bytes(newraw), 9)
    else: z = fsmlib.lz_compress(bytes(newraw), fast); assert fsmlib.lz_decompress(z, len(newraw)) == bytes(newraw)
    slot_old = (0x20 + ocomp + 0x7ff) // 0x800 * 0x800; slot_new = (0x20 + len(z) + 0x7ff) // 0x800 * 0x800
    last = max(r[1] for r in recs) == X
    body = bytes(pk[p:p + 4]) + struct.pack('<II', len(newraw), len(z)) + bytes(pk[p + 12:p + 0x20]) + z
    tail = b'' if last else bytes(pk[p + slot_old:])
    pk = bytearray(bytes(pk[:p]) + body + (b'' if last else bytes(slot_new - len(body))) + tail)
    dsec = (slot_new - slot_old) // 0x800
    nd = bytearray(d); struct.pack_into('>I', nd, i + 4, len(z) + 0x20)
    for j, Xj, szj, nmj in recs:
        if Xj > X: struct.pack_into('>I', nd, j, Xj + dsec)
    _put_dir(pk, 0x800, src, d, bytes(nd), 0x800 - 0x20, 24)
    check(pk)
    print('smkmodel: %s raw %d -> %d, comp %d -> %d, later members moved %+d sectors' % (name, oraw, len(newraw), ocomp, len(z), dsec))
    return bytes(pk)

def check(pk):
    """every directory record must point at a member header whose comp size matches (the r113c rule)"""
    src, d = _dir(pk, 0x800)
    for i, X, sz, nm in _records(d):
        p = 0x1000 + X * 0x800
        assert pk[p] == 0 and pk[p + 1] in (3, 7) and struct.unpack('<I', pk[p + 8:p + 12])[0] + 0x20 == sz, (nm, hex(p))
        assert p + sz <= len(pk), (nm, 'runs past the pack end')

def locate(O, name, base=0x5800):
    """(file offset, size) of archive member `name` (O = archive file)"""
    O.seek(0); head = O.read(0x5800); src, d = _dir(head, 0x800); k = d.find(name.encode() + b'\0')
    assert k > 0 and d.find(name.encode() + b'\0', k + 1) < 0, name
    sec, sz = struct.unpack('>II', d[k - 8:k]); return base + sec * 0x800, sz

def put(O, name, data, nxt, base=0x5800):
    """r116: store a rebuilt pack under the stock name: in its own slot when it fits (the stock size rounded up to a sector),
    else appended at nxt. Returns the new end of the archive."""
    off, sz = locate(O, name, base); data = data + b'\0' * (-len(data) % 32)
    if len(data) <= (sz + 0x7ff) // 0x800 * 0x800:
        O.seek(off); O.write(data + bytes((sz + 0x7ff) // 0x800 * 0x800 - len(data)) if len(data) < sz else data)
        if len(data) != sz: repoint(O, name, off, len(data), base)
        return nxt
    O.seek(nxt); O.write(data); repoint(O, name, nxt, len(data), base)
    return (nxt + len(data) + 2047) // 2048 * 2048

def repoint(O, name, off, size, base=0x5800):
    """re-point the archive directory record of `name` (O = archive file opened r+b) to data at file offset `off`"""
    O.seek(0); head = bytearray(O.read(0x5800)); at = 0x800
    src, d = _dir(head, at); w = name.encode() + b'\0'; ks = [i for i in range(8, len(d), 4) if d.startswith(w, i)]; assert len(ks) == 1, name; k, = ks
    assert (off - base) % 0x800 == 0
    nd = bytearray(d); struct.pack_into('>II', nd, k - 8, (off - base) // 0x800, size)
    _put_dir(head, at, src, d, bytes(nd), base - at - 0x20, 0x18)
    O.seek(0); O.write(head)
    print('smkmodel: archive record %s -> %#x (%d bytes)' % (name, off, size))
