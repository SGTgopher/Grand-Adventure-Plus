import sys, struct, re

VOICE = re.compile(r'(be|bf|bm|bs|bt|cm|fw|mx|rt|tw|we|wm|ws|wx)_[a-z]{3,4}_\d+\.adx$')
AL = 0x800
al = lambda x: (x + AL - 1) // AL * AL

def toc(f):
    f.seek(0); h = f.read(8); assert h[:4] == b'AFS\0'; n = struct.unpack('<I', h[4:])[0]
    t = f.read(8 * n + 8); ents = [struct.unpack('<II', t[8 * i:8 * i + 8]) for i in range(n)]; nt = struct.unpack('<II', t[8 * n:8 * n + 8])
    f.seek(nt[0]); names = f.read(nt[1]); assert len(names) == 48 * n, (len(names), n)
    return n, ents, names

def main(base_p, jp_p, out_p):
    B = open(base_p, 'rb'); J = open(jp_p, 'rb')
    n, ents, names = toc(B); jn, jents, jnames = toc(J)
    assert jn == 1528 and n >= 878, (jn, n)
    nm = lambda tab, i: tab[48 * i:48 * i + 32].split(b'\0')[0].decode('latin1')
    jidx = {nm(jnames, i): i for i in range(jn)}
    rep = {i: jidx[nm(names, i)] for i in range(878) if VOICE.match(nm(names, i)) and nm(names, i) in jidx}
    first = ents[0][0]; pos = first; newents = []
    for i in range(n):
        s = jents[rep[i]][1] if i in rep else ents[i][1]
        newents.append((pos, s)); pos = al(pos + s)
    nt_off = pos; nn = bytearray(names)
    with open(out_p, 'wb') as O:
        O.write(b'AFS\0' + struct.pack('<I', n) + b''.join(struct.pack('<II', o, s) for o, s in newents) + struct.pack('<II', nt_off, len(nn)))
        O.write(bytes(first - O.tell()))
        for i, (o, s) in enumerate(newents):
            src, (so, ss) = (J, jents[rep[i]]) if i in rep else (B, ents[i])
            src.seek(so); d = src.read(ss); assert len(d) == ss == s and d[:2] == b'\x80\x00', (i, nm(names, i))
            assert O.tell() == o; O.write(d); O.write(bytes(al(o + s) - (o + s)))
        assert O.tell() == nt_off
        O.write(bytes(nn)); O.write(bytes(al(len(nn)) - len(nn)))
        total = O.tell()
    kept = [nm(names, i) for i in range(878) if VOICE.match(nm(names, i)) and i not in rep]
    print('mkbgm: %d of %d stock character voice lines replaced by the JP recording, %d EN-only kept; %d files, %d bytes (was %d)' % (
        len(rep), len(rep) + len(kept), len(kept), n, total, B.seek(0, 2)))
    return rep, kept

if __name__ == '__main__':
    main(*sys.argv[1:4])
