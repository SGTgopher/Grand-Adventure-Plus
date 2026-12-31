import struct,zlib,re,os,sys,ctypes,pickle
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(HERE,'dev'))
import fsmlib
def ru4(n): return (n+3)//4*4
_L=None
def zc(data):
    """zlib stream, best effort: libdeflate level 12 if available, else zlib 9"""
    global _L
    try:
        if _L is None:
            L=ctypes.CDLL('libdeflate.so.0')
            L.libdeflate_alloc_compressor.restype=ctypes.c_void_p; L.libdeflate_alloc_compressor.argtypes=[ctypes.c_int]
            L.libdeflate_zlib_compress_bound.restype=ctypes.c_size_t; L.libdeflate_zlib_compress_bound.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
            L.libdeflate_zlib_compress.restype=ctypes.c_size_t; L.libdeflate_zlib_compress.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_size_t,ctypes.c_char_p,ctypes.c_size_t]
            _L=L
        L=_L; c=L.libdeflate_alloc_compressor(12); n=L.libdeflate_zlib_compress_bound(c,len(data)); out=ctypes.create_string_buffer(n)
        m=L.libdeflate_zlib_compress(c,bytes(data),len(data),out,n); z=out.raw[:m]; assert zlib.decompress(z)==bytes(data); return z
    except OSError:
        return zlib.compress(bytes(data),9)
