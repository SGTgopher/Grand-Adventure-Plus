import sys, struct, re, collections
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msd, gafmerge
from esd2 import EN_SZ, JP_SZ, split

U = lambda b, o=0: struct.unpack('>I', b[o:o + 4])[0]
def recs(t, sz): return [t[k:k + sz] for k in range(0, len(t), sz)]

JP2EN_PHASE = {1: [1], 2: [1], 3: [2, 3], 4: [4], 5: [5], 6: [], 7: [6]}
ESD_TMAP = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 7: 6, 9: 7, 10: 8, 12: 9, 13: 10, 14: 12, 15: 13, 16: 16, 17: 17, 18: 18, 19: 19}
DUP_TABLES = {17}
RANM_DELAY = 75

MASK_A, MASK_B = 0x700000, 0x5880000
def ext_mask(v):
    return v | (MASK_A if v & 1 else 0) | (MASK_B if v & 0x200 else 0)

def shotmap(jt0):
    out, m = [], {}
    for k, r in enumerate(recs(jt0, 40)):
        m[k] = []
        for p in JP2EN_PHASE[U(r, 36)]:
            m[k].append(len(out))
            out.append(struct.pack('>I', len(out)) + r[4:36] + struct.pack('>I', p))
    return out, m

def conv_esd(j, log=print):
    jh, jt, end = split(j, 1)
    assert end == len(j), 'JP ESD not fully parsed'
    for t in (6, 8, 11):
        if jh[t] and t != 11: log('ESD: JP-only table %d (%d rows) dropped' % (t, jh[t]))
    s0, m = shotmap(jt[0])
    clash = [en for k, v in m.items() for en in v[:1] if len(v) == 2]
    assert len(clash) == 1, 'expected exactly one phase-3 shot'
    clash = clash[0]
    et = [b''] * 20; et[0] = b''.join(s0)
    for ji, ei in ESD_TMAP.items():
        if ji == 0: continue
        rows = []
        for r in recs(jt[ji], JP_SZ[ji]):
            if ji == 3 and r[4:15] == b'ex_count_ma': ranm = U(r, 36) + RANM_DELAY
            if ji == 3 and r[4:12] == b'ex_count': continue
            if ji == 12: r = r[:4] + struct.pack('>I', ext_mask(U(r, 4)))
            tgt = m[U(r)]
            for en in (tgt if ji in DUP_TABLES else tgt[:1]):
                rows.append(struct.pack('>I', en) + r[4:])
        if ji == 3:
            for en, nm in ((clash, b'r_anmb'), (clash + 1, b'r_anma')):
                rows.append(struct.pack('>I', en) + nm.ljust(32, b'\0') + struct.pack('>I', ranm))
            rows.sort(key=lambda r: U(r))
        et[ei] = b''.join(rows)
    hdr = [len(et[i]) // EN_SZ[i] for i in range(20)]
    out = struct.pack('>20I', *hdr) + b''.join(et)
    eh, et2, end2 = split(out, 0); assert end2 == len(out)
    return out, m

MSD_TMAP = {0: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5}
CURVES = {0: [0, 1, 2, 3, 4, 5, 6, 7, 8, None, 17],
          1: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
          2: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13],
          3: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13],
          4: [0, 1, 2, 3, 4, 5, 6, 7, 8, None, 14, 15],
          5: [0, 1, 2, 16]}
FIX = {0: lambda j: j[0:8] + j[40:80],
       1: lambda j: j[0:36] + j[68:196],
       2: lambda j: j[0:40] + bytes(4) + j[72:112],
       3: lambda j: j[0:76] + j[108:148] + j[76:108],
       4: lambda j: j[0:8] + j[40:84],
       5: lambda j: b''}
FX_COMMON = {'new_com_oughit': ('com_oughit', 19, 1), 'new_com_hit_blow_nom': ('com_hit_blow_nom', 15, 1),
             'new_com_hit_zan_big_b': ('com_hit_zan_big_b', 6, 1), 'new_com_hit_zan_nom_b': ('com_hit_zan_small_a', 9, 1),
             'com_blake_nom': ('gnp_brake_nomal', 86, 0), 'com_blowup_nom': ('gnp_sen_nomal', 111, 0),
             'com_blowup_suna': ('gnp_sen_sand', 115, 0), 'com_bound_nom': ('gnp_down_nomala', 94, 0),
             'com_dash_nom': ('gnp_dash_nomala', 76, 0), 'com_down_nom': ('gnp_down_nomala', 94, 0),
             'com_guard_buki': ('com_guard_buki', 64, 1), 'com_landing_nom': ('gnp_landing_nomal', 67, 0),
             'com_landing_suna': ('gnp_landing_sand', 71, 0), 'new_gnp_landing_nomal': ('gnp_landing_nomal', 67, 0),
             'new_gnp_ten_ground': ('gnp_ten_ground', 107, 0), 'new_gnp_wall_nomal': ('gnp_wall_nomal', 119, 0),
             'new_gnp_wallcrash_nomal': ('gnp_wallcrash_nomal', 128, 0)}

