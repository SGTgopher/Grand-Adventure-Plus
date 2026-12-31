import struct,zlib
def lz_decompress(src, rawsize=None):
    pos=0
    out=bytearray()
    def u16():
        nonlocal pos
        v=src[pos]|(src[pos+1]<<8); pos+=2; return v
    flags=u16(); nb=16
    def bit():
        nonlocal flags,nb,pos
        b=flags&1; flags>>=1; nb-=1
        if nb==0:
            flags=u16() if pos+1<len(src) else 0; nb=16
        return b
    while True:
        if bit():
            out.append(src[pos]); pos+=1
            continue
        if bit()==0:
            hi=bit(); lo=bit()
            ln=2+hi*2+lo
            d=src[pos]; pos+=1
        else:
            b0=src[pos]; b1=src[pos+1]; pos+=2
            d=b0|((b1>>3)<<8)
            f=b1&7
            if f:
                ln=f+2
            else:
                b2=src[pos]; pos+=1
                if b2==0: break
                if b2==1: continue
                ln=b2+1
        for _ in range(ln):
            out.append(out[-d])
        if rawsize and len(out)>=rawsize and False: break
    return bytes(out)

def lz_compress(data,fast=False):
    """same output as the original optimal-parse compressor, less work: (1) match lengths by slice compare (binary search);
    (2) slow mode: candidates come nearest first and a farther one never costs less for the same length, so each one only
    tries lengths beyond the longest already tried at this position; (3) the 2-byte match is the nearest pair (bytes.rfind)."""
    data=bytes(data); n=len(data); W=8191
    INF=10**9
    chains={}
    cost=[INF]*(n+1); choice=[None]*(n+1); cost[0]=0
    reach=0
    for i in range(n):
        ci=cost[i]
        c=ci+9
        if c<cost[i+1]:
            cost[i+1]=c; choice[i+1]=(i,'L',0,0)
            if i+1>reach: reach=i+1
        if i+2<n:
            key=data[i:i+3]
            cands=chains.get(key)
            if cands:
                seen=0; top=2; lim=min(256,n-i); maxseen=6 if fast else 48
                for idx in range(len(cands)-1,-1,-1):
                    j=cands[idx]; d=i-j
                    if d>W: break
                    if not fast:
                        if top>=lim: break
                        if top>=3 and (data[j+top]!=data[i+top] or data[j:j+top]!=data[i:i+top]):
                            seen+=1
                            if seen>=maxseen: break
                            continue
                    if data[j:j+lim]==data[i:i+lim]: l=lim
                    else:
                        lo=3 if top<3 else top+1; hi=lim-1
                        while lo<hi:
                            m=(lo+hi+1)>>1
                            if data[j:j+m]==data[i:i+m]: lo=m
                            else: hi=m-1
                        l=lo
                    if fast:
                        for L in sorted({3,min(l,5),min(l,9),l}):
                            bits=18 if L<=9 else 26
                            if d<256 and L<=5: bits=12
                            c=ci+bits
                            if c<cost[i+L]:
                                cost[i+L]=c; choice[i+L]=(i,'M',L,d)
                                if i+L>reach: reach=i+L
                    elif l>top:
                        for lo,hi,bits in ((3,5,12 if d<256 else 18),(6,9,18),(10,256,26)):
                            if lo<=top: lo=top+1
                            if hi>l: hi=l
                            if lo>hi: continue
                            c=ci+bits; a=i+lo; b=i+hi
                            if a<=reach:
                                e=b if b<reach else reach
                                if max(cost[a:e+1])>c:
                                    for k in range(a,e+1):
                                        if c<cost[k]: cost[k]=c; choice[k]=(i,'M',k-i,d)
                                a=e+1
                            if a<=b:
                                cost[a:b+1]=[c]*(b-a+1); choice[a:b+1]=[(i,'M',k-i,d) for k in range(a,b+1)]; reach=b
                        top=l
                    seen+=1
                    if seen>=maxseen: break
                cands.append(i)
            else: chains[key]=[i]
        if i+1<n and i>0:
            s=data.rfind(data[i:i+2],max(0,i-255),i+1)
            if s>=0:
                c=ci+12
                if c<cost[i+2]:
                    cost[i+2]=c; choice[i+2]=(i,'M',2,i-s)
                    if i+2>reach: reach=i+2
    items=[]; p=n
    while p>0:
        i,k,L,d=choice[p]; items.append((k,L,d,i)); p=i
    items.reverse()
    out=bytearray(); out+=b'\0\0'; nb=0; word=0; cur_slot=0
    def emit(bs):
        nonlocal nb,word,cur_slot
        for b in bs:
            word|=b<<nb; nb+=1
            if nb==16:
                out[cur_slot]=word&255; out[cur_slot+1]=word>>8
                cur_slot=len(out); out.extend(b'\0\0'); nb=0; word=0
    for k,L,d,i in items:
        if k=='L':
            emit((1,)); out.append(data[i])
        else:
            if d<256 and 2<=L<=5:
                v=L-2; emit((0,0,v>>1,v&1)); out.append(d)
            else:
                emit((0,1))
                if L<=9:
                    out.append(d&255); out.append(((d>>8)<<3)|(L-2))
                else:
                    out.append(d&255); out.append(((d>>8)<<3)); out.append(L-1)
    emit((0,1)); out.append(0); out.append(0xf0); out.append(0)
    out[cur_slot]=word&255; out[cur_slot+1]=word>>8
    return bytes(out)

