import os, struct
import numpy as np
import ga_assets
def _dir_records(buf):
    """{member name: (kind, type, grp, slot)} of a big-endian pack directory"""
    at = 0x20 if buf[0x20:0x24] == bytes([0, 3, 0x12, 0]) else 0x800 if buf[0x800:0x804] == bytes([0, 3, 0x12, 0]) else None
    if at is None or buf[2:4] == b' \0': return {}
    d = ga_assets._lz_dir(buf, at); out = {}
    for i in range(0, len(d) - 32, 4):
        if d[i + 8] in (0x6e, 0x78, 0x79, 0x7a, 0x7b) and d[i + 9:i + 12] == b'\0\0\0':
            nm = bytes(d[i + 28:i + 76]).split(b'\0')[0]
            if not (nm and b'.' in nm and all(32 <= c < 127 for c in nm)): continue
            out.setdefault(nm.decode(), struct.unpack('>4I', d[i + 12:i + 28]))
    return out
class StageObject:
    made = None
    marker = None
    def __init__(s, key, otype, gmf, gaf, pos, rot, scale, flags, rec=None, fixed=False):
        """rec: its record's number in OBJ_REG (None: placed by no record); fixed: scenery that ignores its placement so far"""
        s.key, s.otype, s.gmf, s.gaf, s.flags, s.rec, s.fixed = key, otype, gmf, gaf, flags, rec, fixed
        s.put(pos, rot, scale); s.home = s.state()

    def put(s, pos, rot, scale):
        """scale 0: taken off the stage (ga_objects.py)"""
        s.pos, s.rot, s.scale = (np.array(v, float) for v in (pos, rot, scale)); s.on = bool(s.scale.any()); s.size = s.scale if s.on else getattr(s, 'size', np.ones(3)); s.M = matrix(s.pos, s.rot, s.size)
    def state(s): return tuple(tuple(float(x) for x in v) for v in (s.pos, s.rot, s.scale))
HEAD, REC = 1920, 1416
def rotation(r):
    """turn about x, then y, then z (radians), as the game does it"""
    (a, b, c), S, C = r, np.sin(r), np.cos(r)
    return (np.array([[C[2], -S[2], 0], [S[2], C[2], 0], [0, 0, 1]]) @ np.array([[C[1], 0, S[1]], [0, 1, 0], [-S[1], 0, C[1]]])
            @ np.array([[1, 0, 0], [0, C[0], -S[0]], [0, S[0], C[0]]]))
def matrix(pos, rot, scale):
    M = np.eye(4); M[:3, :3] = rotation(np.asarray(rot, float)) @ np.diag(np.asarray(scale, float)); M[:3, 3] = pos; return M
def records(R):
    """[(object type, position, turn, scale, uses its placement)] of an OBJ_REG"""
    out = []
    for k in range(struct.unpack('>I', R[1904:1908])[0]):
        b = R[HEAD + REC * k:HEAD + REC * (k + 1)]; t, w, _, f2 = struct.unpack('>4I', b[:16]); v = np.array(struct.unpack('>9f', b[0xa0:0xc4]))
        v[~np.isfinite(v)] = 0
        if not v[6:].any(): v[6:] = 1
        out.append((t, v[:3], v[3:6], v[6:], bool(w & 2 and f2 & 0x40)))
    return out
def write(R, edits):
    """OBJ_REG bytes with records placed anew: edits {record number: (position, turn, scale)}. Fixed scenery gets the flag that makes the
    game use its placement. Everything else stays byte for byte. Keys (kind, number) are places (ga_places.py)."""
    if any(isinstance(k, tuple) for k in edits): import ga_places; R = ga_places.write(R, {k: v for k, v in edits.items() if isinstance(k, tuple)}); edits = {k: v for k, v in edits.items() if not isinstance(k, tuple)}
    out = bytearray(R); n, = struct.unpack('>I', R[1904:1908])
    for k, (p, r, s) in edits.items():
        if not 0 <= k < n: raise ValueError('the stage has no record %d' % k)
        v = [float(x) for x in (*p, *r, *s)]
        if not all(np.isfinite(v)): raise ValueError('a placement that is not a number')
        o = HEAD + REC * k; w, f1, f2 = struct.unpack('>3I', R[o + 4:o + 16])
        if not w & 2: f1 = f2 = 0
        struct.pack_into('>3I', out, o + 4, w | 2, f1, f2 | 0x40); struct.pack_into('>9f', out, o + 0xa0, *v)
    return bytes(out)
