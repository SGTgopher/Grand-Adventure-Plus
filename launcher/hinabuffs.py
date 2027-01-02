"""hinabuffs.py: the switch "Hina Buffs".  Changes the two tables of her fighter packs, hit rows (PARAM) and moves (AP), in place: no size changes.
The game as it comes has her as close to Grand Battle! 3 as it gets; these are on top of it, from a player's list (Provivi, 2027-01-01):
more stun and less push so that her jabs link, no recovery from what throws a man into the air, R + B goes through a guard (with the glow of every
guard crush), 100 damage for her air attacks, shorter endings.  Written and measured in Tools\\third_game_work\\tables\\hinatab.py, Docs\\research\\HINA.md."""
import struct
ROW = 80
U = lambda b, o: struct.unpack_from('>I', b, o)[0]
SIZES = (32, 16, 16, 16, 48, 12, 12, 32, 36, 32, 16, 32)       # of a move's commands, by kind
FULL = 0x4000                                                   # +0x4c: all of the row's stun, however little the man has taken so far
GLOW = bytes.fromhex('0404183b') + bytes(32) + bytes.fromhex('3f800000') * 3
ROOM = (bytes.fromhex('0600') + bytes(10)) * 4                  # hinatab.py leaves it in R + B: four waits of no frames
# row: (stun, all of it always, byte +0x13 (use not known), push back)     None = as it is
STUN = {0: (45, True, None, -.6), 1: (52, True, None, -.8), 2: (55, True, None, None), 12: (50, True, None, -.7)}
FLY = (3, 4, 5, 6, 8, 17, 18, 19, 20, 21, 23, 24, 25)           # what throws him into the air: 120 frames, always
DAMAGE = {23: 100, 24: 100, 25: 100}                            # the three air attacks; the dive (22) stays
CAGE, CAGE_MOVE = 27, 0x0f
# shorter endings: a move ends with its motion.  The last plain wait (06 00 N) behind the hit becomes 06 07 N speed: the same wait, then the motion and the
# move's clock run at that speed.  A move that chains keeps its clock until a frame after the next one may start (its header says when), or the strings would
# need other presses; so what gets shorter is the ending of a string that stops there
FASTER = {0x00: 2., 0x01: 2., 0x02: 1.6, 0x03: 1.6, 0x04: 2., 0x05: 2., 0x06: 2., 0x0a: 2., 0x0b: 2., 0x0d: 1.6, 0x0f: 1.6}


def sections(ap, move):
    """(offset of its first command, number of commands) of every section of a move"""
    n = U(ap, 4); base = 16 + 16 * n
    for i in range(n):
        h = 16 + 16 * i
        if ap[h + 1] == move:
            e = base + U(ap, h + 12)
            for k in range(2, 10):
                if U(ap, e + 4 * k): yield base + U(ap, e + 4 * k), U(ap, e + 40 + 4 * k)
            return
    raise ValueError(f'her tables have no move {move:02x}')


def commands(ap, at, n):
    for _ in range(n): yield at; at += SIZES[ap[at]]


def apply(ap, param):
    """(AP, PARAM) -> the same with the buffs"""
    a, p = bytearray(ap), bytearray(param)
    def stun(r, n, always):
        p[ROW * r + 0x12] = n
        if always: struct.pack_into('>I', p, ROW * r + 0x4c, (0 if U(p, ROW * r + 0x4c) == 0xffffffff else U(p, ROW * r + 0x4c)) | FULL)
    for r, (n, always, gauge, push) in STUN.items():
        stun(r, n, always)
        if gauge: p[ROW * r + 0x13] = gauge
        if push: struct.pack_into('>f', p, ROW * r + 0x1c, push)
    for r in FLY: stun(r, 120, True)
    for r, n in DAMAGE.items(): struct.pack_into('>h', p, ROW * r + 0x10, n)
    struct.pack_into('>I', p, ROW * CAGE + 0x0c, U(p, ROW * CAGE + 0x0c) | 0x04000001)
    (at, n), *_ = sections(a, 0x0f); k = bytes(a).find(ROOM, at, at + 0x200)
    if k < 0: raise ValueError('her R + B has no room for the glow')
    a[k:k + 48] = GLOW                                          # four commands become one: three fewer in the count
    b = 16 + 16 * U(a, 4); e = next(b + U(a, 16 + 16 * i + 12) for i in range(U(a, 4)) if a[17 + 16 * i] == 0x0f); struct.pack_into('>I', a, e + 48, n - 3)
    crush = next(a[c + 1] for s, n in sections(a, 0x0a) for c in commands(a, s, n) if a[c] == 5)
    for r in (crush, crush + 1): stun(r, 60, False)
    for m, v in FASTER.items():
        s, c = next(sections(a, m)); got = [bytes(a[x:x + SIZES[a[x]]]) for x in commands(a, s, c)]; size = sum(map(len, got)); hit = max(i for i, x in enumerate(got) if x[0] == 5)
        waits = [i for i, x in enumerate(got) if x[:2] in (b'\6\0', b'\6\1')]; chain = next(a[19 + 16 * i] for i in range(U(a, 4)) if a[17 + 16 * i] == m)
        if not waits: raise ValueError(f'her move {m:02x} is not the one these buffs were made for')
        k = waits[-1]; new = list(got); n = got[k][3]
        if k < hit:                                             # X: its wait comes before the hit, whose own frame counts from there
            h = bytearray(got[hit]); struct.pack_into('>H', h, 8, struct.unpack_from('>H', h, 8)[0] + n); new[hit] = bytes(h); new.insert(hit, new.pop(k)); k = hit
        if chain: n = max(1, chain + 1 - sum(got[i][3] for i in waits[:-1]))
        elif m == CAGE_MOVE: n = 12
        new[k] = struct.pack('>BBHfI', 6, 7, n, v, 0); new = b''.join(new); assert len(new) == size; a[s:s + size] = new
    return bytes(a), bytes(p)
