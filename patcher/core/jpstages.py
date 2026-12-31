import sys, os, struct
sys.path.insert(0, '')
from stagesel import _hl, _Dol
from widescreen import A2

STAGES = {20: dict(alias=12, paths=('stage/mrj_j_0.pac', '', '', 'stage/mrj_a_9.pac', ''), keep=()),
          21: dict(alias=18, paths=('stage/sfx_j_0.pac', '', '', 'stage/sfx_j_9.pac', ''), keep='all')}
def _bl(site, t): return 0x48000001 | ((t - site) & 0x03fffffc)
REG_SITES = []
ID_CMPS = (0x80059738, 0x80127f9c, 0x801281a0, 0x80128320, 0x80128348, 0x80128414, 0x80128430, 0x8012846c, 0x80128580)
ID_READS = []
DROP_TYPES = {}
CAMFIX = {7: (0, 0x40b293fc, 0x410ed6b8, 0, 0x4004cccd, 0x3fb33333), 15: (0xbbfc1be4, 0x40d84373, 0xc14fb0d1, 0, 0x3fc00000, 0)}
CAM_MODE_SITES = (0x800bb460, 0x800bb604, 0x800bc164, 0x800bc494, 0x800bc514, 0x800bd22c, 0x800bd3b8)
LOG = bool(os.environ.get('JP_LOG'))
FLYER = {21: dict(type=0x81c, release=int(os.environ.get('PKLREL', '150')), cry=0x2724)}
if os.environ.get('STOCK9'): STAGES[21]['paths'] = STAGES[21]['paths'][:3] + ('stage/sfx_a_9.pac',) + STAGES[21]['paths'][4:]
if os.environ.get('STOCKSFX'): STAGES[21]['paths'] = ('stage/sfx_a_0.pac',) + STAGES[21]['paths'][1:]

