import hashlib, io, json, os, runpy, shutil, struct, sys, time, traceback
HERE = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__)); CORE = os.path.join(HERE, 'core')
sys.path.insert(0, HERE); sys.path.insert(0, CORE)
import gcm, kij10base, dolbase, discname
sys.path.insert(0, CORE); import vertag

ROUND_NUMBER = 171
ROUND = '1.00.00'
PATCHER_VERSION = '1.00.00'
R160_OGA2 = 'db4468dae8434b782af3fec954f6ac31'
REFERENCE = {'oga2.apf': '7c499e1a8d03a310c80ef8412170378f', 'main.dol': '8429c72a8de30f31aa9536618afb7227', 'oga_bgm.afs': '309820941329732b83e4e5f7c9e12eba', 'oga2op.sfd': '85e2c07dda71af1c238a267f38957a09'}
EN_ID, JP_ID = 'GOQEAF', 'GOPJB2'
OUT_ID = b'GOXEAF'
EN_FILES = {'oga2.apf': 'd420b9a1d3bf4f30f1430829bd9baa44', 'oga_bgm.afs': '1d3f1faf325ff84378db0361254861ad', 'movie/oga2op.sfd': 'b1ff97238735e8502bf5abfec0435aed'}
JP_FILES = {'oga.apf': 'ef3263baa93c07380533a22b1c9e672f', 'oga_bgm.afs': '7f96c5a4b1c927abb7831a36de76e921', 'movie/op_def.sfd': '85e2c07dda71af1c238a267f38957a09'}
EN_SIZES = {'oga2.apf': 414865607, 'oga_bgm.afs': 356710400}
NEED_FREE = 5 * 1024 ** 3
GB3_ROUND = '1.00.10'; GB3_ID = 'GOGJB2'
GB3_TAB = 'Saving Ace Expansion [BETA]'
GB3_REFERENCE = {'oga2.apf': 'a2cc49e8eddf0df36accb5a34e92724f', 'main.dol': '17a05f02e89591fbf8149ce1e5b1f684', 'oga_bgm.afs': '7943da4ae7d36cc444f0b20306583f5f', 'oga2op.sfd': REFERENCE['oga2op.sfd']}
VOICES = {'jp': 'Japanese', 'en': 'English'}
REFERENCE_EN = {'oga2.apf': 'ac901e32bf7ba139cbefd5c711b09d19', 'main.dol': '0386b8af8c17c2a09352de420098536a', 'oga_bgm.afs': 'f2c1d1d39dd7dd318478d99775502182', 'oga2op.sfd': REFERENCE['oga2op.sfd']}
GB3_REFERENCE_EN = {'oga2.apf': '7ed7015166ccdcbe939e0f0565dbaf6a', 'main.dol': '91b5b4e496fc40d4d080b90fe66c37ea', 'oga_bgm.afs': REFERENCE_EN['oga_bgm.afs'], 'oga2op.sfd': REFERENCE['oga2op.sfd']}
TEXTURES = {'stock': 'Stock', 'anime': 'Anime Colors (by Remote_Performer2021)'}
ANIME_REFERENCE = {(False, 'jp'): {'oga2.apf': '08c8256094c3bd253c922aa4884a9e67', 'main.dol': 'ec933e4b2b0eedd2ecf584f12ab93391'},
                   (True, 'jp'): {'oga2.apf': 'a973ed8ab35e94f0c45ce4ace5910937', 'main.dol': 'd65fb2a43471f16759a2406f3d5365b3'},
                   (False, 'en'): {'oga2.apf': '5790e921a7f576577b10a145c2468c23', 'main.dol': '11b6bb9f58ec9d805b95e1857734f1fa'},
                   (True, 'en'): {'oga2.apf': '8914e17cec56bbc71c86109894acb50b', 'main.dol': '17e93ae1a52797e5d46c19619e2b777e'}}
def refs(gb3, voice, intro='gbr', textures='stock'):
    r = (GB3_REFERENCE if voice == 'jp' else GB3_REFERENCE_EN) if gb3 else (REFERENCE if voice == 'jp' else REFERENCE_EN)
    r = dict(r, **{'oga2op.sfd': INTRO_MD5[intro]})
    return dict(r, **ANIME_REFERENCE[bool(gb3), voice]) if textures == 'anime' else r
INTROS = {'gbr': 'Grand Battle Rush', 'gb': 'Grand Battle', 'ga': 'Original (Grand Adventure)', 'none': 'None'}
INTRO_MD5 = {'gbr': '85e2c07dda71af1c238a267f38957a09', 'ga': 'b1ff97238735e8502bf5abfec0435aed', 'gb': '7fb6f3fbce3b5f2c2d652eb458aac2c4'}
INTRO_MD5['none'] = INTRO_MD5['ga']
GB_ID, GB_MOVIE = 'GOPEB2', 'movie/op_com0.sfd'
def default_intro(voice): return 'gbr' if voice == 'jp' else 'gb'

NO_INTRO = ((0x8017ae90, 0x38800001, 0x38800003), (0x801cdb0c, 0x7fa4eb78, 0x38800003))
def dol_at(dol, a):
    for i in range(18):
        off, ad, n = (int.from_bytes(dol[b + 4 * i:b + 4 * i + 4], 'big') for b in (0, 0x48, 0x90))
        if n and ad <= a < ad + n: return off + a - ad
    raise BuildError('main.dol has no address %#x.' % a)
def has_no_intro(dol): return all(dol[dol_at(dol, a):][:4] == new.to_bytes(4, 'big') for a, _, new in NO_INTRO)
def set_no_intro(dol, on=True):
    d = bytearray(dol)
    for a, old, new in NO_INTRO:
        if not on: old, new = new, old
        o = dol_at(d, a)
        if d[o:o + 4] != old.to_bytes(4, 'big'): raise BuildError('The opening movie cannot be switched: main.dol is not as expected at %#x.' % a)
        d[o:o + 4] = new.to_bytes(4, 'big')
    return bytes(d)
GB3_EXTRA = 2 * 1024 ** 3

class BuildError(Exception): pass

class Logger:
    def __init__(self, log=print, progress=None):
        if log is print:
            log = lambda s: (sys.__stdout__.write(s + '\n'), sys.__stdout__.flush())
        self.log = log; self.progress = progress
    def write(self, s):
        for line in s.splitlines():
            if line.strip(): self.log('    ' + line)
    def flush(self): pass

