import base64, json, os, struct
import numpy as np
NAMES = ('SPE', 'JY1', 'JY2', 'SYJ', 'BLM_BASE', 'KRH', 'MSR', 'CLK', 'BLM_CT')
HOME = -1.9, 0.0, -7.5
PLACE = (-7, .07, -1.5), (8.4, 0, -6.3), (10.6, 0, -5.5), (2.23, -.92, 14.348)
LAND = (-3, 1), (-3, -2), (0, -5), (4, -5.5), (6.5, -4), (-5, 0), (1, 3), (4, 4)
CRATE = (8, 1, 0, 0, 50 << 16, 0, 0, 0, 0, 0, 0) + (0xfffffffe,) * 5 + (0,) * 4
_f = lambda v: struct.unpack('>I', struct.pack('>f', v))[0]
BLOW = (8, 13, 0, 0x10000200, 50 << 16, 0, _f(.7), _f(-.55), 1, 0x1c, 0) + (0xfffffffe,) * 5 + (0,) * 4
SIZE = (.75, 1.9), (1.3, 2.6), (.75, 1.9), (1.2, 1.9), (.9, 2.0)
WAIT = 4050
def hops():
    """Bellamy springing about: the 37 entries of Grand Battle! 3's BLM_HOP.EPF (frame, 0 a blow / 1 a streak, place, turn)"""
    import ga_gb3stage as G
    b = G.Files('JYY_BASE.PAC').read('BLM_HOP.EPF'); assert struct.unpack_from('>H', b, 16)[0] == 37 and len(b) == 32 + 37 * 32; E = [list(struct.unpack_from('>hBB6fI', b, 32 + 32 * i)) for i in range(37)]
    for x in E:
        if x[1]: x[6] += np.pi / 2
    return b''.join(struct.pack('>hBB6fI', *x) for x in E)
def hands():
    import ga_gb3stage as G, ga_anim as A, ga_stage, ga_model
    F = G.Files('JYY_BASE.PAC'); out = []
    for who, mot in (('MSR', 6), ('CLK', 3)):
        g = G.model(F.read(who + '.GMF')); s = A.Skeleton(g, next(a for n, a, _ in ga_model.subfiles(g) if n.endswith('.act2'))); M = A.motions(G.motion(F.read(who + '.GAF'))); k = next(i for i, n in enumerate(s.names) if n.lower() == 'hang')
        o = next(o for o in G.objects(F) if o.gmf == who + '.GMF'); T = ga_stage.matrix(*[np.array(v, float) for v in o.state()]); out.append([(T @ np.append(A.pose(s, M[mot], f)[k][:3, 3], 1))[:3] for f in range(0, 480, 8)])
    return np.round(np.array(out), 4)
def data(types, sounds, always=False):
    """the struct S of folk.c. types: {model name: object type}"""
    f = lambda *v: struct.pack('>%df' % len(v), *map(float, v)); u = lambda *v: struct.pack('>%dI' % len(v), *v)
    b = u(*(types[n + '.GMF'] for n in NAMES)) + bytes(8 * len(NAMES)) + bytes(8) + bytes(28) + f(*HOME) + f(0, 0, 0, 1, 1 / 40, 1 / 63, 20, 14, -2, *(i / 8 for i in range(8))) + u(int(always)) + u(*sounds)
    b += f(*(v for p in LAND for v in p)) + f(*hands().ravel()) + f(*(v for p in PLACE for v in p), *HOME, 1, 1, 1, 2, -.72, 0, 0, 0, 0, 0, 1.8, 0, 0, 0, 0, 0) + u(*BLOW) + u(0, 0, 0, 0, 0, types['BLM_E_HOP.GMF'], *[0] * 10) + f(0, -60, 0, 0, 0, 0, 1 / 31, *(v for p in SIZE for v in p)) + hops() + u(*(types[n + '.GMF'] for n in ('BLM_E_BANE', 'BLM_MARK0', 'BLM_MARK1')), 0, WAIT) + f(*[0] * 9, .06, 0, .85, 1.5 ** 2, -np.pi / 2, 0, 0) + u(0, 0) + u(*CRATE)
    return b + bytes(0x5a0) + f(0) + u(0, 0) + f(*[0] * 6)


def code(name='folk'):
    """(machine code, {function: where in it}) of folk.c or sky.c"""
    d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name + '.json'))); return base64.b64decode(d['code']), d['functions']
