import struct, zlib, json, os, re, math, hashlib, sys
import fsmlib, lzpatch, smkmodel

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, 'voiceadd.json'), encoding='utf-8'))
APF_BASE = 0x5800; RUSH_BASE = 0x4000

def _sdir_at(hd):
    if hd[:8] != b'FileComb': raise ValueError('not a MusyX FileComb header')
    n = struct.unpack('>I', hd[8:12])[0]; o = 0x20
    for _ in range(n):
        name = hd[o:o + 0x40].split(b'\0')[0].decode('latin1'); size = struct.unpack('>I', hd[o + 0x40:o + 0x44])[0]
        if name.lower().endswith('.sdir'): return o + 0x60
        o += 0x60 + size
    raise ValueError('no .sdir in the header')

def _entries(hd):
    sd = _sdir_at(hd); out = []; o = sd
    while struct.unpack('>I', hd[o:o + 4])[0] != 0xffffffff:
        out.append((o, struct.unpack('>H', hd[o:o + 2])[0], struct.unpack('>I', hd[o + 4:o + 8])[0], struct.unpack('>I', hd[o + 16:o + 20])[0] & 0xffffff))
        o += 32
    return sd, out

def _nbytes(n): return (n + 13) // 14 * 8

def _bd_data(raw):
    """sample bytes of a .BD member / .SAMP file: a 0x20-byte header when u32 LE at 4 and 8 are equal sizes (musyx_np.data_start)"""
    if len(raw) >= 0x20:
        a, b = struct.unpack_from('<II', raw, 4)
        if a == b and 0 < a <= len(raw) - 0x20: return raw[0x20:]
    return raw

