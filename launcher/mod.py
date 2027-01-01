"""python mod.py NAME ...           compile mods\\NAME\\mod.c into builds\\mods\\NAME.dll
python mod.py --watch NAME ...   and again whenever its source or the header changes; the running game (MODS_WATCH=1) takes the new one"""
import glob, hashlib, os, subprocess, sys, threading, time
import gamesetup
HERE = gamesetup.HERE; GCC = gamesetup.compiler()
HEADERS = [HERE + '\\' + f for f in ('ga.h', 'ga_draw.h', 'ga_api.h', 'ga_game.h')]; TEXTS = [HERE + '\\' + f for f in ('signatures.txt', 'layouts.txt')]


def dll(name): return f'{HERE}\\builds\\mods\\{name}.dll'


one = threading.RLock()                                  # the page and the watcher may want the same one
def compile(name, target=None, defines=()):
    with one: return _compile(name, target, defines)


def _compile(name, target, defines):
    """'' if it went well, else what the compiler says about it.  The old library stays when it does not"""
    target = target or dll(name); os.makedirs(os.path.dirname(target), exist_ok=True); new = target + '.new'
    if os.path.exists(target + '.made'): os.remove(target + '.made')      # fresh() writes it again
    r = subprocess.run([GCC, '-O2', '-Wall', '-Wno-unused', '-Wno-scalar-storage-order', '-Werror=incompatible-pointer-types', '-Werror=int-conversion', '-Werror=implicit-function-declaration',
                        '-Werror=return-type', '-fno-diagnostics-show-caret', '-ffp-contract=off', '-fno-strict-aliasing', '-shared', '-static', '-I' + HERE, *defines,
                        f'{HERE}\\mods\\{name}\\mod.c', '-o', new], capture_output=True, text=True, errors='replace', creationflags=0x08000000)
    said = '\n'.join(l.replace(HERE + '\\', '').replace(HERE.replace('\\', '/') + '/', '') for l in r.stderr.splitlines() if ': error:' in l or ': warning:' in l or 'undefined' in l)
    if r.returncode: return said or r.stderr[-1000:] or 'the compiler failed'
    if said: print(said, flush=True)
    for _ in range(50):                                   # the game may be reading the old one this moment
        try: os.replace(new, target); return ''
        except PermissionError: time.sleep(.02)
    return 'the library could not be written'


def time_of(path):
    try: return os.stat(path).st_mtime_ns
    except OSError: return 0


def fresh(name):
    """compile it if its library was made from something else; '' or what is wrong"""
    with one:
        h = hashlib.sha256()                              # not by time: an update brings files that are older than a library made here
        for p in (f'{HERE}\\mods\\{name}\\mod.c', *HEADERS):
            with open(p, 'rb') as f: h.update(f.read())
        key, note = h.hexdigest(), dll(name) + '.made'
        try:
            with open(note) as f:
                if f.read() == key and os.path.isfile(dll(name)): return ''
        except OSError: pass
        wrong = compile(name)
        if not wrong:
            with open(note, 'w') as f: f.write(key)
        return wrong


def watch(names, say=print, stop=lambda: False):
    """compile now and after every change, until stop() says so.  names: a list, or a function that gives it"""
    seen, texts = {}, None
    while not stop():
        now = [time_of(p) for p in TEXTS]
        if texts is not None and now != texts and os.path.isfile(HERE + r'\modheader.py') and not gamesetup.FROZEN:
            r = subprocess.run([sys.executable, HERE + r'\modheader.py'], capture_output=True, text=True, creationflags=0x08000000); say((r.stdout + r.stderr).strip())
        texts = now
        head = [time_of(p) for p in HEADERS]
        for n in names() if callable(names) else names:
            key = [time_of(f'{HERE}\\mods\\{n}\\mod.c'), *head]
            if not key[0] or seen.get(n) == key: continue
            first = n not in seen; seen[n] = key; t = time.time(); wrong = fresh(n) if first else compile(n)
            say(f'[mod] {n}: ' + (f'NOT changed, the one before goes on:\n{wrong}' if wrong else f'compiled in {time.time() - t:.1f} s' if not first else 'ready'))
        time.sleep(.2)


def sweep():
    """copies left by games that have ended (a running one keeps its own open)"""
    for p in glob.glob(HERE + r'\builds\mods\*.tmp'):
        try: os.remove(p)
        except OSError: pass


if __name__ == '__main__':
    sweep(); names = [a for a in sys.argv[1:] if a != '--watch']
    if '--watch' in sys.argv:
        try: watch(names, lambda t: print(t, flush=True))
        except KeyboardInterrupt: pass
    else:
        bad = False
        for n in names: wrong = compile(n); bad |= bool(wrong); print(n, wrong or 'compiled')
        sys.exit(bad)
