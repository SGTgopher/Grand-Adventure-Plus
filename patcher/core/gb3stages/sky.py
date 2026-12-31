import struct
import numpy as np
import folk
WHOLE, BURST = ('SKY_EFC00.GMF', 'SKY_EFC01.GMF', 'SKY_EFC02.GMF'), ('SKY_EFC00B.GMF', 'SKY_EFC01B.GMF', 'SKY_EFC02B.GMF')
AIR, DOWN = (64, 70, 78), .012
SPOT = (0, 0), (3.2, 1.5), (-3, 2.5), (2.5, -3), (-2.5, -2), (4.5, 4), (-4.2, 5), (0, 4)
ROCK = (8, 10, 0, 0, 50 << 16, 0, folk._f(.6), folk._f(-.6), 1, 0x1c, 0) + (0xfffffffe,) * 5 + (0,) * 4
BALL = (8, 1, 0, 0, 30 << 16, 0, 0, 0, 1, 0x1c, 0) + (0xfffffffe,) * 5 + (0,) * 4
MOVERS = (('BLH.GMF', 'BLH.GAF', 'BLH_100%d.MMV', '1:1>2:2>3:3>4:4>4:5>2:6>2:7'), ('SSI.GMF', 'SSI.GAF', 'SSI_100%d.MMV', '1:1>2:2>2:3>2:4>3:5>3:6'),
          ('LKI.GMF', 'LKI.GAF', 'LKI_100%d.MMV', '1:1>2:2>' + '3:-1>' * 13 + '4:3'), ('SSI.GMF', 'SSI2.GAF', 'SSI_200%d.MMV', '1:1>2:2>' + '3:-1>' * 13 + '4:3'))
THROWS, STEP = 96, 8
THROW_ANCHORS = {
    992: (1, 5.3626), 1056: (1, 5.2253), 1120: (2, -12.1881),
    1248: (2, -13.0220), 1312: (1, 3.6401), 1728: (0, 9.4199),
    1984: (1, 5.6443), 2176: (1, 7.4199),
}
def way(m):
    """a path (.MMV) as [x, y, z, turn x, y, z] every 8 frames, and its length in frames. Three lists of keys for the place from 0x60, three for the turn (degrees): value at
    +4 of 28 bytes, its slopes before and after as (cos, sin) at +8 and +16, frame at +24"""
    n = struct.unpack_from('>3I', m, 0x14); k = struct.unpack_from('>3I', m, 0x24); r, = struct.unpack_from('>I', m, 0x30); ch = []
    for base, cnt in ((0x60, n), (r, k)):
        for i in range(3):
            o = base + 28 * sum(cnt[:i]); ch.append([(struct.unpack_from('>H', m, o + 28 * j + 24)[0], *struct.unpack_from('>5f', m, o + 28 * j + 4)) for j in range(cnt[i])])
    end = max(c[-1][0] for c in ch if c)

    def value(c, t):
        if not c: return 0.0
        if t <= c[0][0]: return c[0][1]
        for a, b in zip(c, c[1:]):
            if a[0] <= t <= b[0] and b[0] > a[0]:
                h = b[0] - a[0]; u = (t - a[0]) / h; s0 = a[5] / a[4] if abs(a[4]) > 1e-3 else 0.0; s1 = b[3] / b[2] if abs(b[2]) > 1e-3 else 0.0
                return (2 * u ** 3 - 3 * u * u + 1) * a[1] + (u ** 3 - 2 * u * u + u) * h * s0 + (3 * u * u - 2 * u ** 3) * b[1] + (u ** 3 - u * u) * h * s1
        return c[-1][1]
    return [[value(c, min(t, end)) * (1 if i < 3 else np.pi / 180) for i, c in enumerate(ch)] for t in range(0, end + 2 * STEP, STEP)], end
