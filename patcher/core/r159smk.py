import os, json, hashlib
import fsmlib, smkmodel
md5 = lambda b: hashlib.md5(b).hexdigest()
def _p(PARTS, n): return open(os.path.join(PARTS, n), 'rb').read()
def _g(PARTS): return json.load(open(os.path.join(PARTS, 'r159_stock_md5.json')))
def active(PARTS): return os.path.exists(os.path.join(PARTS, 'r159_stock_md5.json'))

def cos(pk, PARTS):
    """patch image 6 of the rebuilt CHAR_SEL_COS_DEF pack; padded back to the unpatched length so nothing after it moves"""
    f = fsmlib.Fsm(pk); raw, _ = fsmlib.member(pk, f, 'CHAR_SEL_COS_DEF.TPL'); t = fsmlib.tpl_parse(raw)[6]
    assert (t['w'], t['h'], t['fmt'], t['n']) == (256, 417, 9, 256)
    old = raw[t['pd']:t['pd'] + 512] + raw[t['dp']:t['dp'] + t['dlen']]
    assert md5(old) == _g(PARTS)['COS_DEF_6'], 'CHAR_SEL_COS_DEF image 6 is not the stock one'
    new = _p(PARTS, 'smk_cos6.bin'); assert len(new) == len(old)
    raw = bytearray(raw); raw[t['pd']:t['pd'] + 512] = new[:512]; raw[t['dp']:t['dp'] + t['dlen']] = new[512:]
    out = fsmlib.fsm_build(pk, f.dir, {'CHAR_SEL_COS_DEF.TPL': fsmlib.zmember(bytes(raw))})
    assert fsmlib.member(out, fsmlib.Fsm(out), 'CHAR_SEL_COS_DEF.TPL')[0] == bytes(raw)
    if len(out) < len(pk): out += bytes(len(pk) - len(out))
    print('r159: CHAR_SEL_COS_DEF image 6 = Smoker with cigars (%d -> %d bytes)' % (len(pk), len(out)))
    return out

def hud(pk, c, PARTS):
    """replace the two health-bar TPLs of SMK_<c>_A.PAC (c = '1P' / '2P'); LZ members, fast parse (as built in the test copy)"""
    g = _g(PARTS)
    for sd in ('FL', 'FR'):
        n = 'CMN_SMK_%s_%s.TPL' % (c, sd); assert md5(smkmodel.member(pk, n)) == g[n], 'stock %s differs' % n
        pk = smkmodel.replace_grow(pk, n, _p(PARTS, 'hud_smk_%s_%s.tpl' % (c.lower(), sd.lower())), fast=True)
    print('r159: SMK_%s_A health-bar icons = cigar portrait' % c)
    return pk

def charsel(O, PARTS, nxt):
    o, s = smkmodel.locate(O, 'CHAR_SEL_SMK.PAC'); O.seek(o); assert md5(O.read(s)) == _g(PARTS)['CHAR_SEL_SMK.PAC'], 'stock CHAR_SEL_SMK.PAC differs'
    end = nxt; nxt = smkmodel.put(O, 'CHAR_SEL_SMK.PAC', _p(PARTS, 'smk_char_sel.pac'), nxt)
    print('r159: CHAR_SEL_SMK.PAC cigar portraits %s' % ('in place' if nxt == end else 'appended'))
    return nxt
