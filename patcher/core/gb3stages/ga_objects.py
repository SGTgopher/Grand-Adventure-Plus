import json, struct
HEAD, REC, COUNT, LATER, MARK = 1920, 1416, 1904, 0x10000, b'GA+MADE1'
HOLE = (3000.0, -2000.0, 3000.0), 0.01
NEEDED = {int(x, 16) for x in '''3 5 87 8e a9 ac 117 180 210 212 29b 30c 322 402 420 480 481 48f 49a 49b 509 50a 50f 591 59c 59d 59f 5a1 5a2 5a7 5a8 605 606 607 608 612 687 688 689 68a 68d 68e 68f 690 691 692 693 694 695 786 79c 79e 79f 801 805 809 80a 80c 80d 887 88a 88c 900 919 920 921 92c 985 9ac 9ad 9af a03 a04 a20 a23 a31 a56'''.split()}
def split(R):
    """(the layout file as the game wants it, [what each added record was made from])"""
    if R[-8:] != MARK: return bytes(R), []
    n, = struct.unpack('>I', R[-12:-8]); return bytes(R[:-12 - n]), json.loads(bytes(R[-12 - n:-12]))
def join(R, made): j = json.dumps(made, sort_keys=True).encode(); return bytes(R) + j + struct.pack('>I', len(j)) + MARK if made else bytes(R)
def offsets(R, k):
    """[(where in the file, value)] of the offsets record k holds"""
    r = HEAD + REC * k; out = [(r + o, struct.unpack_from('>I', R, r + o)[0]) for o in (0x20, 0x24, 0x28, 0x2c)]
    out += [(r + 0x5c * j + 0x150, struct.unpack_from('>I', R, r + 0x5c * j + 0x150)[0]) for j in range(8) if R[r + 0x5c * j + 0x136] in (2, 4, 5)]
    return [x for x in out if x[1]]
def count(R): return struct.unpack_from('>I', R, COUNT)[0]
def take_off(R, ks):
    out = bytearray(R)
    for k in ks: o = HEAD + REC * k + 4; struct.pack_into('>I', out, o, struct.unpack_from('>I', out, o)[0] | LATER)
    return bytes(out)
def append(R, recs):
    """the file with more records (each 1416 bytes, its offsets as in R)"""
    if not recs: return bytes(R)
    n = count(R); end = HEAD + REC * n; out = bytearray(R[:end]) + b''.join(recs) + R[end:]; struct.pack_into('>I', out, COUNT, n + len(recs)); more = REC * len(recs)
    for k in range(n + len(recs)):
        for o, v in offsets(out, k):
            if v >= end: struct.pack_into('>I', out, o, v + more)
    return bytes(out)
