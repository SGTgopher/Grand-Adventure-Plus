import base64, json, os, struct, zlib
import fsmlib, sfxposters, smkmodel
from stagesel import _Dol, _hl
from widescreen import A2

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = 66
FIRST_FRAME = 46 + STOCK
LABELS = 6
ON, COINS, NO_BUFFS, OFF = range(4)
PAGE_2 = [30, 31, 28, 29, 26, 27, 32, 33, 34, 35, 36, 37, 23, 25]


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

BLK = {0: (8, 8, 4), 1: (8, 4, 8), 2: (8, 4, 8), 3: (4, 4, 16), 4: (4, 4, 16), 5: (4, 4, 16), 6: (4, 4, 32), 8: (8, 8, 4),
       9: (8, 4, 8), 14: (8, 8, 4)}
def data_size(fmt, w, h):
    bw, bh, bpp = BLK[fmt]
    return ((w + bw - 1) // bw * bw) * ((h + bh - 1) // bh * bh) * bpp // 8
def tpl_read(raw):
    n, to = struct.unpack('>II', raw[4:12]); out = []
    for i in range(n):
        ih, ph = struct.unpack('>II', raw[to + 8 * i:to + 8 * i + 8])
        hdr = bytes(raw[ih:ih + 0x24]); h, w, fmt, dp = struct.unpack('>HHII', hdr[:12])
        im = dict(w=w, h=h, fmt=fmt, hdr=hdr, data=bytes(raw[dp:dp + data_size(fmt, w, h)]), pal=None)
        if ph:
            ph_ = bytes(raw[ph:ph + 12]); pn, _, pf, pd = struct.unpack('>HHII', ph_)
            im['pal'] = dict(n=pn, fmt=pf, hdr=ph_, data=bytes(raw[pd:pd + 2 * pn]))
        out.append(im)
    return out
def tpl_write(images):
    n = len(images); out = bytearray(struct.pack('>III', 0x0020AF30, n, 12))
    table = len(out); out += bytes(8 * n)
    hdrs = []
    for im in images:
        ph = len(out) if im['pal'] else 0
        if im['pal']: out += bytes(12)
        ih = len(out); out += bytes(0x24); hdrs.append((ih, ph))
    for i, im in enumerate(images):
        ih, ph = hdrs[i]; struct.pack_into('>II', out, table + 8 * i, ih, ph)
        if im['pal']:
            out += bytes(-len(out) % 32); pd = len(out); out += im['pal']['data']
            p = bytearray(im['pal']['hdr']); struct.pack_into('>HHII', p, 0, im['pal']['n'], 0, im['pal']['fmt'], pd); out[ph:ph + 12] = p
        out += bytes(-len(out) % 64); dp = len(out); out += im['data']
        h = bytearray(im['hdr']); struct.pack_into('>HHII', h, 0, im['h'], im['w'], im['fmt'], dp); out[ih:ih + 0x24] = h
    out += bytes(-len(out) % 32)
    return bytes(out)


def guard_character_cancel(D):
    start = 0x801b4330
    assert D.u32(start) == 0x808600f4
    assert D.u32(0x801b4348) == D.u32(0x801b4368) == 0x80030018
    assert D.u32(0x801b43a4) == 0x80030004
    A = A2(start)
    A.lwz(4, 0xf4, 6)
    A.cmpwi(4, 0)
    A.beq('CHECK_OWNER')
    A.lwz(3, 0x14, 4)
    A.cmpwi(3, 0)
    A.beq('CHECK_OWNER')
    A.lwz(0, 0x18, 3)
    A.cmpwi(0, 7)
    A.beq(0x801b4b90)
    A.cmpwi(0, 6)
    A.beq(0x801b4b90)
    A.lab('CHECK_OWNER')
    A.lwz(0, 0x2c, 31)
    A.cmpwi(0, 0)
    A.bne(0x801b441c)
    A.cmpwi(4, 0)
    A.beq('CANCEL')
    A.cmpwi(3, 0)
    A.beq('CANCEL')
    A.lwz(0, 4, 3)
    A.cmpwi(0, 0)
    A.bne(0x801b441c)
    A.lab('CANCEL')
    A.lwz(0, 0xe0, 6)
    A.cmpwi(0, 1)
    A.bne(0x801b43b0)
    A.li(0, 0)
    A.stw(0, 0xe8, 6)
    assert A.pc() <= 0x801b43b0
    while A.pc() < 0x801b43b0:
        A.raw(0x60000000)
    for i, word in enumerate(A.done()):
        D.put(start + 4 * i, word)


def install(A, D, go, page):
    def hook(site, expected, name, link=0):
        assert D.u32(site) == expected, hex(site)
        A.lab(name)
        go(site, name, link)

    def get_mode(reg):
        A.la(reg, 'ITEM_MODE')
        A.lwz(reg, 0, reg)

    def load_address(reg, address):
        A.lis(reg, (address + 0x8000) >> 16)
        A.addi(reg, reg, address & 0xffff)

    A.lab('ITEM_MODE')
    A.raw(ON)
    A.lab('ITEM_HELD')
    A.raw(0)
    A.lab('ITEM_POS')
    for value in (.64, .052, .76, .875, .851, .58):
        A.raw(struct.unpack('>I', struct.pack('>f', value))[0])

    hook(0x801c9760, 0x54c003df, 'ITEM_INPUT')
    A.or_(11, 28, 29)
    A.andis_(11, 11, 8)
    A.la(12, 'ITEM_HELD')
    A.lwz(0, 0, 12)
    A.stw(11, 0, 12)
    A.andc(11, 11, 0)
    A.cmpwi(11, 0)
    A.beq('ITEM_RESUME')
    A.la(12, 'ITEM_MODE')
    A.lwz(11, 0, 12)
    A.addi(11, 11, 1)
    A.andi_(11, 11, 3)
    A.stw(11, 0, 12)
    A.stwu(1, -32, 1)
    for reg in (4, 6, 7):
        A.stw(reg, reg * 4, 1)
    A.li(3, 0)
    A.li(4, 2)
    A.bl(0x80231a20)
    for reg in (4, 6, 7):
        A.lwz(reg, reg * 4, 1)
    A.addi(1, 1, 32)
    A.lab('ITEM_RESUME')
    A.raw(0x54c003df)
    A.b(0x801c9764)

    A.lab('ITEM_DRAW')
    A.lwz(3, 20, 3)
    A.lwz(0, 8, 3)
    A.cmpwi(0, 0)
    A.beqlr()
    A.lwz(0, 4, 3)
    A.cmpwi(0, 0)
    A.bnelr()
    A.lwz(0, 0, 3)
    A.cmpwi(0, 0)
    A.bnelr()
    A.addi(3, 3, 116 + 10 * 180)
    A.stwu(1, -224, 1)
    A.mflr()
    A.stw(0, 228, 1)
    A.addi(4, 1, 16)
    A.li(0, 45)
    A.mtctr(0)
    A.lab('ITEM_COPY')
    A.lwz(0, 0, 3)
    A.stw(0, 0, 4)
    A.addi(3, 3, 4)
    A.addi(4, 4, 4)
    A.bdnz('ITEM_COPY')
    A.lis(0, 1)
    A.ori(0, 0, 0x860)
    A.stw(0, 16, 1)
    A.li(0, -1)
    A.stw(0, 68, 1)
    A.li(0, 1)
    A.stw(0, 40, 1)
    for index in range(2):
        if index == 0:
            get_mode(4)
        else:
            load_address(4, page)
            A.lwz(4, 0, 4)
        A.addi(4, 4, FIRST_FRAME + index * 4)
        A.stw(4, 32, 1)
        A.la(12, 'ITEM_POS')
        for field, offset in enumerate((72, 76, 104)):
            A.lwz(0, 12 * index + field * 4, 12)
            A.stw(0, 16 + offset, 1)
        A.addi(3, 1, 16)
        A.bl(0x801c5ce4)
    A.lwz(0, 228, 1)
    A.mtlr()
    A.addi(1, 1, 224)
    A.blr()

    hook(0x801ca948, 0x4808e149, 'ITEM_REGISTER', 1)
    A.stwu(1, -32, 1)
    A.mflr()
    A.stw(0, 36, 1)
    A.bl(0x80258a90)
    A.stw(3, 8, 1)
    A.mr(3, 31)
    A.la(4, 'ITEM_DRAW')
    A.li(5, 40)
    A.bl(0x80258a90)
    A.lwz(3, 8, 1)
    A.lwz(0, 36, 1)
    A.mtlr()
    A.addi(1, 1, 32)
    A.blr()

    setup = 0x801ae368
    branch = D.u32(setup)
    assert branch >> 26 == 18 and branch & 3 == 1
    hook(setup, branch, 'ITEM_RESET', 1)
    A.la(12, 'ITEM_MODE')
    A.li(0, ON)
    A.stw(0, 0, 12)
    A.stw(0, 4, 12)
    A.b(setup + ((branch & 0x3fffffc) ^ 0x2000000) - 0x2000000)

    for site, expected, name in ((0x800bd348, 0x9421ffc0, 'ITEM_PLACES'),
                                 (0x800d34e4, 0x9421fa60, 'ITEM_BARRELS')):
        hook(site, expected, name)
        get_mode(12)
        A.cmpwi(12, OFF)
        A.beqlr()
        A.raw(expected)
        A.b(site + 4)

    hook(0x800c5f54, 0x2c1a1007, 'ITEM_BREAK')
    get_mode(12)
    A.cmpwi(12, OFF)
    A.beq('ITEM_EMPTY')
    A.cmpwi(12, COINS)
    A.bne('ITEM_NORMAL')
    A.ori(31, 31, 2)
    A.b(0x800c61e0)
    A.lab('ITEM_NORMAL')
    A.raw(0x2c1a1007)
    A.b(0x800c5f58)
    hook(0x800c6220, 0x2c1a1007, 'ITEM_AFTER_COINS')
    get_mode(12)
    A.cmpwi(12, COINS)
    A.bne('ITEM_NEXT')
    A.lab('ITEM_EMPTY')
    A.li(3, 0)
    A.b(0x800c63a0)
    A.lab('ITEM_NEXT')
    A.raw(0x2c1a1007)
    A.b(0x800c6224)

    hook(0x800c6134, 0x57e007ff, 'ITEM_PRIZE')
    get_mode(12)
    A.cmpwi(12, NO_BUFFS)
    A.bne('ITEM_PRIZE_NORMAL')
    A.cmplwi(25, 0xffff)
    A.beq('ITEM_EMPTY_PRIZE')
    A.lab('ITEM_PRIZE_NORMAL')
    A.raw(0x57e007ff)
    A.b(0x800c6138)
    A.lab('ITEM_EMPTY_PRIZE')
    A.b(0x800c61e0)

    hook(0x800c6760, 0x3b64ffff, 'ITEM_SINGLE')
    A.raw(0x3b64ffff)
    get_mode(12)
    A.cmpwi(12, NO_BUFFS)
    A.beq('ITEM_WEIGHTED')
    A.cmpwi(24, 1)
    A.b(0x800c6764)
    A.lab('ITEM_WEIGHTED')
    A.b(0x800c6784)
    hook(0x800c67bc, 0x3803effb, 'ITEM_WEIGHT')
    get_mode(12)
    A.cmpwi(12, NO_BUFFS)
    A.bne('ITEM_KEEP')
    A.addi(0, 3, -0x1016)
    A.cmplwi(0, 2)
    A.ble('ITEM_SKIP')
    A.lab('ITEM_KEEP')
    A.raw(0x3803effb)
    A.b(0x800c67c0)
    A.lab('ITEM_SKIP')
    A.li(0, 0)
    A.stw(0, 0, 30)
    A.b(0x800c68a4)

    hook(0x800d1fc4, 0x801e0004, 'ITEM_CREATE')
    get_mode(12)
    A.cmpwi(12, ON)
    A.beq('ITEM_ALLOW')
    A.lwz(11, 0, 30)
    A.addi(0, 11, -0x1016)
    A.cmplwi(0, 2)
    A.ble('ITEM_DENY')
    A.cmpwi(12, NO_BUFFS)
    A.beq('ITEM_ALLOW')
    A.cmpwi(11, 0x1011)
    A.bne('ITEM_CONTAINERS')
    A.bl(0x8005a67c)
    A.addi(0, 3, -10)
    A.cmplwi(0, 1)
    A.ble('ITEM_DENY')
    A.b('ITEM_ALLOW')
    A.lab('ITEM_CONTAINERS')
    A.cmpwi(12, OFF)
    A.bne('ITEM_ALLOW')
    for item in (0x1000, 0x1007, 0x101a, 0x102a, 0x102b):
        A.cmpwi(11, item)
        A.beq('ITEM_DENY')
    A.lab('ITEM_ALLOW')
    A.raw(0x801e0004)
    A.b(0x800d1fc8)
    A.lab('ITEM_DENY')
    A.li(3, 0)
    A.b(0x800d2b10)

    for site, expected, end, name in (
        (0x800d69fc, 0xc0229824, 0x800d6a08, 'ITEM_DROP_END'),
        (0x800f1c78, 0x7c7b1b78, 0x800f1c98, 'ITEM_THROW_END'),
    ):
        hook(site, expected, name)
        A.cmpwi(3, 0)
        A.bne(name + '_RESUME')
        A.b(end)
        A.lab(name + '_RESUME')
        A.raw(expected)
        A.b(site + 4)


def code(d):
    """main.dol with the hooks; d = bytearray"""
    D = _Dol(d)
    guard_character_cancel(D)
    off, addr, sz = D.hdr()
    want = struct.pack('>14I', *PAGE_2)
    k = d.find(want)
    assert k > 0 and d.find(want, k + 1) < 0, 'stagemenu: page 2 list'
    i = next(i for i in range(18) if sz[i] and off[i] <= k < off[i] + sz[i])
    page = addr[i] + k - off[i] - 4
    lw, aw = D.u32(0x801f57f0), D.u32(0x801f57f4)
    assert lw >> 16 == 0x3c60 and aw >> 16 == 0x3863, 'stagemenu: OSInit arena code differs'
    arena = ((lw & 0xffff) << 16) + (aw & 0xffff) - (0x10000 if aw & 0x8000 else 0)
    i = max((i for i in range(18) if sz[i]), key=lambda i: addr[i])
    end = addr[i] + sz[i]
    assert end <= arena < end + 64 and max(off[j] + sz[j] for j in range(18)) == off[i] + sz[i], 'stagemenu: last section'
    base = arena + 31 & ~31
    A, patches = A2(base), []

    def go(site, name, link=0):
        patches.append((site, 0x48000000 | (A.L[name] - site & 0x3fffffc) | link))

    install(A, D, go, page)
    blob = b''.join(struct.pack('>I', w & 0xffffffff) for w in A.done())
    blob += bytes(-len(blob) % 32)
    for site, word in patches: D.put(site, word)
    del d[off[i] + sz[i]:]
    d += bytes(base - end) + blob
    sz[i] = base + len(blob) - addr[i]
    d[144:216] = struct.pack('>18I', *sz)
    h, l = _hl(base + len(blob))
    for a, b in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)):
        D.put(a, 0x3c600000 | h)
        D.put(b, 0x38630000 | l)
    print('stagemenu: item setting, page number, Arena cursor at %08x (+%d bytes, section %d), %d patches, arena %08x' % (base, len(blob), i, len(patches), base + len(blob)))
    return d