def run_script(name, args, L):
    """run a build script in this process (works the same frozen into an exe), capturing its output"""
    path = os.path.join(CORE, name); old = (sys.argv, sys.stdout, sys.stderr, os.getcwd(), list(sys.path))
    core = os.path.normcase(os.path.abspath(CORE))
    for m in list(sys.modules):
        f = getattr(sys.modules[m], '__file__', None)
        if f and os.path.isabs(f) and os.path.normcase(os.path.dirname(f)) == core: del sys.modules[m]
    sys.argv = [path] + list(args); sys.stdout = sys.stderr = L; os.chdir(CORE); sys.path.insert(0, CORE)
    try:
        runpy.run_path(path, run_name='__main__')
    except SystemExit as e:
        if e.code not in (None, 0): raise BuildError('%s stopped: %s' % (name, e.code))
    finally:
        sys.argv, sys.stdout, sys.stderr, cwd, sys.path[:] = old[0], old[1], old[2], old[3], old[4]; os.chdir(cwd)

def rm(*paths):
    """delete temp files; Windows keeps files locked while a script's file handles are still open, so collect them first and never fail on this"""
    import gc; gc.collect()
    for p in paths:
        for _ in range(5):
            try: os.remove(p); break
            except FileNotFoundError: break
            except OSError: gc.collect(); time.sleep(0.5)

def md5_of(path, chunk=1 << 22):
    m = hashlib.md5()
    with open(path, 'rb') as f:
        while True:
            b = f.read(chunk)
            if not b: break
            m.update(b)
    return m.hexdigest()

def extract(g, path_in_disc, dest, expect_md5, L, what):
    e = next((x for x in g.files() if x['path'].lower() == path_in_disc.lower()), None)
    if e is None: raise BuildError('%s: %s is not in the disc image - is this the right game?' % (what, path_in_disc))
    L.log('  extracting %s (%.0f MB)' % (path_in_disc, e['size'] / 1e6)); m = hashlib.md5(); g.f.seek(e['off']); left = e['size']
    with open(dest, 'wb') as o:
        while left:
            b = g.f.read(min(1 << 22, left))
            if not b: raise BuildError('%s: disc image ends early while reading %s' % (what, path_in_disc))
            o.write(b); m.update(b); left -= len(b)
    if expect_md5 and m.hexdigest() != expect_md5:
        raise BuildError('%s: %s does not match the expected game dump (md5 %s, expected %s). Use an unmodified dump.' % (what, path_in_disc, m.hexdigest(), expect_md5))
    return e

def check_gb3(gb3_iso):
    """the Grand Battle! 3 disc must be a plain ISO of GOGJB2 (its files are read in place)"""
    g = gcm.GCM(gb3_iso)
    try:
        if g.game_id != GB3_ID: raise BuildError('The Grand Battle! 3 disc is %s (%s). It must be the Japanese One Piece: Grand Battle! 3 (%s).' % (g.game_id, g.title, GB3_ID))
        if g.nkit: raise BuildError('The Grand Battle! 3 disc is an NKit image. Please use a plain (full size) ISO of it.')
        return g.title
    finally: g.close()

def gb_movie(gb_iso, L):
    """the English One Piece: Grand Battle disc (NKit ok) -> (open GCM, the opening's FST entry), checked"""
    g = gcm.GCM(gb_iso)
    if g.game_id != GB_ID:
        t = (g.game_id, g.title); g.close()
        raise BuildError('The Grand Battle disc is %s (%s). For the Grand Battle intro it must be the English One Piece: Grand Battle (%s).' % (t[0], t[1], GB_ID))
    e = next((x for x in g.files() if x['path'].lower() == GB_MOVIE), None)
    h = g.md5_file(e)[0] if e else None
    if h != INTRO_MD5['gb']:
        g.close(); raise BuildError('Grand Battle disc: %s does not match the expected dump (md5 %s). Use an unmodified dump.' % (GB_MOVIE, h))
    L.log('  Grand Battle disc: %s%s, intro movie checked' % (g.title, ' (NKit)' if g.nkit else ''))
    return g, e

def gb3_layer(apf, bgm, gb3_iso, out_apf, out_bgm, workdir, L, voice='jp', dol=None):
    """r160 oga2.apf + oga_bgm.afs -> r160.2's (Smoker's official cigars, Ace's tattoo, Ace / Ohm Japanese voices)"""
    if CORE not in sys.path: sys.path.insert(0, CORE)
    sys.modules.pop('gb3layer', None)
    import gb3layer
    old = sys.stdout, sys.stderr; sys.stdout = sys.stderr = L
    try: gb3layer.apply(apf, bgm, gb3_iso, out_apf, out_bgm, workdir, L.log, voice, dol)
    except ValueError as e: raise BuildError(str(e))
    finally: sys.stdout, sys.stderr = old

def voice_additions(edition, apf, bgm, out_bgm, L, **src):
    """0.162: core voiceadd (Japanese stand-ins for battle lines that were still English); edition 'rush' or 'gb3'"""
    if CORE not in sys.path: sys.path.insert(0, CORE)
    sys.modules.pop('voiceadd', None); import voiceadd
    old = sys.stdout, sys.stderr; sys.stdout = sys.stderr = L
    try: voiceadd.apply(apf, bgm, out_bgm, edition, log=L.log, **src)
    finally: sys.stdout, sys.stderr = old

def texture_layer(apf, dol, L):
    """the Anime Colors textures: changes apf in place, returns the new main.dol"""
    if CORE not in sys.path: sys.path.insert(0, CORE)
    sys.modules.pop('texlayer', None); import texlayer
    L.log('  Textures: %s (under a minute)' % TEXTURES['anime'])
    old = sys.stdout, sys.stderr; sys.stdout = sys.stderr = L
    try: return texlayer.apply(apf, dol, os.path.join(HERE, 'textures', 'anime.bin'), L.log)
    finally: sys.stdout, sys.stderr = old

def elapsed(t0): return time.strftime('%H:%M:%S', time.gmtime(time.time() - t0))

