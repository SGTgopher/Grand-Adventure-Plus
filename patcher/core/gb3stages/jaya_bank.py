import struct, sys, zlib, os
import fsmlib
u16 = lambda d, o: struct.unpack_from('>H', d, o)[0]
u32 = lambda d, o: struct.unpack_from('>I', d, o)[0]
SPLASH = ((8, 0x37), (9, 0x38), (0x2c, 0x36))
SOUNDS = {0x688: 0x737, 0x689: 0x738, 0x6ac: 0x736}
VOICES = ((0x47, 0x31), (0x46, 0x32), (0x48, 0x33), (0x4c, 0x34), (0x39, 0x35), (0x3a, 0x30), (0x43, 0x1e), (0x44, 0x2b), (0x42, 0x2d), (0x3b, 0x2c), (0x41, 0x2e), (0x45, 0x2f), (0x40, 0x24))
PEOPLE = tuple(0x700 + d for _, d in VOICES)
SKY = ((0x34, 0x31), (0x3a, 0x32), (0x2a, 0x33), (0x2c, 0x34), (0x38, 0x35), (0x37, 0x30), (0x39, 0x1e), (0x36, 0x2b), (0x27, 0x2d))
SKYPIEA = tuple(0x700 + d for _, d in SKY)
SPARE = 0x1d, 0x21, 0x25, 0x26
LOOPS = {0x2c: 100, 0x24: 60}
MOVE = {0x31: 0x1d, 0x2c: 0x31, 0x24: 0x21}
class Bank:
    def __init__(s, pk, first):
        F = fsmlib.Fsm(pk); d = bytes(F.dir); s.dir = d; s.pk = bytes(pk); s.rec = {}
        for i in range(0, len(d) - 40, 4):
            nm = d[i + 28:i + 60].split(b'\0')[0]
            if struct.unpack_from('<I', d, i + 8)[0] in (0x78, 0x7a, 0x6e) and nm.endswith((b'.HD', b'.BD')): s.rec[nm[-2:].decode()] = (i,) + struct.unpack_from('>II', d, i)
        s.base = 0x20 + ((u32(pk, 0x18) + 31) // 32) * 32
        s.hp = s.base + 32 * s.rec['HD'][1]; s.bd = s.base + 32 * s.rec['BD'][1]; assert s.bd + s.rec['BD'][2] == len(pk), 'the samples are not the last member'
        s.kind = pk[s.hp + 1]; raw, c = struct.unpack_from('<II', pk, s.hp + 4); z = bytes(pk[s.hp + 0x20:s.hp + 0x20 + c])
        h = zlib.decompress(z) if s.kind == 7 else fsmlib.lz_decompress(z, raw); assert len(h) == raw; s.h = bytearray(h)
        proj = h.find(b'.proj'); s.cue = next(o + 4 for o in range(proj, len(h) - 20, 2) if u16(h, o + 4) == first and u16(h, o + 14) == first + 1 and u16(h, o + 2) == 0)
        s.pool = 0x80, proj; s.find_samples()
    def find_samples(s):
        h = s.h; a = h.find(b'\x3c\x00\xac\x44') - 12; assert a > 0
        ok = lambda o: 0 <= o and o + 32 <= len(h) and u16(h, o + 2) == 0 and u16(h, o) < 0x4000 and h[o + 12] == 0x3c
        while ok(a - 32): a -= 32
        s.sdir = a; s.samples = {}
        while ok(a): s.samples[u16(h, a)] = a; a += 32
        for o in s.samples.values(): assert h[s.sdir + u32(h, o + 28):][:2] == b'\0\x08', 'ADPCM record not where expected'
    def macro(s, num):
        return next((o + 8, (z - 8) // 8) for o in range(*s.pool, 2) for z, m in [struct.unpack_from('>IH', s.h, o)] if m == num and 0x10 <= z <= 0x400 and z % 8 == 0)
    def plain(s, cue, sample, num, frames=0):
        """the cue's macro (number num from now on): the sample once, or for so many frames (60 a second) and out in 300 ms. Arabasta's own macros roll dice:
        0x13 went to the next cue's sound 35 times in 100, 0x17 changed the pitch"""
        o, room = s.macro(num); start = (0x38, 0x107ac0), (0x10 | sample << 8, 0)
        C = start + (((7, round(frames * 1000 / 60) << 16), (0x0400000f, 0x012c0100), (7, 300 << 16), (0x11, 0), (0, 0)) if frames else ((0x01000007, 0xffff0000), (0x31, 0), (0, 0))); assert room >= len(C), ('no room in the macro', room)
        for k in range(room): struct.pack_into('>2I', s.h, o + 8 * k, *(C[k] if k < len(C) else (0, 0)))
        struct.pack_into('>H', s.h, s.cue + 10 * cue + 2, num)
    def sample_of(s, cue):
        num = u16(s.h, s.cue + 10 * cue + 2)
        for o in range(*s.pool, 2):
            size, m = struct.unpack_from('>IH', s.h, o)
            if m == num and 0x10 <= size <= 0x400 and size % 8 == 0:
                for w in range(o + 8, o + size, 8):
                    if u32(s.h, w) & 0xff == 0x10: return (u32(s.h, w) >> 8) & 0xffff
        raise ValueError('cue %#x has no sample' % cue)
class Loose(Bank):
    """Grand Battle! 3's: the same tables in a .MSX (the macros behind the sample directory), the samples in a .SAMP"""
    def __init__(s, msx, samp, first):
        h = s.h = bytearray(msx); s.pk = bytes(samp); s.bd = 0; s.cue = next(o + 4 for o in range(0x20, len(h) - 20, 2) if u16(h, o + 4) == first and u16(h, o + 14) == first + 1 and u16(h, o + 2) == 0)
        s.find_samples(); s.pool = max(s.samples.values()) + 32, len(h) - 8
def make(arb, fsm, msx=None, samp=None, VOICES=VOICES, first=0x656, SPLASH=SPLASH):
    A, F = Bank(arb, 0x488), Bank(fsm, 0x456); h = A.h; bd = bytearray(arb[A.bd:]); J = Loose(msx, samp, first) if msx else None; take = [(F, fsm, *x) for x in SPLASH] + [(J, samp, *x) for x in VOICES if J]
    for W, fsm, src, dst in take:
        we, ae = W.samples[W.sample_of(src)], A.samples[A.sample_of(dst)]
        n = u32(W.h, we + 16); off = u32(W.h, we + 4); data = fsm[W.bd + off:W.bd + off + (n + 13) // 14 * 8]
        bd += bytes(-len(bd) % 32); at = len(bd); bd += data
        coef = u32(h, ae + 28); rec = W.h[W.sdir + u32(W.h, we + 28):][:0x28]
        keep = u16(h, ae); h[ae:ae + 32] = W.h[we:we + 32]; struct.pack_into('>H', h, ae, keep); struct.pack_into('>I', h, ae + 4, at); struct.pack_into('>I', h, ae + 28, coef)
        h[A.sdir + coef:A.sdir + coef + 0x28] = rec
        h[A.cue + 10 * dst + 4:A.cue + 10 * dst + 10] = W.h[W.cue + 10 * src + 4:W.cue + 10 * src + 10]
    spare = [A.samples[A.sample_of(c)] for c in SPARE]
    if J:
        num = {c: u16(h, A.cue + 10 * c + 2) for c in range(0x50)}; smp = {d: A.sample_of(d) for _, d in VOICES}; use = {d: num[MOVE.get(d, d)] for d in smp}; assert len(set(use.values())) == len(use), 'two sounds in one macro'
        for d in smp: A.plain(d, smp[d], use[d], LOOPS.get(d, 0))
    for e in spare:
        o = A.sdir + u32(h, e + 28); h[o:o + 0x28] = rec
    bd += bytes(-len(bd) % 32)
    def packed(ml, st): o = zlib.compressobj(9, zlib.DEFLATED, 15, ml, st); return o.compress(bytes(h)) + o.flush()
    z = min((packed(ml, st) for ml in range(4, 10) for st in (0, 1)), key=len) if A.kind == 7 else fsmlib.lz_compress(bytes(h), True)
    slot = A.bd - A.hp; assert 0x20 + len(z) <= slot, ('the new header does not fit', len(z), slot)
    body = bytearray(arb[:A.bd]); struct.pack_into('<I', body, A.hp + 8, len(z)); body[A.hp + 0x20:A.bd] = z + bytes(slot - 0x20 - len(z))
    d = bytearray(A.dir); struct.pack_into('>I', d, A.rec['HD'][0] + 4, 0x20 + len(z)); struct.pack_into('>I', d, A.rec['BD'][0] + 4, len(bd))
    dz = fsmlib.lz_compress(bytes(d)); old = struct.unpack_from('<I', arb, 0x28)[0]; dz += bytes(max(0, old - len(dz))); assert fsmlib.lz_decompress(dz, len(d)) == bytes(d)
    assert ((0x20 + len(dz) + 31) // 32) * 32 + 0x20 == A.hp, 'the directory no longer fits'
    struct.pack_into('>I', body, 0x18, 0x20 + len(dz)); struct.pack_into('<I', body, 0x28, len(dz)); body[0x40:A.hp] = dz + bytes(A.hp - 0x40 - len(dz))
    out = bytes(body) + bytes(bd); B = Bank(out, 0x488); assert bytes(B.h) == bytes(h)
    for W, fsm, src, dst in take:
        we, be = W.samples[W.sample_of(src)], B.samples[B.sample_of(dst)]; m = (u32(W.h, we + 16) + 13) // 14 * 8
        assert u32(B.h, be + 16) == u32(W.h, we + 16) and out[B.bd + u32(B.h, be + 4):][:m] == fsm[W.bd + u32(W.h, we + 4):][:m]
    return out
