r"""savecvt.py (2026-12-09) - turn a stock One Piece: Grand Adventure save into a Grand Adventure+ save.

Grand Adventure+ has its own Game ID (GOXEAF, since r153), so it looks for the save file GOXE instead of the stock GOQE.
The save layout itself is the stock one (core\savefix.py keeps the added characters out of the per-character records),
so a stock save converts by changing the game code in its directory entry: 'GOQE' -> 'GOXE' (one byte). The save data,
its own checksums and the comment / banner / icon stay as they are. Checked against the GOXE.gci we ship: it is the stock
GOQE.gci with that one byte changed.

Two kinds of input:
  .gci  a single save (Dolphin's GCI folder, Swiss / GCMM exports) -> a new GOXE .gci
  .raw  a whole memory card image (Dolphin MemoryCardA.USA.raw, Nintendont / Swiss / GC Loader emulated cards, also .mcd/.mci/.bin)
        -> a new card image with a GOXE copy of the stock save added; the stock save stays on it. An old GOXE save on the
        card is replaced (convert(..., replace=False) refuses instead).
The input file is never changed. CLI:  py savecvt.py IN OUT [--replace]"""
import os, struct

STOCK, PLUS = b'GOQEAF', b'GOXEAF'
BLOCK = 0x2000
DIR_BLOCKS, BAT_BLOCKS, FIRST_DATA = (1, 2), (3, 4), 5
ENTRIES = 127

class SaveError(Exception): pass
class HasPlus(SaveError): pass               # the card already holds a GOXE save and replace=False

def _checksum(b):
    """the GameCube memory card checksum pair over big-endian 16-bit words (0xffff results become 0)"""
    c1 = c2 = 0
    for (w,) in struct.iter_unpack('>H', b):
        c1 = (c1 + w) & 0xffff; c2 = (c2 + (w ^ 0xffff)) & 0xffff
    return 0 if c1 == 0xffff else c1, 0 if c2 == 0xffff else c2

def _name(e): return e[8:40].split(b'\0')[0].decode('ascii', 'replace')

def _check_entry(e, what):
    code = bytes(e[0:6])
    if code == PLUS: raise SaveError('%s is already a Grand Adventure+ save (GOXE).' % what)
    if code[:4] == b'GOQP' or code[:4] == b'GOQJ': raise SaveError('%s is from a %s disc (%s); Grand Adventure+ is built on the US game (GOQE).' % (what, 'European' if code[3:4] == b'P' else 'Japanese', code.decode('ascii', 'replace')))
    if code != STOCK: raise SaveError('%s is not a One Piece: Grand Adventure save (its game code is %s, expected GOQEAF).' % (what, code.decode('ascii', 'replace')))