def install_files(out, base, tree, dol, ref, version, voice, intro, log, start, progress, steps):
    """Write the same FST and patched files as the ISO path for the local library."""
    if intro != 'ga':
        raise BuildError('Library installs use the original opening.')
    fst, placed = gcm.build_fst(tree, 0)
    at = (base.dol_off + len(dol) + 3) & ~3
    first = (at + len(fst) + 2047) & ~2047
    fst, placed = gcm.build_fst(tree, first)
    end = max(o + src.size for o, src in placed)
    if end > base.size:
        raise BuildError('The files do not fit on the disc.')
    header = bytearray(base.read(0, 0x440))
    header[:6] = OUT_ID
    header[:0x400] = discname.header(bytes(header[:0x400]))
    struct.pack_into('>6I', header, 0x420, base.dol_off, at, len(fst), len(fst), first, end - first)
    if header[:6] != OUT_ID:
        raise BuildError('Wrong output game ID.')
    os.mkdir(out)
    manifest = {}
    for name, data in [('head.bin', header), ('files.bin', fst), ('main.dol', dol)]:
        with open(os.path.join(out, name), 'wb') as f:
            f.write(data)
    for name in ('oga2.apf', 'oga_bgm.afs', 'opening.bnr'):
        src = tree[name]
        path = os.path.join(out, name)
        if src.path:
            os.replace(src.path, path)
        else:
            with open(path, 'wb') as f:
                src.copy_to(f)
        if os.path.getsize(path) != src.size:
            raise BuildError('Incomplete output ' + name)
        manifest[name] = md5_of(path)
    movie = tree['movie']['oga2op.sfd']
    results = dict(manifest, **{'main.dol': md5_of(os.path.join(out, 'main.dol')),
                                'oga2op.sfd': movie.gcm.md5_file(movie.entry)[0]})
    results.pop('opening.bnr')
    if results != ref:
        raise BuildError('The installed files differ from the reference build.')
    report(results, ref, version, start, log, voice, intro)
    with open(os.path.join(out, 'verified.json'), 'w') as f:
        json.dump(dict(results, **{'opening.bnr': manifest['opening.bnr']}), f)
    if progress:
        progress(steps, steps)
    return results


