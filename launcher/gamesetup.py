"""Turn a game's main.dol into a Windows program: translate it to C (lift.py), then compile that.  The program ships no game
code or data: library.py takes main.dol from the player's own discs.  All installed versions become one program, builds/game;
which one it plays is told by the main.dol it loads (dol) and a number (variant)."""
import concurrent.futures, hashlib, json, os, re, shutil, subprocess, sys, tempfile

FROZEN = getattr(sys, 'frozen', False)                       # running as Grand Adventure+.exe: the program's files are beside it
HERE = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
DISTRO = 'Ubuntu-24.04'
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
SOURCES = ['boot.c', 'hle.c', 'runtime.c', 'audio.c', 'gx.c', 'input.c', 'prof.c', 'exi.c', 'realdraw.c', 'mods.c']
HEADERS = ['ppc.h', 'devices.h', 'runtime.h', 'input.h', 'player_gl.h', 'plat.h', 'interp.h', 'mesh.h', 'special.h', 'sound_store.h', 'card.h', 'card_shaders.h', 'card_spirv.h', 'card_vk.h', 'texpack.h', 'diffs.h', 'xxh64.h', 'ga_api.h', 'wrapped.h']


def compiler():
    """MinGW gcc for a native Windows build, or '' (then the game is built and run inside WSL)"""
    for folder in (os.path.join(HERE, 'mingw64'), os.path.join(HERE, '..', '..', 'mingw', 'mingw64')):
        gcc = os.path.abspath(os.path.join(folder, 'bin', 'gcc.exe'))
        if os.path.isfile(gcc):
            return gcc
    return ''


def folder_trouble():
    """why games cannot be built where the program lies, or '': the assembler and the linker only know the letters of the PC's own language"""
    if os.name == 'nt':
        for path, what in ((HERE, 'Grand Adventure+ is in a folder'), (tempfile.gettempdir(), 'Your Windows temporary folder is one')):
            try:
                same = path.encode('mbcs', 'strict').decode('mbcs') == path
            except UnicodeError:
                same = False
            if not same:
                return f'{what} whose name has letters the compiler cannot read:\n{path}\n\nMove Grand Adventure+ to a folder with a plain name, like C:\\Games\\Grand Adventure+.'
    return ''


GAME = os.path.join(HERE, 'builds', 'game')                  # the one program all installed versions share


def program():
    return os.path.join(GAME, 'boot.exe')
FLAGS = '-O1 -foptimize-sibling-calls -ffp-contract=off -fno-strict-aliasing -U_FORTIFY_SOURCE -w -I.'
# for gpu.c.  gcc on Windows keeps the stack on 16-byte borders but writes 32-byte registers there as if on 32: a crash now and then,
# by where a thread's stack happens to begin.  The assembler makes those moves the kind that takes any address.
FAST = ['-O3', '-march=native', '-ffast-math', '-Wa,-muse-unaligned-vector-move']
LINK = ['-static', '-Wl,--stack,16777216', '-lopengl32', '-ld3d11', '-ldxgi', '-ld3dcompiler_47', '-lgdi32', '-luser32', '-lwinmm', '-lpthread', '-lm']


def link_mods(folder):
    """for the linker: mods.c comes between hle.c and the game functions it lies around; everything is exported, so that the switches' libraries
    (switchlib.py) can call and be called like the game's own code: folder/boot.a says how"""
    with open(os.path.join(HERE, 'wrapped.h')) as f:
        names = re.findall(r'X\((\w+),', f.read())
    with open(os.path.join(HERE, 'hle.txt')) as f:
        if names != [n[1:] for n in f.read().split() if n[0] == '+']:
            raise RuntimeError('wrapped.h does not fit hle.txt')
    return [*(f'-Wl,--wrap=orig_{n}' for n in names), '-Wl,--export-all-symbols', '-Wl,--out-implib,' + os.path.join(folder, 'boot.a')]


# names the host code needs the addresses of
WANT = ('sin cos tan atan asin acos log sqrt floor atan2 pow strlen strcpy strcmp strcat strrchr memmove qsort atoi '
        'sprintf SelectThread InterruptHandlerTable OSDisableScheduler OSEnableScheduler __OSReschedule '
        'DecrementerExceptionCallback PSMTXIdentity PSMTXTrans PSMTXScale PSMTX44Copy PSMTX44Concat __start').split()


