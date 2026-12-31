import sys, os, shutil, zlib, base64
TITLE = b'ONE PIECE: GRAND ADVENTURE+'
NAME = b'One Piece: Grand Adventure+'
BANNER_IMG = zlib.decompress(base64.b64decode("""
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
"""))
assert len(BANNER_IMG) == 0x1800

def header(b):
    b = bytearray(b); assert b[0x20:0x40].startswith(b'ONE PIECE'), b[0x20:0x40]
    b[0x20:0x20 + 0x3e0] = TITLE + bytes(0x3e0 - len(TITLE)); return bytes(b)

def banner(b):
    b = bytearray(b); assert b[:4] in (b'BNR1', b'BNR2'), b[:4]
    b[0x20:0x1820] = BANNER_IMG
    for off, n in ((0x1820, 32), (0x1860, 64)): b[off:off + n] = NAME + bytes(n - len(NAME))
    return bytes(b)

if __name__ == '__main__':
    kind, files = sys.argv[1], sys.argv[2:]; f = {'header': header, 'banner': banner}[kind]
    bk = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'BACKUP'); os.makedirs(bk, exist_ok=True)
    for p in files:
        dst = os.path.join(bk, p.replace(':', '').replace('\\', '_').replace('&', ''))
        if not os.path.exists(dst): shutil.copy2(p, dst)
        old = open(p, 'rb').read(); new = f(old)
        if new != old: open(p, 'wb').write(new); print('%s: %s set' % (p, kind))
        else: print('%s: already set' % p)
