import struct
import sfxposters
import zlib, fsmlib
def small_parse(b):
    """small FSM pack: 0x20 header (BE, or LE in the select packs: +0x18 = directory stream + 0x20), LZ directory member at 0x20,
    members at base + 32*X; record = [X][comp+0x20][78/7a 00 00 00]..[name]. Returns (endian, dir, records, base)."""
    E = '>' if struct.unpack('>I', b[0x18:0x1c])[0] < 0x10000 else '<'
    dr, dc = struct.unpack('<II', b[0x24:0x2c]); d = fsmlib.lz_decompress(b[0x40:0x40 + dc], dr); assert len(d) == dr
    assert struct.unpack(E + 'I', b[0x18:0x1c])[0] == dc + 0x20
    recs = []
    for i in range(0, len(d) - 32, 4):
        if d[i + 8] in (0x78, 0x7a) and d[i + 9:i + 12] == b'\0\0\0':
            nm = d[i + 28:i + 60].split(b'\0')[0]
            if nm and b'.' in nm and all(32 <= c < 127 for c in nm):
                X, cf = struct.unpack(E + 'II', d[i:i + 8]); recs.append((i, nm.decode(), X, cf))
    return E, d, recs, 0x20 + ((dc + 0x20 + 31) // 32) * 32
def small_member(b, name):
    E, d, recs, base = small_parse(b)
    for p, nm, X, cf in recs:
        if nm == name:
            q = base + 32 * X; raw, c = struct.unpack('<II', b[q + 4:q + 12]); body = b[q + 0x20:q + 0x20 + c]
            return zlib.decompress(body) if b[q + 1] == 7 else fsmlib.lz_decompress(body, raw)
    raise KeyError(name)
def small_replace(stock, name, new):
    """re-lay the pack out with member `name` replaced (same member type); keeps the stock length when it fits"""
    E, d, recs, base = small_parse(stock); streams = []
    for p, nm, X, cf in recs:
        q = base + 32 * X; ty = stock[q:q + 4]; raw, c = struct.unpack('<II', stock[q + 4:q + 12]); assert cf >= c + 0x20, (nm, cf, c)
        if nm == name:
            if ty in (bytes([0, 3, 0x12, 0]), bytes([0, 3, 0x42, 0])): z = fsmlib.lz_compress(bytes(new), False); assert fsmlib.lz_decompress(z, len(new)) == bytes(new)
            else: assert ty == bytes([0, 7, 0x42, 0]); z = sfxposters.zc(new)
            streams.append(ty + struct.pack('<II', len(new), len(z)) + stock[q + 12:q + 0x20] + z)
        else: streams.append(bytes(stock[q:q + 0x20 + c]))
    nd = bytearray(d); pos = 0
    for k, (p, nm, X, cf) in enumerate(recs):
        struct.pack_into(E + 'II', nd, p, pos // 32, len(streams[k])); pos = (pos + len(streams[k]) + 31) // 32 * 32
    dz = fsmlib.lz_compress(bytes(nd)); assert fsmlib.lz_decompress(dz, len(nd)) == bytes(nd)
    top = bytearray(stock[:0x20]); struct.pack_into(E + 'I', top, 0x18, len(dz) + 0x20)
    hd = bytearray(stock[0x20:0x40]); oraw = struct.unpack('<I', hd[4:8])[0]
    if struct.unpack('<I', hd[0x14:0x18])[0] == oraw: struct.pack_into('<I', hd, 0x14, len(nd))
    struct.pack_into('<II', hd, 4, len(nd), len(dz))
    out = bytes(top) + bytes(hd) + dz; nb = 0x20 + ((len(dz) + 0x20 + 31) // 32) * 32; out += bytes(nb - len(out))
    for s in streams: out += s + bytes((-len(s)) % 32)
    return out + bytes(max(0, len(stock) - len(out)))