def run_build(en_iso, jp_iso, out_iso, workdir, log=print, progress=None, keep_files=None, gb3_iso=None, voice='jp', intro=None, gb_iso=None, textures='stock', direct=False):
    """EN + JP discs -> r160; with gb3_iso also the Grand Battle! 3 content -> r160.2. voice = 'jp' / 'en' (see VOICES);
    intro = 'gbr' / 'gb' / 'ga' (see INTROS; None = the voice's default), gb_iso = the English Grand Battle disc for 'gb';
    textures = 'stock' / 'anime' (see TEXTURES)"""
    if textures not in TEXTURES: raise BuildError('Unknown textures option %r (use stock or anime).' % textures)
    if voice not in VOICES: raise BuildError('Unknown voice option %r (use jp or en).' % voice)
    intro = intro or default_intro(voice)
    if intro not in INTROS: raise BuildError('Unknown intro option %r (use gbr, gb, ga or none).' % intro)
    if intro == 'gb' and not gb_iso:
        raise BuildError('The Grand Battle intro needs your English One Piece: Grand Battle disc (%s, NKit ok). Pick it, or choose the '
                         'Grand Battle Rush or Original intro.' % GB_ID)
    if intro != 'gb': gb_iso = None
    L = Logger(log); log = L.log; t0 = time.time(); N = 10 if gb3_iso else 9
    os.makedirs(workdir, exist_ok=True)
    need = NEED_FREE + (GB3_EXTRA if gb3_iso else 0)
    free = shutil.disk_usage(workdir).free
    if free < need: raise BuildError('Not enough free disk space in %s: %.1f GB free, about %.0f GB needed.' % (workdir, free / 1024 ** 3, need / 1024 ** 3))
    if os.path.abspath(out_iso) in [os.path.abspath(p) for p in (en_iso, jp_iso, gb3_iso, gb_iso) if p]: raise BuildError('The output file must not be one of the input discs.')
    def step(n, text):
        if gb3_iso and n >= 7: n += 1
        log('\n[%d/%d] %s   (%s since start)' % (n, N, text, elapsed(t0))); progress and progress(n - 1, N)
    W = lambda n: os.path.join(workdir, n)
    en = gcm.GCM(en_iso); jp = gcm.GCM(jp_iso); gb = None
    try:
        step(1, 'Checking the game discs')
        if en.game_id != EN_ID: raise BuildError('The first disc is %s (%s). It must be the English One Piece: Grand Adventure (%s).' % (en.game_id, en.title, EN_ID))
        if jp.game_id != JP_ID: raise BuildError('The second disc is %s (%s). It must be the Japanese One Piece: Grand Battle Rush (%s).' % (jp.game_id, jp.title, JP_ID))
        if en.size != 1459978240: raise BuildError('The English disc image has an unexpected size (%d bytes).' % en.size)
        log('  English disc: %s | Japanese disc: %s%s' % (en.title, jp.title, ' (NKit)' if jp.nkit else ''))
        log('  Voices of the characters both games share: %s' % VOICES[voice])
        if gb3_iso: log('  Grand Battle! 3 disc: %s  -> building %s' % (check_gb3(gb3_iso), GB3_ROUND))
        log('  Intro movie: %s' % INTROS[intro])
        log('  Textures: %s' % TEXTURES[textures])
        if gb_iso: gb, ent_gb = gb_movie(gb_iso, L)
        step(2, 'Reading the files needed from the discs')
        extract(en, 'oga2.apf', W('stock_oga2.apf'), EN_FILES['oga2.apf'], L, 'English disc')
        extract(en, 'oga_bgm.afs', W('stock_bgm.afs'), EN_FILES['oga_bgm.afs'], L, 'English disc')
        extract(jp, 'oga.apf', W('jp_oga.apf'), JP_FILES['oga.apf'], L, 'Japanese disc')
        extract(jp, 'oga_bgm.afs', W('jp_bgm.afs'), JP_FILES['oga_bgm.afs'], L, 'Japanese disc')
        ent_op = next((x for x in jp.files() if x['path'].lower() == 'movie/op_def.sfd'), None)
        ent_op or (_ for _ in ()).throw(BuildError('Japanese disc: movie/op_def.sfd not found'))
        h, left = jp.md5_file(ent_op)
        if h != JP_FILES['movie/op_def.sfd']: raise BuildError('Japanese disc: the opening movie does not match the expected dump (md5 %s).' % h)
        dol_stock = gcm.read_dol(en)
        open(W('jp_main.dol'), 'wb').write(gcm.read_dol(jp)); os.environ['GA_JP_DOL'] = W('jp_main.dol')
        step(3, 'Rebuilding the Aokiji base archive')
        kij10base.build(W('stock_oga2.apf'), W('jp_oga.apf'), W('kij10.apf'), os.path.join(HERE, 'kij10_art.delta'))
        open(W('main_grid_logos.dol'), 'wb').write(dolbase.apply(dol_stock))
        log('  rebuilding the mod\'s parts from the two discs (recipes)')
        import partsbuild
        partsbuild.build(W('stock_oga2.apf'), W('jp_oga.apf'), os.path.join(HERE, 'recipes'), os.path.join(CORE, 'parts'), log=log)
        log('  building the ultimate attack and taunt packs from the two discs'); tg = time.time()
        os.environ['GA_EN_APF'] = W('stock_oga2.apf'); os.environ['GA_JP_APF'] = W('jp_oga.apf'); P = os.path.join(CORE, 'parts')
        run_script('mkult.py', [W('')], L)
        for a, b in (('kjx.pac', 'ult_kjx.pac'), ('fxx.pac', 'ult_fxx.pac')): shutil.move(W(a), os.path.join(P, b))
        run_script('mkr160taunt.py', [P], L)
        run_script('mkr160ult.py', [P], L)
        log('  %d generated parts match the reference (%.0f s)' % (partsbuild.check_generated(os.path.join(HERE, 'recipes'), P), time.time() - tg))
        step(4, 'Building oga2.apf (characters, models, voices, art; about a minute)')
        os.environ['GA_VOICE_LANG'] = voice
        run_script('addkij.py', [W('stock_oga2.apf'), W('kij10.apf'), W('oga2_new.apf'), W('side.json'), 'kjx', 'jp_gaf78'], L)
        rm(W('kij10.apf'))
        step(5, 'Building main.dol')
        run_script('addchars.py', [W('main_grid_logos.dol'), W('main_new.dol'), 'kjx', '-', W('side.json'), 'g68'], L)
        step(6, 'Building the voice archive (oga_bgm.afs)')
        run_script('addvoice.py', [W('stock_bgm.afs'), W('jp_bgm.afs'), W('bgm_step1.afs' if voice == 'jp' else 'bgm_new.afs')], L)
        rm(W('stock_bgm.afs'))
        if voice == 'jp':
            run_script('mkbgm.py', [W('bgm_step1.afs'), W('jp_bgm.afs'), W('bgm_step2.afs')], L)
            rm(W('bgm_step1.afs'))
            run_script('enlbgm.py', [W('bgm_step2.afs'), W('jp_bgm.afs'), W('bgm_new.afs')], L)
            rm(W('bgm_step2.afs'))
        else: log('  English voices: the shared characters\' streamed lines stay as on the English disc')
        log('  costume 6 for Luffy, Nami, Usopp, Sanji, Chopper and Robin')
        sys.modules.pop('coslayer', None); sys.modules.pop('cos6dol', None); import coslayer
        old = sys.stdout, sys.stderr; sys.stdout = sys.stderr = L
        try: dol6 = coslayer.apply(W('oga2_new.apf'), open(W('main_new.dol'), 'rb').read(), W('stock_oga2.apf'), log, os.path.join(HERE, 'textures'))
        finally: sys.stdout, sys.stderr = old
        log('  Training stage select')
        sys.modules.pop('trainstage', None); import trainstage; sys.modules.pop('slowbeam', None); import slowbeam; sys.modules.pop('stagemenu', None); import stagemenu
        old = sys.stdout, sys.stderr; sys.stdout = sys.stderr = L
        try:
            dol6 = slowbeam.apply(trainstage.apply(bytearray(dol6)))
            dol6 = stagemenu.apply(W('oga2_new.apf'), dol6)
        finally: sys.stdout, sys.stderr = old
        open(W('main_new.dol'), 'wb').write(dol6); rm(W('stock_oga2.apf'))
        if voice == 'jp':
            log('  Japanese voice additions (Grand Battle Rush lines)')
            voice_additions('rush', W('oga2_new.apf'), W('bgm_new.afs'), W('bgm_va.afs'), L, rush_apf=W('jp_oga.apf'), rush_bgm=W('jp_bgm.afs'))
            rm(W('bgm_new.afs')); os.replace(W('bgm_va.afs'), W('bgm_new.afs'))
        rm(W('jp_bgm.afs')); rm(W('jp_oga.apf'), W('jp_main.dol'))
        vertag.apply_apf(W('oga2_new.apf'), ROUND, log)
        if gb3_iso:
            log('\n[7/%d] Adding the Grand Battle! 3 content (%s)   (%s since start)' % (N, GB3_ROUND, elapsed(t0))); progress and progress(6, N)
            gb3_layer(W('oga2_new.apf'), W('bgm_new.afs'), gb3_iso, W('oga2_gb3.apf'), W('bgm_gb3.afs'), workdir, L, voice, W('main_new.dol'))
            rm(W('oga2_new.apf'), W('bgm_new.afs')); os.replace(W('oga2_gb3.apf'), W('oga2_new.apf')); os.replace(W('bgm_gb3.afs'), W('bgm_new.afs'))
        dol_new = open(W('main_new.dol'), 'rb').read()
        if textures == 'anime': dol_new = texture_layer(W('oga2_new.apf'), dol_new, L)
        dol_md5 = hashlib.md5(dol_new).hexdigest()
        if intro == 'none': dol_new = set_no_intro(dol_new); log('  Opening movie: none, the game starts with the title screen (main.dol is checked without this change)')
        step(7, 'Laying out the new disc image')
        by = {x['path'].lower(): x for x in en.files()}
        S = lambda n: gcm.Src(gcm=en, entry=by[n])
        if intro in ('ga', 'none'):
            h = en.md5_file(by['movie/oga2op.sfd'])[0]
            if h != INTRO_MD5['ga']: raise BuildError('English disc: movie/oga2op.sfd does not match the expected dump (md5 %s).' % h)
        op = {'gbr': lambda: gcm.Src(gcm=jp, entry=ent_op), 'ga': lambda: S('movie/oga2op.sfd'), 'none': lambda: S('movie/oga2op.sfd'), 'gb': lambda: gcm.Src(gcm=gb, entry=ent_gb)}
        for need in ('eventeng.afs', 'movie/e3demo.sfd', 'opening.bnr'):
            if need not in by: raise BuildError('English disc: %s not found' % need)
        tree = {'eventeng.afs': S('eventeng.afs'),
                'movie': {'e3demo.sfd': S('movie/e3demo.sfd'), 'oga2op.sfd': op[intro]()},
                'oga2.apf': gcm.Src(path=W('oga2_new.apf')), 'oga_bgm.afs': gcm.Src(path=W('bgm_new.afs')),
                'opening.bnr': gcm.Src(data=vertag.banner(discname.banner(en.read(by['opening.bnr']['off'], by['opening.bnr']['size'])), (GB3_ROUND if gb3_iso else ROUND)))}
        if direct:
            return install_files(out_iso, en, tree, dol_new, refs(gb3_iso, voice, intro, textures),
                                 GB3_ROUND if gb3_iso else ROUND, voice, intro, log, t0, progress, N)
        step(8, 'Writing the new disc image (%.2f GB)' % (en.size / 1024 ** 3))
        gcm.write_iso(out_iso, en, dol_new, tree, en.size, progress=lambda a, b: progress and progress(N - 2 + a / b, N))
        with open(out_iso, 'r+b') as o:
            o.seek(0); h = bytearray(o.read(0x400)); h[0:6] = OUT_ID; h = discname.header(bytes(h)); o.seek(0); o.write(h)
        step(9, 'Checking the finished image')
        chk = gcm.GCM(out_iso)
        try:
            if chk.game_id != OUT_ID.decode(): raise BuildError('Self-check failed: the new image has game ID %s.' % chk.game_id)
            files = {x['path'].lower(): x for x in chk.files()}
            for p, src in (('oga2.apf', W('oga2_new.apf')), ('oga_bgm.afs', W('bgm_new.afs'))):
                h1 = chk.md5_file(files[p])[0]; h2 = md5_of(src)
                if h1 != h2: raise BuildError('Self-check failed: %s in the new image differs from the built file.' % p)
            if chk.read(chk.dol_off, len(dol_new)) != dol_new: raise BuildError('Self-check failed: main.dol in the new image differs.')
        finally: chk.close()
        results = {'oga2.apf': md5_of(W('oga2_new.apf')), 'oga_bgm.afs': md5_of(W('bgm_new.afs')), 'main.dol': dol_md5, 'oga2op.sfd': INTRO_MD5[intro]}
        report(results, refs(gb3_iso, voice, intro, textures), GB3_ROUND if gb3_iso else ROUND, t0, log, voice, intro, textures)
        if not keep_files:
            rm(*[W(n) for n in ('oga2_new.apf', 'bgm_new.afs', 'main_new.dol', 'main_grid_logos.dol', 'side.json')])
        progress and progress(N, N)
        return results
    finally:
        en.close(); jp.close()
        if gb: gb.close()