def record(R, k): return bytes(R[HEAD + REC * k:HEAD + REC * (k + 1)])
OFF = (0.0, 0.0, 0.0)
def write(R, edits, made, figures=()):
    """the layout file with everything the editor changed. edits {key: (position, turn, scale)}: a record's number (scale 0: taken off), a place
    (ga_places.py) or ('copy', n); made {n: {'rec': k} or what borrow() gave}: what copy n is made from; figures: numbers of records that can be left out for good"""
    import ga_places, ga_stage
    gone = [k for k, v in edits.items() if isinstance(k, int) and v[2][0] == 0]; there = {k: v for k, v in edits.items() if not (isinstance(k, tuple) and k[0] == 'copy') and k not in gone}
    copies = sorted((k[1], v) for k, v in edits.items() if isinstance(k, tuple) and k[0] == 'copy' and v[2][0]); n = count(R); recs = []; notes = []
    alone = next((made[c] for c, _ in copies if made[c].get('alone')), None)
    if alone: figures = {k for k in gone if struct.unpack('>I', record(R, k)[:4])[0] not in NEEDED}
    base = max([struct.unpack('>I', record(R, k)[:4])[0] for k in range(n)] or [0]) & 0xf00; types = {}
    for i, (c, v) in enumerate(copies):
        m = dict(made[c])
        if 'pack' in m:
            what = m['root'], m['pack'], m['rec']; m['type'] = types.setdefault(what, base + 0xd0 + len(types)); recs.append(struck(plain(bytes.fromhex(m['record']), m['type']), m.get('hit')))
            if len(types) > 0x2f: raise ValueError('too many different objects from other stages')
        else:
            r = bytearray(record(R, m['rec'])); struct.pack_into('>I', r, 4, struct.unpack_from('>I', r, 4)[0] & ~LATER); recs.append(bytes(r))
        notes.append(m); there[n + i] = v
    new = append(R, recs)
    for i, m in enumerate(notes):
        if m.get('wall'): new = bytearray(new); struct.pack_into('>I', new, HEAD + REC * (n + i) + 0x28, len(new)); new = bytes(new) + struct.pack('>9f8B2I', *m['wall'], 0, 2, 0xff, 0, 0, 0, 0, 0, 0, 0)
    L = ga_stage.records(R); hole = {k: (HOLE[0], L[k][2], (HOLE[1],) * 3) for k in gone if k not in figures}
    out = join(take_off(ga_stage.write(new, {**{k: v for k, v in there.items() if isinstance(k, int)}, **hole}), [k for k in gone if k in figures]), notes)
    if alone: out = bytearray(out); [out.__setitem__(slice(int(o), int(o) + len(h) // 2), bytes.fromhex(h)) for o, h in alone['head'].items()]
    return ga_places.write(bytes(out), {k: v for k, v in there.items() if isinstance(k, tuple)})
def plain(r, typ):
    """a record that only stands there: another stage's, without its offsets, its code's flags and its trigger parts"""
    r = bytearray(r); f1, f2 = struct.unpack_from('>2I', r, 8); struct.pack_into('>4I', r, 0, typ, 2, f1 & 0x02401000, 0x40 | f2 & 0x80000010); r[0x10:0x30] = bytes(0x20)
    for j in range(8):
        if r[0x5c * j + 0x136] in (2, 4, 5): struct.pack_into('>I', r, 0x5c * j + 0x150, 0); r[0x5c * j + 0x136] = 0
    return bytes(r)
def struck(r, size):
    """the record of a figure fighters can hit, as Loguetown's Alvida has it: the flags and, from +0xc4, the box around it (half as wide, how high)"""
    if not size: return r
    w, h = size; r = bytearray(r); struct.pack_into('>2I', r, 8, 0x20200000, 0x8040); struct.pack_into('>6f', r, 0xc4, -w, 0, -w, w, h, w); return bytes(r)
def put_in(buf, T, made, read):
    """(pack with the models of other stages' objects, its OBJ_TYP with their types): made: the notes of the layout file, read(path) -> bytes"""
    import ga_stage
    new = {m['type']: m for m in made if 'pack' in m}
    if not new: return buf, T
    top = lambda k: 1 + max([v[1] for v in ga_stage._dir_records(buf).values() if v[0] == k and v[2] < 0x1000] or [-1]); num, mo = top(0x21), top(0x22); L = sorted(new.items()); moving = {t: mo + i for i, t in enumerate(t for t, m in L if m.get('gaf'))}
    buf = add_models(buf, [('X%02d_%s' % (i, m['gmf']), num + i, t, source(m, 'gmf', read)) for i, (t, m) in enumerate(L)] + [('X%02d_%s' % (i, m['gaf']), moving[t], t, source(m, 'gaf', read), 0x22) for i, (t, m) in enumerate(L) if m.get('gaf')])
    return buf, add_types(T, [(t, num + i, bytes.fromhex(m['kind']) if not m.get('hit') else (lambda k: k[:12] + struct.pack('>I', 9) + k[16:])(bytes.fromhex(m['kind'])), moving.get(t)) for i, (t, m) in enumerate(L)])
def source(m, what, read=None):
    """the model ('gmf') or motion ('gaf') a note names, as this game reads it"""
    if m['root'].endswith('GB3_JP'): import ga_gb3stage; return ga_gb3stage.converted(m['root'], m['pack'], m[what])
    p = '%s/apf/%s/%s' % (m['root'], m['pack'], m[what])
    if read: d = read(p)
    else:
        import ga_build
        with open(ga_build.source_path(p), 'rb') as f: d = f.read()
    if what == 'gmf' and m.get('skin'): import ga_gb3stage; d = ga_gb3stage.reskin(d, m['skin'], read)
    return d
def add_types(T, new):
    """OBJ_TYP with more types: new [(type, model number, another stage's 208-byte record, motion number or None)]"""
    n, = struct.unpack('>I', T[:4]); add = b''
    for typ, num, r, *mo in new:
        r = bytearray(r); struct.pack_into('>I', r, 8, typ); struct.pack_into('>I', r, 0x1c, num); r[0x3c:0x50] = b'\xff' * 0x14; mo and mo[0] is not None and struct.pack_into('>I', r, 0x3c, mo[0]); add += bytes(r)
    return struct.pack('>I', n + len(new)) + bytes(T[4:16 + 208 * n]) + add + bytes(T[16 + 208 * n:])
def add_models(buf, new):
    """a stage pack with more models: new [(member name, model number, type, bytes), and 0x22 for a motion]. The game finds a model by its number and its object type,
    both in the pack's directory"""
    import zlib, ga_build
    fsmlib = ga_build.fsmlib; at, le, unit, base, d, dz, recs = ga_build._pack_records(buf); pad = lambda b: b + bytes(-len(b) % 4)
    if le or at != 0x20: raise ValueError('this pack cannot take more files')
    nf, nt = struct.unpack('>II', buf[0x10:0x18]); recs = sorted(recs)
    if nf != len(recs): raise ValueError('the pack\'s directory is not what was expected')
    F = []
    for i, X, sz, nm, packed in recs:
        o = base + X * unit; F.append((nm, struct.unpack('>5I', d[i + 8:i + 28]), bytes(buf[o:o + sz])))
    if not any(f[1][1] == 0x21 and f[1][3] < 0x1000 for f in F): raise ValueError('this stage has no models of its own')
    like = next(f for f in F if f[1][1] == 0x21); p = recs[-1][0] + 28 + len(pad(recs[-1][3].encode('latin1') + b'\0')); tree = []; rest = p
    for _ in range(nt):
        mk, a, b = struct.unpack('>3I', d[rest:rest + 12])
        if mk != 0x10000000: raise ValueError('the pack\'s directory is not what was expected')
        nm = d[rest + 12:d.index(b'\0', rest + 12)]; tree.append((d[rest:rest + 12], bytes(nm))); rest += 12 + len(pad(bytes(nm) + b'\0'))
    where = max(i for i, f in enumerate(F) if f[1][1] == 0x21 and f[1][3] < 0x1000) + 1
    for j, (nm, num, typ, data, *kd) in enumerate(new):
        h = like[2][:0x20]; z = zlib.compress(data, 9) if h[1] == 7 else fsmlib.lz_compress(data, True)
        F.insert(where + j, (nm, (like[1][0], kd[0] if kd else 0x21, num, typ, 0), h[:4] + struct.pack('<II', len(data), len(z)) + h[12:0x20] + z))
    names = [f[0].encode('latin1') for f in F] + [t[1] for t in tree]; at_ = 0; head = b''
    for nm in names: head += struct.pack('>H', at_); at_ += len(pad(nm + b'\0'))
    out = bytearray(pad(head)); pos = 0; lay = []
    for nm, v, st in F:
        out += struct.pack('>3I', 0, pos // unit, len(st)) + struct.pack('>5I', *v) + pad(nm.encode('latin1') + b'\0'); lay.append(pos); pos = (pos + len(st) + unit - 1) // unit * unit
    for h, nm in tree: out += h + pad(nm + b'\0')
    out += d[rest:]; z = fsmlib.lz_compress(bytes(out), False); new_ = bytearray(buf[:0x20]); struct.pack_into('>III', new_, 0x10, len(F), nt, len(z) + 0x20)
    h = bytearray(buf[0x20:0x40]); struct.pack_into('<II', h, 4, len(out), len(z)); new_ += h + z; new_ += bytes(-(len(new_) - 0x20) % unit); start = len(new_)
    for (nm, v, st), p in zip(F, lay): new_ += bytes(start + p - len(new_)) + st
    return bytes(new_) + bytes(-len(new_) % unit)
