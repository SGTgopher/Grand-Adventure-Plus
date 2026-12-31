def parse(src):
    pos=0; toks=[]; out=0
    def u16():
        nonlocal pos
        v=src[pos]|(src[pos+1]<<8); pos+=2; return v
    flags=u16(); nb=16
    def bit():
        nonlocal flags,nb
        b=flags&1; flags>>=1; nb-=1
        if nb==0:
            flags=u16() if pos+1<len(src) else 0; nb=16
        return b
    while True:
        if bit():
            toks.append(['L',[1],bytes([src[pos]]),out,1,0]); pos+=1; out+=1; continue
        if bit()==0:
            hi=bit(); lo=bit(); ln=2+hi*2+lo; d=src[pos]
            toks.append(['M',[0,0,hi,lo],bytes([src[pos]]),out,ln,d]); pos+=1; out+=ln; continue
        b0=src[pos]; b1=src[pos+1]; d=b0|((b1>>3)<<8); f=b1&7
        if f:
            toks.append(['M',[0,1],bytes(src[pos:pos+2]),out,f+2,d]); pos+=2; out+=f+2
        else:
            b2=src[pos+2]
            if b2==0: toks.append(['E',[0,1],bytes(src[pos:pos+3]),out,0,0]); pos+=3; break
            if b2==1: toks.append(['C',[0,1],bytes(src[pos:pos+3]),out,0,0]); pos+=3; continue
            toks.append(['M',[0,1],bytes(src[pos:pos+3]),out,b2+1,d]); pos+=3; out+=b2+1
    return toks,out
def emit(toks):
    out=bytearray(); fpos=0; out+=b'\0\0'; acc=0; nb=0
    for t in toks:
        for b in t[1]:
            acc|=b<<nb; nb+=1
            if nb==16:
                out[fpos]=acc&255; out[fpos+1]=acc>>8; acc=0; nb=0
                fpos=len(out); out+=b'\0\0'
        out+=t[2]
    out[fpos]=acc&255; out[fpos+1]=acc>>8
    return bytes(out)
def patch(src,old,new,dec):
    """src: original LZ stream; old/new: raw bytes before/after (same length); dec: decoder function"""
    assert len(old)==len(new)
    toks,n=parse(src); assert n==len(old)
    assert emit(toks)==bytes(src[:len(emit(toks))]) and dec(emit(toks))==old, 'token round trip failed'
    chg=[i for i in range(len(old)) if old[i]!=new[i]]
    bad=set()
    ranges=[(chg[0],chg[-1]+1)] if chg else []
    lit=set()
    def mark(lo,hi):
        for k,t in enumerate(toks):
            if t[0] in 'LM' and t[3]<hi and t[3]+t[4]>lo: lit.add(k)
    mark(*ranges[0])
    for _ in range(50):
        T=[]
        for k,t in enumerate(toks):
            if k in lit:
                for j in range(t[4]): T.append(['L',[1],bytes([new[t[3]+j]]),t[3]+j,1,0])
            else: T.append(t)
        s=emit(T)
        r=dec(s)
        if r==bytes(new): return s
        i=next(i for i in range(len(new)) if r[i]!=new[i])
        before=len(lit); mark(i,i+1)
        if len(lit)==before: raise RuntimeError('cannot fix at %d'%i)
    raise RuntimeError('did not converge')
