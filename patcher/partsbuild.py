import os, sys, json, hashlib, time
from concurrent.futures import ProcessPoolExecutor, as_completed
HERE = os.path.dirname(os.path.abspath(__file__))
import recipe

_R = None
_CACHE_LIMIT = 300 * 1024 * 1024
_PER_WORKER = 700 * 1024 * 1024

def _init(paths):
    global _R
    sys.path[:0] = [HERE, os.path.join(HERE, 'core')]
    _R = recipe.Refs(paths)

def init_path(paths):
    """worker initializer for other modules' process pools (0.162 core voiceadd): make the core folder importable"""
    sys.path[:0] = list(paths)

def _job(args):
    """rebuild one part (+ voice boost) in a worker; returns (name, seconds, boost dB or None)"""
    name, rfile, post, en_name, md5, stock_apf, parts_dir = args
    t = time.time()
    if sum(len(v) for v in _R.cache.values()) > _CACHE_LIMIT: _R.cache.clear()
    part = recipe.apply(open(rfile, 'rb').read(), _R); db = None
    if post == 'boost':
        import voiceboost, bankalign
        part, db = voiceboost.boost(part, en_pack(stock_apf, en_name), bankalign.samples)
    _write(parts_dir, name, part, md5)
    return name, time.time() - t, db

def en_pack(stock_apf, name):
    import smkmodel
    with open(stock_apf, 'rb') as O:
        o, s = smkmodel.locate(O, name); O.seek(o); return O.read(s)

def free_ram():
    """available physical memory in bytes (Windows: GlobalMemoryStatusEx), or None when it cannot be read"""
    try:
        import ctypes
        class MS(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        s = MS(); s.dwLength = ctypes.sizeof(MS)
        return s.ullAvailPhys if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None
    except Exception:
        return None

def workers_default():
    """one fewer than the logical CPUs (the window stays responsive), at most 8, and no more than free RAM allows
    (keeping 1 GB for the rest of the build and the system); always at least 1 = the old single-process speed"""
    limit = os.environ.get('GA_PATCH_JOBS', os.environ.get('GA_JOBS', ''))
    if limit.isdigit(): return max(1, int(limit))
    n = max(1, min(8, (os.cpu_count() or 2) - 1))
    ram = free_ram()
    if ram: n = max(1, min(n, int((ram - 1024 ** 3) // _PER_WORKER)))
    return n

def _cache_dir():
    """2026-12-24: whoever starts the patcher can set GA_PARTS_CACHE to a folder that keeps finished parts between builds: the round tools,
    and since 0.170 Grand Adventure+, which makes both languages one after the other. Every part's md5 is checked when it is taken. The folder's key covers the code that makes parts, a file's key covers its recipe."""
    d = os.environ.get('GA_PARTS_CACHE')
    if not d: return None
    h = hashlib.md5()
    for f in ('recipe.py', 'partsbuild.py', 'voiceboost.py', 'bankalign.py', 'smkmodel.py'):
        p = next((q for q in (os.path.join(HERE, f), os.path.join(HERE, 'core', f)) if os.path.exists(q)), None)
        h.update(open(p, 'rb').read() if p else b'-')
    d = os.path.join(d, h.hexdigest()[:12]); os.makedirs(d, exist_ok=True); return d

def _cache_file(cache, job):
    name, rfile, post, en_name, md5 = job[:5]
    return os.path.join(cache, hashlib.md5(open(rfile, 'rb').read() + repr((name, post, en_name, md5)).encode()).hexdigest())

def build(stock_apf, jp_apf, recipes_dir, parts_dir, log=print, workers=None):
    M = json.load(open(os.path.join(recipes_dir, 'manifest.json'))); os.makedirs(parts_dir, exist_ok=True)
    M = {n: e for n, e in M.items() if not e.get('gen')}
    rpath = lambda e: os.path.join(recipes_dir, e['recipe'])
    jobs = sorted(((n, rpath(e), e.get('post'), e.get('en_pack'), e['md5'], stock_apf, parts_dir) for n, e in M.items()),
                  key=lambda j: -os.path.getsize(j[1]))
    n = workers or workers_default(); t0 = time.time(); boosts = 0
    cache = _cache_dir(); total = len(jobs)
    if cache:
        left = []
        for j in jobs:
            try: data = open(_cache_file(cache, j), 'rb').read(); _write(parts_dir, j[0], data, j[4])
            except (OSError, RuntimeError): left.append(j)
        log('  %d of %d parts reused from the project cache' % (total - len(left), total)); jobs = left
        if not jobs: return len(M)
    ram = free_ram()
    log('  rebuilding %d parts with %d worker processes (%d logical CPUs%s)...' % (len(jobs), n, os.cpu_count() or 0,
        ', %.1f GB RAM free' % (ram / 1024 ** 3) if ram else ''))
    with ProcessPoolExecutor(max_workers=n, initializer=_init, initargs=([stock_apf, jp_apf],)) as P:
        futs = [P.submit(_job, j) for j in jobs]
        for f in as_completed(futs):
            name, sec, db = f.result()
            if db is not None: boosts += 1; log('    %s (+%.1f dB)' % (name, db))
    log('  %d parts rebuilt from the discs (%d voice banks boosted) in %.0f s' % (len(jobs), boosts, time.time() - t0))
    if cache:
        for j in jobs:
            c = _cache_file(cache, j)
            with open(c + '.tmp', 'wb') as f: f.write(open(os.path.join(parts_dir, j[0]), 'rb').read())
            os.replace(c + '.tmp', c)
    return len(M)

def check_generated(recipes_dir, parts_dir):
    """r160b: the parts that core build scripts (mkult, mkr160taunt, mkr160ult) made from the discs must match the reference build"""
    M = json.load(open(os.path.join(recipes_dir, 'manifest.json'))); n = 0
    for name, e in M.items():
        if not e.get('gen'): continue
        p = os.path.join(parts_dir, name)
        if not os.path.exists(p): raise RuntimeError('%s did not make the part %s' % (e['gen'], name))
        h = hashlib.md5(open(p, 'rb').read()).hexdigest()
        if h != e['md5']: raise RuntimeError('generated part %s differs from the reference (md5 %s, expected %s)' % (name, h, e['md5']))
        n += 1
    return n

def _write(parts_dir, name, data, md5):
    h = hashlib.md5(data).hexdigest()
    if h != md5: raise RuntimeError('rebuilt part %s differs from the reference (md5 %s, expected %s)' % (name, h, md5))
    with open(os.path.join(parts_dir, name), 'wb') as f: f.write(data)