def conv_effect(fx, stats):
    nm = fx[:32].split(b'\0')[0].decode('latin1'); idx = U(fx, 32); flag = U(fx, 36)
    if nm in FX_COMMON:
        en, idx, flag = FX_COMMON[nm]; stats['fx common'] += 1
    elif nm.startswith('new_com') or nm.startswith('com_') or nm.startswith('new_gnp'):
        en = nm; stats['fx common WITHOUT EN mapping (kept): ' + nm] += 1
    else:
        en = nm[4:] if nm.startswith('new_') else nm; stats['fx own'] += 1
    return en.encode().ljust(32, b'\0') + struct.pack('>II', idx, flag) + fx[40:]

ACTOR_AS = 'wpo'

def conv_motions(tail, stats):
    """actor motion rows [u32 n] + n x 44 B, name at +4: 'e2xx' = own motion of the shot, four digits = slot of the fighter's battle motion file
    (the opponent, actor 'com'). EN has one slot more at 43, so JP 43..74 are EN 44..75 (every shared scene and all motion names agree)"""
    if not tail: return tail
    b = bytearray(tail); n = U(b)
    for k in range(n):
        o = 4 + 44 * k + 4; nm = bytes(b[o:o + 32]).split(b'\0')[0]
        if len(nm) == 4 and nm.isdigit():
            v = int(nm); assert v < 75, ('motion number without a known EN slot', v)
            if v >= 43: b[o:o + 4] = b'%04d' % (v + 1); stats['opponent motion numbers +1'] += 1
    return bytes(b)

def conv_msd(j, stats, code=None):
    jh, jt = msd.parse(j, 1)
    if jh[3]: stats['J1 rows dropped'] += jh[3]
    tabs = [[] for _ in range(6)]
    for ji, ei in MSD_TMAP.items():
        for r in jt[ji]:
            for k, c in enumerate(r['curves']):
                if c and k not in CURVES[ei]: stats['JP-only curve T%d c%d dropped' % (ei, k)] += 1
            fx = FIX[ei](r['fix'])
            if ei == 2:
                fx = conv_effect(fx, stats)
                nm = fx[:32].split(b'\0')[0]
                if code and nm.startswith(code.encode() + b'_'):
                    fx = (ACTOR_AS.encode() + nm[len(code):]).ljust(32, b'\0') + fx[32:]; stats['effect name %s_* -> %s_*' % (code, ACTOR_AS)] += 1
            if ei == 1 and code and fx[:32].split(b'\0')[0] == code.encode():
                fx = ACTOR_AS.encode().ljust(32, b'\0') + fx[32:]; stats['attacker actor %s -> %s' % (code, ACTOR_AS)] += 1
            tabs[ei].append(dict(fix=fx, curves=[r['curves'][k] if k is not None else b'' for k in CURVES[ei]], tail=conv_motions(r['tail'], stats) if ei == 1 else r['tail']))
    hdr = [jh[0], jh[1]] + [len(t) for t in tabs]
    out = msd.build(hdr, tabs)
    h2, t2 = msd.parse(out, 0); assert msd.build(h2, t2) == out
    return out

HANDLER = {'ESD': (0x20, 0, 0, 0), 'MSD': (0x21, 0, 0, 0), 'CFD': (0x22, 0, 0, 0), 'GMF': (0x23, 0, 1, 0), 'GAF': (0x24, 0, 0, 0)}

def convert(members, log=print):
    """members: {NAME: raw bytes} of the JP pack. Returns ordered list of (NAME, raw) for the EN pack."""
    stats = collections.Counter()
    esd = [n for n in members if n.endswith('_EDITSCENE.ESD')]; assert len(esd) == 1
    code = esd[0].split('_')[0].lower()
    e, m = conv_esd(members[esd[0]], log)
    jh, jt, _ = split(members[esd[0]], 1)
    dropped = {recs(jt[0], 40)[k][4:36].split(b'\0')[0].decode().upper() for k, v in m.items() if not v}
    out = [(esd[0], e)]
    for n in sorted(x for x in members if x.endswith('.MSD')):
        if n[:-4] in dropped: log('MSD %s: shot dropped (JP-only low-health extension)' % n); continue
        out.append((n, conv_msd(members[n], stats, code)))
    for n in sorted(x for x in members if x.endswith('.CFD')):
        if n[:-4] in dropped: continue
        out.append((n, members[n]))
    for n in sorted(x for x in members if x.endswith('.GMF')): out.append((n, members[n]))
    groups = collections.defaultdict(dict)
    for n in members:
        mm = re.fullmatch(r'(.+)_E2([0-9A-F]{2})\.GAF', n)
        if mm: groups[mm.group(1)][int(mm.group(2), 16)] = members[n]
        elif n.endswith('.GAF'): raise ValueError('unexpected GAF name %s' % n)
    for obj in sorted(groups):
        nm = ACTOR_AS.upper() if obj.lower() == code else obj
        out.append((nm + '.GAF', gafmerge.merge(groups[obj])))
    for k, v in sorted(stats.items()): log('  %-34s %d' % (k, v))
    return out