def report(results, ref, rnd, t0, log, voice='jp', intro='gbr', textures='stock'):
    log('\nDone in %.0f minutes. Fingerprints of the built %s files, %s voices, %s intro, %s textures (for the project owner):' % ((time.time() - t0) / 60, rnd, VOICES[voice], INTROS[intro], TEXTURES[textures]))
    for k, v in results.items(): log('  %-12s %s  %s' % (k, v, 'matches the reference build' if ref.get(k) == v else 'DIFFERS from the reference build'))

def disc_tree(g, replace):
    """a read image's file tree in its FST order, as write_iso's {name: Src | dict}; replace = {lower-case path: Src}"""
    tree = {}
    for e in g.files():
        d = tree; parts = e['path'].split('/')
        for p in parts[:-1]: d = d.setdefault(p, {})
        d[parts[-1]] = replace.get(e['path'].lower()) or gcm.Src(gcm=g, entry=e)
    return tree

EARLIER_DOL = {'17a54d6a519f163952c781ed74b2430e': '0.170.0', '91d353d1492dc34d1ed5fb8acc3e1a86': '0.170.0',
               '3de4adc21f3c7466e4f586853f27dd25': '0.170.1', '43c8076079bc5b4d1d9f29dfa1f0435d': '0.170.1',
               'bb99a3771862e0d89839edd316d2a500': '0.170.0 (Anime Colors)', 'd0645595da5e5bb176df11162c8d6d7d': '0.170.0 (Anime Colors)',
               '4b0fd5a13316c8728999a7f3410cf316': '0.170.1 (Anime Colors)', 'c113dedd2d830f6e7591ff5042b898a2': '0.170.1 (Anime Colors)',
               '02928c7b9701b949acba0ce57001bd70': '0.169.0 or 0.169.1', 'f35f16407c29bca07efc4e15f61d4521': '0.169.0 or 0.169.1',
               '539101b37aefdb7343e5ffb3fa781ecc': '0.169.0 (Anime Colors)', '2037b8f2312aaefcd21b76a54cb9cc90': '0.169.0 (Anime Colors)',
               '083d3e5e9eb39a09c7388d1cf472502c': '0.169.1 (Anime Colors)', '6c85cbd403841548ccb32a79b6ea9122': '0.169.1 (Anime Colors)',
               '6eb616ac2cd404168c5e1ad216858941': '0.168.0 or 0.168.1', 'c27a9c503dba1c1b2a23af913c4cd1c5': '0.168.0 or 0.168.1',
               '15c04b3ef6cd83423a7f917527103b95': '0.168.0 (Anime Colors)', 'd1941f1f79faaffd0481522dec7f164a': '0.168.0 (Anime Colors)',
               'af03a3d43fdaa310c21de89ceb3d5c7f': '0.168.1 (Anime Colors)', '284907f22dbe0d57729115843aacb270': '0.168.1 (Anime Colors)',
               '80afe11a6d6d37e4be21a70ef10c55ec': '0.167.0 or 0.167.1', '8c67c54c5b1f1575e4afaae82020c230': '0.167.0 or 0.167.1',
               'bc1eefcea960ca3a8a08e07eb482f20a': '0.167.0 (Anime Colors)', 'b9a02c46dda747a4d399fdeb05155c1a': '0.167.0 (Anime Colors)',
               '2f8333c713dc1a844021f8ae974de392': '0.167.1 (Anime Colors)', 'b0b05a595064c103e1b3be59f930f8e1': '0.167.1 (Anime Colors)',
               '5d58be703e81c5c4d0a04e96531f2784': '0.166.0 or 0.166.1', '66bf65b51e54af70024ff3a1750b50c9': '0.166.0 or 0.166.1',
               'e9f53e404b005c8c00bf0f38a8fb84ae': '0.166.0 (Anime Colors)', '975ff325756342d3211113583f571c2c': '0.166.0 (Anime Colors)',
               '25144b9e07c8f1fcb6bb4015dd77959f': '0.166.1 (Anime Colors)', '6f9f45e1fc5fc7dca74d141e16b30ee3': '0.166.1 (Anime Colors)',
               '0756e3c17d84bb5804d7480d89a5470a': '0.165.0 or 0.165.1', '3ff722f27a8658a2e6bcc159b304bc42': '0.165.0 or 0.165.1',
               '90e69ad370afb63e24f819b3102f51db': '0.165.0 (Anime Colors)', '26e10a48575cb324403a7d93041563eb': '0.165.0 (Anime Colors)',
               '28c9a90d2814cf7480773cde63792dc6': '0.165.1 (Anime Colors)', '26532e1e887ecc4fb77657d8ef049f48': '0.165.1 (Anime Colors)',
               '047cbac25a676e28205a95971e6c6126': '0.164.0 or 0.164.1', 'a393debfd378e802bb738b867ac9e2a4': '0.164.0 or 0.164.1',
               '23c2405cbafb543e6cb8fa540dc666d4': '0.164.0 (Anime Colors)', '96c02ed650d89186777bb86e7460062d': '0.164.0 (Anime Colors)',
               '3b6f85319986d04f4162de948672d350': '0.164.1 (Anime Colors)', '206663b33fddfc9b4d4fc1a69de49623': '0.164.1 (Anime Colors)',
               '6c697e7377d07c299fcdbfea81703fad': '0.163.0 or 0.163.1', '52a391669bb568b9d4feb172c8d9dfae': '0.163.0 or 0.163.1',
               '212d4ace778d24f9a5b730da759db829': '0.163.0 (Anime Colors)', 'b7c465c518a83dbee76aea3479095421': '0.163.0 (Anime Colors)',
               '2ef26ceb023708b0590749274718273c': '0.163.1 (Anime Colors)', '8fcd938d7b45b635633a35901fca1da4': '0.163.1 (Anime Colors)',
               'dc4431b99018688cecc3b7d265f9d965': '0.162.0 or 0.162.1', '5e74eefcf92c40a9e41f945295a88b12': '0.162.0 or 0.162.1',
               '48f039bbf15750fca03fe3b794465cea': '0.161.0', 'c4161e4571bb45cd111cc1ee0b7f61f2': '0.161.0',
               'e12c97a917bc2093bfb9557cff5a7e58': 'r160b or r160.2b (before the Aokiji voice fix)', '60929b863f33e4856e87e95d15f4b402': 'r160b or r160.2b (before the Aokiji voice fix)',
               'daf0b45810b9860e09ba93f51d2f98ed': 'r128', 'f065658e797a6c3531b31bcf5d067968': 'r155',
               '8ec4ddc9644eee8929e07284e421a68e': 'r156', '484886673109aa2d20cfec8f87bbdc83': 'r157 to r159'}
