import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
GB3 = ('JYY_BASE.PAC', 'JYY_ELSE.PAC', 'JYY_SND.PAC', 'SKY_BASE.PAC', 'SKY_ELSE.PAC', 'SKY_SND.PAC', 'FACE_HNA_1.PAC')


def apply(apf, dol, og3, workdir, log=print):
    for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS'): os.environ.setdefault(k, '1')
    sys.path[:0] = [HERE, os.path.dirname(HERE)]
    import ga_assets, ga_build, ga_gb3stage, slots
    ws = os.path.join(workdir, 'gb3_stages'); shutil.rmtree(ws, ignore_errors=True)
    try:
        A = ga_assets.Archive(og3)
        for name in GB3:
            P = ga_assets.Pack(A.raw(name)); d = os.path.join(ws, *ga_gb3stage.ROOT.split('/'), 'apf', name); os.makedirs(d)
            for m, *_ in P.members:
                with open(os.path.join(d, m), 'wb') as f: f.write(P.read(m))
        A.f.f.close()
        ga_build.WS = ws; slots.apply(apf, dol)
    finally: shutil.rmtree(ws, ignore_errors=True)
