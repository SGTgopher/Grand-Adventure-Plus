import struct
BLK = {0: (8, 8, 4), 1: (8, 4, 8), 2: (8, 4, 8), 3: (4, 4, 16), 4: (4, 4, 16), 5: (4, 4, 16), 6: (4, 4, 32), 8: (8, 8, 4),
       9: (8, 4, 8), 14: (8, 8, 4)}
def data_size(fmt, w, h):
    bw, bh, bpp = BLK[fmt]
    return ((w + bw - 1) // bw * bw) * ((h + bh - 1) // bh * bh) * bpp // 8
def read(raw):
    n, to = struct.unpack('>II', raw[4:12]); out = []
    for i in range(n):
        ih, ph = struct.unpack('>II', raw[to + 8 * i:to + 8 * i + 8])
        hdr = bytes(raw[ih:ih + 0x24]); h, w, fmt, dp = struct.unpack('>HHII', hdr[:12])
        im = dict(w=w, h=h, fmt=fmt, hdr=hdr, data=bytes(raw[dp:dp + data_size(fmt, w, h)]), pal=None)
        if ph:
            ph_ = bytes(raw[ph:ph + 12]); pn, _, pf, pd = struct.unpack('>HHII', ph_)
            im['pal'] = dict(n=pn, fmt=pf, hdr=ph_, data=bytes(raw[pd:pd + 2 * pn]))
        out.append(im)
    return out
def write(images):
    n = len(images); out = bytearray(struct.pack('>III', 0x0020AF30, n, 12))
    table = len(out); out += bytes(8 * n)
    hdrs = []
    for im in images:
        ph = len(out) if im['pal'] else 0
        if im['pal']: out += bytes(12)
        ih = len(out); out += bytes(0x24); hdrs.append((ih, ph))
    for i, im in enumerate(images):
        ih, ph = hdrs[i]; struct.pack_into('>II', out, table + 8 * i, ih, ph)
        if im['pal']:
            out += bytes(-len(out) % 32); pd = len(out); out += im['pal']['data']
            p = bytearray(im['pal']['hdr']); struct.pack_into('>HHII', p, 0, im['pal']['n'], 0, im['pal']['fmt'], pd); out[ph:ph + 12] = p
        out += bytes(-len(out) % 64); dp = len(out); out += im['data']
        h = bytearray(im['hdr']); struct.pack_into('>HHII', h, 0, im['h'], im['w'], im['fmt'], dp); out[ih:ih + 0x24] = h
    out += bytes(-len(out) % 32)
    return bytes(out)