EARLIER_OGA2 = {'a79ca76bac2f1279786dd4583c2897ec': '0.170.0', '89d83355d53214dbdd7baf3196b5cf9b': '0.170.0 (Anime Colors)',
                '12afbc30ace897b567372f66b89379a6': '0.170.0', 'f36e8670863f03895f65a70a7cc8b55f': '0.170.0 (Anime Colors)',
                '2aabb447b94cf8d83e53e8107c07fea5': '0.170.1', '0671865b7268238c0ccd747b4315bbdd': '0.170.1 (Anime Colors)',
                '28cf919ff1736369168c1bd1af92f155': '0.170.1', 'd0322bcfd8b2252b39698970b263b4c9': '0.170.1 (Anime Colors)',
                '60a9d53c2021fcb5654a380b85c6e8f5': '0.169.0', '1f6924f40656f1c266f83b201b64e6e9': '0.169.0 (Anime Colors)',
                '78c2e0f91270f53b3bcb26d9d46cd990': '0.169.0', '30d262a17eeb49bd93821c831418f2f0': '0.169.0 (Anime Colors)',
                '6b8245c606177fc30e8161980c8d5dea': '0.169.1', '75974bb4c99941ccb457ae4fa4af7808': '0.169.1 (Anime Colors)',
                '75cd38cf2380f43b1f1db9d3a4a4b870': '0.169.1', '9b61d4703db8723022e0ca5dcb1505a3': '0.169.1 (Anime Colors)',
                'd84dd505d64c6e064d9e66b27241b4c9': '0.168.0', '776fc0e61aeac05314de6997a2e01889': '0.168.0 (Anime Colors)',
                '102186a570249158a6fea8f81e03e449': '0.168.0', '1da9595d974fb18e18a13b9e14496040': '0.168.0 (Anime Colors)',
                'e0db7e43282d9b9f40894dee19d00fe5': '0.168.1', '292937dd3cac6743cbded86bde83c41e': '0.168.1 (Anime Colors)',
                '35e60383bf7b1d18078aaadf0b2b63e7': '0.168.1', '624f8bab6d0e46f403899d89a41c866f': '0.168.1 (Anime Colors)',
                'afc8b38fb4e65ac4e422e9756d1e4f55': '0.167.0', '64f04203c87a43e8ab0a719d73b682bd': '0.167.0 (Anime Colors)',
                'f1700d3628e225132d6ba4a9e02e6883': '0.167.0', '08215235557301a856b71b95a1567311': '0.167.0 (Anime Colors)',
                'f436d28d2e2d4a3c53e34d5778c2771b': '0.167.1', '8d4cf97fcdb0dbdee816a54bcdf4cef7': '0.167.1 (Anime Colors)',
                '3b5f9f072f90002224dbd69a5a1401cc': '0.167.1', '5129b989194ef1653e0e460bd462fed9': '0.167.1 (Anime Colors)',
                '2e2fbbe19c8b7e9ab7969d72c4fa0ee2': 'r157', '246146558c121f30425ea52653be7c90': 'r159', '114a89d106e08958cb3809a4f906edde': 'r158'}

