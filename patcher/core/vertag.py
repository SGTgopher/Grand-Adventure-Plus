import os, re, json, struct
import fsmlib, smkmodel, zcodecs
HERE = os.path.dirname(os.path.abspath(__file__))
ART = json.load(open(next(p for p in (os.path.join(HERE, 'vertag_art.json'), os.path.join(HERE, 'parts', 'vertag_art.json')) if os.path.exists(p))))
ROWS = range(118, 128)
TAG_X0 = 140

def enc5a3(r, g, b, a):
    if a >= 224: return 0x8000 | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
    return ((a >> 5) << 12) | ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4)

def _px_off(w, x, y):
    """RGB5A3 4x4 tiles, row-major"""
    return ((y // 4) * (w // 4) + x // 4) * 32 + ((y % 4) * 4 + x % 4) * 2

def _logo_tpl(raw):
    for m in re.finditer(b'FileComb', raw):
        a = m.start(); n = struct.unpack('>I', raw[a + 8:a + 12])[0]; q = a + 0x20
        for _ in range(n):
            nm = raw[q:q + 0x40].split(b'\0')[0].decode(); s = struct.unpack('>I', raw[q + 0x40:q + 0x44])[0]
            if nm == 'logo.tpl2': return q + 0x60
            q += 0x60 + s
    raise KeyError('logo.tpl2')

def logo(pk, text):
    """TOP_MAIN.PAC bytes -> TOP_MAIN.PAC with `text` ('r160b', 'r160.2b') on the title logo"""
    f = fsmlib.Fsm(pk); raw, _ = fsmlib.member(pk, f, 'LOGO.GMF'); raw = bytearray(raw)
    to = _logo_tpl(raw); t = fsmlib.tpl_parse(bytes(raw[to:]))[4]; assert (t['w'], t['h'], t['fmt']) == (256, 128, 5)
    base = to + t['dp']
    for y in ROWS:
        for x in range(TAG_X0, 256): struct.pack_into('>H', raw, base + _px_off(256, x, y), 0)
    struct.pack_into('>II', raw, to + t['ih'] + 0x0c, 0, 0)
    for x, y, r, g, b, a in ART['logo'][text]:
        assert y in ROWS; struct.pack_into('>H', raw, base + _px_off(256, x, y), enc5a3(r, g, b, a))
    z = zcodecs.ld12(bytes(raw))
    return fsmlib.fsm_build(pk, f.dir, {'LOGO.GMF': fsmlib.zhdr(len(raw), len(z)) + z})

def apply_apf(path, text, log=print):
    """retag TOP_MAIN.PAC inside an oga2.apf in place (its own slot only)"""
    with open(path, 'r+b') as O:
        off, sz = smkmodel.locate(O, 'TOP_MAIN.PAC'); O.seek(off); pk = O.read(sz)
        new = logo(pk, text); new += bytes(-len(new) % 32); slot = (sz + 0x7ff) // 0x800 * 0x800
        if len(new) > slot: raise ValueError('TOP_MAIN.PAC with the version tag (%d bytes) does not fit its slot (%d)' % (len(new), slot))
        O.seek(off); O.write(new + bytes(slot - len(new)))
        if len(new) != sz: smkmodel.repoint(O, 'TOP_MAIN.PAC', off, len(new))
    log('  title logo version: %s (TOP_MAIN.PAC %d -> %d bytes, own slot %d)' % (text, sz, len(new), slot))

def banner(b, text):
    """opening.bnr bytes (image already the GA+ banner) -> with `text` ('160b', '160.2b') on the image and in the long name"""
    b = bytearray(b)
    for x, y, r, g, bl, a in ART['banner'][text]: struct.pack_into('>H', b, 0x20 + _px_off(96, x, y), enc5a3(r, g, bl, a))
    name = b[0x1860:0x18a0].split(b'\0')[0] + b' ' + text.encode(); assert len(name) < 64
    b[0x1860:0x18a0] = name + bytes(64 - len(name)); return bytes(b)
