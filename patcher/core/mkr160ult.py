import sys, os, struct, re, json, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path[:0] = [HERE, SRC, os.path.join(SRC, 'dev', 'costumes'), os.path.join(SRC, 'dev', 'costumes', 'portraits')]
from esoget import *
from esd2 import split, EN_SZ
import ultconv, msd, fsmpack, gafmerge, gaf_transplant as GT
from mkult import readback
md5 = lambda b: hashlib.md5(b).hexdigest()
U = lambda b, o=0: struct.unpack('>I', b[o:o + 4])[0]
NEW = (11, 12)
COPY_OF = {11: 9, 12: 10}
NEWNAME = {11: 'e212', 12: 'e213'}
COSTUME5 = 0x10

def mems(apf, name):
    pk = getpack(apf, 'ESOTERIC', name); d, at = pack_dir(pk); le = is_le(pk)
    return pk, collections.OrderedDict((r['name'], member_bytes(pk, r)) for r in records(d, le))

def esd_edit(e):
    h, t, end = split(e, 0); assert end == len(e)
    rows = [[t[i][k:k + EN_SZ[i]] for k in range(0, len(t[i]), EN_SZ[i])] for i in range(20)]
    sh = [(U(r), r[4:36].split(b'\0')[0].decode(), U(r, 36)) for r in rows[0]]
    assert [s[1] for s in sh[8:11]] == ['luf_e207', 'luf_e208', 'luf_e209'] and all(s[2] == 4 for s in sh[8:11]), sh
    assert [s[1] for s in sh[6:8]] == ['luf_e206', 'luf_e206'], sh
    t10 = {U(r): U(r, 4) for r in rows[10]}; assert t10 == {8: 0x1d, 9: 2, 10: 2}, t10
    t11 = {U(r): U(r, 4) for r in rows[11]}; assert t11 == {9: 0, 10: 1}, t11
    out = [[] for _ in range(20)]
    for i in range(20):
        for r in rows[i]:
            s = U(r); assert s < len(sh), (i, s)
            ns = s + 2 if s >= 11 else s
            r = struct.pack('>I', ns) + r[4:]
            if i == 10 and s == 8: r = r[:4] + struct.pack('>I', 0x1d & ~COSTUME5)
            out[i].append(r)
            for n in NEW:
                if s == COPY_OF[n]:
                    c = struct.pack('>I', n) + r[4:]
                    if i == 0: c = c[:4] + ('luf_' + NEWNAME[n]).encode().ljust(32, b'\0') + c[36:]
                    if i == 10: c = c[:4] + struct.pack('>I', COSTUME5)
                    out[i].append(c)
    for s, nm in ((6, 'luf_o_mie_e206'), (7, 'luf_o_mie_e206'), (11, 'luf_o_mie_e212'), (12, 'luf_o_mie_e213')):
        out[1].append(struct.pack('>I', s) + nm.encode().ljust(32, b'\0') + bytes(4))
    for i in range(20): out[i].sort(key=lambda r: U(r))
    assert [U(r) for r in out[0]] == list(range(len(sh) + 2))
    new = struct.pack('>20I', *[len(x) for x in out]) + b''.join(b''.join(x) for x in out)
    h2, t2, end2 = split(new, 0); assert end2 == len(new)
    return new

def tails(m, old, new):
    h, t = msd.parse(m, 0)
    for rs in t:
        for r in rs:
            if r['tail']:
                n = (len(r['tail']) - 4) // 44; tl = bytearray(r['tail'])
                for k in range(n):
                    f = 4 + 44 * k + 4; assert re.fullmatch(rb'e2[0-9a-f]{2}', bytes(tl[f:f + 4])) and tl[f + 4] == 0, bytes(tl[f:f + 8])
                    if old is None or bytes(tl[f:f + 4]) == old: tl[f:f + 4] = new
                r['tail'] = bytes(tl)
    return msd.build(h, t)

def afro_msd(en_msd, jp207, drop, shot):
    """EN e208/e209 with actor `drop` (luf_hat / luf_khat) replaced by JP e207's converted luf_afuro actor; tails -> shot"""
    jc = ultconv.conv_msd(jp207, collections.Counter())
    jh, jt = msd.parse(jc, 0); af = [r for r in jt[1] if r['fix'][4:].split(b'\0')[0] == b'luf_afuro' or b'luf_afuro\0' in r['fix']]
    assert len(af) == 1, [r['fix'][:40] for r in jt[1]]
    h, t = msd.parse(en_msd, 0); k = [i for i, r in enumerate(t[1]) if (drop + '\0').encode() in r['fix']]; assert len(k) == 1, drop
    t[1][k[0]] = af[0]
    return tails(msd.build(h, t), None, shot.encode())

def rename(g, old, new):
    assert len(old) == len(new) and g.count(old) >= 1; return g.replace(old, new)

def add_slots(dst, jobs):
    """jobs: [(src GAF, src slot, dst slot, name)] -> dst with those slots filled (all source tracks kept)"""
    keep = set(GT.node_names(dst))
    for src, ss, ds, nm in jobs: keep |= {GT.track_name(r) for r in GT.tracks(src, ss)}
    for src, ss, ds, nm in jobs: assert GT.entry(dst, ds)[2] == 0, ('slot in use', ds, nm)
    g, rep = GT.transplant_many(dst, jobs, keep=keep, ptrs=True)
    for (src, ss, ds, nm), r in zip(jobs, rep): assert not r['dropped'] and r['tracks'] == GT.entry(src, ss)[2], (nm, r)
    GT.verify_untouched(dst, g, {ds for _, _, ds, _ in jobs})
    return g