def upgrade_help(found):
    """the message for an image the upgrade cannot take"""
    return ('%s The upgrade only works on an unchanged %s image made by this patcher. To get %s: in the "%s" tab '
            'choose "Build from scratch" with your English Grand Adventure, Japanese Grand Battle Rush and Grand Battle! 3 discs '
            '(it builds the newest version directly), or build %s first with the "Build %s" tab and then upgrade that.'
            % (found, ROUND, GB3_ROUND, GB3_TAB, ROUND, ROUND))

def current_dols():
    """the main.dol fingerprints of this round's own builds"""
    return {refs(g, v, 'gbr', t)['main.dol'] for g in (False, True) for v in VOICES for t in TEXTURES}

def earlier_round(r, hd):
    """the name of the earlier round an image is, or None. hd = its main.dol's md5; oga2.apf decides where rounds share a main.dol"""
    if hd not in EARLIER_DOL: return None
    shared = hd in current_dols()
    if not shared and hd != '484886673109aa2d20cfec8f87bbdc83': return EARLIER_DOL[hd]
    e = next((x for x in r.files() if x['path'].lower() == 'oga2.apf'), None)
    return EARLIER_OGA2.get(r.md5_file(e)[0] if e else '', None if shared else EARLIER_DOL[hd])

def r160_voice(oga2_md5):
    """voice language of an r160 / r160b oga2.apf made by this patcher, or None"""
    if oga2_md5 in (R160_OGA2, REFERENCE['oga2.apf']): return 'jp'
    if oga2_md5 and oga2_md5 == REFERENCE_EN['oga2.apf']: return 'en'
    return None

def run_upgrade(r160_iso, gb3_iso, out_iso, workdir, log=print, progress=None, keep_files=None, voice=None, textures='stock', direct=False):
    """an existing r160 ISO (Grand Adventure+, checked against REFERENCE) + the Grand Battle! 3 disc -> r160.2.
    Same oga2.apf / oga_bgm.afs bytes as run_build(..., gb3_iso=...); every other file is copied from the r160 image.
    The voices follow the r160 image (Japanese or English); voice = the language asked for (None = whatever the image has).
    textures = 'stock' / 'anime': the image itself must have the Stock textures (the Grand Battle! 3 layer is checked against them)."""
    if textures not in TEXTURES: raise BuildError('Unknown textures option %r (use stock or anime).' % textures)
    L = Logger(log); log = L.log; t0 = time.time(); N = 6
    os.makedirs(workdir, exist_ok=True)
    need = 2 * 1024 ** 3 + GB3_EXTRA
    free = shutil.disk_usage(workdir).free
    if free < need: raise BuildError('Not enough free disk space in %s: %.1f GB free, about %.0f GB needed.' % (workdir, free / 1024 ** 3, need / 1024 ** 3))
    if os.path.abspath(out_iso) in (os.path.abspath(r160_iso), os.path.abspath(gb3_iso)): raise BuildError('The output file must not be one of the input discs.')
    def step(n, text): log('\n[%d/%d] %s   (%s since start)' % (n, N, text, elapsed(t0))); progress and progress(n - 1, N)
    W = lambda n: os.path.join(workdir, n)
    r = gcm.GCM(r160_iso, library=direct and r160_iso.endswith('.library.json'))
    try:
        step(1, 'Checking the discs')
        if r.game_id == GB3_ID: raise BuildError('The first disc is Grand Battle! 3 (%s). Pick it in the Grand Battle! 3 row instead.' % GB3_ID + upgrade_help(''))
        if r.game_id == EN_ID:
            raise BuildError(upgrade_help('The first disc has the original Grand Adventure game ID (%s): it is either the unmodified '
                                          'English game or a Grand Adventure+ build from before r153 (older rounds kept that ID).' % EN_ID))
        if r.game_id != OUT_ID.decode():
            raise BuildError(upgrade_help('The first disc is %s (%s), not Grand Adventure+ (%s).' % (r.game_id, r.title, OUT_ID.decode())))
        dol = gcm.read_dol(r); no_intro = has_no_intro(dol)
        if no_intro: dol = set_no_intro(dol, False)
        hd = hashlib.md5(dol).hexdigest()
        rnd = earlier_round(r, hd)
        if rnd:
            raise BuildError(upgrade_help('This is Grand Adventure+ %s, an earlier round.' % rnd))
        if hd in (GB3_REFERENCE['main.dol'], GB3_REFERENCE_EN['main.dol']): raise BuildError('This image is already %s: there is nothing to upgrade.' % GB3_ROUND)
        for (g3, _), a in ANIME_REFERENCE.items():
            if hd == a['main.dol']:
                raise BuildError('This image is already %s: there is nothing to upgrade.' % GB3_ROUND if g3 else
                                 'This %s image was built with the Anime Colors textures. The upgrade needs one built with the Stock textures '
                                 '(you can choose Anime Colors for the upgraded game), or choose "Build from scratch" in the "%s" tab.' % (ROUND, GB3_TAB))
        if hd not in (REFERENCE['main.dol'], REFERENCE_EN['main.dol']):
            raise BuildError(upgrade_help('This Grand Adventure+ image is not a round this patcher knows (its main.dol differs): '
                                          'a newer round, or a modified or damaged image.'))
        log('  Grand Adventure+ image: %s | Grand Battle! 3 disc: %s' % (r.title, check_gb3(gb3_iso)))
        step(2, 'Reading the Grand Adventure+ files')
        have = None
        for n, w in (('oga2.apf', 'r160_oga2.apf'), ('oga_bgm.afs', 'r160_bgm.afs')):
            extract(r, n, W(w), None, L, 'Grand Adventure+ image'); h = md5_of(W(w))
            if n == 'oga2.apf' and h in (GB3_REFERENCE['oga2.apf'], GB3_REFERENCE_EN['oga2.apf']):
                raise BuildError('This image is already %s: there is nothing to upgrade.' % GB3_ROUND)
            if n == 'oga2.apf': have = r160_voice(h)
            ok = have is not None and hd == refs(False, have)['main.dol'] and (n == 'oga2.apf' or h == refs(False, have)[n])
            if not ok:
                raise BuildError(upgrade_help('This image has the %s main.dol, but its %s does not match (md5 %s): it was '
                                              'modified or damaged after it was built.' % (ROUND, n, h)))
        log('  Its voices: %s' % VOICES[have])
        if voice and voice != have:
            raise BuildError('This image has %s voices, but %s voices were chosen. The upgrade keeps the image\'s voices: choose %s, '
                             'or build %s with %s voices from scratch in the "%s" tab.'
                             % (VOICES[have], VOICES[voice], VOICES[have], GB3_ROUND, VOICES[voice], GB3_TAB))
        op = next((x for x in r.files() if x['path'].lower() == 'movie/oga2op.sfd'), None)
        oph = r.md5_file(op)[0] if op else None
        intro = next((k for k, v in INTRO_MD5.items() if v == oph), None)
        if intro is None: raise BuildError('Grand Adventure+ image: movie/oga2op.sfd is missing or not one of the %s intros.' % ROUND)
        if no_intro: intro = 'none'
        log('  Its intro movie: %s (kept)' % INTROS[intro])
        step(3, 'Adding the Grand Battle! 3 content (%s)' % GB3_ROUND)
        open(W('main_new.dol'), 'wb').write(dol)
        gb3_layer(W('r160_oga2.apf'), W('r160_bgm.afs'), gb3_iso, W('oga2_new.apf'), W('bgm_new.afs'), workdir, L, have, W('main_new.dol'))
        dol = open(W('main_new.dol'), 'rb').read(); rm(W('main_new.dol'))
        rm(W('r160_oga2.apf'), W('r160_bgm.afs'))
        if textures == 'anime': dol = texture_layer(W('oga2_new.apf'), dol, L)
        dol_md5 = hashlib.md5(dol).hexdigest()
        if no_intro: dol = set_no_intro(dol)
        step(4, 'Laying out the new disc image')
        bn = next(x for x in r.files() if x['path'].lower() == 'opening.bnr')
        tree = disc_tree(r, {'oga2.apf': gcm.Src(path=W('oga2_new.apf')), 'oga_bgm.afs': gcm.Src(path=W('bgm_new.afs')),
                             'opening.bnr': gcm.Src(data=vertag.banner(discname.banner(r.read(bn['off'], bn['size'])), GB3_ROUND))})
        if direct:
            return install_files(out_iso, r, tree, dol, refs(True, have, intro, textures),
                                 GB3_ROUND, have, intro, log, t0, progress, N)
        step(5, 'Writing the new disc image (%.2f GB)' % (r.size / 1024 ** 3))
        gcm.write_iso(out_iso, r, dol, tree, r.size, progress=lambda a, b: progress and progress(4 + a / b, N))
        step(6, 'Checking the finished image')
        chk = gcm.GCM(out_iso)
        try:
            if chk.game_id != OUT_ID.decode(): raise BuildError('Self-check failed: the new image has game ID %s.' % chk.game_id)
            files = {x['path'].lower(): x for x in chk.files()}
            for p, src in (('oga2.apf', W('oga2_new.apf')), ('oga_bgm.afs', W('bgm_new.afs'))):
                if chk.md5_file(files[p])[0] != md5_of(src): raise BuildError('Self-check failed: %s in the new image differs from the built file.' % p)
            if chk.read(chk.dol_off, len(dol)) != dol: raise BuildError('Self-check failed: main.dol in the new image differs.')
        finally: chk.close()
        results = {'oga2.apf': md5_of(W('oga2_new.apf')), 'oga_bgm.afs': md5_of(W('bgm_new.afs')), 'main.dol': dol_md5, 'oga2op.sfd': oph}
        report(results, refs(True, have, intro, textures), GB3_ROUND, t0, log, have, intro, textures)
        if not keep_files: rm(W('oga2_new.apf'), W('bgm_new.afs'))
        progress and progress(N, N)
        return results
    finally:
        r.close()

