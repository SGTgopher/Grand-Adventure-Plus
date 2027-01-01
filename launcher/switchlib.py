"""The game code that the switches of features.py need on the PC, made once after an install (library.build), from two translations of each
installed version: as it is, and with everything off.  builds\\game\\switches\\VARIANT-NAME.dll
  board        the code that reads the table of switches; always there when anything is off
  widescreen, training-stage     the functions without that option
So a new choice needs no compiling.  Like the program itself these hold game code made from the player's own discs: never published."""
import concurrent.futures, json, os, re, shutil, subprocess, sys
import gamesetup, library
NAMES = ('board', 'widescreen', 'training-stage')
LOW = gamesetup.NOWIN | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
HEAD = re.compile(r'^(?:static )?void ((?:f|orig)_\w+)\(CPU\* c\) \{', re.M)


def folder(): return os.path.join(gamesetup.GAME, 'switches')
def dll(code, name): return os.path.join(folder(), f'{gamesetup.variant(code)}-{name}.dll')


def stamp():
    """changes with the program and with anything these are made from"""
    import features
    files = [os.path.join(gamesetup.HERE, n) for n in ('ga_api.h',)]; h = [gamesetup._record().get(k) for k in ('stamp', 'code')]
    return [*h, features.RECIPE, MAKER, *map(gamesetup.file_hash, files)]


MAKER = 1                                                    # raise it when this file makes them differently


def ready():
    try:
        with open(os.path.join(folder(), 'made.json')) as f: return json.load(f) == stamp()
    except (OSError, ValueError): return False


def functions(folder):
    out = {}
    for i in range(16):
        with open(f'{folder}\\code{i:02d}.c') as f: t = f.read()
        at = [(m.start(), m[1]) for m in HEAD.finditer(t)]
        for (a, n), (b, _) in zip(at, at[1:] + [(len(t), '')]):
            out[n] = re.sub(r'\nvoid hle_\w+\(CPU\*\);\n*$', '\n', re.sub(r'\bENTER\((0x\w+u), \d+\)', r'ENTERED(\1)', t[a:b]))
    return out


def translate(D, name, dol):
    out, p = f'{D}\\{name}', f'{D}\\{name}.dol'; os.makedirs(out); stock = os.path.join(library.ROOT, 'stock', 'main.dol')
    with open(p, 'wb') as f: f.write(dol)
    lifter = [sys.executable, '--lift'] if gamesetup.FROZEN else [sys.executable, '-I', os.path.join(gamesetup.HERE, 'lift.py')]
    r = subprocess.run([*lifter, '--cache', os.path.join(os.path.dirname(gamesetup.GAME), 'translations'), '--dol', p, '--own', '--stock', stock, '--out', out], capture_output=True, text=True, errors='replace', creationflags=LOW)
    if r.returncode: raise RuntimeError('translation failed: ' + (r.stderr + r.stdout)[-1500:])


def bare(t):
    """without the labels nothing goes to: a word of ours that looks like an address makes lift.py put one there"""
    used = set(re.findall(r'goto (L_\w+)', t)); return re.sub(r'^(L_\w+): ', lambda m: m[0] if m[1] in used else '  ', t, flags=re.M)