ZCONST=bytes.fromhex('fcdc4100040000000300000000000000 00ea1200'.replace(' ',''))
def zhdr(raw,comp): return bytes([0,7,0x42,0])+struct.pack('<II',raw,comp)+ZCONST
class Fsm:
    """container: 0x20 header, directory stream at 0x20 (LZ), members laid out from `base` in 32-byte units"""
    def __init__(s,buf):
        s.buf=bytes(buf); b=s.buf
        assert b[8:16]==b'FSM_v1.2'
        s.dirhdr=b[0x20:0x40]; assert s.dirhdr[:4]==bytes([0,3,0x12,0])
        s.dir_raw,s.dir_comp=struct.unpack('<II',s.dirhdr[4:12])
        s.dir=bytearray(lz_decompress(b[0x40:0x40+s.dir_comp])); assert len(s.dir)==s.dir_raw
        s.base=(0x20+((s.dir_comp+0x20+31)//32)*32) if False else None
    def records(s):
        """list of (name, X, comp, field_offset_in_dir) - every directory entry that has the 0x78 marker"""
        d=s.dir; res=[]
        for i in range(0,len(d)-28,4):
            if struct.unpack('<I',d[i+8:i+12])[0]==0x78:
                nm=bytes(d[i+28:i+28+40]).split(b'\0')[0]
                if nm and all(32<=c<127 for c in nm) and nm.upper()==nm: res.append((nm.decode(),i))
        return res

def tex_bytes(w,h,fmt):
    a8=lambda v:(v+7)//8*8; a4=lambda v:(v+3)//4*4
    if fmt==9: return a8(w)*a4(h)
    if fmt==8: return a8(w)*a8(h)//2
    if fmt==14: return a8(w)*a8(h)//2
    if fmt==6: return a4(w)*a4(h)*4
    if fmt in (3,4,5): return a4(w)*a4(h)*2
    if fmt==1: return a8(w)*a4(h)
    if fmt==2: return a8(w)*a4(h)
    if fmt==0: return a8(w)*a8(h)//2
    raise ValueError('format %d'%fmt)
def tpl_parse(raw):
    magic,cnt,tbl=struct.unpack('>III',raw[:12]); assert magic==0x0020af30
    out=[]
    for i in range(cnt):
        ih,ph=struct.unpack('>II',raw[tbl+8*i:tbl+8*i+8])
        h,w,f,dp=struct.unpack('>HHII',raw[ih:ih+12])
        t=dict(ih=ih,ph=ph,w=w,h=h,fmt=f,dp=dp,imghdr=bytes(raw[ih:ih+0x24]),n=0,pf=0,pd=0,palhdr=None)
        if ph:
            n,unp,pad,pf,pd=struct.unpack('>HBBII',raw[ph:ph+12]); t.update(n=n,pf=pf,pd=pd,palhdr=bytes(raw[ph:ph+12]))
        t['dlen']=tex_bytes(w,h,f)
        out.append(t)
    return out
def tpl_tex_data(raw,t):
    img=bytes(raw[t['dp']:t['dp']+t['dlen']]); pal=bytes(raw[t['pd']:t['pd']+2*t['n']]) if t['ph'] else b''
    return img,pal
def tpl_append(raw,newtex):
    """newtex: list of (imghdr_template, palhdr_template_or_None, imgdata, paldata). Appends them after the existing data and moves the table to the end (nothing else moves)."""
    raw=bytearray(raw); cnt=struct.unpack('>I',raw[4:8])[0]; tbl=struct.unpack('>I',raw[8:12])[0]
    old=bytes(raw[tbl:tbl+8*cnt])
    def al(n=32):
        while len(raw)%n: raw.append(0)
    ent=[]
    for ih,ph,img,pal in newtex:
        al(); pd=len(raw); raw+=pal; al(); dp=len(raw); raw+=img; al()
        ent.append([ih,ph,dp,pd,len(pal)//2])
    al(32)
    ihs=[];phs=[]
    for e in ent:
        ih,ph,dp,pd,n=e
        e.append(len(raw)); b=bytearray(ih); struct.pack_into('>I',b,8,dp); raw+=b
    for e in ent:
        ih,ph,dp,pd,n,_=e
        if ph is None: e.append(0); continue
        e.append(len(raw)); b=bytearray(ph); struct.pack_into('>I',b,8,pd); raw+=b
    al(4)
    newtbl=len(raw); raw+=old
    for e in ent: raw+=struct.pack('>II',e[5],e[6])
    struct.pack_into('>II',raw,4,cnt+len(newtex),newtbl)
    return bytes(raw)
def member(fsm_bytes,fsm,name):
    d=fsm.dir
    for nm,i in fsm.records():
        if nm==name:
            X,comp=struct.unpack('<II',d[i:i+8]); p=0x20+((struct.unpack('<I',fsm_bytes[0x18:0x1c])[0]+31)//32)*32+32*X
            raw,c=struct.unpack('<II',fsm_bytes[p+4:p+12]);
            return zlib.decompress(fsm_bytes[p+0x20:p+0x20+c]),i
    raise KeyError(name)

def fsm_members(buf,fsm):
    """[(record_offset_in_dir, X, stream_bytes)] ordered by X"""
    d=fsm.dir; base=0x20+((struct.unpack('<I',buf[0x18:0x1c])[0]+31)//32)*32
    res=[]
    for nm,i in fsm.records():
        X,comp=struct.unpack('<II',d[i:i+8]); p=base+32*X
        c=struct.unpack('<I',buf[p+8:p+12])[0]
        res.append((nm,i,X,bytes(buf[p:p+0x20+c])))
    res.sort(key=lambda r:r[2]); return res,base
def fsm_build(old,dirraw,streams):
    """old: original container bytes; dirraw: directory bytes (records still hold old X/comp); streams: {record_name: new stream bytes (header+data)} replaces members.
    Lays everything out again (members in order, 32-byte aligned) and rewrites every record's X and size and the directory stream."""
    fsm=Fsm(old); mem,base0=fsm_members(old,fsm)
    d=bytearray(dirraw)
    cur=[(nm,i,st) for nm,i,X,st in [(m[0],m[1],m[2],streams.get(m[0],m[3])) for m in mem]]
    def layout(dcomp):
        pos=0; X=[]
        for nm,i,st in cur:
            X.append(pos//32 if pos%32==0 else None); pos=((pos+len(st)+31)//32)*32
        return X
    pos=0
    for nm,i,st in cur:
        struct.pack_into('<II',d,i,pos//32,len(st)); pos=((pos+len(st)+31)//32)*32
    dz=lz_compress(bytes(d)); assert lz_decompress(dz)==bytes(d)
    dh=bytearray(fsm.dirhdr); struct.pack_into('<I',dh,8,len(dz))
    top=bytearray(old[:0x20]); struct.pack_into('<I',top,0x18,len(dz)+0x20)
    out=bytearray(top)+dh+dz
    while len(out)%32: out.append(0)
    start=len(out); assert start==0x20+((len(dz)+0x20+31)//32)*32
    for nm,i,st in cur:
        while (len(out)-start)%32: out.append(0)
        out+=st
    return bytes(out)
def zmember(raw):
    c=zlib.compress(bytes(raw),9); return zhdr(len(raw),len(c))+c