def art(apf):
    with open(os.path.join(HERE, 'stage_labels.json'), encoding='utf-8') as f: labels = json.load(f)
    assert len(labels) == LABELS
    with open(apf, 'r+b') as f:
        o, z = smkmodel.locate(f, 'STAGE_SEL_MAIN.PAC')
        f.seek(o)
        pack = f.read(z)
        c = tpl_read(small_member(pack, 'C16.TPL'))
        assert len(c) == STOCK, 'stagemenu: C16.TPL has %d images' % len(c)
        for x in labels:
            pal = base64.b64decode(x['pal'])
            c.append(dict(w=x['w'], h=x['h'], fmt=9, hdr=c[60]['hdr'], data=base64.b64decode(x['data']), pal=dict(n=len(pal) // 2, fmt=2, hdr=c[60]['pal']['hdr'], data=pal)))
        t = tpl_write(c)
        pack = small_replace(pack, 'C16.TPL', t)
        assert small_member(pack, 'C16.TPL') == t
        f.seek(0, 2)
        end = smkmodel.put(f, 'STAGE_SEL_MAIN.PAC', pack, f.tell() + 2047 & ~2047)
        f.seek(0, 2)
        f.write(bytes(max(0, end - f.tell())))
    print('stagemenu: %d labels, stage select pack %d bytes' % (LABELS, len(pack)))


def apply(apf, d):
    art(apf)
    return code(d)