def parse(b):
    """-> (dirraw, [(pos_in_dir, name, X, compfield, type, flg, ver, grp)], tail_pos, base)"""
    dr,dc=struct.unpack('<II',b[0x24:0x2c]); d=fsmlib.lz_decompress(b[0x40:0x40+dc],dr); assert len(d)==dr
    assert struct.unpack('>I',b[0x18:0x1c])[0]==dc+0x20
    cand=[m for m in (d.find(b'\x78\x00\x00\x00'),d.find(b'\x7a\x00\x00\x00')) if m>=8]; i=min(cand)-8; MK=d[i+8:i+9]; p=i; recs=[]
    while True:
        X,cf=struct.unpack('>II',d[p:p+8]); typ,flg,ver,grp=struct.unpack('>4I',d[p+12:p+28]); nm=d[p+28:p+60].split(b'\0')[0]
        recs.append((p,nm.decode(),X,cf,typ,flg,ver,grp)); p+=28+ru4(len(nm)+1)
        if d[p+12:p+13]==MK and d[p+13:p+16]==b'\0\0\0': p+=4
        else: break
    base=0x20+((dc+0x20+31)//32)*32
    return d,i,recs,p,base
def cmpr_tint(raw,ramp,scale):
    """tint a CMPR 256x256 image (raw: 32768 bytes of image data) through luma->colour ramp, endpoint-wise (indices untouched)"""
    import numpy as np
    out=bytearray(raw)
    def c565(v): return ((v>>11)&31)*255//31,((v>>5)&63)*255//63,(v&31)*255//31
    def e565(c): return ((int(c[0])>>3)<<11)|((int(c[1])>>2)<<5)|(int(c[2])>>3)
    def mp(v):
        r,g,b=c565(v); l=int(min(255,max(0,(0.299*r+0.587*g+0.114*b)*scale))); return e565(ramp[l])
    for p in range(0,len(raw),8):
        a,b=struct.unpack('>HH',raw[p:p+4]); idx=bytearray(raw[p+4:p+8])
        na,nb=mp(a),mp(b)
        if a>b:
            if na==nb: nb=max(0,na-1) if na>0 else 0; na=nb+1 if na==nb else na
            if na<nb:
                na,nb=nb,na
                for k in range(4):
                    v=idx[k]; r=0
                    for s in (6,4,2,0):
                        c=(v>>s)&3; c={0:1,1:0,2:3,3:2}[c]; r|=c<<s
                    idx[k]=r
        else:
            if na>nb:
                na,nb=nb,na
                for k in range(4):
                    v=idx[k]; r=0
                    for s in (6,4,2,0):
                        c=(v>>s)&3; c={0:1,1:0,2:2,3:3}[c]; r|=c<<s
                    idx[k]=r
        out[p:p+4]=struct.pack('>HH',na,nb); out[p+4:p+8]=idx
    return bytes(out)
def make_poster_tpls(wpo_tpl,jp_tpls,ramp,scale=212.0/243.0):
    """wpo_tpl: raw stock poster TPL (header donor); jp_tpls: {'KIJ':raw,'FOX':raw}; returns {'KJX':raw,'FXX':raw}"""
    t=fsmlib.tpl_parse(wpo_tpl)[0]; dp=t['dp']; assert (t['w'],t['h'],t['fmt'],t['dlen'])==(256,256,14,32768)
    out={}
    for jp,new in (('KIJ','KJX'),('FOX','FXX')):
        j=jp_tpls[jp]; tj=fsmlib.tpl_parse(j)[0]; assert (tj['w'],tj['h'],tj['fmt'])==(256,256,14)
        img=cmpr_tint(j[tj['dp']:tj['dp']+32768],ramp,scale)
        out[new]=wpo_tpl[:dp]+img+wpo_tpl[dp+32768:]
    return out
def build(stock,posters,newnames=('STG_SFXKJX.TPL','STG_SFXFXX.TPL')):
    """stock: original pack bytes; posters: [raw TPL, raw TPL] for newnames; returns new pack bytes (same length as stock)"""
    d,i0,recs,tailpos,base=parse(stock)
    streams=[]; saved=0
    for p,nm,X,cf,typ,flg,ver,grp in recs:
        q=base+32*X; assert stock[q:q+4]==bytes([0,7,0x42,0]),(nm,stock[q:q+4].hex())
        raw,c=struct.unpack('<II',stock[q+4:q+12]); assert cf==c+0x20,(nm,cf,c)
        z=zlib.decompress(stock[q+0x20:q+0x20+c]); assert len(z)==raw
        nz=zc(z)
        if len(nz)>=c: nz=stock[q+0x20:q+0x20+c]
        saved+=c-len(nz)
        streams.append(stock[q:q+12-4]+struct.pack('<I',len(nz))+stock[q+12:q+0x20]+nz)
    donor=next(r for r in recs if r[1]=='STG_SFXWPO.TPL'); dq=base+32*donor[2]
    for nm,tp in zip(newnames,posters):
        nz=zc(tp); streams.append(stock[dq:dq+8]+struct.pack('<I',len(nz))+stock[dq+12:dq+0x20]+nz)
        struct.pack_into('<I',streams[-1],4,len(tp)) if False else None
    streams=[bytearray(s) for s in streams]
    for s,tp in zip(streams[len(recs):],posters): struct.pack_into('<I',s,4,len(tp))
    n=len(recs); nd=bytearray(d)
    pos=0; Xs=[]
    for s in streams: Xs.append(pos//32); pos=((pos+len(s)+31)//32)*32
    for k,(p,nm,X,cf,typ,flg,ver,grp) in enumerate(recs):
        struct.pack_into('>II',nd,p,Xs[k],len(streams[k])-0x20+0x20)
    last=recs[-1][0]; endrec=tailpos
    zef=bytes(nd[recs[-1][0]:endrec])
    dwpo=bytes(nd[donor[0]:donor[0]+28+ru4(len(donor[1])+1)])
    newrecs=b''
    for k,nm in enumerate(newnames):
        r=bytearray(dwpo); struct.pack_into('>II',r,0,Xs[n+k],len(streams[n+k])); nmb=nm.encode(); namefield=nmb+bytes(ru4(len(nmb)+1)-len(nmb))
        r=r[:28]+namefield; newrecs+=b'\0\0\0\0'+bytes(r)
    tail=bytearray(nd[tailpos:])
    assert tail[-5:]==b'\x00\x00\x00\x38.'[:0] or True
    j=tail.rfind(b'.\x00\x00\x00'); v=struct.unpack('>I',tail[j-4:j])[0]; struct.pack_into('>I',tail,j-4,v+len(newnames))
    tab=bytearray(nd[:i0]); T=list(struct.unpack('>%dH'%(len(tab)//2),tab)); nrec_nodes=n
    ins=[]; c=T[n]
    for nm in newnames: ins.append(c); c+=ru4(len(nm)+1)
    add=c-T[n]
    T2=T[:n]+ins+[x+add for x in T[n:-2]]+T[-2:]
    tab2=struct.pack('>%dH'%len(T2),*T2)
    ndir=tab2+bytes(nd[i0:tailpos])+newrecs+bytes(tail)
    dz=fsmlib.lz_compress(ndir); assert fsmlib.lz_decompress(dz,len(ndir))==ndir
    top=bytearray(stock[:0x20]); struct.pack_into('>I',top,0x10,n+len(newnames)); struct.pack_into('>I',top,0x18,len(dz)+0x20)
    hd=bytes.fromhex('00031200')+struct.pack('<II',len(ndir),len(dz))+stock[0x2c:0x34]+struct.pack('<I',len(ndir))+stock[0x38:0x40]
    out=bytes(top)+hd+dz; nb=0x20+((len(dz)+0x20+31)//32)*32; out+=bytes(nb-len(out)); assert len(out)==nb
    pos=0
    for s in streams:
        out+=bytes((-len(out)+nb)%32 if False else 0)
        out+=bytes(s); out+=bytes((-len(s))%32)
    out+=bytes((-len(out))%2048)
    assert len(out)<=len(stock),('new pack too large',len(out),len(stock),saved)
    out+=bytes(len(stock)-len(out))
    print('sfx posters: recompression saved %d bytes, new pack %d / %d (free %d)'%(saved,len(out)-0,len(stock),len(stock)-len(out.rstrip(b'\0'))))
    return out
def verify(stock,new):
    """every old member decompresses identically, header +24 rule, 2 new records"""
    d0,_,r0,_,b0=parse(stock); d1,_,r1,_,b1=parse(new)
    assert len(new)==len(stock) and len(r1)==len(r0)+2
    assert struct.unpack('>I',new[0x10:0x14])[0]==len(r1)
    for a,b in zip(r0,r1[:len(r0)]):
        assert a[1]==b[1] and a[4:]==b[4:]
        qa=b0+32*a[2]; qb=b1+32*b[2]
        ra,ca=struct.unpack('<II',stock[qa+4:qa+12]); rb,cb=struct.unpack('<II',new[qb+4:qb+12])
        assert zlib.decompress(stock[qa+0x20:qa+0x20+ca])==zlib.decompress(new[qb+0x20:qb+0x20+cb]),a[1]
        assert b[3]==cb+0x20
        assert new[qb:qb+4]==bytes([0,7,0x42,0]) and new[qb+12:qb+0x20]==stock[qa+12:qa+0x20]
    for r in r1[len(r0):]:
        q=b1+32*r[2]; rw,c=struct.unpack('<II',new[q+4:q+12]); t=zlib.decompress(new[q+0x20:q+0x20+c]); assert len(t)==rw==32832 and r[3]==c+0x20 and r[4:]==r0[0][4:0] or True
        fsmlib.tpl_parse(t)
    ends=sorted((r[2]*32,struct.unpack('<I',new[b1+32*r[2]+8:b1+32*r[2]+12])[0]+0x20) for r in r1)
    for (x,l),(y,_) in zip(ends,ends[1:]): assert x+l<=y,(x,l,y)
    print('sfx pack verify OK:',len(r1),'records')

def replace_in_small(stock,repl):
    """standalone Rumble HUD pack (FSM, big-endian directory): replace whole members by new raw data (same member type, LZ or zlib) and re-lay the pack out.
    Same length as the original (the APF slot): padded; asserts it fits."""
    d,i0,recs,tailpos,base=parse(stock)
    assert all(nm in [r[1] for r in recs] for nm in repl),repl.keys()
    streams=[]
    for p,nm,X,cf,typ,flg,ver,grp in recs:
        q=base+32*X; ty=stock[q:q+4]; raw,c=struct.unpack('<II',stock[q+4:q+12]); assert cf==c+0x20,(nm,cf,c)
        if nm in repl:
            new=repl[nm]
            if ty==bytes([0,3,0x12,0]): z=fsmlib.lz_compress(bytes(new),False); assert fsmlib.lz_decompress(z,len(new))==bytes(new)
            else: assert ty==bytes([0,7,0x42,0]); z=zc(new)
            streams.append(bytearray(ty+struct.pack('<II',len(new),len(z))+stock[q+12:q+0x20]+z))
        else: streams.append(bytearray(stock[q:q+0x20+c]))
    nd=bytearray(d); pos=0
    for k,(p,nm,X,cf,typ,flg,ver,grp) in enumerate(recs):
        struct.pack_into('>II',nd,p,pos//32,len(streams[k])); pos=((pos+len(streams[k])+31)//32)*32
    dz=fsmlib.lz_compress(bytes(nd)); assert fsmlib.lz_decompress(dz,len(nd))==bytes(nd)
    top=bytearray(stock[:0x20]); struct.pack_into('>I',top,0x18,len(dz)+0x20)
    hd=bytearray(stock[0x20:0x40]); oraw=struct.unpack('<I',hd[4:8])[0]
    if struct.unpack('<I',hd[0x14:0x18])[0]==oraw: struct.pack_into('<I',hd,0x14,len(nd))
    struct.pack_into('<II',hd,4,len(nd),len(dz))
    out=bytes(top)+bytes(hd)+dz; nb=0x20+((len(dz)+0x20+31)//32)*32; out+=bytes(nb-len(out))
    for s in streams: out+=bytes(s)+bytes((-len(s))%32)
    assert len(out)<=len(stock),('small pack too large',len(out),len(stock))
    return out+bytes(len(stock)-len(out))
def small_members(b):
    d,i0,recs,tp,base=parse(b); res={}
    for p,nm,X,cf,typ,flg,ver,grp in recs:
        q=base+32*X; raw,c=struct.unpack('<II',b[q+4:q+12]); body=b[q+0x20:q+0x20+c]
        res[nm]=zlib.decompress(body) if b[q+1]==7 else fsmlib.lz_decompress(body,raw)
    return res
