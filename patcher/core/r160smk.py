import os, json, hashlib, struct, zlib
import fsmlib
md5 = lambda b: hashlib.md5(b).hexdigest()
def active(PARTS): return os.path.exists(os.path.join(PARTS, 'r160smk_md5.json'))
def _g(PARTS): return json.load(open(os.path.join(PARTS, 'r160smk_md5.json')))
def _p(PARTS, n): return open(os.path.join(PARTS, n), 'rb').read()

def _put(raw, t, new, guard, what):
    raw = bytearray(raw); old = bytes(raw[t['pd']:t['pd'] + 512] + raw[t['dp']:t['dp'] + t['dlen']])
    assert md5(old) == guard, '%s is not the texture the r160 art was made from' % what
    assert len(new) == len(old); raw[t['pd']:t['pd'] + 512] = new[:512]; raw[t['dp']:t['dp'] + t['dlen']] = new[512:]
    return bytes(raw)

def icon(pk, PARTS):
    f = fsmlib.Fsm(pk); raw, _ = fsmlib.member(pk, f, 'CHAR_SEL.TPL'); t = fsmlib.tpl_parse(raw)[6]
    assert (t['w'], t['h'], t['fmt'], t['n']) == (40, 47, 9, 256)
    raw = _put(raw, t, _p(PARTS, 'smk_icon6.bin'), _g(PARTS)['icon'], 'CHAR_SEL.TPL image 6')
    out = fsmlib.fsm_build(pk, f.dir, {'CHAR_SEL.TPL': fsmlib.zmember(raw)})
    if len(out) > len(pk):
        c = zlib.compressobj(9, zlib.DEFLATED, 13, 5); z = c.compress(raw) + c.flush()
        assert zlib.decompress(z) == raw
        out = fsmlib.fsm_build(pk, f.dir, {'CHAR_SEL.TPL': fsmlib.zhdr(len(raw), len(z)) + z})
    assert fsmlib.member(out, fsmlib.Fsm(out), 'CHAR_SEL.TPL')[0] == raw
    assert len(out) <= len(pk), ('CHAR_SEL_MAIN grew', len(pk), len(out))
    print('r160: CHAR_SEL.TPL image 6 = Smoker icon with cigars (%d -> %d bytes, padded back)' % (len(pk), len(out)))
    return out + bytes(len(pk) - len(out))

def vs(vsfile, c, PARTS):
    """vsfile = ENG_SMK_<c>.PAC bytes as in its slot (vsnames layout: header 0x80, one zlib member); returns same length"""
    P = 128; rawn, compn = struct.unpack('<II', vsfile[P + 4:P + 12]); r = zlib.decompress(vsfile[P + 0x20:P + 0x20 + compn])
    t = fsmlib.tpl_parse(r)[0]; assert (t['w'], t['h'], t['fmt'], t['n']) == (296, 344, 9, 256)
    r = _put(r, t, _p(PARTS, 'smk_vs%s_t0.bin' % c.lower()), _g(PARTS)['vs' + c], 'SMK_%s.TPL image 0' % c)
    o = bytes(vsfile[:P]) + fsmlib.zmember(r); assert len(o) <= len(vsfile), ('ENG_SMK_%s no longer fits its slot' % c, len(o), len(vsfile))
    print('r160: ENG_SMK_%s VS portrait with cigars (member %d bytes in a %d-byte slot)' % (c, len(o), len(vsfile)))
    return o + bytes(len(vsfile) - len(o))