# ---------------------------------------------------------------- single saves (.gci)
def convert_gci(src, out):
    d = bytearray(open(src, 'rb').read())
    if len(d) < 64 or (len(d) - 64) % BLOCK: raise SaveError('%s is not a .gci save file (unexpected size %d bytes).' % (os.path.basename(src), len(d)))
    _check_entry(d, os.path.basename(src))
    blocks = struct.unpack('>H', d[56:58])[0]
    if blocks * BLOCK != len(d) - 64: raise SaveError('%s is damaged: its header says %d blocks but it holds %d.' % (os.path.basename(src), blocks, (len(d) - 64) // BLOCK))
    d[0:6] = PLUS
    _write(out, d)
    return ['Converted %s (%d blocks) -> %s' % (_name(d), blocks, out)]

# ---------------------------------------------------------------- memory card images (.raw)
class Card:
    def __init__(self, data):
        self.d = bytearray(data)
        n = len(self.d)
        if n < 8 * BLOCK or n % BLOCK: raise SaveError('This is not a GameCube memory card image (size %d bytes).' % n)
        self.nblocks = n // BLOCK
        mbits = struct.unpack('>H', self.d[0x22:0x24])[0]
        if mbits * 16 != self.nblocks: raise SaveError('This is not a GameCube memory card image (header says %d Mbit, file is %d blocks).' % (mbits, self.nblocks))
        self.dir = self._pick(DIR_BLOCKS, self._dir_ok, lambda b: struct.unpack('>H', b[0x1ffa:0x1ffc])[0])
        self.bat = self._pick(BAT_BLOCKS, self._bat_ok, lambda b: struct.unpack('>H', b[4:6])[0])
    def blk(self, i): return self.d[i * BLOCK:(i + 1) * BLOCK]
    @staticmethod
    def _dir_ok(b): return _checksum(b[:0x1ffc]) == struct.unpack('>HH', b[0x1ffc:0x2000])
    @staticmethod
    def _bat_ok(b): return _checksum(b[4:]) == struct.unpack('>HH', b[0:4])
    def _pick(self, pair, ok, counter):
        good = [bytearray(self.blk(i)) for i in pair if ok(self.blk(i))]
        if not good: raise SaveError('The memory card image is damaged or unformatted (no valid %s).' % ('directory' if pair == DIR_BLOCKS else 'block table'))
        return max(good, key=counter)           # the newer of the two copies
    def entries(self): return [(i, self.dir[i * 64:(i + 1) * 64]) for i in range(ENTRIES) if self.dir[i * 64:i * 64 + 4] != b'\xff' * 4]
    def nxt(self, b): return struct.unpack('>H', self.bat[0xa + 2 * (b - FIRST_DATA):0xc + 2 * (b - FIRST_DATA)])[0]
    def setnxt(self, b, v): self.bat[0xa + 2 * (b - FIRST_DATA):0xc + 2 * (b - FIRST_DATA)] = struct.pack('>H', v)
    def chain(self, e):
        b = struct.unpack('>H', e[54:56])[0]; n = struct.unpack('>H', e[56:58])[0]; out = []
        while len(out) < n:
            if not FIRST_DATA <= b < self.nblocks or b in out: raise SaveError('The save "%s" on this card is damaged (broken block chain).' % _name(e))
            out.append(b); b = self.nxt(b)
        return out
    def read(self, e): return b''.join(self.blk(b) for b in self.chain(e))
    def delete(self, slot):
        e = self.dir[slot * 64:(slot + 1) * 64]
        for b in self.chain(e): self.setnxt(b, 0)
        self.bat[6:8] = struct.pack('>H', struct.unpack('>H', self.bat[6:8])[0] + struct.unpack('>H', e[56:58])[0])
        self.dir[slot * 64:(slot + 1) * 64] = b'\xff' * 64
    def add(self, entry, data):
        n = len(data) // BLOCK
        free = struct.unpack('>H', self.bat[6:8])[0]
        slot = next((i for i in range(ENTRIES) if self.dir[i * 64:i * 64 + 4] == b'\xff' * 4), None)
        if slot is None: raise SaveError('The memory card has no free file slot (127 saves already).')
        last = struct.unpack('>H', self.bat[8:10])[0]
        order = list(range(last + 1, self.nblocks)) + list(range(FIRST_DATA, last + 1))     # like the console: search after the last allocated block
        blocks = [b for b in order if FIRST_DATA <= b < self.nblocks and self.nxt(b) == 0][:n]
        if len(blocks) < n or free < n: raise SaveError('The memory card needs %d free blocks for the Grand Adventure+ save, but has %d.' % (n, min(free, len(blocks))))
        for k, b in enumerate(blocks):
            self.setnxt(b, blocks[k + 1] if k + 1 < n else 0xffff)
            self.d[b * BLOCK:(b + 1) * BLOCK] = data[k * BLOCK:(k + 1) * BLOCK]
        self.bat[6:8] = struct.pack('>H', free - n); self.bat[8:10] = struct.pack('>H', blocks[-1])
        e = bytearray(entry); e[54:56] = struct.pack('>H', blocks[0])
        self.dir[slot * 64:(slot + 1) * 64] = e
    def save(self):
        """bump both update counters and write each table to both of its copies"""
        c = (struct.unpack('>H', self.dir[0x1ffa:0x1ffc])[0] + 1) & 0xffff
        self.dir[0x1ffa:0x1ffc] = struct.pack('>H', c); self.dir[0x1ffc:0x2000] = struct.pack('>HH', *_checksum(self.dir[:0x1ffc]))
        c = (struct.unpack('>H', self.bat[4:6])[0] + 1) & 0xffff
        self.bat[4:6] = struct.pack('>H', c); self.bat[0:4] = struct.pack('>HH', *_checksum(self.bat[4:]))
        for i in DIR_BLOCKS: self.d[i * BLOCK:(i + 1) * BLOCK] = self.dir
        for i in BAT_BLOCKS: self.d[i * BLOCK:(i + 1) * BLOCK] = self.bat
        return bytes(self.d)

def convert_card(src, out, replace=True):
    c = Card(open(src, 'rb').read())
    ents = c.entries()
    stock = [(i, e) for i, e in ents if bytes(e[0:6]) == STOCK]
    plus = [(i, e) for i, e in ents if bytes(e[0:6]) == PLUS]
    if not stock:
        other = sorted({bytes(e[0:4]).decode('ascii', 'replace') for i, e in ents if bytes(e[0:3]) == b'GOQ'})
        raise SaveError('This memory card has no stock One Piece: Grand Adventure save (GOQE)%s.' % (' (it has %s)' % ', '.join(other) if other else ''))
    log = []
    if plus:
        if not replace: raise HasPlus('This memory card already has a Grand Adventure+ save (GOXE).')
        for i, e in plus: c.delete(i); log.append('Replaced the Grand Adventure+ save that was on the card (%s).' % _name(e))
    for i, e in stock:
        data = c.read(e); ne = bytearray(e); ne[0:6] = PLUS
        c.add(ne, data); log.append('Added a Grand Adventure+ copy of %s (%d blocks); the stock save stays on the card.' % (_name(e), len(data) // BLOCK))
    new = c.save()
    Card(new)                                   # self-check: the new image parses with valid checksums
    _write(out, new); log.append('Wrote %s' % out)
    return log

# ----------------------------------------------------------------
def _write(out, data):
    tmp = out + '.part'
    with open(tmp, 'wb') as f: f.write(data)
    os.replace(tmp, out)

CARD_EXT = ('.raw', '.mcd', '.mci', '.bin')
def kind(path):
    """'gci' or 'card' by content (a .gci is 64 + n*8192 bytes, a card image a whole number of 8 KB blocks with a size header)"""
    n = os.path.getsize(path)
    if n >= 64 and (n - 64) % BLOCK == 0: return 'gci'
    if n % BLOCK == 0: return 'card'
    raise SaveError('%s is neither a .gci save nor a memory card image.' % os.path.basename(path))

def convert(src, out, replace=True):
    """returns a list of log lines; raises SaveError with a readable message"""
    if not os.path.isfile(src): raise SaveError('Pick the stock save file or memory card image to convert.')
    if not out: raise SaveError('Pick where to save the converted file.')
    if os.path.abspath(src).lower() == os.path.abspath(out).lower(): raise SaveError('Save the converted file under a new name; the original is never changed.')
    k = kind(src)
    if k == 'gci':
        if os.path.splitext(out)[1].lower() != '.gci': out += '.gci'
        return convert_gci(src, out)
    return convert_card(src, out, replace)

def suggest_out(src):
    """the default output name next to the input: GOQE.gci -> GOXE.gci, a card image -> <name>_GA+.<ext>"""
    d, b = os.path.split(src); stem, ext = os.path.splitext(b)
    try: k = kind(src)
    except (OSError, SaveError): k = 'card' if ext.lower() in CARD_EXT else 'gci'
    if k == 'gci': return os.path.join(d, stem.replace('GOQE', 'GOXE') if 'GOQE' in stem else stem + '_GA+') + '.gci'
    reg = ''                                    # Dolphin names card files <path>.USA.raw: keep the region last so Dolphin finds it
    for r in ('.USA', '.EUR', '.JAP'):
        if stem.upper().endswith(r): stem, reg = stem[:-4], stem[-4:]
    return os.path.join(d, (stem.replace('GOQE', 'GOXE') if 'GOQE' in stem else stem + '_GA+') + reg) + (ext or '.raw')

if __name__ == '__main__':
    import sys
    a = [x for x in sys.argv[1:] if x != '--replace']
    if len(a) != 2: sys.exit('usage: savecvt.py IN OUT [--replace]')
    try:
        for s in convert(a[0], a[1], replace='--replace' in sys.argv): print(s)
    except SaveError as e: sys.exit('ERROR: %s' % e)
