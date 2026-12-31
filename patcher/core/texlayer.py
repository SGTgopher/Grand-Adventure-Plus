import hashlib, json, os, re, struct, zlib
from concurrent.futures import ProcessPoolExecutor
import fsmlib, lzpatch, smkmodel, zcodecs

BLOCK = {0: (8, 8, 4), 1: (8, 4, 8), 2: (8, 4, 8), 3: (4, 4, 16), 4: (4, 4, 16), 5: (4, 4, 16), 6: (4, 4, 32),
         8: (8, 8, 4), 9: (8, 4, 8), 10: (4, 4, 16), 14: (8, 8, 4)}
SKIP = ('.ADX', '.SAMP', '.BD', '.HD', '.GAF', '.ACX', '.POOL', '.PROJ', '.SDIR', '.MSX')
_T = None

def xor(a, b): return (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).to_bytes(len(a), 'big')

def load(path):
    b = zlib.decompress(open(path, 'rb').read()); n = struct.unpack('>I', b[:4])[0]
    return json.loads(b[4:4 + n]), b[4 + n:]

def textures(raw):
    """(data offset, size, palette offset, palette bytes) of every texture in the TPLs of a file"""
    out = []; at = raw.find(b'\x00\x20\xaf\x30')
    while at >= 0:
        try:
            n, tab = struct.unpack_from('>II', raw, at + 4)
            for i in range(n if n < 5000 else 0):
                ih, ph = struct.unpack_from('>II', raw, at + tab + 8 * i); h, w, f, dp = struct.unpack_from('>HHII', raw, at + ih)
                if f not in BLOCK or not (0 < w <= 1024 and 0 < h <= 1024): continue
                bw, bh, bits = BLOCK[f]; size = -(-w // bw) * -(-h // bh) * bw * bh * bits // 8
                if at + dp + size > len(raw): continue
                pd = pn = 0
                if ph and f in (8, 9, 10): pn, _, _, _, pd = struct.unpack_from('>HBBII', raw, at + ph); pd += at
                out.append((at + dp, size, pd, 2 * pn))
        except struct.error: pass
        at = raw.find(b'\x00\x20\xaf\x30', at + 4)
    return out

def cloth(raw):
    """(offset, size, room) of the small pack with the textures inside a cloth file (.DDB: capes, coat and shirt tails), or None"""
    if len(raw) < 128 or raw[:2] != b'\0\4': return None
    size, at, end = struct.unpack_from('>III', raw, 64)
    if not (128 <= at < at + size <= end <= len(raw)) or raw[at + 8:at + 16] != b'FSM_v1.2': return None
    return at, size, end - at

def recloth(raw, T):
    c = cloth(raw)
    if not c: return None, 0
    at, size, room = c; new, n = repaint(raw[at:at + size], T, tight=True)
    if not new: return None, 0
    out = bytearray(raw); struct.pack_into('>I', out, 64, len(new))
    if len(new) <= room: out[at:at + room] = new + bytes(room - len(new))
    else: out += bytes(-len(out) % 32); struct.pack_into('>I', out, 68, len(out)); out += new; out += bytes(-len(out) % 32)
    return bytes(out), n

def recolour(raw, T):
    """a file's bytes with the textures in T replaced, or None when it has none; also returns how many"""
    if cloth(raw): return recloth(raw, T)
    index, blob = T; hits = []; rest = []
    for dp, size, pd, pn in textures(raw):
        e = index.get(hashlib.md5(raw[dp:dp + size] + raw[pd:pd + pn]).hexdigest())
        if e and e[1] == size + pn: hits.append((dp, size, pd, pn, e[0]))
        else: rest += [(dp, dp + size), (pd, pd + pn)]
    out = bytearray(raw); n = 0
    for dp, size, pd, pn, at in hits:
        if any(a < dp + size and dp < b or pn and a < pd + pn and pd < b for a, b in rest): continue
        out[dp:dp + size] = xor(raw[dp:dp + size], blob[at:at + size]); n += 1
        if pn: out[pd:pd + pn] = xor(raw[pd:pd + pn], blob[at + size:at + size + pn])
    return (bytes(out), n) if n else (None, 0)

def records(buf):
    at = 0x20 if buf[0x20:0x24] == b'\0\3\x12\0' else 0x800 if buf[0x800:0x804] == b'\0\3\x12\0' else None
    if at is None: return None
    le = buf[2:4] == b' \0'; unit = 32 if le else struct.unpack('>H', buf[2:4])[0] or 32
    raw, comp = struct.unpack_from('<II', buf, at + 4); src = bytes(buf[at + 0x20:at + 0x20 + comp]); d = fsmlib.lz_decompress(src, raw)
    base = at + (0x20 + comp + unit - 1) // unit * unit; recs = []
    for i in range(0, len(d) - 32, 4):
        if d[i + 8:i + 12] == b'x\0\0\0' or not le and d[i + 8] in (0x6e, 0x79, 0x7a, 0x7b) and d[i + 9:i + 12] == b'\0\0\0':
            nm = bytes(d[i + 28:i + 76]).split(b'\0')[0]
            if not (b'.' in nm and all(32 <= c < 127 for c in nm)): continue
            X, sz = struct.unpack_from('<II' if le else '>II', d, i); off = base + X * unit
            packed = off + 12 <= len(buf) and buf[off] == 0 and buf[off + 1] in (3, 7) and buf[off + 2:off + 4] in (b'\x12\0', b'\x42\0')
            recs.append((i, X, sz, nm.decode(), packed))
    return at, le, unit, base, d, src, sorted(recs, key=lambda r: r[1])

def unpack(st):
    raw, c = struct.unpack_from('<II', st, 4); b = bytes(st[0x20:0x20 + c])
    return zlib.decompress(b) if st[1] == 7 else fsmlib.lz_decompress(b, raw)

def pack(new, hdr, tight=False):
    if hdr[1] == 7: z = min(zcodecs.ld12(new), zlib.compress(new, 9), key=len)
    else: z = fsmlib.lz_compress(new, not tight)
    return hdr[:4] + struct.pack('<II', len(new), len(z)) + hdr[12:0x20] + z

def rebuild(buf, R, streams):
    """the pack with new member streams {record offset: stream}; every member is laid out again"""
    at, le, unit, base, d, src, recs = R; end = '<' if le else '>'; nd = bytearray(d); pos = 0; lay = []
    for i, X, sz, nm, packed in recs:
        off = base + X * unit
        st = streams.get(i) or bytes(buf[off:off + (0x20 + struct.unpack_from('<I', buf, off + 8)[0] if packed else sz)])
        struct.pack_into(end + 'II', nd, i, pos // unit, len(st)); lay.append((pos, st)); pos = (pos + len(st) + unit - 1) // unit * unit
    nd = bytes(nd); dz = src
    if nd != d:
        dz = lzpatch.patch(src, d, nd, fsmlib.lz_decompress); full = fsmlib.lz_compress(nd, False)
        if len(full) < len(dz): dz = full
        assert fsmlib.lz_decompress(dz, len(nd)) == nd
    out = bytearray(buf[:at + 0x20]) + dz; nbase = at + (0x20 + len(dz) + unit - 1) // unit * unit
    struct.pack_into('<I', out, at + 8, len(dz)); struct.pack_into(end + 'I', out, 0x18, len(dz) + 0x20)
    for p, st in lay: out += bytes(nbase + p - len(out)); out += st
    return bytes(out)

def job(a):
    """one pack: (offset, new bytes or None, textures replaced)"""
    apf, off, size, bin_path = a; global _T
    if _T is None: _T = load(bin_path)
    with open(apf, 'rb') as f: f.seek(off); buf = f.read((size + 0x7ff) // 0x800 * 0x800 + 0x800)
    return (off, *repaint(buf, _T))

def repaint(buf, T, tight=False):
    """a pack with the textures in T replaced: (new bytes or None, how many)"""
    if buf[0x20:0x24] != b'\0\3\x12\0' and buf[0x800:0x804] != b'\0\3\x12\0': return None, 0
    R = records(buf); streams = {}; want = {}; total = 0; at, le, unit, base, d, src, recs = R
    for i, X, sz, nm, packed in recs:
        if nm.upper().endswith(SKIP): continue
        p = base + X * unit; old = unpack(buf[p:]) if packed else bytes(buf[p:p + sz]); new, n = recolour(old, T)
        if n: streams[i] = pack(new, bytes(buf[p:p + 0x20]), tight) if packed else new; want[nm] = new; total += n
    if not total: return None, 0
    out = rebuild(buf, R, streams); R2 = records(out)
    assert len(R2[6]) == len(recs)
    for (i, X, sz, nm, packed), (_, X2, sz2, nm2, packed2) in zip(recs, R2[6]):
        p, q = base + X * unit, R2[3] + X2 * unit; assert (nm, packed) == (nm2, packed2)
        if i in streams: assert (unpack(out[q:]) if packed else out[q:q + sz2]) == want[nm]
        else: n = 0x20 + struct.unpack_from('<I', buf, p + 8)[0] if packed else sz; assert out[q:q + n] == buf[p:p + n]
    return out, total

def archive(head):
    at = head.find(b'\0\3\x12\0', 0x800); src, d = smkmodel._dir(head, at); base = (at + 0x20 + len(src) + 0x7ff) // 0x800 * 0x800; out = {}
    for m in re.finditer(rb'(?<![A-Z0-9_])[A-Z0-9_]+\.[A-Z0-9]{2,4}\0', d):
        k = (m.start() + 3) // 4 * 4
        if k < 8 or k >= m.end() - 2: continue
        sec, sz = struct.unpack_from('>II', d, k - 8)
        if sz: out[k - 8] = (base + sec * 0x800, sz)
    return at, base, src, d, out

def side(dol, size):
    """main.dol's lists of GA+'s own packs: {record offset: (offset, size)}; costume 6 brought a second, longer list (both are kept right)"""
    out = {}; key = struct.pack('>I', _hash('kjx_1p_a.pac')); k = dol.find(key)
    ok = lambda p: struct.unpack_from('>I', dol, p)[0] and struct.unpack_from('>I', dol, p + 4)[0] % 0x800 == 0 and 0x5800 < struct.unpack_from('>I', dol, p + 4)[0] < size
    while k >= 0:
        if ok(k):
            p = k
            while ok(p - 12): p -= 12
            while ok(p): out[p] = struct.unpack_from('>II', dol, p + 4); p += 12
        k = dol.find(key, k + 4)
    return out

def _hash(name):
    h = 0
    for c in name.encode(): h = (h * 31 + c) & 0xffffffff
    return h

def apply(apf, dol, bin_path, log=print, workers=None):
    import partsbuild
    with open(apf, 'rb') as f: head = f.read(0x40000)
    at, base, src, d, recs = archive(head); sides = side(dol, os.path.getsize(apf)); assert len(sides) > 60, 'GA+ pack list not found in main.dol'
    size = {}
    for o, s in [*recs.values(), *sides.values()]: size[o] = max(s, size.get(o, 0))
    jobs = sorted(((apf, o, s, bin_path) for o, s in size.items()), key=lambda j: -j[2]); here = os.path.dirname(os.path.abspath(__file__))
    with ProcessPoolExecutor(workers or partsbuild.workers_default(), initializer=partsbuild.init_path, initargs=([here, os.path.dirname(here)],)) as P:
        done = {o: (b, n) for o, b, n in P.map(job, jobs, chunksize=4) if b}
    nd, dol = bytearray(d), bytearray(dol); moved = 0
    with open(apf, 'r+b') as O:
        for o in sorted(done):
            b = done[o][0]; b += bytes(-len(b) % 32); slot = (size[o] + 0x7ff) // 0x800 * 0x800; to = o
            if len(b) > slot:
                to = (O.seek(0, 2) + 0x7ff) // 0x800 * 0x800; moved += 1
                O.seek(o); O.write(bytes(slot)); O.seek(to); O.write(b + bytes(-len(b) % 0x800))
            else: O.seek(o); O.write(b + bytes(slot - len(b)))
            for k, (oo, _) in recs.items():
                if oo == o: struct.pack_into('>II', nd, k, (to - base) // 0x800, len(b))
            for k, (oo, _) in sides.items():
                if oo == o: struct.pack_into('>II', dol, k + 4, to, len(b))
        h = bytearray(head[:base]); smkmodel._put_dir(h, at, src, d, bytes(nd), base - at - 0x20, 0x18); O.seek(0); O.write(h)
    log('  %d textures recoloured in %d packs (%d packs moved to the end of oga2.apf)' % (sum(n for _, n in done.values()), len(done), moved))
    return bytes(dol)
