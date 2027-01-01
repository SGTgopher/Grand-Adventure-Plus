import os
import fsmlib
import kijstub
from dolread import Dol, side_table

PACKS = ('char_sel_mai2.pac', 'char_sel_cos_dx2.pac')
FACE = ('FACE_HNA_1.PAC', 'FACE_HNA_1.TPL')
SCALE = 0.77
MIDDLE = 253
DARK, LIGHT = 0x15, 0xb9
HEAD = (184, 60, 312, 210)
CAPTION_Y = 198
CAPTION_MIDDLE = 131


def portrait(g, face, w, h):
    top = h - 448 * SCALE
    im = g.warp(face, [[SCALE, 0, w / 2 - MIDDLE * SCALE], [0, SCALE, top]], w, h)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'coming_soon.bin'), 'rb') as f:
        cw, ch, *data = f.read()
    x0 = CAPTION_MIDDLE - cw // 2
    for y in range(h):
        for x in range(w):
            r, gr, b, a = im.px[y * w + x]
            solid = a >= 250
            v = DARK + (LIGHT - DARK) * (.299 * r + .587 * gr + .114 * b) / 255 if solid else 0
            alpha = 255 if solid else 0
            i, j = x - x0, y - CAPTION_Y
            if 0 <= i < cw and 0 <= j < ch:
                c, o = data[j * cw + i], data[cw * ch + j * cw + i]
                v = (c * o + v * alpha * (255 - o) / 255) / max(1, o + alpha * (255 - o) / 255)
                alpha = max(alpha, o)
            im.px[y * w + x] = [v, v, v, alpha]
    return im


def clean_rim(im):
    """The black rim comes from another fighter's icon and her hair reaches it at its four outermost points: bright specks there become black"""
    w, h = im.w, im.h
    solid = {(i % w, i // w) for i, p in enumerate(im.px) if p[3] >= 128}
    inner = solid
    for _ in range(2):
        inner = {(x, y) for x, y in inner if {(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)} <= inner}
    for x, y in solid - inner:
        tip = y < 2 or y > h - 3 or (16 < y < 28 and (x < 4 or x > w - 4))
        if tip and max(im.px[y * w + x][:3]) > 60:
            im.px[y * w + x][:3] = [0, 0, 0]
    return im


def packs(apf, d, face_tpl):
    """the two select packs with her pictures; the DATA1 picture of her cell moves to the last cell"""
    import gb3layer as g
    game = Dol(d)
    _, records, _ = side_table(game, game.btarget(0x80252f98))
    files = {key: (offset, size) for key, offset, size in records}
    face = g.decode(face_tpl, fsmlib.tpl_parse(face_tpl)[0])
    assert (face.w, face.h) == (512, 448)
    with open(apf, 'rb') as archive:
        for name, member, index in zip(PACKS, ('CHAR_SEL.TPL', 'CHAR_SEL_COS_DEF.TPL'), (26, 25)):
            offset, size = files[kijstub.hsh(name)]
            archive.seek(offset)
            pk = archive.read(size)
            fs = fsmlib.Fsm(pk)
            raw = bytearray(fsmlib.member(pk, fs, member)[0])
            textures = fsmlib.tpl_parse(raw)
            target = textures[index]
            assert (target['fmt'], target['pf'], target['n']) == (9, 2, 256)
            if index == 26:
                for key, length in (('dp', target['dlen']), ('pd', 512)):
                    start, other = target[key], textures[28][key]
                    raw[other:other + length] = raw[start:start + length]
                rim = g.decode(raw, textures[10])
                raw = g.enc_c8(raw, target, clean_rim(g.icon_from(face, rim, HEAD)))
            else:
                raw = g.enc_c8(raw, target, portrait(g, face, target['w'], target['h']))
            yield name, fsmlib.fsm_build(pk, fs.dir, {member: fsmlib.zmember(bytes(raw))})


def install(A, D, go):
    game = Dol(D.d)
    assert D.u32(0x801bf96c) == 0x3c7e0003 and D.u32(0x801bf964) == 0x38840039
    A.lab('HINA_ICON')
    go(0x801bf96c, 'HINA_ICON')
    A.raw(0x3c7e0003)
    A.lwz(0, 0x1f88, 3)
    A.cmpwi(0, 25)
    A.bne('HINA_LIT')
    A.li(4, 20)
    for offset in (0x34, 0x35, 0x36):
        A.raw(38 << 26 | 4 << 21 | 29 << 16 | offset)
    A.lab('HINA_LIT')
    A.b(0x801bf970)

    A.lab('HINA_PREVIEW')
    go(0x801b307c, 'HINA_PREVIEW')
    A.cmpwi(4, 25)
    A.beq('HINA_PICTURE')
    A.b(game.btarget(0x801b307c))
    A.lab('HINA_PICTURE')
    A.li(30, 25)
    A.li(29, 0)
    A.b(0x801b30fc)

    A.lab('HINA_LABEL')
    go(0x801b2fc8, 'HINA_LABEL')
    A.cmpwi(5, 25)
    A.bne('HINA_OTHER_LABEL')
    A.b(0x801b300c)
    A.lab('HINA_OTHER_LABEL')
    A.bl(game.btarget(0x801b2fc8))
    A.b(0x801b2fcc)

    assert D.u32(0x801b6fe8) == 0x801b0018
    A.lab('HINA_CONFIRM')
    go(0x801b6fe8, 'HINA_CONFIRM')
    A.lwz(0, 24, 27)
    A.cmpwi(0, 0)
    A.bne('HINA_NORMAL')
    A.lwz(3, 180, 27)
    A.mulli(3, 3, 44)
    A.lwz(5, 252, 27)
    A.addis(5, 5, 3)
    A.add(3, 3, 5)
    A.lwz(3, 8072, 3)
    A.cmpwi(3, 25)
    A.bne('HINA_NORMAL')
    A.li(3, 0)
    A.li(4, 6)
    A.bl(0x80231a20)
    A.b(0x801b75d8)
    A.lab('HINA_NORMAL')
    A.b(0x801b6fec)
