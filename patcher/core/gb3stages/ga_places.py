import os, struct
import numpy as np
ITEMS, BACK = 16, 8
KINDS = {'start': (2, 'Fighter %d starts', (0.95, 0.3, 0.3)), 'item': (ITEMS, 'Item place %d', (1.0, 0.8, 0.2)),
         'land': (BACK, 'Lands after falling %d', (0.35, 0.9, 0.4))}
WHERE = {'item': (0x18, '>I', 0x20), 'land': (0x13c, '>H', 0x580)}
TABLE, PATHS, MARK = 0x80301488, 0x8030e948, b'GA+START'
SHARED = {'sfx_j_0.pac': 18, 'mrj_j_0.pac': 12}
ON, OFF = (1.0, 1.0, 1.0), (0.0, 0.0, 0.0)
def read(R):
    """{(kind, n): (position, turn, scale)} of a layout file; unused places are OFF, starts only when the file carries them"""
    out = {}
    for k, (c, f, at) in WHERE.items():
        n = min(struct.unpack_from(f, R, c)[0], KINDS[k][0])
        for i in range(KINDS[k][0]):
            x, y, z, t = struct.unpack_from('>4f', R, at + 16 * i) if i < n else (0.0,) * 4; out[k, i] = (x, y, z), (0.0, t, 0.0), ON if i < n else OFF
    v = split(R)[1]
    if v:
        for i in (0, 1):
            if np.isfinite(v[6 * i:6 * i + 6]).all(): out['start', i] = tuple(v[6 * i:6 * i + 3]), tuple(v[6 * i + 3:6 * i + 6]), ON
    return out
def write(R, edits):
    """the layout file with places changed: edits {(kind, n): (position, turn, scale)}. Places in use move up to close gaps"""
    raw, v = split(R); out = bytearray(raw); now = read(raw)
    for (k, i), st in edits.items():
        if not np.isfinite(np.array(st, float)).all(): raise ValueError('a place that is not a number')
        if k != 'start' and (k, i) not in now: raise ValueError('the stage has no such place: %s %d' % (k, i + 1))
        now[k, i] = st
    for k in {k for k, _ in edits} - {'start'}:
        c, f, at = WHERE[k]; L = [now[k, i] for i in range(KINDS[k][0]) if (k, i) in now and now[k, i][2][0] > .5]; had, = struct.unpack_from(f, out, c); struct.pack_into(f, out, c, len(L))
        for i in range(max(len(L), had)): struct.pack_into('>4f', out, at + 16 * i, *((*L[i][0], L[i][1][1]) if i < len(L) else (0.0,) * 4))
    v = list(v or [float('nan')] * 12)
    for i in (0, 1):
        if ('start', i) in edits: p, r, _ = edits['start', i]; v[6 * i:6 * i + 6] = [*p, 0.0, r[1], 0.0]
    return bytes(out) + (MARK + struct.pack('>12f', *v) if np.isfinite(v).any() else b'')
def split(R):
    """(the layout file as the game wants it, the 12 numbers of a changed start or None)"""
    n = len(MARK) + 48
    return (bytes(R[:-n]), struct.unpack('>12f', R[-48:])) if R[-n:-48] == MARK else (bytes(R), None)
def _at(dol, a, n):
    for i in range(18):
        o, b, z = (struct.unpack_from('>I', dol, x + 4 * i)[0] for x in (0, 0x48, 0x90))
        if z and b <= a and a + n <= b + z: return o + a - b
    raise ValueError('main.dol has nothing at %08x' % a)
def numbers(dol, pack):
    """the stage numbers whose start a pack uses"""
    n = pack.split('@')[0].lower(); f = lambda i: _at(dol, PATHS + 0xa0 * i, 48); own = [i for i in range(34) if bytes(dol[f(i):f(i) + 48]).split(b'\0')[0] == b'stage/' + n.encode()]
    return own or [SHARED[n]][:1] if own or n in SHARED else []