def wsl_path(p):
    p = os.path.abspath(p)
    return '/mnt/' + p[0].lower() + p[2:].replace('\\', '/')


def symbols_file():
    own = os.path.join(HERE, 'symbols.txt')
    return own if os.path.exists(own) else os.path.join(HERE, '..', 'ga_decomp', 'config', 'GOQE', 'symbols.txt')


def write_addrs(out):
    addr = {}
    for line in open(symbols_file(), encoding='utf-8'):
        m = re.match(r'(\S+) = \.(?:text|init|sbss|sdata|bss|data):0x(\w+);', line)
        if m and re.sub(r'_[0-9A-F]{8}$', '', m[1]) in WANT:
            addr[re.sub(r'_[0-9A-F]{8}$', '', m[1])] = m[2]
    with open(os.path.join(out, 'addrs.h'), 'w') as f:
        f.write(''.join(f'#define A_{k} 0x{v}u\n' for k, v in addr.items()))


def stamp():
    """changes when the program itself changes, so that old builds are made again"""
    h = hashlib.md5()
    h.update(f'{FLAGS} {FAST} {WANT} {bool(compiler())}'.encode())
    for name in ['lift.py', 'hle.txt', 'gpu.c', 'plat_win.c', 'card_d3d11.c', 'card_vulkan.c', *SOURCES, *HEADERS, symbols_file()]:
        h.update(open(name if os.path.isabs(name) else os.path.join(HERE, name), 'rb').read())
    return h.hexdigest()


def wsl(script, say):
    p = subprocess.Popen(['wsl.exe', '-d', DISTRO, '-e', 'bash', '-c', script], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, creationflags=NOWIN)
    for raw in p.stdout:
        line = raw.decode('utf-8', 'replace').replace('\0', '').rstrip()
        if line:
            say(line)
    return p.wait()


def dol(code):
    """a game version's main.dol as the program loads it"""
    return os.path.join(GAME, 'dol', code + '.dol')


def _record():
    try:
        with open(os.path.join(GAME, 'built.json')) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def variant(code):
    """which of the versions inside the program this one is"""
    return _record().get('variants', {}).get(code, 0)


def is_current(code):
    made = _record()
    return (made.get('stamp') == stamp() and code in made.get('variants', {}) and os.path.isfile(dol(code))
            and (not made.get('dol_hashes') or made['dol_hashes'].get(code) == file_hash(dol(code)))
            and _have_program())


def _have_program():
    return os.path.isfile(program()) if compiler() else subprocess.run(
        ['wsl.exe', '-d', DISTRO, '-e', 'bash', '-c', 'test -x ~/ga_lift/game/boot'], creationflags=NOWIN).returncode == 0


