import sys,json,hashlib,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import mkselect,pickle,sfxposters
import r159smk
import r160smk
PARTS=os.path.join(os.path.dirname(os.path.abspath(__file__)),'parts')
NAMEPL=pickle.load(open(os.path.join(PARTS,'hud_names.pkl'),'rb'))
stock,kij,out,side=sys.argv[1:5]
CODE=sys.argv[5] if len(sys.argv)>5 else 'kjx'
assert len(CODE)==3
FCODE='fxx'
ALL5={'FA','AP','ST','CFD','HUD'}; ENA=set(ALL5); ENF=set(ALL5)
VOICELANG=os.environ.get('GA_VOICE_LANG','jp')
assert VOICELANG in ('jp','en'),VOICELANG
VOICE=sys.argv[6] if len(sys.argv)>6 else 'jp'
if VOICE.startswith('exp1'): ENA=ALL5-{'CFD'}
if VOICE.startswith('bisect4'): ENA={'CFD'}; ENF={'CFD'}
if VOICE.startswith('bisect3'): ENA={'CFD'}; ENF={'ST'}
if VOICE.startswith('bisect2'): ENA={'FA','AP'}; ENF={'ST','CFD'}
F=[('CHAR_SEL_WPO',29049,89183,'char_sel_%s.pac'%CODE),
   ('ENG_WPO_1P',3416,52093,'eng_%s_1p.pac'%CODE),
   ('ENG_WPO_2P',3442,48810,'eng_%s_2p.pac'%CODE),
   ('WPO_1P_A',90112,606591,'%s_1p_a.pac'%CODE),
   ('WPO_1P_B',90409,364206,'%s_1p_b.pac'%CODE),
   ('WPO_1P_C',90587,1921064,'%s_1p_c.pac'%CODE),
   ('WPO_2P_A',91549,604218,'%s_2p_a.pac'%CODE)]
def md5(p):
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<24),b''): h.update(b)
    return h.hexdigest()
if md5(stock)!='d420b9a1d3bf4f30f1430829bd9baa44': sys.exit('first file is not the stock oga2')
if md5(kij)!='3a75a109d0b356e95adaeb64444da1d4': sys.exit('second file is not the kij10 oga2')
import struct,fsmlib,lzpatch,re,zlib
JPGROUP=71
WAVEDELTA=2010
KIJ_FXBASE,FOX_FXBASE=0xc00,0xc60
def regroup_bank(pk,newg,WAVEDELTA=WAVEDELTA,FXBASE=None):
    """JP battle voice pack (1P_C): HD member 0 at 0x1000 (LZ). The sound-group number of the bank lives at HD+0x84 (BE16); the engine only registers a bank whose group equals the group of the row it asked for."""
    pk=bytearray(pk)
    assert pk[0x1000:0x1004]==bytes([0,3,0x12,0])
    raw,comp=struct.unpack('<II',pk[0x1004:0x100c])
    hd=bytearray(fsmlib.lz_decompress(bytes(pk[0x1020:0x1020+comp]),raw)); assert len(hd)==raw and hd[:8]==b'FileComb'
    old=struct.unpack('>H',hd[0x84:0x86])[0]; hd[0x84:0x86]=struct.pack('>H',newg)
    r=0x80
    def lst(fo):
        o=r+struct.unpack('>I',hd[r+fo:r+fo+4])[0]; items=[]
        while True:
            h=struct.unpack('>H',hd[o:o+2])[0]
            if h==0xffff: break
            if h&0x8000: items.append((o,True)); o+=4
            else: items.append((o,False)); o+=2
        return items
    def nums(items):
        s=set()
        for o,rg in items:
            h=struct.unpack('>H',hd[o:o+2])[0]
            if rg: s|=set(range(h&0x7fff,struct.unpack('>H',hd[o+2:o+4])[0]+1))
            else: s.add(h)
        return s
    LA=lst(8); LB=lst(0xc); setA=nums(LA); setB=nums(LB)
    recs=None
    for X in range(0,0x2000,4):
        a=struct.unpack('>I',hd[X:X+4])[0]
        if not 0<a<len(hd)-X-8: continue
        p=X+a; ch=[]
        while p+8<=len(hd):
            n=struct.unpack('>I',hd[p:p+4])[0]
            if n==0xffffffff: break
            ch.append(p)
            if n==0 or len(ch)>400: break
            p+=n
        if len(ch)==len(setA) and {struct.unpack('>H',hd[q+4:q+6])[0] for q in ch}==setA: recs=ch; break
    assert recs, 'wave record chain not found'
    for o,rg in LA+LB:
        h=struct.unpack('>H',hd[o:o+2])[0]
        if rg:
            hd[o:o+2]=struct.pack('>H',0x8000|((h&0x7fff)+WAVEDELTA)); e=struct.unpack('>H',hd[o+2:o+4])[0]; hd[o+2:o+4]=struct.pack('>H',e+WAVEDELTA)
        else: hd[o:o+2]=struct.pack('>H',h+WAVEDELTA)
    for q in recs:
        hd[q+4:q+6]=struct.pack('>H',struct.unpack('>H',hd[q+4:q+6])[0]+WAVEDELTA)
    h16=lambda o:struct.unpack('>H',hd[o:o+2])[0]
    st=[o for o in range(0x100,len(hd)-64,2) if h16(o) in setB and h16(o+32) in setB and h16(o+64) in setB][0]
    tab=[]; o=st
    while h16(o) in setB and len(tab)<len(setB): tab.append(o); o+=32
    assert len(tab)==len(setB) and {h16(o) for o in tab}==setB, 'sample table not found'
    for o in tab: hd[o:o+2]=struct.pack('>H',h16(o)+WAVEDELTA)
    for k,q in enumerate(recs):
        end=recs[k+1] if k+1<len(recs) else q+0x60
        end=min(end,len(hd)); hits=[w for w in range(q+8,end-3,4) if (struct.unpack('>I',hd[w:w+4])[0]&0xff)==0x10 and ((struct.unpack('>I',hd[w:w+4])[0]>>8)&0xffff) in setB]
        assert len(hits)==1,(hex(q),hits)
        w=hits[0]; v=struct.unpack('>I',hd[w:w+4])[0]; hd[w:w+4]=struct.pack('>I',(((v>>8)&0xffff)+WAVEDELTA)<<8|0x10)
    eB=LB[-1][0]+(4 if LB[-1][1] else 2); assert struct.unpack('>H',hd[eB:eB+2])[0]==0xffff
    npos=eB+10; ncue=struct.unpack('>H',hd[npos:npos+2])[0]; c0=npos+4; B0=struct.unpack('>H',hd[c0:c0+2])[0]
    for i in range(ncue):
        e=c0+10*i; assert struct.unpack('>H',hd[e:e+2])[0]==B0+i
        w=struct.unpack('>H',hd[e+2:e+4])[0]; assert w in setA; hd[e+2:e+4]=struct.pack('>H',w+WAVEDELTA)
        if FXBASE is not None: hd[e:e+2]=struct.pack('>H',FXBASE+i)
    print('voice bank: %d wave records, %d cue waves renumbered +%d'%(len(recs),ncue,WAVEDELTA))
    if FXBASE is not None: print('voice bank: sound-effect ids %d..%d -> %d..%d'%(B0,B0+ncue-1,FXBASE,FXBASE+ncue-1))
    c=fsmlib.lz_compress(bytes(hd)); assert fsmlib.lz_decompress(c,raw)==bytes(hd)
    if len(c)>comp:
        if (0x20+len(c)+0x7ff)//0x800!=(0x20+comp+0x7ff)//0x800: sys.exit('re-compressed bank header no longer fits its sectors (%d > %d)'%(len(c),comp))
        pk[0x1008:0x100c]=struct.pack('<I',len(c)); pk[0x1020:0x1020+len(c)]=c; comp=len(c)
    else: pk[0x1020:0x1020+comp]=c+bytes(comp-len(c))
    print('voice bank: sound group %d -> %d (header stream %d bytes, slot %d)'%(old,newg,len(c),comp))
    return bytes(pk)

