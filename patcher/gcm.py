import struct, os, hashlib, json


class LibraryReader:
    """Read logical disc ranges from installed files without materializing an ISO."""
    def __init__(self, manifest):
        with open(manifest, encoding='utf-8') as f:
            entries = json.load(f)
        self.ranges = entries['ranges']
        self.size = entries['size']
        self.pos = 0
        self.end = 0
        for offset, name, start, length in self.ranges:
            if offset < self.end or start < 0 or length < 0 or start + length > os.path.getsize(name):
                raise ValueError('Invalid installed file range')
            self.end = offset + length
        if self.end > self.size:
            raise ValueError('Installed game exceeds disc size')

    def seek(self, pos):
        self.pos = pos

    def read(self, n):
        end = min(self.size, self.pos + n)
        data = bytearray(max(0, end - self.pos))
        for offset, name, start, length in self.ranges:
            if offset >= end:
                break
            left, right = max(offset, self.pos), min(offset + length, end)
            if left < right:
                with open(name, 'rb') as f:
                    f.seek(start + left - offset)
                    part = f.read(right - left)
                if len(part) != right - left:
                    raise ValueError('Incomplete installed file')
                data[left - self.pos:right - self.pos] = part
        self.pos = end
        return bytes(data)

    def close(self):
        pass

class GCM:
    def __init__(self, path, library=False):
        self.path = path
        self.f = LibraryReader(path) if library else open(path, 'rb')
        self.size = self.f.size if library else os.path.getsize(path)
        h = self.read(0, 0x440)
        self.game_id = h[0:6].decode('latin1'); self.disc_no = h[6]; self.version = h[7]
        self.title = h[0x20:0x60].split(b'\0')[0].decode('latin1', 'replace')
        self.magic = struct.unpack('>I', h[0x1c:0x20])[0]
        self.dol_off, self.fst_off, self.fst_size, self.fst_max = struct.unpack('>4I', h[0x420:0x430])
        self.nkit = self.read(0x200, 4) == b'NKIT'
        self.entries = None
    def read(self, off, n):
        self.f.seek(off); return self.f.read(n)
    def close(self): self.f.close()
    def load_fst(self):
        fst = self.read(self.fst_off, self.fst_size)
        n = struct.unpack('>I', fst[8:12])[0]
        names = 12 * n
        def name(i):
            o = struct.unpack('>I', b'\0' + fst[12 * i + 1:12 * i + 4])[0]
            e = fst.index(b'\0', names + o); return fst[names + o:e].decode('latin1')
        out = []; stack = [('', n)]
        for i in range(1, n):
            while stack and i >= stack[-1][1] and len(stack) > 1: stack.pop()
            isdir = fst[12 * i]; a, b = struct.unpack('>II', fst[12 * i + 4:12 * i + 12])
            path = (stack[-1][0] + '/' if stack[-1][0] else '') + name(i)
            if isdir: out.append(dict(path=path, dir=True, index=i, next=b)); stack.append((path, b))
            else: out.append(dict(path=path, dir=False, index=i, off=a, size=b))
        self.entries = out; return out
    def files(self):
        if self.entries is None: self.load_fst()
        return [e for e in self.entries if not e['dir']]
    def sys_sizes(self):
        """apploader length from its header"""
        a = self.read(0x2440, 0x20); sz, tr = struct.unpack('>2I', a[0x14:0x1c]); return 0x20 + sz + tr
    def md5_file(self, e, chunk=1 << 22):
        m = hashlib.md5(); self.f.seek(e['off']); left = e['size']
        while left:
            b = self.f.read(min(chunk, left)); 
            if not b: break
            m.update(b); left -= len(b)
        return m.hexdigest(), left


class Src:
    """a data source for one file in the new image: bytes, a file on disk (path), or a file inside a read GCM"""
    def __init__(self, data=None, path=None, gcm=None, entry=None):
        self.data, self.path, self.gcm, self.entry = data, path, gcm, entry
        if data is not None: self.size = len(data)
        elif path is not None: self.size = os.path.getsize(path)
        else: self.size = entry['size']
    def copy_to(self, out, progress=None, chunk=1 << 22):
        if self.data is not None: out.write(self.data); return
        if self.path is not None: f = open(self.path, 'rb')
        else: f = self.gcm.f; f.seek(self.entry['off'])
        left = self.size
        try:
            while left:
                b = f.read(min(chunk, left))
                if not b: raise IOError('short read while copying (source ended early)')
                out.write(b); left -= len(b)
                if progress: progress(len(b))
        finally:
            if self.path is not None: f.close()

def _align(v, a): return (v + a - 1) // a * a

def build_fst(tree, first_offset, align=32):
    """tree: ordered {name: Src | dict}. Returns (fst_bytes, [(offset, Src)] in layout order)."""
    entries = []; names = bytearray(); placed = []; pos = [first_offset]
    def name_off(n):
        o = len(names); names.extend(n.encode('latin1') + b'\0'); return o
    def walk(d, parent):
        for n, v in d.items():
            if isinstance(v, dict):
                idx = len(entries) + 1; entries.append(None)
                no = name_off(n); walk(v, idx)
                entries[idx - 1] = bytes([1]) + no.to_bytes(3, 'big') + struct.pack('>II', parent, len(entries) + 1)
            else:
                off = _align(pos[0], align); pos[0] = off + v.size
                entries.append(bytes([0]) + name_off(n).to_bytes(3, 'big') + struct.pack('>II', off, v.size)); placed.append((off, v))
    walk(tree, 0)
    root = bytes([1]) + (0).to_bytes(3, 'big') + struct.pack('>II', 0, len(entries) + 1)
    return root + b''.join(entries) + bytes(names), placed

def write_iso(out_path, base, dol_bytes, tree, disc_size, progress=None, align=32):
    """base: a read GCM (EN image) supplying boot.bin / bi2.bin / apploader. Writes a complete image of exactly disc_size bytes."""
    hdr = bytearray(base.read(0, base.dol_off))
    dol_off = base.dol_off
    fst_off = _align(dol_off + len(dol_bytes), 4)
    probe, _ = build_fst(tree, 0, align); fst_size = len(probe)
    first = _align(fst_off + fst_size, 2048)
    fst, placed = build_fst(tree, first, align)
    end = max(o + s.size for o, s in placed)
    if end > disc_size: raise ValueError('files need %d bytes but the disc image is only %d' % (end, disc_size))
    struct.pack_into('>5I', hdr, 0x420, dol_off, fst_off, fst_size, fst_size, first)
    struct.pack_into('>I', hdr, 0x434, end - first)
    total = sum(s.size for _, s in placed); done = [0]
    def step(n):
        done[0] += n
        if progress: progress(done[0], total)
    with open(out_path, 'wb') as out:
        out.write(hdr); out.write(dol_bytes); out.write(bytes(fst_off - dol_off - len(dol_bytes)))
        out.write(fst); pos = fst_off + fst_size
        for off, s in placed:
            out.write(bytes(off - pos)); s.copy_to(out, step); pos = off + s.size
        out.write(bytes(disc_size - pos))
    return end

def dol_length(dol_header):
    """size of a DOL from its header: max(section offset + size)"""
    offs = struct.unpack('>18I', dol_header[0:72]); sizes = struct.unpack('>18I', dol_header[0x90:0xd8])
    return max(o + s for o, s in zip(offs, sizes) if s)

def read_dol(g):
    n = dol_length(g.read(g.dol_off, 0x100)); return g.read(g.dol_off, n)
