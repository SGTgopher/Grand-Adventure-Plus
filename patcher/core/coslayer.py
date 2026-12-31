import struct, re
import hashlib, os
import fsmlib, smkmodel, kijstub, cos6dol, texlayer
from dolread import Dol, side_table

BASE = 0x5800
CH = ['LUF', 'NAM', 'USO', 'SNJ', 'CHO', 'NIC']

def directory(O):
    O.seek(0); head = O.read(0x5800); src, d = smkmodel._dir(head, 0x800); return d

def records(d, name):
    out = []; key = name.encode() + b'\0'; k = d.find(key)
    while k >= 0:
        if k % 4 == 0 and k >= 8:
            sec, sz = struct.unpack('>II', d[k - 8:k])
            if sec < 0x40000 and 0 < sz < 0x8000000: out.append((k - 8, BASE + sec * 0x800, sz))
        k = d.find(key, k + 1)
    return out

def names(d):
    c = {m.group(1).decode() for m in re.finditer(rb'([A-Za-z0-9_]{2,40}\.[A-Za-z0-9]{2,4})\x00', d)}
    out = set()
    for n in c:
        for i in range(0, 4):
            if records(d, n[i:]): out.add(n[i:]); break
    return sorted(out)

def read(O, d, name):
    r = records(d, name)
    if not r: raise KeyError(name)
    _, off, sz = r[0]; O.seek(off); return O.read(sz)

def side_rec(dol, name):
    """(offset, size) of a side-table pack (main.dol table of [name hash][offset][size])"""
    T, ents, _ = side_table(Dol(dol)); h = kijstub.hsh(name.lower())
    m = [(o, s) for hh, o, s in ents if hh == h]; assert len(m) == 1, name; return m[0]

def redraw(T, img, pal):
    """one picture's (data, palette) with its difference in T applied"""
    at, n = T[0][hashlib.md5(img + pal).hexdigest()]; assert n == len(img) + len(pal); new = texlayer.xor(img + pal, T[1][at:at + n]); return new[:len(img)], new[len(img):]

def apply(apf, dol, stock_apf, log=print, textures=None):
    textures = textures or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'textures')
    T6, T7 = (texlayer.load(os.path.join(textures, 'luffy%d.bin' % k)) for k in (6, 7))
    US = open(stock_apf, 'rb'); dU = directory(US); nm = names(dU)
    new = {}
    for c in CH:
        pat = re.compile(r'^(%s(_E|_W)?_5P_[A-D]|ENG_%s_5P|LUF[AW]_5P)\.PAC$' % (c, c))
        for n in nm:
            if pat.match(n):
                assert len(records(dU, n)) == 1, n
                new[n.replace('_5P', '_6P')] = read(US, dU, n)
    alias = {}; drawn = 0
    for n in [n for n in new if n.startswith(('LUF', 'ENG_LUF'))]:
        b7, k7 = texlayer.repaint(new[n], T7); n7 = n.replace('_6P', '_7P')
        if not b7: alias[n7] = n; continue
        b6, k6 = texlayer.repaint(new[n], T6); assert k6 == k7 or not b6 and n.startswith(('LUFA', 'LUFW')), n; new[n], new[n7] = b6 or new[n], b7; drawn += k7
    assert drawn and set(alias) | {n for n in new if '_7P' in n} == {n.replace('_6P', '_7P') for n in new if n.startswith(('LUF', 'ENG_LUF')) and '_6P' in n}
    O = open(apf, 'r+b'); dE = directory(O)
    for n in new: assert not records(dE, n), n + ' already in the archive'
    repoint = {}
    for c in CH:
        pn = 'CHAR_SEL_%s.PAC' % c; tn = 'CHAR_SEL_%s.TPL' % c
        assert len(records(dE, pn)) == 1, pn
        pe = read(O, dE, pn); fe = fsmlib.Fsm(pe); te = fsmlib.member(pe, fe, tn)[0]
        pu = read(US, dU, pn); tu = fsmlib.member(pu, fsmlib.Fsm(pu), tn)[0]
        ie = fsmlib.tpl_parse(te); iu = fsmlib.tpl_parse(tu); assert len(ie) == 5 and len(iu) == 5, c
        img, pal = fsmlib.tpl_tex_data(tu, iu[4])
        pics = [(img, pal)] if c != 'LUF' else [redraw(T6, img, pal), redraw(T7, img, pal)]
        t2 = fsmlib.tpl_append(te, [(iu[4]['imghdr'], iu[4]['palhdr'], *p) for p in pics])
        repoint[pn] = fsmlib.fsm_build(pe, fe.dir, {tn: fsmlib.zmember(t2)})
    US.close()
    mo, ms = side_rec(dol, 'char_sel_mai2.pac'); O.seek(mo); pm = O.read(ms)
    tg = fsmlib.member(pm, fsmlib.Fsm(pm), 'ENG_STR_CHARSEL_ITEM.TPL')[0]; ig = fsmlib.tpl_parse(tg)
    SP = 'char_sel_suppor2.pac'; so, sz = side_rec(dol, SP)
    O.seek(so); pe = O.read(sz); fe = fsmlib.Fsm(pe); te = fsmlib.member(pe, fe, 'SUPPORT.TPL')[0]
    assert len(fsmlib.tpl_parse(te)) == cos6dol.CREW_FRM6 - 173 == 54, 'SUPPORT.TPL: expected 54 pictures (6P = frame 227)'
    add = []
    for i in range(5, 16):
        img, pal = fsmlib.tpl_tex_data(tg, ig[i]); add.append((ig[i]['imghdr'], ig[i]['palhdr'], img, pal))
    sup = fsmlib.fsm_build(pe, fe.dir, {'SUPPORT.TPL': fsmlib.zmember(fsmlib.tpl_append(te, add))})
    rec = struct.pack('>III', kijstub.hsh(SP), so, sz); assert dol.count(rec) == 1, 'side record of ' + SP
    end = (O.seek(0, 2) + 2047) // 2048 * 2048; side = {}
    for n, b in list(new.items()) + list(repoint.items()):
        O.seek(end); O.write(b); side[n] = [end, len(b)]; end = (end + len(b) + 2047) // 2048 * 2048
    O.truncate(max(O.seek(0, 2), end)); side.update({n7: list(side[n]) for n7, n in alias.items()})
    for pn in repoint: smkmodel.repoint(O, pn, side.pop(pn)[0], len(repoint[pn]))
    O.seek(end); O.write(sup); dol = dol.replace(rec, struct.pack('>III', kijstub.hsh(SP), end, len(sup)))
    end = (end + len(sup) + 2047) // 2048 * 2048; O.truncate(max(O.seek(0, 2), end))
    O.close()
    log('  Luffy costume 7: %d packs, %d textures; %d packs shared with costume 6' % (sum('_7P' in n for n in new), drawn, len(alias)))
    log('  costume 6: %d packs added (%.1f MB), %d select portraits, crew labels 6P-16P' % (len(new), sum(len(b) for b in new.values()) / 1e6, len(repoint)))
    return cos6dol.apply(dol, {k: tuple(v) for k, v in side.items()})
