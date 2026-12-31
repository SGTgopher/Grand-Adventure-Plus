import sys, struct
ADD = ['bt_enl_%d.adx' % i for i in range(1, 10)] + ['bf_enl_1.adx', 'bf_enl_2.adx', 'we_enl_4.adx'] + ['tw_enl_%d.adx' % i for i in range(1, 8)] + ['fw_enl_1.adx', 'fw_enl_2.adx']
AL = 0x800
al = lambda x: (x + AL - 1) // AL * AL

def toc(f):
    f.seek(0); h = f.read(8); assert h[:4] == b'AFS\0'; n = struct.unpack('<I', h[4:])[0]
    t = f.read(8 * n + 8); ents = [struct.unpack('<II', t[8 * i:8 * i + 8]) for i in range(n)]; nt = struct.unpack('<II', t[8 * n:8 * n + 8])
    f.seek(nt[0]); names = f.read(nt[1]); assert len(names) == 48 * n, (len(names), n)
    return n, ents, names

def main(base_p, jp_p, out_p):
    B = open(base_p, 'rb'); J = open(jp_p, 'rb'); n, ents, names = toc(B); jn, jents, jnames = toc(J)
    assert n == 975 and jn == 1528, ('BASE must be the 975-file archive from mkbgm.py, JP the Grand Battle archive', n, jn)
    nm = lambda tab, i: tab[48 * i:48 * i + 32].split(b'\0')[0].decode('latin1'); jidx = {nm(jnames, i): i for i in range(jn)}
    assert not set(ADD) & {nm(names, i) for i in range(n)}
    first = ents[0][0]; pos = first
    for i, (o, s) in enumerate(ents): assert o == pos, ('BASE is not contiguous at file', i); pos = al(o + s)
    end_data = pos; nn = n + len(ADD); assert 8 + 8 * nn + 8 <= first
    newents = list(ents); data = []
    for a in ADD:
        o, s = jents[jidx[a]]; J.seek(o); d = J.read(s); assert len(d) == s and d[:2] == b'\x80\x00', a
        newents.append((pos, s)); data.append(d); pos = al(pos + s)
    nt = pos; nname = names + b''.join(jnames[48 * jidx[a]:48 * jidx[a] + 48] for a in ADD)
    with open(out_p, 'wb') as O:
        O.write(b'AFS\0' + struct.pack('<I', nn) + b''.join(struct.pack('<II', o, s) for o, s in newents) + struct.pack('<II', nt, len(nname)))
        O.write(bytes(first - O.tell())); B.seek(first); rem = end_data - first
        while rem:
            b = B.read(min(rem, 1 << 24)); assert b; O.write(b); rem -= len(b)
        for (o, s), d in zip(newents[n:], data):
            assert O.tell() == o; O.write(d); O.write(bytes(al(o + s) - (o + s)))
        assert O.tell() == nt; O.write(nname); O.write(bytes(al(len(nname)) - len(nname))); total = O.tell()
    print('enlbgm: %d Enel lines appended as files %d..%d; %d files, %d bytes' % (len(ADD), n, nn - 1, nn, total))

if __name__ == '__main__':
    main(*sys.argv[1:4])
