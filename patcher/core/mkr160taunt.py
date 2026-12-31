import sys, os, json, hashlib, struct
SRC = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, SRC); sys.path.insert(0, os.path.join(SRC, 'dev', 'ult')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smkmodel, gaf_transplant as GT, apfdir, esopack, esoget

APF = {'EN': esopack.EN, 'JP': esopack.JP}
_D = {}
def raw(lab, name):
    if lab not in _D: _D[lab] = (apfdir.load_dir(APF[lab]), apfdir.BASE)
    d, base = _D[lab]; i = d.find(name.encode() + b'\0'); assert i > 0, name
    sec, sz = struct.unpack('>II', d[i - 8:i]); f = open(APF[lab], 'rb'); f.seek(base + sec * 0x800); return f.read(sz)
def jp_member(pack, name):
    pk = raw('JP', pack); dd, at = esopack.pack_dir(pk)
    for r in esopack.records(dd, esopack.is_le(pk)):
        if r['name'] == name: return esoget.member_bytes(pk, r)
    raise KeyError(name)
def slot_name(g, s):
    A = GT.entry(g, s)[0]; return g[A:g.index(b'\0', A)].decode()

def verify(g, src):
    """track by track in order (two face-shape tracks share a node name): same header, frames, value/tangent bytes, shape link
    to the copy of the same track, same shape-target string"""
    A, B = GT.tracks(g, TAUNT), GT.tracks(src, TAUNT); assert len(A) == len(B)
    bg, bs = GT.entry(g, TAUNT)[1], GT.entry(src, TAUNT)[1]
    for r, q in zip(A, B):
        assert r[0:4] == q[0:4] and r[8:0x20] == q[8:0x20] and r[0x24:0x64] == q[0x24:0x64] and r[0x68:] == q[0x68:]
        p, pq = struct.unpack('>I', r[0x20:0x24])[0], struct.unpack('>I', q[0x20:0x24])[0]
        assert (p == 0) == (pq == 0) and (not p or (p - bg) == (pq - bs))
        p, pq = struct.unpack('>I', r[0x64:0x68])[0], struct.unpack('>I', q[0x64:0x68])[0]
        assert (p == 0) == (pq == 0) and (not p or g[p:g.index(b'\0', p)] == src[pq:src.index(b'\0', pq)])
        kp, kc = struct.unpack('>IH', r[4:10]); kq = struct.unpack('>I', q[4:8])[0]
        for k in range(kc):
            a = struct.unpack('>fII', g[kp + 12 * k:kp + 12 * k + 12]); b = struct.unpack('>fII', src[kq + 12 * k:kq + 12 * k + 12])
            assert a[0] == b[0] and (a[1] == 0) == (b[1] == 0) and (a[2] == 0) == (b[2] == 0)
            if b[1]: assert g[a[1]:a[1] + 12] == src[b[1]:b[1] + 12]
            if b[2]: assert g[a[2]:a[2] + 12] == src[b[2]:b[2] + 12]

TAUNT = 3
AP_SIZE = [0x20, 0x10, 0x10, 0x10, 0x30, 0x0c, 0x0c, 0x20, 0x20, 0x20, 0x10, 0x20]
COSTUME5 = 4
def ap_action(a, aid):
    n = struct.unpack('>I', a[4:8])[0]; H = 16 + 16 * n
    ids = [a[17 + 16 * i] for i in range(n)]; ent = [struct.unpack('>I', a[28 + 16 * i:32 + 16 * i])[0] for i in range(n)]
    i = ids.index(aid); E0 = ent[i]; w = list(struct.unpack('>22I', a[H + E0:H + E0 + 88]))
    return H, E0, w, ent
def ap_branch(a, aid, k):
    H, E0, w, ent = ap_action(a, aid); p = H + w[2 + k]; out = []
    for _ in range(w[12 + k]): out.append((p, a[p:p + AP_SIZE[a[p]]])); p += AP_SIZE[a[p]]
    return out
def drop_costume5_check(a):
    """EN routes costume 5 (index 4) to a branch of its own (Usopp: goggles via slot 4, Sanji: the jacket timing); JP plays slot 3
    straight away. The check's costume becomes 0xffffffff (never matches), so costume 5 falls through to branch 0's own slot-3 record."""
    a = bytearray(a); hit = [p for p, r in ap_branch(bytes(a), 0x2b, 0) if r[:2] == b'\x07\x21' and r[0x10:0x14] == struct.pack('>I', COSTUME5)]
    assert len(hit) == 1, hit
    struct.pack_into('>I', a, hit[0] + 0x10, 0xffffffff)
    assert any(r[:4] == bytes.fromhex('00010301') for p, r in ap_branch(bytes(a), 0x2b, 0))
    return bytes(a)
JP_LUF_PARAM_ROWS = range(55, 61)
def luf_afro(a, prm, jp_a, jp_prm):
    """Luffy costume 5: JP's taunt branch 3 (taken for costume index 4: slot 3 = luf_0020_5p, his line = voice cues 0x03 / 0x26 - the
    same cue numbers in our r157 bank - and six hits) becomes EN branch 6; branch 0's costume check (EN: costume 2 -> branch 3) is
    pointed at it for costume 5. The six hits' PARAM rows are appended (EN has rows 0..58, JP 0..60; rows 55..60 -> 59..64)."""
    jb = [r for p, r in ap_branch(jp_a, 0x28, 3)]; assert len(jb) == 25 and jb[0][:4] == bytes.fromhex('00010301')
    jchk = [r for p, r in ap_branch(jp_a, 0x28, 0) if r[:2] == b'\x07\x21']
    assert len(jchk) == 1 and jchk[0][2] == 3 and jchk[0][0x10:0x14] == struct.pack('>I', COSTUME5)
    assert len(prm) == 59 * 80 and len(jp_prm) == 61 * 80
    base = len(prm) // 80; rowmap = {j: base + k for k, j in enumerate(JP_LUF_PARAM_ROWS)}
    prm = prm + b''.join(jp_prm[80 * j:80 * j + 80] for j in JP_LUF_PARAM_ROWS)
    nb = bytearray()
    for r in jb:
        r = bytearray(r)
        assert r[0] in (0, 3, 5, 6), r.hex()
        if r[0] == 5: r[1] = rowmap[r[1]]
        nb += r
    a = bytearray(a); H, E0, w, ent = ap_action(bytes(a), 0x2b)
    assert E0 == max(ent) and w[2 + 6] == 0 and w[12 + 6] == 0, 'taunt action must be the last one, branch 6 free'
    dlen = len(a) - H; assert struct.unpack('>I', a[8:12])[0] == dlen
    struct.pack_into('>I', a, H + E0 + 4 * (2 + 6), dlen); struct.pack_into('>I', a, H + E0 + 4 * (12 + 6), len(jb))
    chk = [p for p, r in ap_branch(bytes(a), 0x2b, 0) if r[:2] == b'\x07\x21']; assert len(chk) == 1
    a[chk[0] + 2] = 6; struct.pack_into('>I', a, chk[0] + 0x10, COSTUME5)
    a += nb; struct.pack_into('>I', a, 8, len(a) - H)
    got = b''.join(r for p, r in ap_branch(bytes(a), 0x2b, 6)); assert got == bytes(nb)
    return bytes(a), prm
def edit_member(pk, name, fn):
    old = smkmodel.member(pk, name); new = fn(old); assert new != old
    out = smkmodel.replace_grow(pk, name, new)
    for i, X, sz, m in smkmodel._records(smkmodel._dir(pk, 0x800)[1]):
        assert smkmodel.member(out, m) == (new if m == name else smkmodel.member(pk, m)), m
    return out

JOBS = [('LUF_5P_B.PAC', 'LUF_5P.GAF', 'LUF_5P_B.PAC', 'LUF_5P.GAF', 'luf_0020_5p'),
        ('LUF_E_5P_B.PAC', 'LUF_5P.GAF', 'LUF_5P_B.PAC', 'LUF_5P.GAF', 'luf_0020_5p'),
        ('USO_5P_B.PAC', 'USO_5P.GAF', 'USO_5P_B.PAC', 'USO_5P.GAF', 'uso_0020_5p'),
        ('SNJ_5P_B.PAC', 'SNJ_5P.GAF', 'SNJ_5P_B.PAC', 'SNJ_5P.GAF', 'snj_0020_5p'),
        ('SNJ_W_5P_B.PAC', 'SNJ_W_5P.GAF', 'SNJ_W_5P_B.PAC', 'SNJ_W_5P.GAF', 'snj_0020')]

def main(out):
    md5 = {}
    for pack, gname, jpack, jgaf, want in JOBS:
        st = raw('EN', pack); smkmodel.check(st)
        dst = smkmodel.member(st, gname)
        src = jp_member(jpack, jgaf)
        nm = slot_name(src, TAUNT); assert nm == want, nm
        keep = set(GT.node_names(dst)) | {GT.track_name(r) for r in GT.tracks(src, TAUNT)}
        g, rep = GT.transplant_many(dst, [(src, TAUNT, TAUNT, nm)], keep=keep, ptrs=True)
        rep = rep[0]; assert not rep['dropped'] and rep['tracks'] == GT.entry(src, TAUNT)[2], rep
        verify(g, src); GT.verify_untouched(dst, g, {TAUNT})
        new = smkmodel.replace_grow(st, gname, g)
        for i, X, sz, m in smkmodel._records(smkmodel._dir(st, 0x800)[1]):
            if m != gname: assert smkmodel.member(new, m) == smkmodel.member(st, m), m
        assert smkmodel.member(new, gname) == g
        open(os.path.join(out, 'taunt5p_%s' % pack.lower()), 'wb').write(new); md5[pack] = hashlib.md5(st).hexdigest()
        print('%-15s slot %d %s -> %s (%d tracks), %s %d -> %d bytes' % (pack, TAUNT, slot_name(dst, TAUNT), nm, rep['tracks'], gname, len(dst), len(g)))
    st = raw('EN', 'SNJ_W_5P_A.PAC'); smkmodel.check(st)
    model = smkmodel.member(open(os.path.join(out, 'cos5p_snj_5p_a.pac'), 'rb').read(), 'SNJ_5P.GMF')
    assert smkmodel.member(st, 'SNJ_5P.GMF') == smkmodel.member(raw('EN', 'SNJ_5P_A.PAC'), 'SNJ_5P.GMF')
    new = smkmodel.replace_grow(st, 'SNJ_5P.GMF', model)
    for i, X, sz, m in smkmodel._records(smkmodel._dir(st, 0x800)[1]):
        if m != 'SNJ_5P.GMF': assert smkmodel.member(new, m) == smkmodel.member(st, m), m
    new = edit_member(new, 'SNJ_AP.BIN', drop_costume5_check)
    open(os.path.join(out, 'cos5p_snj_w_5p_a.pac'), 'wb').write(new); md5['SNJ_W_5P_A.PAC'] = hashlib.md5(st).hexdigest()
    print('SNJ_W_5P_A.PAC  SNJ_5P.GMF -> JP costume-5 model, taunt costume-5 check dropped, %d -> %d bytes' % (len(st), len(new)))
    json.dump(md5, open(os.path.join(out, 'r160_stock_md5.json'), 'w'), indent=1)
    pmd5 = {}
    jp_ap = jp_member('LUF_1P_A.PAC', 'LUF_AP.BIN'); jp_prm = jp_member('LUF_1P_A.PAC', 'LUF_PARAM.BIN')
    assert jp_member('LUF_5P_A.PAC', 'LUF_AP.BIN') == jp_ap and jp_member('LUF_5P_A.PAC', 'LUF_PARAM.BIN') == jp_prm
    for pack, part, c in (('LUF_5P_A.PAC', 'cos5p_luf_5p_a.pac', 'LUF'), ('LUF_E_5P_A.PAC', 'cos5p_luf_e_5p_a.pac', 'LUF'),
                          ('USO_5P_A.PAC', 'cos5p_uso_5p_a.pac', 'USO'), ('SNJ_5P_A.PAC', 'cos5p_snj_5p_a.pac', 'SNJ')):
        pk = open(os.path.join(out, part), 'rb').read(); smkmodel.check(pk)
        assert smkmodel.member(pk, '%s_AP.BIN' % c) == smkmodel.member(raw('EN', pack), '%s_AP.BIN' % c)
        if c == 'LUF':
            a2, p2 = luf_afro(smkmodel.member(pk, 'LUF_AP.BIN'), smkmodel.member(pk, 'LUF_PARAM.BIN'), jp_ap, jp_prm)
            new = edit_member(pk, 'LUF_AP.BIN', lambda _: a2); new = edit_member(new, 'LUF_PARAM.BIN', lambda _: p2)
            what = 'JP Afro taunt branch + 6 PARAM rows'
        else:
            new = edit_member(pk, '%s_AP.BIN' % c, drop_costume5_check); what = 'taunt costume-5 check dropped'
        open(os.path.join(out, 'taunt5p_%s' % pack.lower()), 'wb').write(new); pmd5[pack] = hashlib.md5(pk + bytes(-len(pk) % 32)).hexdigest()
        print('%-15s %s, %d -> %d bytes' % (pack, what, len(pk), len(new)))
    json.dump(pmd5, open(os.path.join(out, 'r160_part_md5.json'), 'w'), indent=1)

if __name__ == '__main__': main(sys.argv[1])
