import struct
EN_FIX = [48, 164, 84, 148, 52, 0]
EN_NC = [11, 10, 11, 11, 12, 4]
JP_FIX = [80, 96, 196, 112, 148, 84, 0]
EN_TAIL = [0, 1, 0, 0, 0, 0]
JP_TAIL = [0, 0, 1, 0, 0, 0, 0]
def _anim(d, o, nc):
    cnt = list(struct.unpack('>%dI' % nc, d[o:o + 4 * nc])); o += 4 * nc
    curves = []
    for c in cnt:
        curves.append(d[o:o + 24 * c]); o += 24 * c
    return curves, o
def parse(d, jp):
    nh = 9 if jp else 8
    hdr = list(struct.unpack('>%dI' % nh, d[:4 * nh])); o = 4 * nh
    FIX, TAIL = (JP_FIX, JP_TAIL) if jp else (EN_FIX, EN_TAIL)
    tabs = []
    for t, n in enumerate(hdr[2:]):
        rs = []
        for i in range(n):
            fx = d[o:o + FIX[t]]; o += FIX[t]
            curves, o = _anim(d, o, 18 if jp else EN_NC[t])
            tail = b''
            if TAIL[t]:
                k = struct.unpack('>I', d[o:o + 4])[0]; tail = d[o:o + 4 + 44 * k]; o += 4 + 44 * k
            rs.append(dict(fix=fx, curves=curves, tail=tail))
        tabs.append(rs)
    assert o == len(d), ('parse did not consume the file', o, len(d))
    return hdr, tabs
def build(hdr, tabs, jp=False):
    out = bytearray(struct.pack('>%dI' % len(hdr), *hdr))
    for t, rs in enumerate(tabs):
        for r in rs:
            out += r['fix']
            out += struct.pack('>%dI' % len(r['curves']), *[len(c) // 24 for c in r['curves']])
            for c in r['curves']: out += c
            out += r['tail']
    return bytes(out)