def gaf_moves(swing): return [(d,d-1) for d in range(44,76)]+[(43,swing),(80,79),(79,78),(78,77)]
GAF_MOVES=gaf_moves(82)
SWING_AOK=103; SWING_FOX=87

def en_smk_gaf():
    """EN Smoker 1P_B member 0 (zlib) = source of the EN item swing / throw motions (0490, 0430, 0440)"""
    S.seek(0x94C1000); pk=S.read(393216); assert pk[0x1000:0x1004]==bytes([0,7,0x42,0])
    raw,comp=struct.unpack('<II',pk[0x1004:0x100c]); g=zlib.decompress(pk[0x1020:0x1020+comp]); assert len(g)==raw and g[:4]==bytes.fromhex('02403146')
    return g
def reslot_gaf(pk,moves,transplants=()):
    """r32: Aokiji's JP motion file (1P_B member 0, LZ at 0x1000) numbers its motions by JP slot; the EN engine asks by EN slot. moves = [(dst,src)] copies table entry src to slot dst (12 bytes each, applied in the order given).
    r113: transplants = [(en_slot,dst_slot,name)]: EN Smoker motions (with the 'hang' item node track) are copied into the table (gaf_transplant.py); the member grows, so the pack is rebuilt (the pack lives at the end of the APF and may grow)."""
    pk=bytearray(pk)
    assert pk[0x1000:0x1004]==bytes([0,3,0x12,0])
    raw,comp=struct.unpack('<II',pk[0x1004:0x100c])
    g=bytearray(fsmlib.lz_decompress(bytes(pk[0x1020:0x1020+comp]),raw)); assert len(g)==raw and g[:4]==bytes.fromhex('02403146')
    to,n=struct.unpack('>II',g[4:12])
    for dst,src in moves: assert dst<n and src<n
    old=bytes(g)
    for dst,src in moves:
        g[to+12*dst:to+12*dst+12]=old[to+12*src:to+12*src+12]
    if transplants:
        import gaf_transplant
        en=en_smk_gaf(); gg=bytes(g)
        hk=gaf_transplant.root_height(gg,1)/gaf_transplant.root_height(en,1)
        for ss,ds,nm in transplants:
            gg,rep=gaf_transplant.transplant_motion(gg,en,ss,ds,nm); gaf_transplant.verify(gg,ds,en,ss)
            print('r113: GAF slot %d <- EN smk slot %d (%s): %d tracks, dropped %s'%(ds,ss,nm,rep['tracks'],rep['dropped']))
            gg,nk=gaf_transplant.scale_root(gg,ds,hk)
            print('r114e: slot %d pelvis position scaled x%.3f (%d keys)'%(ds,hk,nk))
        g=bytearray(gg)
    import gaf_transplant
    gg,got=gaf_transplant.cutin_slots(bytes(g)); g=bytearray(gg)
    print('r126: cut-in poses %s'%', '.join('%d <- %d %s'%(d,s_,nm) for d,(s_,nm) in sorted(got.items())))
    for slot in (78,79,80):
        k0=[r for r in gaf_transplant.tracks(bytes(g),slot) if gaf_transplant.track_name(r)=='Body_Pelvis']
        if not k0: continue
        kp=struct.unpack('>I',k0[0][4:8])[0]; p1=struct.unpack('>I',bytes(g)[kp+4:kp+8])[0]; y0=struct.unpack('>h',bytes(g)[p1+2:p1+4])[0]
        stand=gaf_transplant.root_height(bytes(g),1)
        if y0<0<stand:
            gg,nk=gaf_transplant.offset_root(bytes(g),slot,stand-y0); g=bytearray(gg)
            print('r128/r143: slot %d pelvis +%d (first key %d -> %d, %d keys)'%(slot,stand-y0,y0,int(stand),nk))
    if len(g)==raw:
        z=lzpatch.patch(bytes(pk[0x1020:0x1020+comp]),old,bytes(g),fsmlib.lz_decompress)
        print('reslot_gaf: comp %d -> %d'%(comp,len(z)))
        assert len(z)+0x20+comp-comp <= 0x57000-0x1000
    else:
        z=fsmlib.lz_compress(bytes(g),False); assert fsmlib.lz_decompress(z,len(g))==bytes(g)
        print('reslot_gaf: raw %d -> %d, comp %d -> %d (member grows)'%(raw,len(g),comp,len(z)))
    slot_old=((0x20+comp+0x7ff)//0x800)*0x800; slot_new=((0x20+len(z)+0x7ff)//0x800)*0x800
    if slot_new!=slot_old or len(g)!=raw:
        pk=bytearray(bytes(pk[:0x1000])+bytes(pk[0x1000:0x1020])+bytes(slot_new-0x20)+bytes(pk[0x1000+slot_old:]))
    oldsz=struct.pack('>I',comp+0x20); newsz=struct.pack('>I',len(z)+0x20)
    draw,dcomp=struct.unpack('<II',pk[0x804:0x80c])
    dsrc=bytes(pk[0x820:0x820+dcomp]); dold=fsmlib.lz_decompress(dsrc,draw); assert len(dold)==draw and dold.count(oldsz)==1
    dnew=bytearray(dold.replace(oldsz,newsz))
    dsec=(slot_new-slot_old)//0x800
    if dsec:
        for i in range(0,len(dnew)-12,4):
            if dnew[i+8:i+12]==b'\x7a\x00\x00\x00':
                X=struct.unpack('>I',dnew[i:i+4])[0]
                if X>0: struct.pack_into('>I',dnew,i,X+dsec)
        print('r113c: directory sectors of the following members moved by %+d'%dsec)
    dnew=bytes(dnew); dz=lzpatch.patch(dsrc,dold,dnew,fsmlib.lz_decompress)
    assert len(dz)<=0x7e0
    pk[0x820:0x820+0x7e0]=dz+bytes(0x7e0-len(dz)); struct.pack_into('<I',pk,0x808,len(dz)); struct.pack_into('>I',pk,24,len(dz)+0x20)
    struct.pack_into('<II',pk,0x1004,len(g),len(z))
    pk[0x1020:0x1020+slot_new-0x20]=z+bytes(slot_new-0x20-len(z))
    dchk=fsmlib.lz_decompress(bytes(pk[0x820:0x820+struct.unpack('<I',pk[0x808:0x80c])[0]]),draw)
    for i in range(0,len(dchk)-12,4):
        if dchk[i+8:i+12]==b'\x7a\x00\x00\x00':
            X,sz=struct.unpack('>II',dchk[i:i+8]); p=0x1000+X*0x800
            assert pk[p]==0 and pk[p+1] in (3,7) and struct.unpack('<I',pk[p+8:p+12])[0]+0x20==sz, ('directory record does not match member',hex(X),hex(p))
    return bytes(pk)

EN_FA_TAIL=bytes.fromhex('ffffffffffffffff00000000ffff00ffffffffff0000000000000000ffffffffffffffff0000000000000000000000000000000000000000')
assert len(EN_FA_TAIL)==0x38
def conv_firearm(jp,keep=False):
    """The EN engine reads FIREARM.BIN rows as 160 bytes (mulli r,r,160 in 0x80028548), the JP file has 128-byte rows with the same field layout up to byte 0x67. Rows are copied up to 0x68 and padded with the EN defaults.
    keep=True (Foxy, r52): EN rows of characters present in both games are the JP row byte for byte (0x00..0x7f, checked on ARN/BGY/BON) + `00000000 ff*8 + 20 zeros`, so the JP bytes 0x68..0x7f are kept."""
    assert len(jp)%128==0, len(jp)
    out=bytearray()
    for r in range(len(jp)//128):
        row=jp[r*128:(r+1)*128]
        if keep:
            row=bytearray(row)
            for o in (0x38,0x3b,0x3d):
                if row[o]==2: row[o]=3
            for spec in os.environ.get('FA_PATCH','').split(';'):
                if spec:
                    pr,po,pb=spec.split(':')
                    if int(pr)==r: row[int(po,16):int(po,16)+len(bytes.fromhex(pb))]=bytes.fromhex(pb)
            out+=bytes(row)+EN_FA_TAIL[24:]; continue
        if any(row[0x68:0x80]): print('  firearm row %d: JP-only bytes at 0x68..0x7f dropped: %s'%(r,row[0x68:0x80].hex()))
        out+=row[:0x68]+EN_FA_TAIL
    assert len(out)==len(jp)//128*160
    return bytes(out)
AP_SIZE=[0x20,0x10,0x10,0x10,0x30,0x0c,0x0c,0x20,0x20,0x20,0x10,0x20]
AP_EN_SIZE=[0x20,0x10,0x10,0x10,0x30,0x0c,0x0c,0x20,0x24,0x20,0x10,0x20]
AP_T4={0:0,1:1,2:2,3:3,4:5,5:7,6:8,7:9,8:10,9:12,10:14,11:15,12:16,13:17,14:18,15:19}
def conv_ap(ap,spawn_z=None):
    """spawn_z: {FIREARM row: forward offset} for category-8 spawn records (float at +0x10; Foxy's cutout uses 0.5)"""
    ap=bytes(ap); H=16+24*16
    assert struct.unpack('>II',ap[:8])==(0x180,24)
    ent=[struct.unpack('>I',ap[16+i*16+12:16+i*16+16])[0] for i in range(24)]
    data=ap[H:]; assert struct.unpack('>I',ap[8:12])[0]==len(data)
    bounds=ent+[len(data)]
    out=bytearray(); newent=[]; n8=0; n4=0; skipped=[]
    for i in range(24):
        E0,E1=bounds[i],bounds[i+1]; e=data[E0:E1]
        offs=list(struct.unpack('>12I',e[:48]))
        starts=sorted(set(o-E0 for o in offs if o-E0>=0x58 and o<=E1))
        first=starts[0] if starts else len(e)
        ne=bytearray(e[:first]); remap={}
        for k,s0 in enumerate(starts):
            s1=starts[k+1] if k+1<len(starts) else len(e)
            seg=e[s0:s1]; p=0; recs=[]
            while p<len(seg) and seg[p]<12:
                recs.append(seg[p:p+AP_SIZE[seg[p]]]); p+=AP_SIZE[seg[p]]
            remap[s0]=len(ne)
            if p!=len(seg):
                skipped.append((ap[16+i*16+1],hex(E0+s0))); ne+=seg; continue
            for r in recs:
                r=bytearray(r)
                if r[0]==8:
                    if spawn_z and r[2] in spawn_z: struct.pack_into('>f',r,0x10,spawn_z[r[2]]); print('conv_ap: row %d spawn moved %.2f forward'%(r[2],spawn_z[r[2]]))
                    r=r[:4]+b'\xff'+r[5:]+struct.pack('>f',-1.0); n8+=1
                elif r[0]==4: r[1]=AP_T4[r[1]]; n4+=1
                ne+=r
        for j,o in enumerate(offs):
            if o-E0 in remap: struct.pack_into('>I',ne,4*j,len(out)+remap[o-E0])
        newent.append(len(out)); out+=ne
    hdr=bytearray(ap[:H])
    ids=[hdr[16+i*16+1] for i in range(24)]; assert ids.count(0x28)==1 and 0x2b not in ids, ids
    hdr[16+ids.index(0x28)*16+1]=0x2b; print('conv_ap: r160 taunt action 0x28 -> 0x2b')
    for spec in os.environ.get('AP_IDMAP','').split(','):
        if spec:
            o_,n_=(int(x,16) for x in spec.split(':'))
            for i in range(24):
                if hdr[16+i*16+1]==o_: hdr[16+i*16+1]=n_; print('conv_ap: EXPERIMENT entry %d move id %#x -> %#x'%(i,o_,n_))
    for i in range(24): struct.pack_into('>I',hdr,16+i*16+12,newent[i])
    struct.pack_into('>I',hdr,8,len(out))
    print('conv_ap: %d firearm records widened 0x20->0x24, %d attack-event types remapped, raw sections kept: %s, size %d -> %d'%(n8,n4,skipped,len(ap),H+len(out)))
    assert [s[0] for s in skipped] in ([],[0x13,0x14]), skipped
    res=bytes(hdr)+bytes(out)
    d2=res[H:]; bd=[struct.unpack('>I',res[16+i*16+12:16+i*16+16])[0] for i in range(24)]+[len(d2)]
    for i in range(24):
        e2=d2[bd[i]:bd[i+1]]; o2=struct.unpack('>12I',e2[:48])
        st=sorted(set(o-bd[i] for o in o2 if o-bd[i]>=0x58 and o<=bd[i+1]))
        for k,s0 in enumerate(st):
            s1=st[k+1] if k+1<len(st) else len(e2); seg=e2[s0:s1]; p=0
            while p<len(seg) and seg[p]<12:
                if seg[p]==4: assert seg[p+1]<20
                p+=AP_EN_SIZE[seg[p]]
            assert p==len(seg) or res[16+i*16+1] in (0x13,0x14), ('EN walk fails',i,hex(s0),p,len(seg))
    return res
DIVE_IF=bytes.fromhex('07070100'+'00'*8+'00000007'+'00'*16); DIVE_LAND=bytes.fromhex('0609'+'00'*10)
DIVE_BOUNCE=bytes.fromhex('01'+'00'*15 + '071e0000'+'00'*8+'00000007'+'00'*16 + '0001130100ff0000'+'00'*16+'3f8000003f800000'
    + '01060000000000003ee6666600000000' + '01030000000000003f33333300000000' + '060000280000000000000000')
def dive_bounce(ap):
    ap=bytearray(ap); H=16+24*16; i=[ap[16+k*16+1] for k in range(24)].index(0x12); u=lambda o: struct.unpack_from('>I',ap,o)[0]
    b=H+u(16+i*16+12); end=H+(u(16+(i+1)*16+12) if i<23 else u(8)); sec=H+u(b+8); n=u(b+48); assert not any(u(b+4*k) for k in range(3,10)), 'dive: more than one section'
    q=sec; at=None
    for _ in range(n):
        if ap[q:q+12]==DIVE_LAND: assert at is None; at=q
        q+=AP_EN_SIZE[ap[q]]
    assert at and q==end, ('dive: records',at,q,end)
    body=bytes(ap[b:at])+DIVE_IF+bytes(ap[at:end])+DIVE_BOUNCE; grow=len(DIVE_IF)+len(DIVE_BOUNCE); body=bytearray(body)
    struct.pack_into('>I',body,48,n+1); struct.pack_into('>I',body,12,end-H+len(DIVE_IF)); struct.pack_into('>I',body,52,6)
    for k in range(i+1,24):
        e=16+k*16+12; b2=H+u(e)
        for j in range(10):
            if j!=1 and u(b2+4*j): struct.pack_into('>I',ap,b2+4*j,u(b2+4*j)+grow)
        struct.pack_into('>I',ap,e,u(e)+grow)
    struct.pack_into('>I',ap,8,u(8)+grow); print('dive_bounce: guarded dive bounces off (+%d bytes)'%grow)
    res=bytes(ap[:b]+body+ap[end:]); v=lambda o: struct.unpack_from('>I',res,o)[0]
    for k in range(24):
        b2=H+v(16+k*16+12)
        if v(b2): assert v(b2)+32*v(b2+4)==v(b2+8), ('dive: throw camera table',hex(res[16+k*16+1]),v(b2+4))
    return res
CFD_IDX={'KIJ_0D00_GC.CFD':6,'KIJ_0D10_GC.CFD':7,'KIJ_0D20_GC.CFD':8,'KIJ_0D30_GC.CFD':5}
def set_cfd_idx(pk,mapping):
    pk=bytearray(pk); draw,dcomp=struct.unpack('<II',pk[0x804:0x80c]); dsrc=bytes(pk[0x820:0x820+dcomp])
    d=fsmlib.lz_decompress(dsrc,draw); assert len(d)==draw
    dn=bytearray(d)
    for nm,idx in mapping.items():
        pos=d.find(nm.encode()); assert pos>=28 and d.count(nm.encode())==1, nm
        rec=pos-28
        assert dn[rec+12:rec+16]==struct.pack('>I',0x2a) or dn[rec+15]==0x2a, (nm,dn[rec:rec+28].hex())
        old=struct.unpack('>I',dn[rec+16:rec+20])[0]; struct.pack_into('>I',dn,rec+16,idx); print('  CFD %s idx %d -> %d'%(nm,old,idx))
    dz=lzpatch.patch(dsrc,d,bytes(dn),fsmlib.lz_decompress); assert len(dz)<=0x7e0
    pk[0x820:0x820+0x7e0]=dz+bytes(0x7e0-len(dz)); struct.pack_into('<I',pk,0x808,len(dz)); struct.pack_into('>I',pk,24,len(dz)+0x20)
    return bytes(pk)
def pack_dir(pk):
    raw,comp=struct.unpack('<II',pk[0x804:0x80c])
    d=fsmlib.lz_decompress(bytes(pk[0x820:0x820+comp]),raw); assert len(d)==raw
    return d,[n.decode() for n in re.findall(rb'[A-Za-z0-9_]{2,}\.[A-Za-z]{3}',d)]
def member_offsets(pk,names):
    offs=[]; p=0x1000
    for n in names:
        comp=struct.unpack('<I',pk[p+8:p+12])[0]; offs.append(p); p+=(0x20+comp+0x7ff)//0x800*0x800
    return offs
def read_member(pk,name):
    d,names=pack_dir(pk); offs=member_offsets(pk,names); i=names.index(name); p=offs[i]
    raw,comp=struct.unpack('<II',pk[p+4:p+12]); assert pk[p:p+4]==bytes([0,3,0x12,0])
    return fsmlib.lz_decompress(bytes(pk[p+0x20:p+0x20+comp]),raw)
def replace_member(pk,name,newraw,fast=False,pad=False):
    """replace one LZ member by a re-compressed one (size may change inside its 2048-byte sector slot); updates the member header and the BE size in the container directory"""
    pk=bytearray(pk); d,names=pack_dir(pk); offs=member_offsets(pk,names); i=names.index(name); p=offs[i]
    assert pk[p:p+4] in (bytes([0,3,0x12,0]),bytes([0,7,0x42,0]))
    oraw,ocomp=struct.unpack('<II',pk[p+4:p+12])
    if pk[p+1]==7: z=zlib.compress(bytes(newraw),9)
    else: z=fsmlib.lz_compress(bytes(newraw),fast); assert fsmlib.lz_decompress(z,len(newraw))==bytes(newraw)
    slot=((0x20+ocomp+0x7ff)//0x800)*0x800
    if pad and len(z)<ocomp: z=z+bytes(ocomp-len(z))
    if ((0x20+len(z)+0x7ff)//0x800)*0x800<slot: z=z+bytes(ocomp-len(z))
    assert 0x20+len(z)<=slot, 'new %s does not fit its slot (%d > %d)'%(name,0x20+len(z),slot)
    struct.pack_into('<II',pk,p+4,len(newraw),len(z))
    pk[p+0x20:p+slot]=z+bytes(slot-0x20-len(z))
    oldsz=struct.pack('>I',ocomp+0x20); newsz=struct.pack('>I',len(z)+0x20)
    if oldsz!=newsz:
        draw,dcomp=struct.unpack('<II',pk[0x804:0x80c]); dsrc=bytes(pk[0x820:0x820+dcomp])
        if pad:
            pos=d.find(name.encode()+b'\0'); rec=pos-28; assert pos>=28 and d[rec+4:rec+8]==oldsz, name
            dnew=d[:rec+4]+newsz+d[rec+8:]
        else:
            assert d.count(oldsz)==1, 'directory size field of %s not unique'%name
            dnew=d.replace(oldsz,newsz)
        dz=lzpatch.patch(dsrc,d,dnew,fsmlib.lz_decompress); assert len(dz)<=0x7e0
        pk[0x820:0x820+0x7e0]=dz+bytes(0x7e0-len(dz)); struct.pack_into('<I',pk,0x808,len(dz)); struct.pack_into('>I',pk,24,len(dz)+0x20)
    print('replace_member %s: raw %d -> %d, comp %d -> %d'%(name,oraw,len(newraw),ocomp,len(z)))
    return bytes(pk)
VOICE_KIJ=[(0xa0,0x8017,0x8372),(0xa2,0x8018,0x8373),(0xa4,0x8019,0x8374),(0xa6,0x801a,0x8375),(0xb4,0x8086,0x8377),(0xb6,0x8087,0x8378),(0xb8,0x8088,0x8379),(0xba,0x8089,0x837a),
 (0xc4,0x816b,0x839e),(0xc8,0x80ba,0x837d),(0xda,0x80ba,0x837d),(0xca,0x80bb,0x837e),(0xdc,0x80bb,0x837e),(0xcc,0x80bc,0x837f),(0xde,0x80bc,0x837f),
 (0xe0,0x8217,0x83a7),(0xe2,0x8218,0x83a8),(0xe4,0x8219,0x83a9),(0xe6,0x821a,0x83aa),(0xf6,0x825a,0x83ac),(0xf8,0x825b,0x83ad),(0xfa,0x825c,0x83ae),(0x102,0x81c0,0x83a3)]
VOICE_FOX=[(0xa0,0x8013,0x836e),(0xa2,0x8014,0x836f),(0xa4,0x8015,0x8370),(0xa6,0x8016,0x8371),(0xb4,0x8085,0x8376),(0xc4,0x816a,0x839d),(0xc8,0x80b8,0x837b),(0xda,0x80b8,0x837b),
 (0xca,0x80b9,0x837c),(0xdc,0x80b9,0x837c),(0xe0,0x8215,0x83a5),(0xe2,0x8216,0x83a6),(0xf6,0x8259,0x83ab),(0x102,0x81be,0x83a1),(0x104,0x81bf,0x83a2),(0x112,0x8121,0x8398)]
assert len(VOICE_KIJ)==23 and len(VOICE_FOX)==16
def voice_status(pk,name,table):
    """re-point the stream ids of one *_STATUS.BIN member in place: the member keeps its compressed size (zero-padded), so the pack directory is untouched"""
    pk=bytearray(pk); d,names=pack_dir(pk); offs=member_offsets(pk,names); p=offs[names.index(name)]
    assert pk[p:p+4]==bytes([0,3,0x12,0])
    oraw,ocomp=struct.unpack('<II',pk[p+4:p+12]); old=fsmlib.lz_decompress(bytes(pk[p+0x20:p+0x20+ocomp]),oraw); assert len(old)==oraw==352
    new=bytearray(old)
    for off,o,n in table:
        assert 0xa0<=off<0x120 and struct.unpack('>H',old[off:off+2])[0]==o,(name,hex(off),hex(o))
        struct.pack_into('>H',new,off,n)
    z=fsmlib.lz_compress(bytes(new),False)
    if len(z)>ocomp:
        z=lzpatch.patch(bytes(pk[p+0x20:p+0x20+ocomp]),bytes(old),bytes(new),fsmlib.lz_decompress)
    assert len(z)<=ocomp,(name,len(z),ocomp)
    assert fsmlib.lz_decompress(z,len(new))==bytes(new)
    pk[p+0x20:p+0x20+ocomp]=z+bytes(ocomp-len(z))
    print('voice_status %s: %d ids re-pointed (comp %d, slot %d)'%(name,len(table),len(z),ocomp))
    return bytes(pk)
S=open(stock,'rb'); K=open(kij,'rb')
import shutil; shutil.copyfile(kij,out)
O=open(out,'r+b')
O.seek(0,2); end=O.tell()
nxt=(end+2047)//2048*2048
ents=[]
def append(name,data):
    global nxt
    assert (nxt-0x5800)%2048==0
    data=data+b'\0'*(-len(data)%32)
    O.seek(nxt); O.write(data); ents.append([name,nxt,len(data)]); print('%-22s offset %08X size %d'%(name,nxt,len(data)))
    nxt=(nxt+len(data)+2047)//2048*2048
def part(nm):
    pp=os.path.join(PARTS,nm)
    if not os.path.exists(pp): sys.exit('missing parts\\'+nm+' (copy the parts folder next to addkij.py)')
    return open(pp,'rb').read()
def cutin_en(pk):
    """r127: the super cut-in overlay (CUTIN1/2.GMF + CUTIN*_0x.GAF) is Wapol's EN one (speed lines, transparent) instead of the JP one (coloured BgPred background); the JP cameras stay (they frame the character's own pose). Dev: CUTIN_EN=1 also swaps the cameras, CUTIN_EN=0 keeps the JP overlay."""
    for m in ('CUTIN1.GMF','CUTIN2.GMF','CUTIN1_01.GAF','CUTIN1_02.GAF','CUTIN2_01.GAF','CUTIN2_02.GAF'):
        pk=replace_member(pk,m,part('cutin_wpo_'+m.lower()),pad=True)
    if os.environ.get('CUTIN_EN','2')=='2': return pk
    for m in ('CUTIN1_01','CUTIN1_02','CUTIN2_01','CUTIN2_02'):
        pk=replace_member(pk,m+'_GC.CFD',part('cutin_wpo_'+m.lower()+'.cfd'),pad=True)
    return pk
CUTIN_EN=os.environ.get('CUTIN_EN','2') in ('1','2')
for nm,sec,sz,new in F:
    off=0x5800+sec*2048
    S.seek(off); wap=S.read(sz); K.seek(off); aok=K.read(sz)
    assert len(wap)==sz and len(aok)==sz and wap!=aok
    O.seek(off); O.write(wap)
    if (VOICE=='rawjp' or (VOICE.startswith('bisect1') and nm in ('WPO_1P_A','WPO_2P_A'))) and nm.startswith('WPO_'): print('DIAGNOSTIC: raw JP pack, no edits:',nm); append(new,aok); continue
    if nm=='CHAR_SEL_WPO': aok=mkselect.fix_pac_id(aok,24)
    if VOICE=='jpbank' and nm in ('WPO_1P_A','WPO_1P_B','WPO_2P_A'): aok=wap; print('DIAGNOSTIC: Wapol motion for',nm,'(JP voice bank kept)')
    if VOICE=='allwpo' and nm in ('WPO_1P_A','WPO_1P_B','WPO_1P_C','WPO_2P_A'): aok=wap; print('DIAGNOSTIC: Aokiji uses ALL stock Wapol battle packs for',nm)
    if nm=='WPO_1P_C' and VOICE=='wpo': aok=wap; print('DIAGNOSTIC: Aokiji uses the stock Wapol battle voice bank')
    if nm in ('WPO_1P_A','WPO_2P_A') and aok is not wap and 'FA' in ENA: aok=replace_member(aok,'KIJ_FIREARM.BIN',conv_firearm(read_member(aok,'KIJ_FIREARM.BIN'))); print('r39: %s FIREARM rows converted 128 -> 160 bytes'%nm)
    if nm in ('WPO_1P_A','WPO_2P_A') and aok is not wap and 'AP' in ENA: aok=replace_member(aok,'KIJ_AP.BIN',dive_bounce(conv_ap(read_member(aok,'KIJ_AP.BIN')))); print('r40: %s AP.BIN converted to EN event framing'%nm)
    if nm in ('WPO_1P_A','WPO_2P_A') and aok is not wap and 'ST' in ENA: aok=voice_status(aok,'KIJ_STATUS.BIN',VOICE_KIJ)
    if nm in ('WPO_1P_A','WPO_2P_A') and aok is not wap and 'CFD' in ENA: aok=set_cfd_idx(aok,({'KIJ_0D00_GC.CFD':6,'KIJ_0D10_GC.CFD':4,'KIJ_0D20_GC.CFD':8,'KIJ_0D30_GC.CFD':5} if VOICE.startswith('bisect4') else CFD_IDX)); print('r41: %s intro camera CFD indices renumbered for EN'%nm)
    if nm in ('WPO_1P_A','WPO_2P_A') and aok is not wap and 'HUD' in ENA:
        for sd in ('fl','fr'): aok=replace_member(aok,'CMN_KIJ_%s_%s.TPL'%(nm[4:6].upper(),sd.upper()),part('hud_kjx_%s_%s.tpl'%(nm[4:6].lower(),sd)),True)
        print('r64: %s HUD face icons in the EN style'%nm)
        aok=replace_member(aok,'CMN_CHR_NAME_KIJ.TPL',NAMEPL['Aokiji']); print('r103: %s health-bar name plate = English Aokiji'%nm)
    if CUTIN_EN and nm in ('WPO_1P_A','WPO_2P_A') and aok is not wap: aok=cutin_en(aok); print('r127: %s cut-in overlay = EN (transparent)'%nm)
    if nm=='WPO_1P_B' and 'gaf78' in VOICE and aok is not wap: aok=reslot_gaf(aok,gaf_moves(SWING_AOK),[(43,43,'kij_0490'),(37,37,'kij_0430'),(38,38,'kij_0440')]); print('r32/r44: GAF table re-slotted to EN numbering (77..79 -> 78..80; 43..74 -> 44..75; 43 = copy of 42)')
    if nm=='WPO_1P_C' and VOICE.startswith(('jp','exp1','bisect1','bisect2','bisect3','bisect4')) and aok is not wap:
        aok=regroup_bank(aok,JPGROUP,FXBASE=KIJ_FXBASE)
    if nm=='ENG_WPO_1P': aok=part(new); print('r61: cleaned Aokiji name graphic in',new)
    if nm=='CHAR_SEL_WPO' or nm=='ENG_WPO_2P':
        aok=part(new); print('using recolored 2P portrait file',new)
    append(new,aok)
FOXY_CFD={'FOX_0D00_GC.CFD':6,'FOX_0D10_GC.CFD':7,'FOX_0D20_GC.CFD':8}
FOXY_GROUP,FOXY_WAVEDELTA=70,3500
for src,new,kind in (('fxx_src_1p_a.pk','%s_1p_a.pac'%FCODE,'A'),('fxx_src_1p_b.pk','%s_1p_b.pac'%FCODE,'B'),('fxx_src_1p_c.pk','%s_1p_c.pac'%FCODE,'C'),('fxx_src_2p_a.pk','%s_2p_a.pac'%FCODE,'A')):
    pk=part(src)
    if VOICE=='rawjp' or (VOICE.startswith(('bisect1','bisect2','bisect3','bisect4')) and kind in ('B','C')): print('DIAGNOSTIC: raw JP pack, no edits:',new); append(new,pk); continue
    if kind=='A':
        if 'FA' in ENF: pk=replace_member(pk,'FOX_FIREARM.BIN',conv_firearm(read_member(pk,'FOX_FIREARM.BIN'),keep=True))
        if 'AP' in ENF: pk=replace_member(pk,'FOX_AP.BIN',dive_bounce(conv_ap(read_member(pk,'FOX_AP.BIN'),{8:float(os.environ.get('FOX_TRAP_Z','1.0'))})))
        if 'ST' in ENF: pk=voice_status(pk,'FOX_STATUS.BIN',VOICE_FOX)
        if CUTIN_EN: pk=cutin_en(pk); print('r127: %s cut-in overlay = EN (transparent)'%new)
        if 'CFD' in ENF: pk=set_cfd_idx(pk,({'FOX_0D00_GC.CFD':6,'FOX_0D10_GC.CFD':4,'FOX_0D20_GC.CFD':8} if VOICE.startswith('bisect4') else FOXY_CFD))
        if 'HUD' in ENF:
            for sd in ('fl','fr'): pk=replace_member(pk,'CMN_FOX_%s_%s.TPL'%(src[8:10].upper(),sd.upper()),part('hud_fxx_%s_%s.tpl'%(src[8:10],sd)),True)
            pk=replace_member(pk,'CMN_CHR_NAME_FOX.TPL',NAMEPL['Foxy']); print('r103: %s health-bar name plate = English Foxy'%new)
    elif kind=='B': pk=reslot_gaf(pk,gaf_moves(SWING_FOX),([] if 'foxa112' in VOICE else [(43,43,'fox_0490')])+[(37,37,'fox_0430'),(38,38,'fox_0440')])
    else: pk=regroup_bank(pk,FOXY_GROUP,FOXY_WAVEDELTA,FOX_FXBASE)
    append(new,pk)
for new in ('char_sel_%s.pac'%FCODE,'eng_%s_1p.pac'%FCODE,'eng_%s_2p.pac'%FCODE): append(new,part(new))
for c in (CODE,FCODE): append('cmd_%s.pac_eng'%c,part('cmd_%s.pac'%c))
for c in (CODE,FCODE): append('%s.pac'%c,part('ult_%s.pac'%c))
FX=mkselect.load_fxx(os.path.join(PARTS,'fxx_tex.bin'))
SA=mkselect.load_fxx(os.path.join(PARTS,'sup_art.bin'))
NP=mkselect.load_fxx(os.path.join(PARTS,'name_plates.bin')); NP['n092']=(open(os.path.join(PARTS,'young_zoro.bin'),'rb').read(),b'')
if os.path.exists(os.path.join(PARTS,'support_labels.bin')):
    NP.update(mkselect.load_fxx(os.path.join(PARTS,'support_labels.bin'))); print('r146: support labels', sorted(t for t in NP if t[0]=='l'))
for nm,sec,sz,new,fn in (('CHAR_SEL_MAIN',15198,476371,'char_sel_mai2.pac',mkselect.build_csm),('CHAR_SEL_COS_DEF',27952,801118,'char_sel_cos_dx2.pac',mkselect.build_cos)):
    off=0x5800+sec*2048
    S.seek(off); st=S.read(sz); K.seek(off); kj=K.read(sz)
    assert len(st)==sz and len(kj)==sz
    O.seek(off); O.write(st)
    _built=fn(st,kj,FX,SA,NP) if nm=='CHAR_SEL_MAIN' else fn(st,kj,FX)
    if nm=='CHAR_SEL_COS_DEF' and r159smk.active(PARTS): _built=r159smk.cos(_built,PARTS)
    if nm=='CHAR_SEL_MAIN' and r160smk.active(PARTS): _built=r160smk.icon(_built,PARTS)
    append(new,_built)
ICE_PART='support_ice_a.pac' if 'iceA' in VOICE else 'support_ice.pac'
for new,pn in (('ice.pac',ICE_PART),('pol.pac','support_pol.pac'),('han.pac','support_han.pac')): append(new,part(pn))
S.seek(0x5800+15440*2048); append('char_sel_suppor2.pac',mkselect.build_sup(S.read(200704),SA))
O.truncate(nxt)
import vsnames
_NPV=mkselect.load_fxx(os.path.join(PARTS,'name_plates.bin'))
for _o,_s,_nm,_tag in vsnames.FILES:
    O.seek(_o); _vs=O.read(_s); _n=vsnames.patch(_vs,_NPV[_tag][0])
    if _nm in ('SMK_1P','SMK_2P') and r160smk.active(PARTS): _n=r160smk.vs(_n,_nm[4:],PARTS)
    O.seek(_o); O.write(_n); print('VS badge',_nm,'patched in place')
_sp=part('str_pause_eng.bin'); O.seek(0x3E6000); _old=O.read(len(_sp)); assert _old[8:16]==b'FSM_v1.2' and len(_sp)==83968
O.seek(0x3E6000); O.write(_sp); print('str_pause (support names) patched in place')
BIG_NAMES=[('Zoro','ZOR',o) for o in (191463424,194295808,195500032,196706304,197965824)]+[('Ace','ACE',o) for o in (88723456,91457536)]+[('Smoker','SMK',o) for o in (155629568,157843456)]
BIG_SIZES={191463424:632832,194295808:624640,195500032:622592,196706304:679936,197965824:632832,88723456:483328,91457536:483328,155629568:350208,157843456:350208}
for _n,_c,_o in BIG_NAMES:
    O.seek(_o); _pk=O.read(BIG_SIZES[_o]); _nm='CMN_CHR_NAME_%s.TPL'%_c
    _new=replace_member(_pk,_nm,NAMEPL[_n]); assert len(_new)==len(_pk) and _new[:4]==_pk[:4]
    O.seek(_o); O.write(_new); print('r103: %s plate patched in place @%08X'%(_n,_o))
SMALL_NAMES=[('Smoker','SMK',14254080,20480),('Smoker','SMK',14274560,20480)]+[('Zoro','ZOR',o,18432) for o in (14524416,14542848,14561280,14579712,14598144)]
for _n,_c,_o,_s in SMALL_NAMES:
    O.seek(_o); _pk=O.read(_s); _new=sfxposters.replace_in_small(_pk,{'CMN_CHR_NAME_%s.TPL'%_c:NAMEPL['small'][_n]}); assert len(_new)==_s
    O.seek(_o); O.write(_new); print('r103: standalone HUD pack %s plate patched in place @%08X'%(_n,_o))
import c16names
_meta=json.load(open(os.path.join(PARTS,'c16_meta.json')))
for _o,_s,_n in ((0x1B77800,387072,'c16_509.bin'),(0xE8E800,2521088,'c16_373.bin'),(0x1BD6000,133120,'c16_510.bin'),(0x1D6A000,305152,'c16_518.bin')):
    O.seek(_o); _pk=O.read(_s); assert hashlib.md5(_pk).hexdigest()==_meta[_n], 'base pack at %X is not the one the prebuilt C16 pack was made from'%_o
    _new=part(_n); assert len(_new)==_s; O.seek(_o); O.write(_new); print('r107: C16 brush names patched in place @%08X'%_o)
SFX_OFF,SFX_SIZE=280295424,1630208
O.seek(SFX_OFF); _sfx=O.read(SFX_SIZE); S.seek(SFX_OFF); assert S.read(SFX_SIZE)==_sfx, 'sfx stage pack differs from stock'
_new=part('sfx_pack_r103.bin')
assert len(_new)==SFX_SIZE; sfxposters.verify(_sfx,_new)
O.seek(SFX_OFF); O.write(_new); print('r103: sfx stage pack rebuilt with Aokiji/Foxy wanted posters')
import smkmodel
for _c,_o in (('1P',155629568),('2P',157843456)):
    O.seek(_o); _pk=O.read(BIG_SIZES[_o])
    _new=smkmodel.replace_grow(_pk,'SMK_%s.GMF'%_c,part('smk_jp_%s.gmf'%_c.lower()))
    if r159smk.active(PARTS): _new=r159smk.hud(_new,_c,PARTS)
    _new+=b'\0'*(-len(_new)%32)
    O.seek(nxt); O.write(_new); smkmodel.repoint(O,'SMK_%s_A.PAC'%_c,nxt,len(_new)); nxt=(nxt+len(_new)+2047)//2048*2048
_md5=json.load(open(os.path.join(PARTS,'r116_stock_md5.json')))
for _n,_h in sorted(_md5.items()):
    _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r116 part was made from'%_n
    _p=('voice_%s'%_n.lower()) if _n.endswith('_1P_C.PAC') else ('cigar_%s'%_n.lower())
    if VOICELANG=='en' and _p.startswith('voice_'): print('English voices: %s kept as on the English disc'%_n); continue
    _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
    print('r116: %-17s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
_md5=json.load(open(os.path.join(PARTS,'r118_stock_md5.json')))
for _n,_h in sorted(_md5.items()):
    _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r118 part was made from'%_n
    _p='cos5p_%s'%_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
    print('r118: %-17s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
_md5=json.load(open(os.path.join(PARTS,'r119_stock_md5.json')))
for _n,_h in sorted(_md5.items()):
    _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r119 part was made from'%_n
    _p=('props5p_%s' if _n.startswith('LUF') and not _n.startswith('LUF_') else 'port5p_%s')%_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
    print('r119: %-17s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
_md5=json.load(open(os.path.join(PARTS,'r119b_stock_md5.json')))
for _n,_h in sorted(_md5.items()):
    _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r119b part was made from'%_n
    _p='cos5p_%s'%_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
    print('r119b: %-16s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
_md5=json.load(open(os.path.join(PARTS,'r129_stock_md5.json')))
for _n,_h in sorted(_md5.items()):
    _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r129 part was made from'%_n
    _p=_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
    print('r129: %-17s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
_md5=json.load(open(os.path.join(PARTS,'r131_stock_md5.json')))
for _n,_h in sorted(_md5.items()):
    _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r131 part was made from'%_n
    _end=nxt; nxt=smkmodel.put(O,_n,part(_n.lower()),nxt)
    print('r131: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_n.lower()))))
for _n in ('sp_sou','sp_dnt','sp_grk','sp_det_a','sp_det_b','sp_shp_a','sp_shp_b','sp_twn_a','sp_twn_b','sp_mry_a','sp_mry_b','sp_mrf_a','sp_mrf_b'):
    append(_n+'.pac',part(_n+'.pac'))
if os.path.exists(os.path.join(PARTS,'mrj_j_0.pac')):
    for _n in ('mrj_j_0','sfx_j_0'): append(_n+'.pac',part(_n+'.pac')); print('r146: stage/%s.pac appended'%_n)
if os.path.exists(os.path.join(PARTS,'sfx_j_9.pac')):
    append('sfx_j_9.pac',part('sfx_j_9.pac')); print('r150o: stage/sfx_j_9.pac appended')
if os.path.exists(os.path.join(PARTS,'jp_mrj.pac')):
    for _n in ('jp_mrj','jp_sfx'): append(_n+'.pac',part(_n+'.pac')); print('r149: %s.pac (preview) appended'%_n)
if os.path.exists(os.path.join(PARTS,'r137_stock_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r137_stock_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r137 part was made from'%_n
        _end=nxt; nxt=smkmodel.put(O,_n,part(_n.lower()),nxt)
        print('r137: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_n.lower()))))
if os.path.exists(os.path.join(PARTS,'r141_stock_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r141_stock_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r141 part was made from'%_n
        _end=nxt; nxt=smkmodel.put(O,_n,part(_n.lower()),nxt)
        print('r141: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_n.lower()))))
if os.path.exists(os.path.join(PARTS,'r142_stock_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r142_stock_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r142 part was made from'%_n
        _end=nxt; nxt=smkmodel.put(O,_n,part(_n.lower()),nxt)
        print('r142: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_n.lower()))))
if os.path.exists(os.path.join(PARTS,'r153_stock_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r153_stock_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r153 part was made from'%_n
        _end=nxt; nxt=smkmodel.put(O,_n,part(_n.lower()),nxt)
        print('r153: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_n.lower()))))
if os.path.exists(os.path.join(PARTS,'r155_stock_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r155_stock_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r155 part was made from'%_n
        _end=nxt; nxt=smkmodel.put(O,_n,part(_n.lower()),nxt)
        print('r155: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_n.lower()))))
import r157post
if VOICELANG=='jp':
    nxt=r157post.gallery(O,stock,PARTS,nxt)
    r157post.enel(O)
else: print('English voices: Treasure-mode voice gallery and Enel streamed lines kept as on the English disc')
if r159smk.active(PARTS): nxt=r159smk.charsel(O,PARTS,nxt)
if os.path.exists(os.path.join(PARTS,'r160_stock_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r160_stock_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, 'stock %s is not the pack the r160 part was made from'%_n
        _p=('cos5p_%s' if _n.endswith('_A.PAC') else 'taunt5p_%s')%_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
        print('r160: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
if os.path.exists(os.path.join(PARTS,'r160_part_md5.json')):
    for _n,_h in sorted(json.load(open(os.path.join(PARTS,'r160_part_md5.json'))).items()):
        _o,_s=smkmodel.locate(O,_n); O.seek(_o); assert hashlib.md5(O.read(_s)).hexdigest()==_h, '%s is not the part the r160 edit was made from'%_n
        _p='taunt5p_%s'%_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
        print('r160: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
if os.path.exists(os.path.join(PARTS,'r160ult_md5.json')):
    _g=json.load(open(os.path.join(PARTS,'r160ult_md5.json')))
    for _kind in ('stock','part'):
        for _n,_h in sorted(_g[_kind].items()):
            _o,_s=smkmodel.locate(O,_n); O.seek(_o); _b=O.read(_s)
            assert hashlib.md5(_b if _kind=='stock' else _b+bytes(-len(_b)%32)).hexdigest()==_h, '%s is not the pack the r160 ultimate part was made from'%_n
            _p='ult5p_%s'%_n.lower(); _end=nxt; nxt=smkmodel.put(O,_n,part(_p),nxt)
            print('r160: %-18s %s (%d -> %d bytes)'%(_n,'appended' if nxt!=_end else 'in place',_s,len(part(_p))))
O.truncate(nxt)
O.close()
json.dump(ents,open(side,'w'))
print('wrote',out,'and',side)