def file_hash(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def translation_key(dols, codes, stock):
    inputs = [os.path.join(HERE, n) for n in ('lift.py', 'hle.txt')]
    inputs += [symbols_file(), stock, *(dols[c] for c in codes)]
    return [codes, WANT, sys.version, *map(file_hash, inputs)]


def output_hashes(out):
    return {n: file_hash(os.path.join(out, n)) for n in sorted(os.listdir(out))}


def build(dols, stock, say=print):
    """One program for all of these versions.  dols = {code: main.dol file}, stock = the stock game's main.dol file.
    What they share is compiled once; versions that differ only in data (the voices) need no compiling of their own."""
    if folder_trouble():
        raise RuntimeError(folder_trouble())
    codes = sorted(dols, key=lambda c: (dols[c] != stock, c))
    old, gcc = _record(), compiler()
    key = translation_key(dols, codes, stock)
    if old.get('translation', key) == key and all(is_current(code) for code in dols):
        say('Already built.')
        return
    new = GAME + '.new'                                      # the program there is stays usable until this one is finished
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(os.path.join(new, 'dol'))
    out = os.path.join(new, 'out')
    for code in codes:
        shutil.copy(dols[code], os.path.join(new, 'dol', code + '.dol'))
    previous = os.path.join(GAME, 'out')
    if (gcc and old.get('translation') == key and os.path.isdir(previous)
            and old.get('outputs') == output_hashes(previous)
            and all(os.path.isfile(dol(c)) and old.get('dol_hashes', {}).get(c) == file_hash(dol(c)) for c in codes)):
        say('Reusing verified game translation.')
        shutil.copytree(previous, out)
        for code in codes:
            shutil.copyfile(dol(code), os.path.join(new, 'dol', code + '.dol'))
    else:
        translate(new, codes, stock, out, say)
    with open(os.path.join(out, 'variants.txt')) as f:
        made = {'stamp': stamp(), 'variants': dict(zip(codes, map(int, f.read().split())))}
    made['translation'] = key
    made['outputs'] = output_hashes(out)
    made['dol_hashes'] = {c: file_hash(os.path.join(new, 'dol', c + '.dol')) for c in codes}
    h = hashlib.md5()
    for name in sorted(os.listdir(out)):
        if name != 'variants.txt':
            with open(os.path.join(out, name), 'rb') as f:
                h.update(name.encode() + f.read())
    made['code'] = h.hexdigest()
    if (old.get('stamp'), old.get('code')) == (made['stamp'], made['code']) and _have_program():
        say('The program already has this code.')
        if gcc:
            shutil.copy(program(), new)
            shutil.copy(os.path.join(GAME, 'boot.a'), new)
    else:
        say('Compiling changed files...')
        native_compile(gcc, new, say) if gcc else wsl_compile(out, say)
    with open(os.path.join(new, 'built.json'), 'w') as f:
        json.dump(made, f, indent=1)
    previous = GAME + '.previous'
    if os.path.exists(GAME):
        shutil.rmtree(previous, ignore_errors=True)
        os.replace(GAME, previous)
    try:
        os.replace(new, GAME)
    except OSError:
        if os.path.exists(previous):
            os.replace(previous, GAME)
        raise
    shutil.rmtree(previous, ignore_errors=True)
    for name in os.listdir(os.path.dirname(GAME)):
        if re.fullmatch('[0-9a-f]{8}', name):
            shutil.rmtree(os.path.join(os.path.dirname(GAME), name), ignore_errors=True)


def translate(new, codes, stock, out, say):
    say('Translating the game code...')
    lifter = [sys.executable, '--lift'] if FROZEN else [sys.executable, '-I', os.path.join(HERE, 'lift.py')]
    log = os.path.join(new, 'lift.log')
    cache = os.path.join(os.path.dirname(GAME), 'translations')
    if compiler():
        lifter += ['--cache', cache]
    with open(log, 'w') as f:
        r = subprocess.run(lifter + ['--dol', '|'.join(os.path.join(new, 'dol', c + '.dol') for c in codes), '--own', '--stock', stock, '--out', out],
                           stdout=f, stderr=f, creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError('translation failed:\n' + open(log, errors='replace').read()[-2000:])
    write_addrs(out)
    if os.path.isdir(cache):
        files = sorted((os.path.join(cache, n) for n in os.listdir(cache) if re.fullmatch('[0-9a-f]{64}\\.json', n)),
                       key=os.path.getmtime, reverse=True)
        for path in files[10:]:
            os.remove(path)


def wsl_compile(out, say):
    files = ' '.join([*SOURCES, *HEADERS, 'gpu.c'])
    script = (f'set -e; which gcc >/dev/null || {{ echo "STOPPED: gcc is not installed in WSL (sudo apt install gcc)"; exit 1; }}; '
              f'O=$HOME/ga_lift/game; rm -rf $O; mkdir -p $O/src/out; '
              f'cd "{wsl_path(HERE)}"; cp {files} $O/src/; cp "{wsl_path(out)}"/* $O/src/out/; cd $O/src; '
              f'F="{FLAGS}"; ls out/*.c {" ".join(SOURCES)} | xargs -P 6 -I{{}} sh -c "nice gcc $F -c {{}} -o {{}}.o"; '
              f'gcc $F {" ".join(FAST[:3])} -c gpu.c -o gpu.c.o; '
              'gcc out/*.o *.c.o /usr/lib/x86_64-linux-gnu/libX11.so.6 /usr/lib/x86_64-linux-gnu/libGL.so.1 '
              '-o $O/boot -lpthread -lm -rdynamic; rm -rf $O/src')
    if wsl(script, say):
        raise RuntimeError('compiling failed')


def native_compile(gcc, folder, say=print):
    obj, out = os.path.join(folder, 'obj'), os.path.join(folder, 'out')
    shutil.rmtree(obj, ignore_errors=True)
    os.makedirs(obj)
    flags = FLAGS.replace('-I.', '').split() + ['-I' + HERE, '-I' + os.path.dirname(out)]
    jobs = [(os.path.join(out, f), []) for f in sorted(os.listdir(out)) if f.endswith('.c')]
    jobs += [(os.path.join(HERE, f), []) for f in [*SOURCES, 'plat_win.c', 'card_d3d11.c', 'card_vulkan.c']] + [(os.path.join(HERE, 'gpu.c'), FAST)]
    # our own sources include "out/funcs.h": give them this build's copy
    src = os.path.join(obj, 'src')
    shutil.copytree(out, os.path.join(src, 'out'), ignore=shutil.ignore_patterns('*.c'))
    for f in [*SOURCES, *HEADERS, 'plat_win.c', 'card_d3d11.c', 'card_vulkan.c', 'gpu.c']:
        shutil.copy(os.path.join(HERE, f), src)
    shutil.copy(os.path.join(HERE, 'ppc.h'), os.path.dirname(obj))        # out/funcs.h includes "../ppc.h"
    jobs = [(os.path.join(src, os.path.basename(p)) if os.path.dirname(p) == HERE else p, e) for p, e in jobs]

    cache = os.path.join(os.path.dirname(GAME), 'objects')
    os.makedirs(cache, exist_ok=True)
    toolchain = hashlib.sha256()
    for exe in (gcc, *(subprocess.check_output([gcc, '-print-prog-name=' + n], creationflags=NOWIN).decode().strip()
                       for n in ('cc1', 'as'))):
        toolchain.update(file_hash(exe).encode())
    toolchain.update(subprocess.check_output([gcc, '-march=native', '-Q', '--help=target'], creationflags=NOWIN))
    compiled = []

    def one(job):
        path, extra = job
        target = os.path.join(obj, os.path.basename(path) + '.o')
        options = [*flags, *extra, '-I' + src]
        # Resolve the compiler's actual include graph, including generated and system headers.
        pre = subprocess.run([gcc, *options, '-E', '-P', path], capture_output=True, creationflags=NOWIN)
        if pre.returncode:
            raise RuntimeError(pre.stderr.decode(errors='replace')[-2000:])
        key = toolchain.copy()
        key.update(repr((options, path, file_hash(path))).encode())
        key.update(pre.stdout)
        del pre
        cached = os.path.join(cache, os.path.basename(target))
        try:
            with open(cached + '.json') as f:
                record = json.load(f)
            if record['key'] == key.hexdigest() and record['sha256'] == file_hash(cached):
                shutil.copyfile(cached, target)
                return target
        except (OSError, ValueError, KeyError):
            pass
        compiled.append(os.path.basename(path))
        r = subprocess.run([gcc, *options, '-c', path, '-o', target], capture_output=True, text=True,
                           creationflags=NOWIN | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        if r.returncode:
            raise RuntimeError(f'compiling {os.path.basename(path)} failed:\n{r.stderr[-2000:]}')
        shutil.copyfile(target, cached + '.new')
        os.replace(cached + '.new', cached)
        with open(cached + '.json', 'w') as f:
            json.dump(dict(key=key.hexdigest(), sha256=file_hash(target)), f)
        return target

    workers = os.environ.get('GA_COMPILE_JOBS', os.environ.get('GA_JOBS', '1'))
    with concurrent.futures.ThreadPoolExecutor(max(1, int(workers)) if workers.isdigit() else 1) as pool:
        objects = list(pool.map(one, jobs))
    say('Compiled %d, reused %d. %s' % (len(compiled), len(jobs) - len(compiled), ', '.join(sorted(compiled))))
    r = subprocess.run([gcc, *objects, *link_mods(folder), '-o', os.path.join(folder, 'boot.exe'), *LINK], capture_output=True, text=True, creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError('linking failed:\n' + r.stderr[-2000:])
    shutil.rmtree(obj, ignore_errors=True)
