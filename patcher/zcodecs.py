import ctypes, os, sys, zlib
HERE = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
_Z = None

def ng9(d): return zlib.compress(d, 9)
def ng8(d): return zlib.compress(d, 8)

def classic9(d):
    global _Z
    if _Z is None:
        _Z = ctypes.CDLL(os.path.join(HERE, 'zlib1.dll'))
        _Z.compress2.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_ulong), ctypes.c_char_p, ctypes.c_ulong, ctypes.c_int]
        _Z.compressBound.restype = ctypes.c_ulong; _Z.compressBound.argtypes = [ctypes.c_ulong]
    d = bytes(d); n = ctypes.c_ulong(_Z.compressBound(len(d))); out = ctypes.create_string_buffer(n.value)
    if _Z.compress2(out, ctypes.byref(n), d, len(d), 9) != 0: raise RuntimeError('classic zlib failed')
    return out.raw[:n.value]

def ld12(d):
    import deflate
    return deflate.zlib_compress(bytes(d), 12)

BY_TYPE = {b'Z': ng9, b'C': classic9, b'X': ld12, b'Q': ng8}
