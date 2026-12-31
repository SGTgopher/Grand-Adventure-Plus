import hashlib, os, struct, zlib, sys
STOCK_MD5 = 'd420b9a1d3bf4f30f1430829bd9baa44'; JP_MD5 = 'ef3263baa93c07380533a22b1c9e672f'; RESULT_MD5 = '3a75a109d0b356e95adaeb64444da1d4'
COPIES = [(90112, 606591, 0x26AB800, 544768), (90409, 364206, 0x2730800, 362496), (90587, 1921064, 0x2789000, 1574912), (91549, 604218, 0x2909800, 546816)]
def copies(jp):
    out = []
    for sec, sz, jo, js in COPIES:
        jp.seek(jo); jb = jp.read(js); assert len(jb) == js
        out.append((0x5800 + sec * 2048, jb + bytes(sz - js)))
    return out
def make_delta(stock_path, jp_path, kij10_path, delta_path):
    """author tool: compute the residual sectors"""
    S = open(stock_path, 'rb'); K = open(kij10_path, 'rb'); J = open(jp_path, 'rb'); cp = copies(J)
    runs = []; off = 0; CH = 1 << 20
    while True:
        sb = S.read(CH); kb = K.read(CH)
        if not sb: break
        b = bytearray(sb)
        for co, cb in cp:
            s = max(off, co); e = min(off + len(sb), co + len(cb))
            if s < e: b[s - off:e - off] = cb[s - co:e - co]
        if bytes(b) != kb:
            for i in range(0, len(kb), 2048):
                if bytes(b[i:i + 2048]) != kb[i:i + 2048]:
                    o = off + i
                    if runs and runs[-1][0] + len(runs[-1][1]) == o: runs[-1][1] += kb[i:i + 2048]
                    else: runs.append([o, bytearray(kb[i:i + 2048])])
        off += len(sb)
    raw = struct.pack('>I', len(runs)) + b''.join(struct.pack('>QI', o, len(d)) + bytes(d) for o, d in runs)
    open(delta_path, 'wb').write(b'K10D' + zlib.compress(raw, 9)); return len(raw)
def recipe_delta(delta_path, runs_dir, out_path):
    """author tool (r160b): K10D -> K10R, every run replaced by its recipe (runs_dir/k10run_<k>_<offset>.bin.prc from mkrecipe.py)"""
    d = open(delta_path, 'rb').read(); assert d[:4] == b'K10D'; raw = zlib.decompress(d[4:]); n = struct.unpack('>I', raw[:4])[0]; p = 4
    out = bytearray(b'K10R' + struct.pack('>I', n))
    for k in range(n):
        o, l = struct.unpack('>QI', raw[p:p + 12]); p += 12; p += l
        r = open(os.path.join(runs_dir, 'k10run_%03d_%010x.bin.prc' % (k, o)), 'rb').read(); out += struct.pack('>QI', o, len(r)) + r
    open(out_path, 'wb').write(bytes(out)); return len(out)
def read_runs(delta_path, stock_path, jp_path):
    """K10D: the changed sectors themselves; K10R (r160b): one recipe per run, rebuilt from the two stock archives"""
    d = open(delta_path, 'rb').read(); runs = []
    if d[:4] == b'K10D':
        raw = zlib.decompress(d[4:]); n = struct.unpack('>I', raw[:4])[0]; p = 4
        for _ in range(n):
            o, l = struct.unpack('>QI', raw[p:p + 12]); p += 12; runs.append((o, raw[p:p + l])); p += l
        return runs
    assert d[:4] == b'K10R'; n = struct.unpack('>I', d[4:8])[0]; p = 8
    import recipe
    R = recipe.Refs([stock_path, jp_path])
    try:
        for _ in range(n):
            o, l = struct.unpack('>QI', d[p:p + 12]); p += 12; runs.append((o, recipe.apply(d[p:p + l], R))); p += l
    finally: R.close()
    return runs
def build(stock_path, jp_path, out_path, delta_path, progress=None):
    runs = read_runs(delta_path, stock_path, jp_path)
    J = open(jp_path, 'rb'); patches = copies(J) + runs; patches.sort()
    S = open(stock_path, 'rb'); O = open(out_path, 'wb'); S.seek(0, 2); total = S.tell(); S.seek(0); pos = 0
    m = hashlib.md5()
    for o, b in patches + [(total, b'')]:
        while pos < o:
            c = S.read(min(1 << 22, o - pos)); assert c; O.write(c); m.update(c); pos += len(c)
            if progress: progress(pos, total)
        S.seek(o + len(b)); O.write(b); m.update(b); pos = o + len(b)
    O.close()
    if m.hexdigest() != RESULT_MD5: raise ValueError('kij10 rebuild md5 mismatch: ' + m.hexdigest())
    return m.hexdigest()
if __name__ == '__main__':
    if sys.argv[1] == 'delta': print(make_delta(*sys.argv[2:6]))
    elif sys.argv[1] == 'recipes': print(recipe_delta(*sys.argv[2:5]))
    else: print(build(*sys.argv[2:6]))
