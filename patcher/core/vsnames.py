import struct,zlib,os
from fsmlib import *
HERE=os.path.dirname(os.path.abspath(__file__))
FILES=[(0x5D3000,65536,'SMK_1P','n006'),(0x5E3000,63488,'SMK_2P','n006'),
       (0x6E0800,38912,'ZOR_1P','n001'),(0x6EA000,40960,'ZOR_2P','n001'),(0x6F4000,45056,'ZOR_3P','n001'),(0x6FF000,38912,'ZOR_4P','n001'),
       (0x3FA800,59392,'ACE_1P','n017'),(0x409000,59392,'ACE_2P','n017')]
def c4_to_idx(d,w,h):
    W=(w+7)//8*8; H=(h+7)//8*8; a=[[0]*W for _ in range(H)]; p=0
    for ty in range(0,H,8):
        for tx in range(0,W,8):
            for y in range(8):
                for x in range(0,8,2):
                    b=d[p]; p+=1; a[ty+y][tx+x]=b>>4; a[ty+y][tx+x+1]=b&15
    return a
def idx_to_c8(a,w,h):
    o=bytearray()
    for ty in range(0,(h+3)//4*4,4):
        for tx in range(0,(w+7)//8*8,8):
            for y in range(4):
                for x in range(8):
                    X=tx+x;Y=ty+y; o.append(a[Y][X] if X<w and Y<h else 0)
    return bytes(o)
def patch(vs,plate):
    """vs = original file bytes, plate = C4 image data -> new file bytes (same length)"""
    P=128; rawn,compn=struct.unpack('<II',vs[P+4:P+12]); r=bytearray(zlib.decompress(vs[P+0x20:P+0x20+compn])); t=tpl_parse(bytes(r))[1]
    assert (t['fmt'],t['n'])==(9,16)
    w,h=t['w'],t['h']; assert len(plate)==((w+7)//8*8)*((h+7)//8*8)//2,(len(plate),w,h)
    d8=idx_to_c8(c4_to_idx(plate,w,h),w,h); assert len(d8)==t['dlen'],(len(d8),t['dlen'])
    r[t['dp']:t['dp']+len(d8)]=d8
    o=bytes(vs[:P])+zmember(bytes(r)); assert len(o)<=len(vs),(len(o),len(vs)); return o+bytes(len(vs)-len(o))