def cli_options(a):
    """pull --english, --intro gbr|gb|ga|none, --gb GRAND_BATTLE.iso and --textures stock|anime out of an argument list -> (rest, voice, intro, gb_iso, textures)"""
    a = list(a); v = 'jp'; intro = gb = None; tex = 'stock'
    if '--english' in a: a.remove('--english'); v = 'en'
    for opt in ('--intro', '--gb', '--textures'):
        if opt in a:
            i = a.index(opt); val = a[i + 1] if i + 1 < len(a) else None; del a[i:i + 2]
            if opt == '--intro': intro = val
            elif opt == '--gb': gb = val
            else: tex = val
    return a, v, intro, gb, tex

if __name__ == '__main__':
    import multiprocessing; multiprocessing.freeze_support()
    a, v, intro, gb, tex = cli_options(sys.argv[1:])
    if len(a) == 5 and a[0] == '--upgrade': run_upgrade(*a[1:], voice=v if '--english' in sys.argv else None, textures=tex)
    elif len(a) == 4: run_build(*a, voice=v, intro=intro, gb_iso=gb, textures=tex)
    elif len(a) == 5: run_build(a[0], a[1], a[3], a[4], gb3_iso=a[2], voice=v, intro=intro, gb_iso=gb, textures=tex)
    else:
        print('usage:  py build.py [options] EN.iso JP.iso OUT.iso WORKDIR                 (1.00.00)\n'
              '        py build.py [options] EN.iso JP.iso GB3.iso OUT.iso WORKDIR         (1.00.10)\n'
              '        py build.py --upgrade R160.iso GB3.iso OUT.iso WORKDIR              (1.00.00 ISO -> 1.00.10; keeps its voices and intro)\n'
              'options: --english             English voices for the characters both games share (default Japanese)\n'
              '         --intro gbr|gb|ga|none  intro movie: Grand Battle Rush, Grand Battle, the original, or none: straight to\n'
              '                               the title screen (default: gbr for Japanese voices, gb for English)\n'
              '         --gb GRAND_BATTLE.iso the English One Piece: Grand Battle disc, needed for --intro gb\n'
              '         --textures stock|anime  Anime Colors = Remote_Performer2021\'s texture pack (default stock)'); sys.exit(1)