def libraries(D, ed, sites, numbers):
    new, old = functions(f'{D}\\{ed}_off'), functions(f'{D}\\{ed}_on'); changed = sorted(n for n in new if n in old and new[n] != old[n] and bare(new[n]) != bare(old[n])); added = sorted(n for n in new if n not in old)
    where = {l.split(' = ')[0]: int(l.split(':0x')[1].split(';')[0], 16) for l in open(gamesetup.symbols_file(), encoding='utf-8') if 'type:function' in l}
    at = lambda n: where[n[5:]] if n.startswith('orig_') else int(n[2:], 16)
    starts = sorted({at(n) for n in new}); of = lambda s: max(a for a in starts if a <= s); group = {}
    for g, ss in sites.items():
        for s in ss:
            if group.setdefault(of(s), g) != g: raise RuntimeError(f'{of(s):08x} belongs to two switches')
    for n in added: group.setdefault(at(n), 'board')
    for n in changed:                                         # these take in the board's code: random stage, availability, supports, start of the memory, cursor past the end, VS picture
        if at(n) in (0x80071848, 0x80193908, 0x801BB834, 0x801F56D8, 0x801C3B58, 0x801C3BD0, 0x801C96C0, 0x800ADBE0): assert at(n) not in group or group[at(n)] == 'board'; group[at(n)] = 'board'
    changed = [n for n in changed if at(n) != numbers]        # features.item_words: numbers, never carried out
    lost = [n for n in changed if at(n) not in group]
    if lost: raise RuntimeError(f'changed, but by no switch: {lost}')
    deaf = [n for n in changed if '{   /* patch code */' in old[n][:120]]
    if deaf: raise RuntimeError(f'patch code cannot be replaced on the PC: {deaf}')
    made = []
    for g in sites:
        mine = [n for n in changed + added if group[at(n)] == g]; name = f'{ed}-{g}'
        own = {n: 's' + n for n in mine}
        def text(n):
            t = HEAD.sub(f'void {own[n]}(CPU* c) {{', new[n], count=1)
            return re.sub(r'\bf_[0-9A-F]{8}(?=\(c\))', lambda x: own[x[0]] if x[0] in added and x[0] in own else x[0], t)
        body = [text(n) for n in mine]; called = sorted({x for t in body for x in re.findall(r'(?<!\w)(f_[0-9A-F]{8})\(c\)', t)}); wrong = [x for x in called if x in added]
        if wrong: raise RuntimeError(f'{name} calls what only another switch has: {wrong}')
        c = ['#include "ppc.h"', '#include "ga_api.h"', *(f'void {n}(CPU*);' for n in called), *(f'void {n}(CPU*);' for n in own.values()), *body,
             'static const ModCode code[] = {' + ', '.join(f'{{0x{at(n):08X}u, (void*){own[n]}}}' for n in sorted(mine, key=at)) + '};',
             'static ModInfo info = {.code = code, .codes = sizeof code / sizeof *code};',
             '__declspec(dllexport) ModInfo* mod_start(const ModApi* api) { return api->version == MOD_API && api->cpu_size == sizeof(CPU) && api->ram == ram ? &info : 0; }']
        open(f'{D}\\{name}.c', 'w', newline='\n').write('\n'.join(c)); made.append(name)
    return made


def compile_(D, new, name):
    flags = [*gamesetup.FLAGS.replace('-I.', '').split(), '-I' + gamesetup.HERE]
    r = subprocess.run([gamesetup.compiler(), *flags, '-shared', '-static', f'{D}\\{name}.c', os.path.join(gamesetup.GAME, 'boot.a'), '-o', f'{new}\\{name}.dll'], capture_output=True, text=True, errors='replace', creationflags=LOW)
    if r.returncode: raise RuntimeError(f'compiling the switches failed:\n{r.stderr[-2000:]}')


def make(say=print):
    """for everything that is installed; nothing to do if they are there"""
    import features
    if not gamesetup.compiler() or ready(): return
    versions = {}
    for key, g in library.index()['games'].items():
        if key != 'stock' and features.known(key): versions.setdefault(gamesetup.variant(g['code']), key)        # the two voices of a game share their code
    if not versions: return
    say('Making the switches for characters, stages and options...')
    D, new = os.path.join(gamesetup.GAME, 'switches.work'), folder() + '.new'
    for d in (D, new): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    jobs, about = [], {}
    for v, key in versions.items():
        m = features.compose(key, [f.key for f in features.offered(key)], pc=True); about[v] = m.sites, m.numbers
        with open(os.path.join(library.ROOT, key, 'main.dol'), 'rb') as f: jobs += [(f'{v}_on', f.read()), (f'{v}_off', m.dol)]
    workers = os.environ.get('GA_COMPILE_JOBS', '2')
    with concurrent.futures.ThreadPoolExecutor(max(1, int(workers)) if workers.isdigit() else 2) as pool:
        list(pool.map(lambda j: translate(D, *j), jobs))
        list(pool.map(lambda n: compile_(D, new, n), [n for v in versions for n in libraries(D, str(v), *about[v])]))
    with open(os.path.join(new, 'made.json'), 'w') as f: json.dump(stamp(), f)
    shutil.rmtree(folder(), ignore_errors=True); os.replace(new, folder()); shutil.rmtree(D, ignore_errors=True)
