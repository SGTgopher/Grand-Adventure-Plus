import os, re, struct, zlib
import fsmlib, smkmodel, lzpatch

BANK = {'LUF': 'LUF', 'LUFE': 'LUF_E', 'ZOR': 'ZOR', 'NAM': 'NAM', 'USO': 'USO', 'SNJ': 'SNJ', 'SNJM': 'SNJ', 'SNJW': 'SNJ_W', 'CHO': 'CHO', 'NIC': 'NIC',
        'SMK': 'SMK', 'CRC': 'CRC', 'BON': 'BON', 'MHK': 'MHK', 'ARN': 'ARN', 'ENL': 'ENL', 'SYN': 'SYN', 'KRK': 'KRK', 'BGY': 'BGY', 'KRO': 'KRO'}
ENL = [(0xc8, 0x801f, 0x83cf), (0xca, 0x8020, 0x83d0), (0xcc, 0x8021, 0x83d1), (0xce, 0x8022, 0x83d2), (0xd0, 0xffff, 0x83d3), (0xd2, 0xffff, 0x83d4),
       (0xd4, 0xffff, 0x83d5), (0xd6, 0xffff, 0x83d6), (0xd8, 0xffff, 0x83d7), (0xda, 0x801f, 0x83d8), (0xdc, 0xffff, 0x83d9), (0xe6, 0xffff, 0x83da),
       (0x102, 0x8279, 0x83db), (0x104, 0x827a, 0x83dc), (0x106, 0x827b, 0x83dd), (0x108, 0xffff, 0x83de), (0x10a, 0xffff, 0x83df), (0x10c, 0xffff, 0x83e0),
       (0x10e, 0xffff, 0x83e1), (0x112, 0x8279, 0x83e2), (0x114, 0xffff, 0x83e3)]

def _hdbd(pk):
    """HD (decompressed) and BD (raw data) of a <B>_1P_C pack: HD = member at 0x1000, BD located through the pack directory"""
    raw, comp = struct.unpack('<II', pk[0x1004:0x100c]); s = bytes(pk[0x1020:0x1020 + comp])
    hd = zlib.decompress(s) if pk[0x1001] == 7 else fsmlib.lz_decompress(s, raw)
    _, d = smkmodel._dir(pk, 0x800); k = re.search(rb'[A-Za-z0-9_]+\.BD\0', d).start(); X, sz = struct.unpack('>II', d[k - 28:k - 20])
    return hd, bytes(pk[0x1000 + X * 0x800 + 0x20: 0x1000 + X * 0x800 + sz])

def gallery(O, stock_apf, parts_dir, nxt):
    O.seek(0); head = O.read(0x5800); _, d = smkmodel._dir(head, 0x800); S = open(stock_apf, 'rb')
    for pb in sorted(set(re.findall(rb'(VOICE_[A-Z]{3})\.PAC\0', d))):
        pn = pb.decode() + '.PAC'; off, sz = smkmodel.locate(O, pn); O.seek(off); pk = O.read(sz)
        f = fsmlib.Fsm(pk); mem, base = fsmlib.fsm_members(pk, f); streams = {}; done = []
        for nm, i, X, st in mem:
            m = re.match(r'OGA2_([A-Z]+)\.(MSX|SAMP)$', nm)
            if not m or m.group(1) not in BANK: continue
            b = BANK[m.group(1)]; raw, comp = struct.unpack('<II', st[4:12]); cur = zlib.decompress(st[0x20:0x20 + comp])
            o2, s2 = smkmodel.locate(S, '%s_1P_C.PAC' % b); S.seek(o2); shd, sbd = _hdbd(S.read(s2))
            if cur != (shd if m.group(2) == 'MSX' else sbd): print('r157: %s %s differs from the stock bank - left' % (pn, nm)); continue
            nhd, nbd = _hdbd(open(os.path.join(parts_dir, 'voice_%s_1p_c.pac' % b.lower()), 'rb').read())
            streams[nm] = fsmlib.zmember(nhd if m.group(2) == 'MSX' else nbd); done.append(nm)
        if not streams: continue
        new = fsmlib.fsm_build(pk, f.dir, streams); g = fsmlib.Fsm(new); chk, _ = fsmlib.fsm_members(new, g)
        for nm, i, X, st in chk:
            if nm in streams: assert st[:len(streams[nm])] == streams[nm], nm
        nxt = smkmodel.put(O, pn, new, nxt); print('r157: %s gallery bank = battle bank (%s), %d -> %d bytes' % (pn, ', '.join(done), len(pk), len(new)))
    S.close(); return nxt

def enel(O):
    n = 0
    for pack in ('ENL_1P_A.PAC', 'ENL_2P_A.PAC'):
        off, sz = smkmodel.locate(O, pack); O.seek(off); pk = bytearray(O.read(sz)); src_d, d = smkmodel._dir(pk, 0x800)
        i = d.find(b'ENL_STATUS.BIN\0') - 28; X, msz = struct.unpack('>II', d[i:i + 8]); p = 0x1000 + X * 0x800; raw, comp = struct.unpack('<II', pk[p + 4:p + 12])
        assert raw == 352 and msz == 0x20 + comp, (pack, raw, msz, comp)
        old = zlib.decompress(bytes(pk[p + 0x20:p + 0x20 + comp])) if pk[p + 1] == 7 else fsmlib.lz_decompress(bytes(pk[p + 0x20:p + 0x20 + comp]), raw)
        new = bytearray(old)
        for o, a, b in ENL:
            assert struct.unpack('>H', old[o:o + 2])[0] == a, (pack, hex(o), hex(a)); struct.pack_into('>H', new, o, b)
        room = (0x20 + comp + 0x7ff) // 0x800 * 0x800 - 0x20
        if pk[p + 1] == 7: z = zlib.compress(bytes(new), 9)
        else:
            z = fsmlib.lz_compress(bytes(new), False)
            if len(z) > room: z = lzpatch.patch(bytes(pk[p + 0x20:p + 0x20 + comp]), bytes(old), bytes(new), fsmlib.lz_decompress)
            assert fsmlib.lz_decompress(z, 352) == bytes(new)
        assert len(z) <= room, (pack, len(z), room)
        pk[p + 4:p + 12] = struct.pack('<II', 352, len(z)); pk[p + 0x20:p + 0x20 + room] = z + bytes(room - len(z))
        nd = bytearray(d); struct.pack_into('>I', nd, i + 4, 0x20 + len(z)); smkmodel._put_dir(pk, 0x800, src_d, d, bytes(nd), 0x800 - 0x20, 24)
        assert len(pk) == sz; O.seek(off); O.write(pk); n += 1
        print('r157: %s ENL_STATUS.BIN - %d stream slots set to the JP lines (member %d -> %d bytes)' % (pack, len(ENL), comp, len(z)))
    return n
