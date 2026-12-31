import os
import sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from esoget import *
EN_SZ = [40,40,40,40,44,16,36,8,8,8,8,8,8,40,36,36,64,52,32,12]
JP_SZ = [40,40,40,40,44,16,12,36,24,8,8,8,8,8,8,40,64,52,32,12]
def split(e, jp):
    sz = JP_SZ if jp else EN_SZ
    hdr = list(struct.unpack('>20I', e[:80])); o = 80; tabs = []
    for i, n in enumerate(hdr):
        if i < 20 and sz[i] is not None:
            tabs.append(e[o:o + n * sz[i]]); o += n * sz[i]
        else:
            tabs.append(None); return hdr, tabs, o
    return hdr, tabs, o
if __name__ == '__main__':
    for apf, pk, jp in ((EN, sys.argv[1], 0), (JP, sys.argv[2], 1)):
        e = get(apf, pk + '.PAC', pk + '_EDITSCENE.ESD')
        hdr, tabs, o = split(e, jp)
        print('==', 'JP' if jp else 'EN', pk, len(e), 'hdr', hdr, 'parsed to', hex(o))
        for i, t in enumerate(tabs):
            if t is None: break
            sz = (JP_SZ if jp else EN_SZ)[i]
            recs = [t[k:k + sz] for k in range(0, len(t), sz)]
            def fmt(r):
                out = []
                for k in range(0, len(r), 4):
                    w = r[k:k+4]
                    if 32 <= w[0] < 127 and all(32 <= c < 127 or c == 0 for c in w):
                        s = r[k:].split(b'\0')[0]
                        if len(s) >= 3:
                            out.append('"%s"' % s.decode('latin1')); continue
                    out.append(w.hex())
                return ' '.join(out)
            print(' T%d (%d x %d)' % (i, len(recs), sz))
            for r in recs[:60]: print('    ', fmt(r)[:160])