def throws(F):
    """[(frame of the snake's motion, where its head (joint14) is)]: the times at which it hangs over the ruins"""
    import ga_gb3stage as G, ga_anim as A, ga_stage, ga_model
    g = G.model(F.read('SNK01.GMF')); s = A.Skeleton(g, next(a for n, a, _ in ga_model.subfiles(g) if n.endswith('.act2'))); M = A.motions(G.motion(F.read('SNK01.GAF')))[0]; k = [n.lower() for n in s.names].index('joint14')
    o = next(o for o in G.objects(F) if o.gmf == 'SNK01.GMF'); T = ga_stage.matrix(*[np.array(v, float) for v in o.state()]); out = []
    for f in range(0, int(M.length), 32):
        p = (T @ np.append(A.pose(s, M, f + 10)[k][:3, 3], 1))[:3]
        if np.hypot(p[0], p[2]) < 19 and p[1] > 2.5:
            point = [round(float(v), 4) for v in p]
            if f in THROW_ANCHORS:
                axis, value = THROW_ANCHORS[f]
                if abs(point[axis] - value) <= 0.0002:
                    point[axis] = value
            out.append((f, point))
    return out
def spots(F):
    """SPOT with the height of the floor there"""
    import ga_gb3stage as G, ga_collision
    fl = [q for q, kind, surf, _ in G.polygons(F.collision()) if kind == 1 and surf != 18]; out = []
    for x, z in SPOT:
        y = [float(ga_collision._height(q, np.array(float(x)), np.array(float(z)))) for q in fl]; y = [v for v in y if v == v and v < 4]; assert y, (x, z); out.append((x, round(max(y) + .45, 4), z))
    return out
def data(types, sounds):
    """the struct S of sky.c. types: {(model, motion): object type}"""
    import ga_gb3stage as G
    F = G.Files('SKY_BASE.PAC'); f = lambda *v: struct.pack('>%df' % len(v), *map(float, v)); u = lambda *v: struct.pack('>%dI' % len(v), *(x & 0xffffffff for x in v)); W = []

    def add(rows): W.extend(rows); return len(W) - len(rows)
    paths = []
    for i in range(5): rows, end = way(F.read('STR_100%d.MMV' % (i + 1))); paths.append((0, end, add(rows)))
    m = []
    for gmf, gaf, name, plan in MOVERS:
        legs, made = [], {}
        for x in plan.split('>'):
            mo, k = map(int, x.split(':'))
            if k < 0: legs.append((mo - 1, 180, -1)); continue
            if k not in made: rows, end = way(F.read(name % k)); made[k] = end, add(rows)
            legs.append((mo - 1, *made[k]))
        m.append((types[gmf, gaf], legs, 0.0))
    ring = []
    for t in range(0, 1440 + 2 * STEP, STEP): a = t / 1440 * 2 * np.pi; ring.append([9.5 * np.cos(a), 2.6 + .35 * np.sin(3 * a), 9.5 * np.sin(a), 0.0, -a, 0.0])
    k = add(ring); m += [(types['SSI_CL.GMF', 'SSI_CL.GAF'], [(0, 1440, k)], 0.0), (types['SSI.GMF', 'SSI_0001.GAF'], [(0, 1440, k)], .35)]
    T = throws(F); assert len(T) <= THROWS; assert T, 'the snake never gets near enough'
    leg = lambda mo, n, first: struct.pack('>HHi', mo, n, first)
    b = u(types['SNK01.GMF', 'SNK01.GAF'], *(types[n, None] for n in WHOLE), *(types[n, 'SKY_BURST%d.GAF' % i] for i, n in enumerate(BURST)), types['STR.GMF', 'STR.GAF'], types['STR_BK00.GMF', None], *[types['STR_BK01.GMF', None]] * 4)
    b += u(0, 1350, 0, 1350, 0, len(T), 0, 0) + u(*sounds) + f(0, DOWN, .5, 1 / 32, 0, 1.4 ** 2, 1.9 ** 2, 1, 0, -60, 0, 0, 0, 0, 1, 1, 1, *(i / 8 for i in range(8)))
    b += f(*(1 / n for n in AIR), *(DOWN * (n + 1) / 2 for n in AIR), *(x for q in spots(F) for x in q)) + u(*AIR) + f(.05, .02, .07, -.04, .03, .06, .08, 0, -.05, *[0] * 7) + u(*ROCK) + u(*BALL) + b''.join(leg(*p) for p in paths)
    b += b''.join(struct.pack('>i3f', t[0], *t[1]) for t in T) + bytes(16 * (THROWS - len(T)))
    for ty, legs, lift in m: assert len(legs) <= 18; b += u(ty, len(legs), 0, 0) + f(lift) + b''.join(leg(*x) for x in legs) + bytes(8 * (18 - len(legs)))
    return b + bytes(44 * 3) + b''.join(f(*(round(float(v), 4) for v in r)) for r in W)