def build(base):
    A = A2(base); P = []
    def hook(site, orig, lab_): P.append((site, orig, lab_))
    A.lab('REAL'); A.raw(0)
    A.lab('JPOK'); A.raw(0); A.raw(0); A.raw(0)
    for sid, st in STAGES.items():
        A.lab('REC%d' % sid)
        for p in st['paths']:
            b = p.encode().ljust(0x20, b'\0')
            for q in range(0, 0x20, 4): A.raw(struct.unpack('>I', b[q:q + 4])[0])
    if LOG:
        A.lab('LFMT')
        for w in struct.unpack('>8I', b'J path id %x slot %x real %x\n'.ljust(32, b'\0')): A.raw(w)
        A.lab('LOGS'); A.stwu(1, -0x90, 1); A.mflr(); A.stw(0, 0x94, 1); A.stmw(3, 0x10, 1)
        A.mr(5, 4); A.mr(4, 3); A.la(6, 'REAL'); A.lwz(6, 0, 6); A.la(3, 'LFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x10, 1); A.lwz(0, 0x94, 1); A.mtlr(); A.addi(1, 1, 0x90); A.blr()
    rh, rl = _hl(A.L['REAL'])
    jh, jl = _hl(A.L['JPOK'])
    A.lab('GET'); A.lwz(3, 16, 3); A.lis(4, jh); A.lwz(0, jl, 4); A.lis(4, rh); A.cmpwi(0, 0); A.beq('GNONE')
    for sid, st in STAGES.items():
        A.cmpwi(3, sid); A.bne('G%d' % sid); A.stw(3, rl, 4); A.li(3, st['alias']); A.blr(); A.lab('G%d' % sid)
    A.lab('GNONE'); A.li(0, 0); A.stw(0, rl, 4); A.blr()
    hook(0x8005a688, 0x80630010, 'GET')
    if LOG:
        A.lab('SFMT')
        for w in struct.unpack('>8I', b'J set id %x from %x\n'.ljust(32, b'\0')): A.raw(w)
    for lab_, v in (('SETX', 0), ('SETV', 1)):
        A.lab(lab_)
        if LOG:
            A.stwu(1, -0x90, 1); A.mflr(); A.stw(0, 0x94, 1); A.stmw(3, 0x10, 1)
            A.mr(5, 0); A.mr(4, 3); A.la(3, 'SFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
            A.lmw(3, 0x10, 1); A.lwz(0, 0x94, 1); A.mtlr(); A.addi(1, 1, 0x90)
        if not v: A.lis(4, jh); A.li(0, 0); A.stw(0, jl, 4); A.stw(0, jl + 4, 4); A.stw(0, jl + 8, 4)
        A.lwz(4, -30720, 13); A.b(0x80059ad8)
    hook(0x80059ad4, 0x808d8800, 'SETX')
    A.lab('SELH'); A.lis(12, jh); A.li(11, 0)
    A.cmpwi(26, 36); A.beq('SH1'); A.cmpwi(26, 37); A.bne('SH2')
    A.lab('SH1'); A.li(11, 1)
    A.lab('SH2'); A.stw(11, jl, 12); A.li(11, 0); A.cmpwi(26, 20); A.bne('SH3'); A.li(11, 1)
    A.lab('SH3'); A.stw(11, jl + 4, 12); A.li(11, 0); A.cmpwi(26, 23); A.bne('SH4'); A.li(11, 7)
    A.lab('SH4'); A.cmpwi(26, 25); A.bne('SH5'); A.li(11, 15)
    A.lab('SH5'); A.stw(11, jl + 8, 12); A.li(0, 0); A.b(0x801c98e8)
    hook(0x801c98e4, 0x38000000, 'SELH')
    A.lab('RNDH'); A.lis(12, jh); A.lwz(11, jl + 4, 12); A.cmpwi(11, 0); A.beq('RH1')
    A.cmpwi(3, 22); A.bne('RH2'); A.li(11, 15); A.stw(11, jl + 8, 12); A.b('RH1')
    A.lab('RH2'); A.cmpwi(3, 20); A.beq('RH0'); A.cmpwi(3, 21); A.bne('RH1')
    A.lab('RH0'); A.li(11, 1); A.stw(11, jl, 12)
    A.lab('RH1'); A.raw(0xbb61000c); A.b(0x80071c58)
    hook(0x80071c54, 0xbb61000c, 'RNDH')
    A.lab('FLAG'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.beq('FL0')
    A.cmplwi(3, 0x2000); A.beqlr()
    A.lab('FL0'); A.lwz(4, -30720, 13); A.b(0x80059808)
    if os.environ.get('FLAGHOOK'): hook(0x80059804, 0x808d8800, 'FLAG')
    A.lab('CAM7')
    for w in CAMFIX[7]: A.raw(w)
    A.lab('CAM15')
    for w in CAMFIX[15]: A.raw(w)
    A.lab('CFIX'); A.lis(12, jh); A.lwz(12, jl + 8, 12)
    for m in (7, 15):
        A.cmpwi(12, m); A.bne('CF%d' % m); A.la(3, 'CAM%d' % m); A.addi(4, 3, 12); A.b(0x800462b0); A.lab('CF%d' % m)
    A.b(0x800462b0)
    P.append((0x8004e974, 'call462b0', 'CFIX'))
    A.lab('SPT')
    for w in (0x40000000, 0, 0, 0, 0xbfc90fdb, 0): A.raw(w)
    A.lab('STRT'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 7); A.bne('ST0')
    A.cmpwi(4, 0); A.bne('ST0'); A.cmpwi(3, 20); A.bne('ST0'); A.la(12, 'SPT')
    for out, o in ((5, 0), (6, 12)):
        A.cmplwi(out, 0); A.beq('STS%d' % out)
        for q in range(3): A.lwz(0, o + 4 * q, 12); A.stw(0, 4 * q, out)
        A.lab('STS%d' % out)
    A.blr()
    A.lab('ST0'); A.raw(0x2c040001); A.b(0x800ad830)
    hook(0x800ad82c, 0x2c040001, 'STRT')
    A.lab('FOLW')
    if os.environ.get('CRASHTEST'): A.raw(0x7fe00008)
    A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.bne('CFIX')
    A.raw(0x9421fff0); A.b(0x800465f8)
    hook(0x800465f4, 0x9421fff0, 'FOLW')
    A.lab('GRAB'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.bne('GRB1')
    A.lwz(0, 0, 31); A.b(0x80047bd0)
    A.lab('GRB1'); A.bl('CFIX'); A.b(0x80047fdc)
    hook(0x80047bcc, 0x801f0000, 'GRAB')
    if os.environ.get('EYELOG'):
        A.lab('EFMT')
        for w in struct.unpack('>12I', b'E %x %x %x / %x %x %x mode %x\n'.ljust(48, b'\0')): A.raw(w)
        A.lab('ECNT'); A.raw(0)
        A.lab('ELOG'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.la(12, 'ECNT'); A.lwz(11, 0, 12); A.addi(11, 11, 1); A.stw(11, 0, 12); A.cmpwi(11, 300); A.blt('EL9'); A.li(11, 0); A.stw(11, 0, 12)
        A.lwz(31, -30744, 13); A.cmplwi(31, 0); A.beq('EL9')
        for i, o in enumerate((64, 68, 72, 88, 92, 96)): A.lwz(4 + i, o, 31)
        A.lwz(10, 0, 31); A.la(3, 'EFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lab('EL9'); A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100)
        A.raw(0x9421fff0); A.b(0x8004b248)
        hook(0x8004b244, 0x9421fff0, 'ELOG')
    if os.environ.get('BTNLOG'):
        A.lab('BFMT')
        for w in struct.unpack('>4I', b'B %x\n'.ljust(16, b'\0')): A.raw(w)
        A.lab('BLOG'); A.cmpwi(4, 0); A.beq('BL9')
        A.stwu(1, -0x90, 1); A.mflr(); A.stw(0, 0x94, 1); A.stmw(3, 0x10, 1)
        A.la(3, 'BFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x10, 1); A.lwz(0, 0x94, 1); A.mtlr(); A.addi(1, 1, 0x90)
        A.lab('BL9'); A.raw(0x9421fff0); A.b(0x801c3210)
        hook(0x801c320c, 0x9421fff0, 'BLOG')
    A.lab('CAM'); A.lis(12, jh); A.lwz(12, jl + 8, 12)
    if os.environ.get('CAMALL'): A.li(12, 1)
    A.cmpwi(12, 0); A.beq('CAM1'); A.li(3, 5)
    A.lab('CAM1'); A.cmpwi(3, 5); A.b(0x800bc16c)
    if os.environ.get('CAMALL'): hook(0x800bc168, 0x2c030005, 'CAM')
    if LOG:
        A.lab('CFMT')
        for w in struct.unpack('>4I', b'C %x %x %x\n'.ljust(16, b'\0')): A.raw(w)
    A.lab('CMODE')
    if LOG:
        A.stwu(1, -0x90, 1); A.mflr(); A.stw(0, 0x94, 1); A.stmw(3, 0x10, 1)
        A.lis(12, jh); A.lwz(4, jl, 12); A.lwz(5, jl + 4, 12); A.lwz(6, jl + 8, 12); A.la(3, 'CFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x10, 1); A.lwz(0, 0x94, 1); A.mtlr(); A.addi(1, 1, 0x90)
    A.lis(12, jh); A.lwz(12, jl + 8, 12)
    if os.environ.get('CMALWAYS'): A.li(12, 1)
    A.cmpwi(12, 0); A.beq('CM1'); A.li(3, int(os.environ.get('CAMMODE', '3'))); A.blr()
    A.lab('CM1'); A.lwz(3, -30720, 13); A.b(0x8005a4dc)
    if os.environ.get('CAMMODE'): hook(0x8005a4d8, 0x806d8800, 'CMODE')
    A.lab('CTGT'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.beq('CT1'); A.li(3, 10)
    A.lab('CT1'); A.cmpwi(3, 10); A.b(0x800bd234)
    if os.environ.get('CTGT'): hook(0x800bd230, 0x2c03000a, 'CTGT')
    A.lab('CTYPE'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.beq('CY1')
    A.li(12, int(os.environ.get('CAMTYPE', '2'))); A.stw(12, 8, 3)
    A.lab('CY1'); A.raw(0x7c771b78); A.b(0x800bc164)
    A.lab('CM15'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.beq('C15a'); A.mr(3, 12); A.blr()
    A.lab('C15a'); A.b(0x8005a6b4)
    for site in (CAM_MODE_SITES if os.environ.get('CAMMODES') else ()): P.append((site, 'callmode', 'CM15'))
    A.lab('CSKIP'); A.lis(12, jh); A.lwz(12, jl + 8, 12)
    if os.environ.get('SKIPALL'): A.li(12, 1)
    A.cmpwi(12, 0); A.bnelr(); A.b(0x800bd348)
    if os.environ.get('CSKIP'): P.append((0x8006363c, 'callcam', 'CSKIP'))
    if os.environ.get('CAMTYPE'): hook(0x800bc160, 0x7c771b78, 'CTYPE')
    if os.environ.get('CAMCOUNT'):
        A.lab('CCNT'); A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.beq('CC1'); A.li(3, 1); A.blr()
        A.lab('CC1'); A.b(0x800599a0)
        for site in (0x800bb3e0, 0x800bb44c, 0x800bb518, 0x800bb59c, 0x800bd2ac): P.append((site, 'call599a0', 'CCNT'))
    if os.environ.get('CAMDUMP'):
        A.lab('CAMPTR'); A.raw(0)
        A.lab('CPSAVE'); A.la(12, 'CAMPTR'); A.stw(3, 0, 12); A.mr(30, 3); A.b(0x800bd370)
        hook(0x800bd36c, 0x7c7e1b78, 'CPSAVE')
    if os.environ.get('CAMDUMP'):
        A.lab('CDFMT')
        for w in struct.unpack('>20I', b'K %x: %x %x %x %x %x %x %x %x %x %x %x %x %x %x %x %x\n'.ljust(80, b'\0')): A.raw(w)
        A.lab('CDCNT'); A.raw(0)
        A.lab('CDUMP'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.la(12, 'CDCNT'); A.lwz(11, 0, 12); A.addi(11, 11, 1); A.stw(11, 0, 12); A.cmpwi(11, 120); A.blt('CD9')
        A.li(11, 0); A.stw(11, 0, 12); A.la(3, 'CAMPTR'); A.lwz(3, 0, 3); A.cmplwi(3, 0); A.beq('CD9')
        base = int(os.environ['CAMDUMP'], 16)
        A.mr(4, 3)
        for i in range(16):
            r = 5 + i
            if r <= 10: A.lwz(r, base + 4 * i, 3)
            else: A.lwz(0, base + 4 * i, 3); A.stw(0, 8 + 4 * (r - 11), 1)
        A.mr(31, 3); A.la(3, 'CDFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lab('CD9'); A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100)
        A.raw(0x7c771b78); A.b(0x800bc164)
        hook(0x800bc160, 0x7c771b78, 'CDUMP')
    if os.environ.get('MODELOG'):
        A.lab('MFMT')
        for w in struct.unpack('>4I', b'M %x %x\n'.ljust(16, b'\0')): A.raw(w)
        A.lab('MLOG'); A.stwu(1, -0x90, 1); A.mflr(); A.stw(0, 0x94, 1); A.stmw(3, 0x10, 1)
        A.mr(4, 0); A.lwz(5, -30720, 13); A.cmplwi(5, 0); A.beq(A.pc() + 8); A.lwz(5, 4, 5)
        A.la(3, 'MFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x10, 1); A.lwz(0, 0x94, 1); A.mtlr(); A.addi(1, 1, 0x90)
        A.lwz(3, -30720, 13); A.b(0x8005a6b8)
        hook(0x8005a6b4, 0x806d8800, 'MLOG')
    if os.environ.get('IDXLOG'):
        A.lab('XFMT')
        for w in struct.unpack('>16I', b'IDX type %x fl %x anim %d m %x %x by %x <- %x\n'.ljust(64, b'\0')): A.raw(w)
        A.lab('XLOG'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.lwz(12, 0x108, 1); A.lwz(4, 0, 12); A.lwz(5, 4, 12); A.mr(6, 31)
        A.lwz(11, 0x10c, 1); A.lwz(7, 28, 11); A.lwz(8, 32, 11)
        A.lwz(12, 0x100, 1); A.lwz(12, 0, 12); A.lwz(9, 4, 12); A.lwz(12, 0, 12); A.lwz(10, 4, 12)
        A.la(3, 'XFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100); A.b(0x800b7e98)
        hook(0x800b7e94, 0x4bfc143d, 'XLOG')
    if os.environ.get('LOTLOG'):
        A.lab('LFMT')
        for w in struct.unpack('>24I', b'LOT t %x n %d blk %x v %d: %x %x %x %x %x %x %x %x %x %x %x %x\n'.ljust(96, b'\0')): A.raw(w)
        A.lab('LLOG'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        for base in (192, 256):
            A.mr(5, 4); A.mr(4, 3); A.lwz(6, -30304, 13); A.lwz(7, -30308, 13)
            A.rlwinm(31, 7, 8, 0, 23); A.add(31, 31, 6); A.addi(31, 31, base)
            A.lwz(8, 0, 31); A.lwz(9, 4, 31); A.lwz(10, 8, 31)
            for i in range(9): A.lwz(0, 12 + 4 * i, 31); A.stw(0, 8 + 4 * i, 1)
            A.la(3, 'LFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
            A.lwz(3, 0x80, 1); A.lwz(4, 0x84, 1)
        A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100)
        A.raw(0x9421ff80); A.b(0x800c672c)
        hook(0x800c6728, 0x9421ff80, 'LLOG')
    if os.environ.get('SNDLOG'):
        A.lab('SFMT')
        for w in struct.unpack('>12I', b'SND %x %x %x lr %x obj %x\n'.ljust(48, b'\0')): A.raw(w)
        A.lab('SLOG'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        if not os.environ.get('SNDALL'): A.cmplwi(4, 0x2000); A.blt('SL9')
        A.mr(6, 5); A.mr(5, 4); A.mr(4, 3); A.lwz(7, 0x100, 1); A.mr(8, 7); A.lwz(7, 4, 7)
        A.lwz(8, 52, 8); A.lis(0, 0x8000); A.cmplw(8, 0); A.blt('SL8'); A.lis(0, 0x8180); A.cmplw(8, 0); A.bge('SL8'); A.lwz(8, 24, 8)
        A.lab('SL8')
        A.la(3, 'SFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lab('SL9')
        if os.environ.get('SCANON'): A.lwz(4, 0x84, 1); A.cmplwi(4, int(os.environ['SCANON'], 16)); A.bne('SL7'); A.bl('SCANSUB'); A.lab('SL7')
        A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100)
        A.raw(0x9421ffc0); A.b(0x800a6268)
        hook(0x800a6264, 0x9421ffc0, 'SLOG')
    if os.environ.get('STGONLY'):
        A.lab('MUTE'); A.cmplwi(4, 0x2716); A.blt('MU0'); A.cmplwi(4, 0x2720); A.bgt('MU0')
        A.raw(0x9421ffc0); A.b(0x800a6268)
        A.lab('MU0'); A.li(3, 0); A.blr()
        hook(0x800a6264, 0x9421ffc0, 'MUTE')
    if os.environ.get('ONLYIMP'):
        for k, (site, orig) in enumerate(((0x80231928, 0x9421ffe0), (0x80231bac, 0x9421fff0), (0x80231bf8, 0x9421fff0))):
            A.lab('OI%d' % k); A.rlwinm(0, 4, 0, 16, 31); A.cmplwi(0, int(os.environ['ONLYIMP'], 16) if len(os.environ['ONLYIMP']) > 1 else 0x2718); A.bne('OIX'); A.raw(orig); A.b(site + 4)
            hook(site, orig, 'OI%d' % k)
        A.lab('OIX'); A.li(3, 0); A.blr()
    if os.environ.get('IMPPAN'):
        A.lab('IMPP'); A.li(6, 0); A.li(7, 0); A.li(8, 0); A.li(9, 0); A.li(10, int(os.environ['IMPPAN'])); A.b(0x800a6264)
        P.append((0x80111e74, 'call7574', 'IMPP'))
    if os.environ.get('LDLOG'):
        A.lab('DFMT')
        for w in struct.unpack('>8I', b'LD id %x slot %x -> %x\n'.ljust(32, b'\0')): A.raw(w)
        A.lab('DLOG'); A.stw(3, 12, 31); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.mr(6, 3); A.lwz(4, 4, 31); A.lwz(5, 8, 31); A.la(3, 'DFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100); A.b(0x800c0e84)
        hook(0x800c0e80, 0x907f000c, 'DLOG')
    if os.environ.get('FREELOG'):
        A.lab('FRFM')
        for w in struct.unpack('>12I', b'FREE %x lr %x %x %x %x\n'.ljust(48, b'\0')): A.raw(w)
        A.lab('FRLG'); A.cmplwi(3, 0); A.beq('FR9'); A.lwz(12, -0x18, 3); A.raw(0x7d8c00d0)
        A.cmplwi(12, int(os.environ['FREELOG'], 16)); A.bne('FR9')
        A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.mr(4, 3); A.mr(5, 0); A.addi(12, 1, 0x100); A.lwz(12, 0, 12); A.lwz(6, 4, 12); A.lwz(12, 0, 12); A.lwz(7, 4, 12); A.lwz(12, 0, 12); A.lwz(8, 4, 12)
        A.la(3, 'FRFM'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100)
        A.lab('FR9'); A.raw(0x9421fff0); A.b(0x802bc160)
        hook(0x802bc15c, 0x9421fff0, 'FRLG')
    if os.environ.get('PUSHLOG'):
        A.lab('PUFM')
        for w in struct.unpack('>12I', b'PUSH %x %x %x %x idx %x\n'.ljust(48, b'\0')): A.raw(w)
        A.lab('PUFR')
        for w in struct.unpack('>8I', b'PUSHED -> %x\n'.ljust(32, b'\0')): A.raw(w)
        A.lab('PULG'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.mr(7, 6); A.mr(6, 5); A.mr(5, 4); A.mr(4, 3); A.lwz(8, -30312, 13); A.la(3, 'PUFM'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100); A.bl(0x80232990)
        A.stwu(1, -0x100, 1); A.stmw(3, 0x80, 1); A.mr(4, 3); A.la(3, 'PUFR'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lmw(3, 0x80, 1); A.addi(1, 1, 0x100); A.b(0x80232e58)
        hook(0x80232e54, 0x4bfffb3d, 'PULG')
    if os.environ.get('PLAYLOG'):
        A.lab('PFMT')
        for w in struct.unpack('>8I', b'PLAY %x -> %x vol %x\n'.ljust(32, b'\0')): A.raw(w)
        A.lab('PLOG'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
        A.cmplwi(29, 0x2000); A.blt('PL9')
        A.mr(5, 3); A.mr(4, 29); A.mr(6, 30); A.la(3, 'PFMT'); A.raw(0x4cc63182); A.bl(0x801f7a10)
        A.lab('PL9'); A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100)
        A.cmplwi(3, 0); A.b(0x80231968)
        hook(0x80231964, 0x28030000, 'PLOG')
    A.lab('PATH')
    if LOG: A.stwu(1, -16, 1); A.mflr(); A.stw(0, 20, 1); A.bl('LOGS'); A.lwz(0, 20, 1); A.mtlr(); A.addi(1, 1, 16)
    A.lis(5, rh); A.lwz(5, rl, 5)
    for sid, st in STAGES.items():
        A.cmpwi(5, sid); A.bne('P%d' % sid); A.cmpwi(3, st['alias']); A.bne('P%d' % sid)
        h, l = _hl(A.L['REC%d' % sid]); A.lis(3, h); A.addi(3, 3, l); A.raw(0x5480283e)
        A.add(3, 3, 0); A.blr(); A.lab('P%d' % sid)
    A.raw(0x1ca300a0); A.b(0x801299f8)
    hook(0x801299f4, 0x1ca300a0, 'PATH')
    A.lab('REGF'); A.lis(12, rh); A.lwz(12, rl, 12); A.cmpwi(12, 0); A.beq('RGO')
    for sid, st in STAGES.items():
        if st.get('keep') == 'all': A.cmpwi(12, sid); A.beq('RGA%d' % sid if sid in FLYER else 'RGO'); continue
        for t in st.get('keep', ()):
            A.cmpwi(12, sid); A.bne('RK%d_%x' % (sid, t)); A.cmpwi(3, t); A.beq('RGO'); A.lab('RK%d_%x' % (sid, t))
    A.li(3, 0); A.blr()
    A.lab('RGO'); A.b(0x801252f4)
    for site in REG_SITES: P.append((site, None, 'REGF'))
    if FLYER:
        A.lab('GIAN'); A.lis(12, rh); A.lwz(12, rl, 12)
        for sid in FLYER: A.cmpwi(12, sid); A.beq('GIA1')
        A.li(0, 0); A.b(0x80111888)
        A.lab('GIA1'); A.li(0, 2)
        A.D(44, 0, 31, 0)
        A.b(0x801118a4)
        hook(0x80111884, 0x38000000, 'GIAN')
        A.lab('GSPN'); A.lis(12, rh); A.lwz(12, rl, 12)
        for sid, fl in FLYER.items(): A.cmpwi(12, sid); A.bne('GSP%d' % sid); A.cmpwi(0, fl['release']); A.b(0x8011192c); A.lab('GSP%d' % sid)
        A.cmpwi(0, 150); A.b(0x8011192c)
        hook(0x80111928, 0x2c000096, 'GSPN')
        A.b('PKPE'); A.lab('PKPD')
        for v in (-10.5, 1.5, 0.0, 0.0, 0.0, 0.0, -0.6981316804885864, 0.0, 0.0): A.raw(struct.unpack('>I', struct.pack('>f', v))[0])
        A.lab('PKPE')
        for k, (site, orig, reg) in enumerate(((0x801113e0, 0x38844750, 4), (0x801115e0, 0x38834750, 4), (0x80111630, 0x38a44750, 5))):
            A.lab('PKP%d' % k); A.lis(12, rh); A.lwz(12, rl, 12)
            for sid in FLYER: A.cmpwi(12, sid); A.beq('PKQ%d' % k)
            A.raw(orig); A.b(site + 4)
            A.lab('PKQ%d' % k); A.la(reg, 'PKPD'); A.b(site + 4)
            hook(site, orig, 'PKP%d' % k)
    if FLYER:
        A.b('ANNE'); A.lab('ANNPOS'); A.raw(0); A.raw(0); A.raw(0); A.lab('ANNE')
    for sid, fl in FLYER.items():
        A.lab('RGA%d' % sid); A.cmpwi(3, 0x805); A.bne('RGO'); A.li(3, fl['type']); A.b('RGO')
        A.lab('CRY%d' % sid); A.lis(12, rh); A.lwz(12, rl, 12); A.cmpwi(12, sid); A.beq('CRZ%d' % sid)
        if os.environ.get('CSALL'): A.b('CRZ%d' % sid)
        A.addi(4, 3, -1); A.b(0x80111b4c)
        if os.environ.get('CRYCENTER'):
            A.b('CRV%d' % sid); A.lab('CRP%d' % sid); A.raw(0); A.raw(0); A.raw(0)
            A.lab('CRV%d' % sid); A.lab('CRZ%d' % sid); A.li(4, fl['cry']); A.la(5, 'CRP%d' % sid); A.b(0x80111b50)
        elif os.environ.get('CRYSCAN'):
            A.lab('CSF%d' % sid)
            for w in struct.unpack('>8I', b'SD %x: %x %x %x %x %x %x\n'.ljust(32, b'\0')): A.raw(w)
            A.lab('CRZ%d' % sid); A.bl('SCANSUB')
            A.lis(12, rh); A.lwz(12, rl, 12); A.cmpwi(12, sid); A.beq('CSZ%d' % sid); A.addi(4, 3, -1); A.b(0x80111b4c)
            A.lab('CSZ%d' % sid); A.li(4, fl['cry']); A.b(0x80111b4c)
            A.lab('SCANSUB'); A.stwu(1, -0x100, 1); A.mflr(); A.stw(0, 0x104, 1); A.stmw(3, 0x80, 1)
            A.lis(28, int(os.environ.get('CSSTART', '8000'), 16)); A.lis(29, 0x8180); A.lis(27, 1); A.ori(27, 27, 0x87f6)
            cw = [int(x, 16) for x in os.environ.get('CSW', '3c00bb80,3c00ac44').split(',')]; A.lis(27, cw[0] >> 16); A.ori(27, 27, cw[0] & 0xffff); A.lis(26, cw[1] >> 16); A.ori(26, 26, cw[1] & 0xffff); A.li(25, int(os.environ.get('CSMAX', '40')))
            A.lab('CSL%d' % sid); A.lwz(6, int(os.environ.get('CSOFF', '12')), 28); A.raw(0x7c06d840); A.beq('CSY%d' % sid)
            A.raw(0x7c06d040); A.bne('CSN%d' % sid)
            A.lab('CSY%d' % sid); A.D(40, 6, 28, 0); A.cmplwi(6, int(os.environ.get('CSLO', '740'), 16)); A.blt('CSN%d' % sid); A.cmplwi(6, int(os.environ.get('CSHI', '780'), 16)); A.bgt('CSN%d' % sid)
            A.addi(25, 25, -1); A.cmpwi(25, 0); A.blt('CSN%d' % sid)
            for half in ([int(x) for x in os.environ['CSH'].split(',')] if os.environ.get('CSH') else (0,) if os.environ.get('CSONE') else (-32, 0)):
                A.la(3, 'CSF%d' % sid); A.addi(4, 28, half)
                for k in range(6): A.lwz(5 + k, half + 4 * k, 28)
                A.raw(0x4cc63182); A.bl(0x801f7a10)
            A.lab('CSN%d' % sid); A.addi(28, 28, 4); A.raw(0x7c1ce840); A.blt('CSL%d' % sid)
            if os.environ.get('CSDUMP'):
                da, dn = [int(x, 16) for x in os.environ['CSDUMP'].split(',')]
                A.lis(28, da >> 16); A.ori(28, 28, da & 0xffff); A.li(25, dn)
                A.lab('CSD%d' % sid); A.la(3, 'CSF%d' % sid); A.mr(4, 28)
                for k in range(6): A.lwz(5 + k, 4 * k, 28)
                A.raw(0x4cc63182); A.bl(0x801f7a10); A.addi(28, 28, 24); A.addi(25, 25, -1); A.cmpwi(25, 0); A.bgt('CSD%d' % sid)
            A.la(3, 'CSF%d' % sid); A.mr(4, 28); A.li(5, 0); A.li(6, 0); A.li(7, 0); A.li(8, 0); A.li(9, 0); A.li(10, 0)
            A.raw(0x4cc63182); A.bl(0x801f7a10)
            A.lmw(3, 0x80, 1); A.lwz(0, 0x104, 1); A.mtlr(); A.addi(1, 1, 0x100); A.blr()
        else:
            A.lab('CRZ%d' % sid); A.li(4, fl['cry']); A.la(5, 'ANNPOS'); A.b(0x80111b50)
        hook(0x80111b48, 0x3883ffff, 'CRY%d' % sid)
    if FLYER and os.environ.get('CRYPASS') and not (os.environ.get('CRYCENTER') or os.environ.get('CRYSCAN')):
        cryt = [int(x) for x in os.environ.get('CRYT', '139,115,281,150,60').split(',')] + [0]
        A.b('CRDE'); A.lab('CRYT')
        for k in range(0, 6, 2): A.raw((cryt[k] << 16) | cryt[k + 1])
        A.lab('CRYPOS'); A.raw(0); A.raw(0); A.raw(0)
        A.lab('CRDE')
        A.lab('CRS'); A.li(12, 0); A.stw(12, 8, 31); A.raw(0x807f0004); A.b(0x80111a4c)
        hook(0x80111a48, 0x807f0004, 'CRS')
        A.lab('BCRY'); A.lis(12, rh); A.lwz(12, rl, 12)
        for sid in FLYER: A.cmpwi(12, sid); A.beq('BCRY1')
        A.cmpwi(0, 600); A.b(0x80111b38)
        A.lab('BCRY1'); A.D(40, 12, 31, 2); A.rlwinm(12, 12, 1, 0, 30); A.la(11, 'CRYT')
        A.raw((31 << 26) | (12 << 21) | (11 << 16) | (12 << 11) | (279 << 1))
        A.raw(0x7c006000); A.bne('BCRY9')
        A.li(3, 0); A.li(4, list(FLYER.values())[0]['cry']); A.la(5, 'CRYPOS'); A.bl(0x800a7574)
        A.lab('BCRY9'); A.b(0x80111b58)
        hook(0x80111b34, 0x2c000258, 'BCRY')
    if FLYER:
        A.lab('PKS'); A.lis(12, rh); A.lwz(12, rl, 12)
        for sid in FLYER: A.cmpwi(12, sid); A.beq('PKS1')
        A.raw(0x3883ffff); A.b(0x80110e30)
        A.lab('PKS1'); A.li(4, 0x2725); A.b(0x80110e30)
        hook(0x80110e2c, 0x3883ffff, 'PKS')
        for k, (site, sid_) in enumerate(((0x80110a0c, 0x2722), (0x80110a2c, 0x2723))):
            A.lab('FEL%d' % k); A.lis(12, rh); A.lwz(12, rl, 12)
            for sid in FLYER: A.cmpwi(12, sid); A.beq('FEM%d' % k)
            A.raw(0x3884ffff); A.b(site + 4)
            A.lab('FEM%d' % k); A.li(4, sid_); A.la(5, 'ANNPOS'); A.b(site + 4)
            hook(site, 0x3884ffff, 'FEL%d' % k)
    for site, rid, rst in ((0x80064198, 29, 31), (0x80064554, 31, 30)):
        n = 'TB%x' % site; A.lab(n); A.lis(12, jh); A.lwz(12, jl, 12); A.cmpwi(12, 0); A.beq(n + 'x')
        for sid, st in STAGES.items(): A.cmpwi(rid, sid); A.bne(A.pc() + 8); A.li(rid, st['alias'])
        A.lab(n + 'x')
        if os.environ.get('FIXEXP'):
            A.lis(12, jh); A.lwz(12, jl + 8, 12); A.cmpwi(12, 0); A.beq(n + 'y')
            A.lwz(12, -30720, 13); A.cmplwi(12, 0); A.beq(n + 'y'); A.li(11, int(os.environ['FIXEXP'])); A.stw(11, 24, 12)
            A.lab(n + 'y')
        A.D(36, rid, rst, 4); A.b(site + 4)
        P.append((site, 0x90000004 | (rid << 21) | (rst << 16), n))
    A.lab('FIND'); A.lis(12, rh); A.lwz(12, rl, 12)
    for sid in STAGES:
        A.cmpwi(12, sid); A.bne('FN%d' % sid)
        for t in sorted(DROP_TYPES.get(sid, ())): A.cmpwi(3, t); A.beq('FNONE')
        A.lab('FN%d' % sid)
    A.raw(0x9421ffd0); A.b(0x8005ed5c)
    A.lab('FNONE'); A.li(3, 0); A.blr()
    hook(0x8005ed58, 0x9421ffd0, 'FIND')
    A.lab('CCOL')
    for w in (0x10801080, 0xeb80eb80, 0x29f0296e, 0xd210d292, 0x10801080): A.raw(w)
    A.lab('CWRD')
    for _ in range(6): A.raw(0)
    A.lab('CRSH'); A.la(12, 'CWRD'); A.stw(24, 0, 12); A.lwz(3, 408, 25); A.stw(3, 4, 12); A.lwz(3, 132, 25); A.stw(3, 8, 12)
    A.stw(27, 12, 12); A.lwz(3, 4, 25)
    for k in range(2):
        A.lis(0, 0x8000); A.cmplw(3, 0); A.blt('CRB'); A.lis(0, 0x8180); A.cmplw(3, 0); A.bge('CRB')
        A.lwz(3, 0 if k == 0 else 4, 3)
    A.b('CRC')
    A.lab('CRB'); A.li(3, 0)
    A.lab('CRC'); A.stw(3, 16, 12)
    for reg in (0x201c,):
        A.lis(3, 0xcc00); A.lwz(3, reg, 3); A.bl('CDRW')
    A.raw(0x387f007c); A.b(0x801f7f74)
    A.lab('CDRW')
    A.rlwinm(4, 3, 0, 8, 31); A.andis_(0, 3, 0x1000); A.beq('CDR0'); A.rlwinm(4, 4, 5, 0, 26)
    A.lab('CDR0'); A.cmplwi(4, 0); A.beqlr(); A.oris(4, 4, 0xc000)
    A.lis(5, 0xcc00); A.raw(0xa0a52048); A.rlwinm(5, 5, 24, 24, 31)
    A.cmplwi(5, 8); A.blt('CDQ'); A.cmplwi(5, 48); A.bgt('CDQ'); A.stw(5, 20, 12); A.li(5, 0)
    A.lab('CDB'); A.rlwinm(7, 5, 2, 0, 29); A.lwzx(6, 12, 7)
    A.lwz(0, 20, 12); A.rlwinm(0, 0, 5, 0, 26)
    A.mulli(9, 5, 88); A.addi(9, 9, 16); A.mullw(9, 9, 0); A.add(9, 4, 9); A.li(8, 64)
    A.lab('CDR'); A.li(10, 0); A.mr(7, 9)
    A.lab('CDX'); A.slw(0, 6, 10)
    A.rlwinm(3, 0, 1, 31, 31); A.rlwinm(11, 10, 31, 30, 30); A.or_(3, 3, 11)
    A.rlwinm(3, 3, 2, 0, 29); A.la(11, 'CCOL'); A.lwzx(3, 11, 3); A.lwz(0, 16, 11); A.stw(0, 0, 7)
    A.lwz(11, 20, 12); A.rlwinm(11, 11, 30, 2, 31); A.addi(11, 11, -1); A.mtctr(11)
    A.lab('CDW'); A.stw(3, 4, 7); A.addi(7, 7, 4); A.bdnz('CDW')
    A.addi(7, 7, 4); A.addi(10, 10, 1); A.cmpwi(10, 32); A.blt('CDX')
    A.lwz(0, 20, 12); A.rlwinm(0, 0, 5, 0, 26); A.add(9, 9, 0); A.addi(8, 8, -1); A.cmpwi(8, 0); A.bne('CDR')
    A.addi(5, 5, 1); A.cmpwi(5, 5); A.blt('CDB')
    A.lab('CDQ'); A.blr()
    hook(0x801f7f70, 0x387f007c, 'CRSH')
    return A.done(), P, A.L

def apply(d):
    D = _Dol(d)
    lw, aw = D.u32(0x801f57f0), D.u32(0x801f57f4)
    assert lw >> 16 == 0x3c60 and aw >> 16 == 0x3863, 'jpstages: OSInit arena code differs'
    base = (((lw & 0xffff) << 16) + ((aw & 0xffff) - 0x10000 if aw & 0x8000 else aw & 0xffff) + 31) & ~31
    REG_SITES[:] = [a for lo, hi in ((0x8010be00, 0x8010c100), (0x801130dc, 0x80113400))
                    for a in range(lo, hi, 4) if D.u32(a) == _bl(a, 0x801252f4)]
    DROP_TYPES.clear()
    for a in REG_SITES:
        sid = 20 if a < 0x80110000 else 21
        t = next((D.u32(a - 4 * k) & 0xffff for k in range(1, 12) if D.u32(a - 4 * k) >> 16 == 0x3860), None)
        if t is None: continue
        if STAGES[sid]['keep'] != 'all' and t not in STAGES[sid]['keep']: DROP_TYPES.setdefault(sid, set()).add(t)
    ID_READS[:] = []
    for c in ID_CMPS:
        w = D.u32(c); r = (w >> 16) & 31
        for k in range(1, 4):
            p = D.u32(c - 4 * k)
            if p >> 26 == 32 and (p & 0xffff) == 4 and (p >> 21) & 31 == r:
                if (c - 4 * k, r, (p >> 16) & 31) not in ID_READS: ID_READS.append((c - 4 * k, r, (p >> 16) & 31))
                break
        else: raise SystemExit('jpstages: no stage-id read before %08x' % c)
    code, P, L = build(base)
    for site, orig, t in P:
        cur = D.u32(site)
        if orig is None:
            assert cur == (0x48000001 | ((0x801252f4 - site) & 0x03fffffc)), hex(site)
            D.put(site, 0x48000001 | ((L[t] - site) & 0x03fffffc)); continue
        if orig == 'callcam':
            assert cur == _bl(site, 0x800bd348), hex(site); D.put(site, _bl(site, L[t])); continue
        if orig == 'call462b0':
            assert cur == _bl(site, 0x800462b0), hex(site); D.put(site, _bl(site, L[t])); continue
        if orig == 'call7574':
            assert cur == _bl(site, 0x800a7574), hex(site); D.put(site, _bl(site, L[t])); continue
        if orig == 'callmode':
            assert cur == _bl(site, 0x8005a6b4), hex(site); D.put(site, _bl(site, L[t])); continue
        if orig == 'call599a0':
            assert cur == _bl(site, 0x800599a0), hex(site); D.put(site, _bl(site, L[t])); continue
        if orig == 'call':
            assert cur == _bl(site, 0x80059ad4), hex(site)
            D.put(site, _bl(site, L[t])); continue
        if cur != orig: raise SystemExit('jpstages: %08x has %08x, expected %08x (wrong DOL?)' % (site, cur, orig))
        D.put(site, 0x48000000 | ((L[t] - site) & 0x03fffffc))
    T = 0x802ee324; row = lambda k: tuple(D.u32(T + 24 * k + 4 * j) for j in range(6)); NO = 0xffffffff
    assert row(21) == row(9) == (0x190, NO, NO, 0x2e, NO, 1), 'jpstages: stage-object rule table differs'
    assert all(row(k)[0] != 0x610 for k in range(49)), 'jpstages: 0x610 already has a rule'
    for j, v in enumerate((0x610, 14, NO, NO, NO, 2)): D.put(T + 24 * 21 + 4 * j, v)
    blob = b''.join(struct.pack('>I', w) for w in code); size = (len(blob) + 31) & ~31; arena = base + size
    off, addr, sz = D.hdr(); slot = next(i for i in range(7) if sz[i] == 0)
    fo = (len(d) + 31) & ~31; d.extend(b'\0' * (fo - len(d))); d.extend(blob); d.extend(b'\0' * (fo + size - len(d)))
    off[slot], addr[slot], sz[slot] = fo, base, size
    d[0:72] = struct.pack('>18I', *off); d[72:144] = struct.pack('>18I', *addr); d[144:216] = struct.pack('>18I', *sz)
    h, l = _hl(arena)
    for la_, aa_ in ((0x801f57f0, 0x801f57f4), (0x801f5828, 0x801f582c)): D.put(la_, 0x3c600000 | h); D.put(aa_, 0x38630000 | l)
    print('jpstages: code at %08x (+%d bytes, section %d), %d hooks, arena %08x' % (base, size, slot, len(P), arena))
    return d

if __name__ == '__main__':
    d = bytearray(open(sys.argv[1], 'rb').read()); d = apply(d); open(sys.argv[2], 'wb').write(d); print('wrote', sys.argv[2])