def build_base(en_name, jp_name):
    pk, E = mems(EN, en_name); _, J = mems(JP, jp_name)
    out = collections.OrderedDict(E)
    out['LUF_EDITSCENE.ESD'] = esd_edit(E['LUF_EDITSCENE.ESD'])
    out['LUF_E212.MSD'] = afro_msd(E['LUF_E208.MSD'], J['LUF_E207.MSD'], 'luf_hat', 'e212')
    out['LUF_E213.MSD'] = afro_msd(E['LUF_E209.MSD'], J['LUF_E207.MSD'], 'luf_khat', 'e213')
    out['LUF_O_MIE_E206.MSD'] = ultconv.conv_msd(J['LUF_O_MIE_E206.MSD'], collections.Counter())
    for n in ('e212', 'e213'):
        out['LUF_O_MIE_%s.MSD' % n.upper()] = tails(ultconv.conv_msd(J['LUF_O_MIE_E207.MSD'], collections.Counter()), b'e207', n.encode())
    out['LUF_E212.CFD'] = E['LUF_E208.CFD']; out['LUF_E213.CFD'] = E['LUF_E209.CFD']
    out['LUF_O_MIE_E206.CFD'] = J['LUF_O_MIE_E206.CFD']; out['LUF_O_MIE_E212.CFD'] = out['LUF_O_MIE_E213.CFD'] = J['LUF_O_MIE_E207.CFD']
    j207 = J['LUF_E207.GAF']
    out['LUF.GAF'] = add_slots(E['LUF.GAF'], [(j207, 0, 0x12, 'luf_e212'), (j207, 0, 0x13, 'luf_e213')])
    out['LUF_HAIR.GAF'] = add_slots(E['LUF_HAIR.GAF'], [(E['LUF_HAIR.GAF'], 8, 0x12, 'luf_hair_e212'), (E['LUF_HAIR.GAF'], 9, 0x13, 'luf_hair_e213')])
    out['LUF_O_SPOT.GAF'] = add_slots(E['LUF_O_SPOT.GAF'], [(E['LUF_O_SPOT.GAF'], 8, 0x12, 'luf_o_spot_e212'), (E['LUF_O_SPOT.GAF'], 9, 0x13, 'luf_o_spot_e213')])
    af = J['LUF_AFURO_E207.GAF']
    out['LUF_AFURO.GAF'] = gafmerge.merge({0x12: rename(af, b'luf_afuro_e207', b'luf_afuro_e212'), 0x13: rename(af, b'luf_afuro_e207', b'luf_afuro_e213')})
    mi = J['LUF_O_MIE_E207.GAF']
    out['LUF_O_MIE.GAF'] = gafmerge.merge({0x06: J['LUF_O_MIE_E206.GAF'], 0x12: rename(mi, b'luf_o_mie_e207', b'luf_o_mie_e212'),
                                           0x13: rename(mi, b'luf_o_mie_e207', b'luf_o_mie_e213')})
    for n, raw in out.items():
        if n.endswith('.MSD'): msd.parse(raw, 0)
    return pk, out, J

def pack(members):
    files = [(n,) + ultconv.HANDLER[n.split('.')[-1]] + (raw,) for n, raw in members.items()]
    built = fsmpack.build(files); assert readback(built) == dict(members), 'read-back mismatch'
    return built

def keys(members):
    return sum(len(c) // 24 for n, raw in members.items() if n.endswith('.MSD') for rs in msd.parse(raw, 0)[1] for r in rs for c in r['curves'])

if __name__ == '__main__':
    parts = sys.argv[1]; guard = {}; pmd5 = {}
    for en, jp in (('LUFA', 'LUFA'), ('LUFW', 'LUFF')):
        stock, base, J = build_base(en + '.PAC', jp + '.PAC')
        b = pack(base); open(os.path.join(parts, 'ult5p_%s.pac' % en.lower()), 'wb').write(b); guard[en + '.PAC'] = md5(stock)
        print('%s.PAC: %d -> %d bytes, %d members, MSD keys %d' % (en, len(stock), len(b), len(base), keys(base)))
        _, J5 = mems(JP, jp + '_5P.PAC'); mie = J['LUF_O_MIE.GMF']
        p5 = open(os.path.join(parts, 'props5p_%s_5p.pac' % en.lower()), 'rb').read(); d5, _ = pack_dir(p5)
        clear = [member_bytes(p5, r) for r in records(d5, False) if r['name'] == 'LUF_O_KIE.GMF'][0]
        assert clear != mems(EN, en + '_5P.PAC')[1]['LUF_O_KIE.GMF'], 'r119 KIE is not the transparent one'
        for c in range(1, 6):
            nm = '%s_%dP.PAC' % (en, c)
            if c == 5:
                prev = open(os.path.join(parts, 'props5p_%s' % nm.lower()), 'rb').read(); d, at = pack_dir(prev)
                m = collections.OrderedDict((r['name'], member_bytes(prev, r)) for r in records(d, False))
                m['LUF_O_MIE.GMF'] = mie; m['LUF_AFURO.GMF'] = J5['LUF_AFURO.GMF']; m['LUF_HAIR.GMF'] = J5['LUF_HAIR.GMF']
                pmd5[nm] = md5(prev + bytes(-len(prev) % 32))
            else:
                st, m = mems(EN, nm); m['LUF_O_MIE.GMF'] = clear; guard[nm] = md5(st)
            b = pack(m); open(os.path.join(parts, 'ult5p_%s' % nm.lower()), 'wb').write(b)
            print('%-12s %d members -> %d bytes%s' % (nm, len(m), len(b), ' (real kana, afro, hair)' if c == 5 else ' (kana transparent)'))
    json.dump(dict(stock=guard, part=pmd5), open(os.path.join(parts, 'r160ult_md5.json'), 'w'), indent=1)
    print('guards', json.dumps(dict(stock=guard, part=pmd5)))