def adpcm(data, coef, n):
    out = []; h1 = h2 = 0
    for f in range(0, len(data) - 7, 8):
        ps = data[f]; c1, c2 = coef[2 * ((ps >> 4) & 7)], coef[2 * ((ps >> 4) & 7) + 1]; sc = 1 << (ps & 15)
        for i in range(14):
            v = data[f + 1 + i // 2]; v = (v >> 4) if i % 2 == 0 else (v & 15); v -= 16 if v >= 8 else 0
            v = (((sc * v) << 11) + 1024 + c1 * h1 + c2 * h2) >> 11; v = -32768 if v < -32768 else 32767 if v > 32767 else v
            out.append(v); h2, h1 = h1, v
            if len(out) >= n: return out
    return out

def dsp_encode(pcm, coef, first_ps=None):
    out = bytearray(); h1 = h2 = 0
    for f in range(0, len(pcm), 14):
        x = list(pcm[f:f + 14]); x += [0] * (14 - len(x)); best = None
        for p in (range(8) if f or first_ps is None else (first_ps >> 4,)):
            c1, c2 = coef[2 * p], coef[2 * p + 1]
            r = max(abs(x[i] - ((c1 * (x[i - 1] if i else h1) + c2 * (x[i - 2] if i > 1 else (h1 if i == 1 else h2)) + 1024) >> 11)) for i in range(14))
            s0 = 0
            while s0 < 12 and (1 << s0) * 7 < r: s0 += 1
            for s in (range(max(0, s0 - 1), min(12, s0 + 1) + 1) if f or first_ps is None else (first_ps & 15,)):
                sc = 1 << s; a1, a2 = h1, h2; err = 0; nb = []
                for i in range(14):
                    pr = (1024 + c1 * a1 + c2 * a2) >> 11
                    n = int(round((x[i] - pr) / sc)); n = -8 if n < -8 else 7 if n > 7 else n
                    v = sc * n + pr; v = -32768 if v < -32768 else 32767 if v > 32767 else v
                    err += (x[i] - v) ** 2; nb.append(n); a2, a1 = a1, v
                    if best is not None and err >= best[0]: break
                else:
                    if best is None or err < best[0]: best = (err, p, s, nb, a1, a2)
        _, p, s, nb, h1, h2 = best
        out.append((p << 4) | s)
        for i in range(0, 14, 2): out.append(((nb[i] & 15) << 4) | (nb[i + 1] & 15))
    return bytes(out)

KNEE = 24000
def louder(pcm, db):
    """voicegain.louder: db louder with a soft knee above 24000 (int(round()) per sample)"""
    g = 10 ** (db / 20.0); top = 32767 - KNEE; out = []
    for v in pcm:
        y = v * g; a = abs(y)
        if a > KNEE: a = KNEE + top * math.tanh((a - KNEE) / top); y = a if y > 0 else -a
        out.append(int(round(y)))
    return out

def gain_pcm(pcm, db):
    """ga_build.gain_pcm (numpy there): float64 product, soft knee, round half to even"""
    if not db: return list(pcm)
    K = 24000.0; top = 32767 - K; g = 10 ** (db / 20.0); out = []
    for v in pcm:
        y = float(v) * g; a = abs(y)
        if a > K: a = K + top * math.tanh((a - K) / top)
        out.append(int(round(math.copysign(a, y) if y else 0.0)))
    return out

def cached_conversion(kind, inputs, encode):
    folder = os.environ.get('GA_VOICE_CACHE')
    if not folder:
        return encode()
    key = hashlib.sha256(repr((kind, inputs, sys.version)).encode())
    with open(__file__, 'rb') as f:
        key.update(hashlib.file_digest(f, 'sha256').digest())
    path = os.path.join(folder, key.hexdigest())
    try:
        with open(path, 'rb') as f:
            checksum, data = f.read(32), f.read()
        if checksum == hashlib.sha256(data).digest():
            return data
    except OSError:
        pass
    data = encode()
    try:
        os.makedirs(folder, exist_ok=True)
        tmp = path + '.' + str(os.getpid()) + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(hashlib.sha256(data).digest() + data)
        os.replace(tmp, path)
    except OSError:
        pass
    return data


def raise_db(data, coef, n, db):
    if os.environ.get('GA_VOICE_CACHE'):
        return cached_conversion('gain', (data, coef, n, db),
                                 lambda: dsp_encode(louder(adpcm(data, coef, n), db), coef, first_ps=data[0])[:len(data)])
    return dsp_encode(louder(adpcm(data, coef, n), db), coef, first_ps=data[0])[:len(data)]

def _bank_coefs(hd):
    sd, E = _entries(hd); out = []
    for o, i, off, n in E:
        io = struct.unpack('>I', hd[o + 28:o + 32])[0]; c = struct.unpack('>16h', hd[sd + io + 8:sd + io + 40])
        if any(c) and c not in out: out.append(c)
    return out

def _fit(pcm, coef):
    n = len(pcm) // 14 * 14
    if not n: return 0.0
    x = [float(v) for v in pcm]; tot = 0.0
    for f in range(0, n, 14):
        best = None
        for p in range(8):
            c1, c2 = coef[2 * p] / 2048.0, coef[2 * p + 1] / 2048.0; e = 0.0
            for i in range(f, f + 14):
                x1 = x[i - 1] if i >= 1 else 0.0; x2 = x[i - 2] if i >= 2 else 0.0
                d = x[i] - (coef[2 * p] * x1 + coef[2 * p + 1] * x2) / 2048.0; e += d * d
            if best is None or e < best: best = e
        tot += best
    return tot

def encode_pcm(hd, pcm, rate):
    """ga_bench.encode_pcm: a recording for this bank from PCM -> (entry fields 12..28, 40-byte DSP info, ADPCM)"""
    if rate > 0xffff: raise ValueError('sample rate %d Hz is too high for a bank' % rate)
    cs = _bank_coefs(hd)
    coef = min(cs, key=lambda c: _fit(pcm, c))
    rec = dsp_encode([int(v) for v in pcm], coef); n = len(pcm)
    ent = bytes([0x3c, 0]) + struct.pack('>HIII', rate, n & 0xffffff, 0, 0)
    info = bytes([0, 8, rec[0], 0, 0, 0, 0, 0]) + struct.pack('>16h', *coef)
    return ent, info, bytes(rec) + bytes(-len(rec) % 32)

def adx_info(d):
    if d[:2] != b'\x80\x00': raise ValueError('not ADX')
    off = struct.unpack('>H', d[2:4])[0] + 4; rate, n = struct.unpack('>II', d[8:16])
    return dict(off=off, enc=d[4], bs=d[5], bits=d[6], ch=d[7], rate=rate, n=n, hp=struct.unpack('>H', d[16:18])[0], flag=d[0x13])

def adx_decode(d):
    """-> ([[ch0, ch1..] per sample], rate); float filter with the coefficients truncated to 1/4096 like adx_np"""
    I = adx_info(d)
    if I['enc'] != 3 or I['bits'] != 4 or I['flag']: raise ValueError('unsupported ADX')
    bs, ch, rate, n, hp = I['bs'], I['ch'], I['rate'], I['n'], I['hp']
    a = math.sqrt(2) - math.cos(2 * math.pi * hp / rate); b = math.sqrt(2) - 1; c = (a - math.sqrt((a + b) * (a - b))) / b
    c1, c2 = int(c * 2 * 4096) / 4096, int(-(c * c) * 4096) / 4096
    spb = (bs - 2) * 2; nb = min((len(d) - I['off']) // (bs * ch), (n + spb - 1) // spb)
    out = [[0] * ch for _ in range(nb * spb)]; s1 = [0.0] * ch; s2 = [0.0] * ch; p = I['off']
    for blk in range(nb):
        for c_ in range(ch):
            sc = ((d[p] << 8 | d[p + 1]) & 0x1fff); y1, y2 = s1[c_], s2[c_]; k = blk * spb
            blk = []
            for j in range(spb):
                v = d[p + 2 + j // 2]; v = (v >> 4) if j % 2 == 0 else (v & 15); v = v - 16 if v >= 8 else v
                y = v * sc + c1 * y1 + c2 * y2; blk.append(y); y2, y1 = y1, y
            blk = [-32768.0 if y < -32768 else 32767.0 if y > 32767 else y for y in blk]
            for j, y in enumerate(blk): out[k + j][c_] = y
            s1[c_], s2[c_] = blk[-1], blk[-2]; p += bs
    return [[int(round(v)) for v in fr] for fr in out[:n]], rate

def _adx_coef(rate, hp=500):
    a = math.sqrt(2) - math.cos(2.0 * math.pi * hp / rate); b = math.sqrt(2) - 1.0; c = (a - math.sqrt((a + b) * (a - b))) / b
    f = lambda x: int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))
    return f(c * 2.0 * 4096), f(-(c * c) * 4096)

def _tdiv(a, b):
    q = abs(a) // abs(b); return q if (a >= 0) == (b > 0) else -q

def _adx_blocks(pcm, rate):
    """FFmpeg adx_encode: 18-byte blocks, channels interleaved per block, prediction from the original samples for the scale"""
    ch = len(pcm[0]); C0, C1 = _adx_coef(rate); n = len(pcm); pad = -n % 32
    p = [list(fr) for fr in pcm] + [[0] * ch for _ in range(pad)]
    st = [[0, 0] for _ in range(ch)]; out = bytearray()
    for b in range(0, len(p), 32):
        for c in range(ch):
            s1, s2 = st[c]; mx = mn = 0; t1, t2 = s1, s2
            for j in range(32):
                s0 = p[b + j][c]; d = s0 + ((-C0 * t1 - C1 * t2) >> 12)
                if mx < d: mx = d
                if mn > d: mn = d
                t2, t1 = t1, s0
            if mx == 0 and mn == 0:
                st[c] = [t1, t2]; out += bytes(18); continue
            scale = mx // 7 if mx // 7 > (-mn) // 8 else (-mn) // 8
            if scale == 0: scale = 1
            blk = bytearray(struct.pack('>H', scale & 0xffff)); nib = []
            for j in range(32):
                d = p[b + j][c] + ((-C0 * s1 - C1 * s2) >> 12)
                q = _tdiv(d + (scale >> 1) if d >= 0 else d - (scale >> 1), scale)
                q = -8 if q < -8 else 7 if q > 7 else q
                nib.append(q & 15)
                s0 = q * scale + ((C0 * s1 + C1 * s2) >> 12); s2, s1 = s1, s0
            st[c] = [s1, s2]
            for j in range(0, 32, 2): blk.append((nib[j] << 4) | nib[j + 1])
            out += blk
    return bytes(out)

def adx_encode(pcm, rate, like):
    """adx_enc.encode(pcm, rate, like): the original's header (loop points, padding) with the new sample count"""
    ch = len(pcm[0]); n = len(pcm); I = adx_info(like); off = I['off']; hd = bytearray(like[:off])
    if I['ch'] != ch: raise ValueError('channel count differs')
    loop = off > 0x3c and struct.unpack('>I', hd[0x28:0x2c])[0] == 1
    align = struct.unpack('>H', hd[0x22:0x24])[0] if loop else 0
    struct.pack_into('>II', hd, 8, rate, n)
    if align: pcm = [[0] * ch for _ in range(align)] + list(pcm)
    data = _adx_blocks(pcm, rate); bpb = 18 * ch
    if loop:
        ls, le = struct.unpack('>I', hd[0x2c:0x30])[0], struct.unpack('>I', hd[0x34:0x38])[0]
        if ls >= n: struct.pack_into('>I', hd, 0x28, 0)
        else:
            le = min(le, n)
            struct.pack_into('>IIII', hd, 0x2c, ls, off + (ls + align) // 32 * bpb, le, off + -(-(le + align) // 32) * bpb)
        out = bytes(hd) + data
        return out + bytes(-len(out) % 2048) if len(like) % 2048 == 0 else out
    return bytes(hd) + data + b'\x80\x01\x00\x0e' + bytes(14)

def _pack_records(buf):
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

def pack_member(buf, name):
    at, le, unit, base, d, src, recs = _pack_records(buf)
    for i, X, sz, nm, packed in recs:
        if nm != name: continue
        off = base + X * unit
        if not packed: return bytes(buf[off:off + sz])
        raw, c = struct.unpack('<II', buf[off + 4:off + 12]); s = bytes(buf[off + 0x20:off + 0x20 + c])
        return zlib.decompress(s) if buf[off + 1] == 7 else fsmlib.lz_decompress(s, raw)
    raise KeyError(name)

def rebuild_pack(buf, repl):
    at, le, unit, base, d, dsrc, recs = _pack_records(buf)
    names = {r[3] for r in recs}
    for n in repl:
        if n not in names: raise KeyError('pack has no member %s' % n)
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

def apf_records(f, name, base=APF_BASE, hdr=0x5800):
    """[(dir record offset, file offset, size)] of every oga*.apf directory record named exactly `name` (f = open file)"""
    f.seek(0); head = f.read(hdr); at = head.find(bytes([0, 3, 0x12, 0]), 0x800)
    raw, comp = struct.unpack('<II', head[at + 4:at + 12]); d = fsmlib.lz_decompress(head[at + 0x20:at + 0x20 + comp], raw)
    out = []; key = name.encode() + b'\0'; k = d.find(key)
    while k >= 0:
        if k % 4 == 0 and k >= 8:
            sec, sz = struct.unpack('>II', d[k - 8:k])
            if sec < 0x40000 and 0 < sz < 0x8000000: out.append((k - 8, base + sec * 0x800, sz))
        k = d.find(key, k + 1)
    return out

def apf_read(f, name, base=APF_BASE):
    r = apf_records(f, name, base)
    if not r: raise KeyError('%s is not in the archive' % name)
    f.seek(r[0][1]); return f.read(r[0][2])

def afs_index(f, off=0):
    f.seek(off); h = f.read(8); n = struct.unpack('<I', h[4:])[0]; t = f.read(8 * n + 8)
    ents = [struct.unpack('<II', t[8 * i:8 * i + 8]) for i in range(n)]; nto, ntl = struct.unpack('<II', t[8 * n:8 * n + 8])
    f.seek(off + nto); nt = f.read(ntl)
    return {nt[48 * i:48 * i + 32].split(b'\0')[0].decode('latin1').lower(): (off + o, s) for i, (o, s) in enumerate(ents)}

def rebuild_afs(src_path, dst_path, repl):
    """ga_build.rebuild_afs, streamed: every file contiguous and 0x800-aligned (repl: {name: bytes})"""
    al = lambda x: (x + 0x7ff) // 0x800 * 0x800
    with open(src_path, 'rb') as S:
        h = S.read(8); n = struct.unpack('<I', h[4:])[0]; t = S.read(8 * n + 8)
        ents = [struct.unpack('<II', t[8 * i:8 * i + 8]) for i in range(n)]; nto, ntl = struct.unpack('<II', t[8 * n:8 * n + 8])
        S.seek(nto); names = bytearray(S.read(ntl))
        nm = lambda i: bytes(names[48 * i:48 * i + 32]).split(b'\0')[0].decode('latin1')
        idx = {nm(i): i for i in range(n)}
        for k in repl:
            if k not in idx: raise KeyError('oga_bgm.afs has no file %s' % k)
        first = ents[0][0]; pos = first; offs = []; sizes = []
        for i, (o, s) in enumerate(ents):
            sz = len(repl[nm(i)]) if nm(i) in repl else s; sizes.append(sz)
            if len(names) >= 48 * (i + 1): struct.pack_into('<I', names, 48 * i + 44, sz)
            offs.append(pos); pos = al(pos + sz)
        with open(dst_path, 'wb') as O:
            O.write(b'AFS\0' + struct.pack('<I', n) + b''.join(struct.pack('<II', o, s) for o, s in zip(offs, sizes)) + struct.pack('<II', pos, len(names)))
            O.write(bytes(first - O.tell()))
            for i, (o, s) in enumerate(ents):
                O.write(bytes(offs[i] - O.tell()))
                if nm(i) in repl: O.write(repl[nm(i)])
                else: S.seek(o); O.write(S.read(s))
            O.write(bytes(pos - O.tell())); O.write(names); O.write(bytes(al(O.tell()) - O.tell()))

GAIN = re.compile(r'@([+-]?\d+(?:\.\d+)?)dB$')
def split_gain(src):
    m = GAIN.search(src)
    return (src[:m.start()], float(m.group(1))) if m else (src, 0.0)

class Sources:
    """reads 'rush:' / 'self:' / 'gb3:' sources. self_apf / self_bgm = the build before any swap (read only)"""
    def __init__(s, self_apf, self_bgm, rush_apf=None, rush_bgm=None, gb3=None):
        s.f = {'self': (open(self_apf, 'rb'), open(self_bgm, 'rb'))}
        if rush_apf: s.f['rush'] = (open(rush_apf, 'rb'), open(rush_bgm, 'rb'))
        s.gb3 = gb3; s.afs = {}; s.packs = {}
    def close(s):
        for a, b in s.f.values(): a.close(); b.close()
    def stream(s, root, name):
        if root == 'gb3':
            if 'gb3' not in s.afs: s.afs['gb3'] = s.gb3.afs()
            o, n = s.afs['gb3'][name.lower()]; return s.gb3.read(o, n)
        if root not in s.afs: s.afs[root] = afs_index(s.f[root][1])
        o, n = s.afs[root][name.lower()]; f = s.f[root][1]; f.seek(o); return f.read(n)
    def pack(s, root, name):
        if (root, name) not in s.packs:
            s.packs[root, name] = s.gb3.pack(name) if root == 'gb3' else apf_read(s.f[root][0], name, RUSH_BASE if root == 'rush' else APF_BASE)
        return s.packs[root, name]
    def bank(s, root, pk, hdname):
        """(header bytes, sample data bytes) of a bank: .HD + .BD of a Grand Adventure / Rush pack, .MSX + .SAMP of a GB3 pack"""
        buf = s.pack(root, pk); stem, ext = hdname.rsplit('.', 1)
        if root == 'gb3':
            m = s.gb3.members(buf); hd = [d for t, d in m if d[:8] == b'FileComb']; bd = [d for t, d in m if t == 0 and d[:8] != b'FileComb']
            assert len(hd) == 1 and bd, (pk, len(hd), len(bd)); return hd[0], _bd_data(max(bd, key=len))
        return pack_member(buf, hdname), _bd_data(pack_member(buf, stem + ('.BD' if ext.isupper() else '.bd')))
    def sample(s, src):
        """'<root>:apf/<PACK>/<.HD>#id' -> (hd, entry offset, adpcm bytes) ; gain applied (raise_db)"""
        b, db = split_gain(src); root, _, rest = b.partition(':'); _, pk, mem = rest.split('/', 2); hdn, _, sid = mem.rpartition('#')
        hd, data = s.bank(root, pk, hdn); sd, E = _entries(hd)
        for o, i, off, n in E:
            if i != int(sid): continue
            rec = data[off:off + _nbytes(n)]
            if db:
                io = struct.unpack('>I', hd[o + 28:o + 32])[0]; coef = struct.unpack('>16h', hd[sd + io + 8:sd + io + 40])
                rec = raise_db(rec, coef, n, db)
            return hd, o, rec
        raise KeyError('%s has no sample %s' % (hdn, sid))
    def pcm_of(s, src):
        """mono PCM + rate of a GB3 .MSX sample or an ADX stream (gain applied): for encoding into another bank"""
        b, db = split_gain(src); root, _, rest = b.partition(':')
        if '#' in rest:
            _, pk, mem = rest.split('/', 2); hdn, _, sid = mem.rpartition('#'); hd, data = s.bank(root, pk, hdn); sd, E = _entries(hd)
            o, i, off, n = next(e for e in E if e[1] == int(sid))
            io = struct.unpack('>I', hd[o + 28:o + 32])[0]; coef = struct.unpack('>16h', hd[sd + io + 8:sd + io + 40])
            rate = struct.unpack('>H', hd[o + 14:o + 16])[0]; pcm = adpcm(data[off:off + _nbytes(n)], coef, n)
        else:
            pcm, rate = adx_decode(s.stream(root, rest.split('/', 1)[1]))
            pcm = [fr[0] if len(fr) == 1 else int(round(sum(fr) / len(fr))) for fr in pcm]
        return gain_pcm(pcm, db), rate
    def stream_bytes(s, src):
        b, db = split_gain(src); root, _, rest = b.partition(':'); data = s.stream(root, rest.split('/', 1)[1])
        if db:
            pcm, rate = adx_decode(data); data = adx_encode([[int(v) for v in row] for row in _gain_rows(pcm, db)], rate, data)
        return data

def _gain_rows(pcm, db):
    ch = len(pcm[0]); cols = [gain_pcm([fr[c] for fr in pcm], db) for c in range(ch)]
    return [[cols[c][k] for c in range(ch)] for k in range(len(pcm))]

def _is_dsp_sample(src):
    b = split_gain(src)[0]; return '#' in b and b.rpartition('#')[0].upper().endswith('.HD')

def swap_samples(S, hd, bd, repl):
    """ga_build.swap_samples: hd / bd = the target bank's .HD and .BD members; repl {sample id: source}. The .BD is laid out again."""
    hd = bytearray(hd); sd, E = _entries(hd); data = bd[0x20:]; out = bytearray(); placed = {}
    ids = {i for _, i, _, _ in E}; missing = set(repl) - ids
    if missing: raise KeyError('the bank has no sample %s' % sorted(missing))
    enc = {}; got = {}
    for o, i, off, n in E:
        if i in repl and not _is_dsp_sample(repl[i]):
            if repl[i] not in enc:
                pcm, rate = S.pcm_of(repl[i])
                if os.environ.get('GA_VOICE_CACHE'):
                    encoded = cached_conversion('bank', (_bank_coefs(hd), pcm, rate),
                                                lambda: b''.join(encode_pcm(bytes(hd), pcm, rate)))
                    enc[repl[i]] = encoded[:16], encoded[16:56], encoded[56:]
                else:
                    enc[repl[i]] = encode_pcm(bytes(hd), pcm, rate)
            ent, info, rec = enc[repl[i]]; key = ('src', repl[i]); rec = rec[:_nbytes(struct.unpack('>I', ent[4:8])[0] & 0xffffff)]
            hd[o + 14:o + 28] = ent[2:16]
            io = struct.unpack('>I', hd[o + 28:o + 32])[0]; hd[sd + io:sd + io + 40] = info
        elif i in repl:
            shd, so, rec = S.sample(repl[i]); key = ('src', repl[i])
            struct.pack_into('>H', hd, o + 14, struct.unpack('>H', shd[so + 14:so + 16])[0])
            hd[o + 16:o + 28] = shd[so + 16:so + 28]
            sio = struct.unpack('>I', shd[so + 28:so + 32])[0]; ssd = _sdir_at(shd); io = struct.unpack('>I', hd[o + 28:o + 32])[0]
            hd[sd + io:sd + io + 40] = shd[ssd + sio:ssd + sio + 40]
        else:
            key = ('own', off); rec = data[off:off + _nbytes(n)]
        if i in repl: got[i] = rec
        if key not in placed: placed[key] = len(out); out += rec; out += bytes(-len(out) % 32)
        struct.pack_into('>I', hd, o + 4, placed[key])
    nbd = bytes(bd[:4]) + struct.pack('<II', len(out), len(out)) + bytes(bd[12:0x20]) + bytes(out)
    for o, i, off, n in _entries(bytes(hd))[1]:
        if i in repl: assert nbd[0x20 + off:0x20 + off + _nbytes(n)] == got[i][:_nbytes(n)], i
    return bytes(hd), nbd

def plan(edition):
    """the swaps of one edition: {'packs': {(pack, .HD): {id: src}}, 'afs': {stream: src}}; Luffy's twins (LUF_ / LUF_E_ packs)
    are listed in the data as they were built (ga_build.twins found them on the disc)"""
    P = {}; A = {}
    for slot, src, ed in DATA['swaps']:
        if ed != edition: continue
        t, _, rest = slot.partition('|')
        if t == 'A': A[rest.split('|', 1)[1]] = src
        else:
            pk, mem = rest.split('|', 1); hdn, _, sid = mem.rpartition('#'); P.setdefault((pk, hdn), {})[int(sid)] = src
    return P, A

def apply(apf, bgm, out_bgm, edition, rush_apf=None, rush_bgm=None, gb3=None, log=print, workdir=None):
    """apf: the build's oga2.apf, edited in place (rebuilt packs go back in their slot or at the end; the archive directory is
    re-pointed); bgm -> out_bgm with the swapped streams. Sources are read from the unswapped files (a copy of the apf's packs)."""
    P, A = plan(edition)
    log('  %d bank recordings in %d banks, %d streamed lines (%s)' % (sum(len(v) for v in P.values()), len(P), len(A), 'Grand Battle Rush' if edition == 'rush' else 'Grand Battle! 3'))
    S = Sources(apf, bgm, rush_apf, rush_bgm, gb3)
    try:
        byp = {}
        for (pk, hdn), rep in sorted(P.items()): byp.setdefault(pk, []).append((hdn, rep))
        if edition == 'gb3': newpacks = {pk: _pack_job(S, pk, banks) for pk, banks in sorted(byp.items())}
        else: newpacks = _parallel(_bank_job, [(pk, banks, (apf, bgm, rush_apf, rush_bgm)) for pk, banks in sorted(byp.items())],
                                   lambda: {pk: _pack_job(S, pk, banks) for pk, banks in sorted(byp.items())})
        heavy = [(n, src) for n, src in sorted(A.items()) if split_gain(src)[1] and not src.startswith('gb3:')]
        streams = {n: S.stream_bytes(src) for n, src in sorted(A.items()) if (n, src) not in heavy}
        if heavy:
            files = {'self': bgm, 'rush': rush_bgm}
            streams.update(_parallel(_stream_job, [(nm, src, files) for nm, src in heavy], lambda: dict(_stream_job((nm, src, files)) for nm, src in heavy)))
    finally: S.close()
    with open(apf, 'r+b') as O:
        end = (O.seek(0, 2) + 2047) // 2048 * 2048
        for pk, new in sorted(newpacks.items()):
            for rec, off, size in apf_records(O, pk):
                slot = (size + 0x7ff) // 0x800 * 0x800
                if len(new) <= slot: O.seek(off); O.write(new + bytes(slot - len(new))); at = off
                else:
                    O.seek(off); O.write(bytes(slot)); at = end; O.seek(at); O.write(new); end = (at + len(new) + 2047) // 2048 * 2048
                _repoint_record(O, rec, at, len(new))
        O.truncate(max(O.seek(0, 2), end))
    rebuild_afs(bgm, out_bgm, streams)
    log('  %d banks rebuilt, %d streams replaced' % (len(newpacks), len(streams)))

_AFS = {}
def _stream_job(a):
    name, src, files = a; b, db = split_gain(src); root, _, rest = b.partition(':'); fn = rest.split('/', 1)[1].lower()
    if root not in _AFS: f = open(files[root], 'rb'); _AFS[root] = (f, afs_index(f))
    f, idx = _AFS[root]; o, n = idx[fn]; f.seek(o); data = f.read(n)
    def encode():
        pcm, rate = adx_decode(data)
        return adx_encode(_gain_rows(pcm, db), rate, data)
    return name, cached_conversion('stream', (data, db), encode)

def _pack_job(S, pk, banks):
    """one pack with its banks' recordings swapped (banks: [(.HD name, {id: source})])"""
    buf = S.pack('self', pk)
    for hdn, rep in banks:
        bdn = hdn.rsplit('.', 1)[0] + ('.BD' if hdn.endswith('.HD') else '.bd')
        nh, nb = swap_samples(S, pack_member(buf, hdn), pack_member(buf, bdn), rep)
        buf = rebuild_pack(buf, {hdn: nh, bdn: nb})
        assert pack_member(buf, hdn) == nh and pack_member(buf, bdn) == nb, pk
    return buf

_SRC = None
def _bank_job(a):
    global _SRC
    pk, banks, paths = a
    if _SRC is None: _SRC = Sources(*paths)
    return pk, _pack_job(_SRC, pk, banks)

def _parallel(fn, jobs, serial):
    """fn over jobs on the patcher's worker processes (partsbuild's count) -> dict; serial() when there is only one worker
    (encoding is pure Python: a few seconds to a minute per bank or volume-changed stream)"""
    try:
        import partsbuild
        from concurrent.futures import ProcessPoolExecutor
        n = min(partsbuild.workers_default(), len(jobs))
        if n > 1:
            with ProcessPoolExecutor(max_workers=n, initializer=partsbuild.init_path, initargs=([HERE],)) as P:
                return dict(P.map(fn, jobs))
    except ImportError: pass
    return serial()

def _repoint_record(O, rec, off, size, base=APF_BASE):
    O.seek(0); head = bytearray(O.read(0x5800)); at = head.find(bytes([0, 3, 0x12, 0]), 0x800)
    src, d = smkmodel._dir(head, at); nd = bytearray(d); struct.pack_into('>II', nd, rec, (off - base) // 0x800, size)
    smkmodel._put_dir(head, at, src, d, bytes(nd), base - at - 0x20, 0x18); O.seek(0); O.write(head)
