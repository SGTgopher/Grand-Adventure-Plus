import sys,struct
src,dst=sys.argv[1:3]
CODE24=sys.argv[3] if len(sys.argv)>3 else 'wpo'
CODE26='fxx'
assert len(CODE24)==3
CODE19=sys.argv[4] if len(sys.argv)>4 and sys.argv[4]!='-' else None
SIDE=sys.argv[5] if len(sys.argv)>5 else None
MODE6=sys.argv[6] if len(sys.argv)>6 else 'g68'
EXTRA=sys.argv[7] if len(sys.argv)>7 else ''
assert MODE6=='g68'
NROW=27
d=bytearray(open(src,'rb').read())
off=struct.unpack('>18I',d[0:72]);addr=struct.unpack('>18I',d[72:144]);sz=struct.unpack('>18I',d[144:216])
def fo(a,n=4):
    for i in range(18):
        if sz[i] and addr[i]<=a and a+n<=addr[i]+sz[i]: return off[i]+a-addr[i]
    sys.exit('address %x not in DOL'%a)
def rd(a,n): o=fo(a,n); return bytes(d[o:o+n])
def wr(a,b): o=fo(a,len(b)); d[o:o+len(b)]=b
def cw(i): return struct.pack('>I',i&0xFFFFFFFF)
def W(ws): return b''.join(cw(x) for x in ws)
def br(src,dst):
    dd=dst-src; assert -0x2000000<=dd<0x2000000,(hex(src),hex(dst)); return 0x48000000|(dd&0x03FFFFFC)
def bcc(src,dst,base): return base|((dst-src)&0xFFFC)
def I_addi(d_,a,i): return 0x38000000|(d_<<21)|(a<<16)|(i&0xFFFF)
def I_lis(d_,i): return 0x3c000000|(d_<<21)|(i&0xFFFF)
def I_addis(d_,a,i): return 0x3c000000|(d_<<21)|(a<<16)|(i&0xFFFF)
def I_ori(a,s,i): return 0x60000000|(s<<21)|(a<<16)|(i&0xFFFF)
def I_lwz(d_,off_,a): return 0x80000000|(d_<<21)|(a<<16)|(off_&0xFFFF)
def I_stw(s,off_,a): return 0x90000000|(s<<21)|(a<<16)|(off_&0xFFFF)
def I_cmpwi(a,i): return 0x2c000000|(a<<16)|(i&0xFFFF)
def I_bne(at,to): return 0x40820000|((to-at)&0xFFFC)
def I_beq(at,to): return 0x41820000|((to-at)&0xFFFC)
def I_blt(at,to): return 0x41800000|((to-at)&0xFFFC)
def I_b(at,to): return br(at,to)
def I_bl(at,to): return br(at,to)|1
def hi_lo(a): return ((a+0x8000)>>16)&0xFFFF, a&0xFFFF
BLR=0x4e800020
REG=[[0x80003de0,716,1],[0x800048e0,460,1],[0x80004ae0,204,1],[0x80004be0,1228,1],[0x800050e0,204,1],
     [0x800051e0,204,1],
     [0x800052e0,204,1],
     [0x802ef460,144,0],[0x802f0214,264,0],[0x8033bb8c,96,0],[0x80300df0,120,0]]
for a,n,z in REG:
    if z and rd(a,n)!=bytes(n): sys.exit('free space at %08X is not empty - wrong DOL?'%a)
def alloc_at(a,n):
    n=(n+3)&~3
    for f in REG:
        if f[0]==a and f[1]>=n: f[0]+=n; f[1]-=n; return a
    sys.exit('cannot reserve %x'%a)
def alloc(n):
    n=(n+3)&~3
    for f in sorted(REG,key=lambda f:f[1]):
        if f[1]>=n:
            a=f[0]; f[0]+=n; f[1]-=n; wr(a,bytes(n)); return a
    sys.exit('out of stub space (%d bytes wanted)'%n)
PATCH2=[]
def stub(site,orig,words_fn,n):
    """stub at `site`: words_fn(base) -> n instructions (the displaced instruction `orig` is part of them)"""
    a=alloc(4*n); w=words_fn(a); assert len(w)==n,(hex(site),len(w),n)
    wr(a,W(w)); PATCH2.append((site,orig,I_b(site,a))); return a
def repoint(lis_site,add_site,old,new):
    """re-point a lis/addi pair that formed address `old` to `new` (same registers)"""
    lw=struct.unpack('>I',rd(lis_site,4))[0]; aw=struct.unpack('>I',rd(add_site,4))[0]
    assert lw>>26==15 and (lw>>16)&31==0 and aw>>26==14 and (aw>>16)&31==(lw>>21)&31,(hex(lis_site),hex(lw),hex(aw))
    s16=lambda x:x-65536 if x&0x8000 else x
    assert ((lw&0xffff)<<16)+s16(aw&0xffff)==old,(hex(lis_site),hex(old))
    h,l=hi_lo(new)
    PATCH2.append((lis_site,lw,(lw&0xffff0000)|h)); PATCH2.append((add_site,aw,(aw&0xffff0000)|l))
if SIDE:
    import json,os
    sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
    import kijstub
    ents=[(n,o,z) for n,o,z in json.load(open(SIDE))]
    KC=0x800048e0
    kcode,ktable=kijstub.build(KC,0x80400000,ents,(CODE24,CODE26))
    assert len(kcode)<=460,len(kcode)
    alloc_at(KC,len(kcode)); wr(KC,kcode)
codes=rd(0x802ef490,96)
if CODE19: assert len(CODE19)==3 and codes[76:80]==b'wpo\0'; codes=codes[:76]+CODE19.encode()+b'\0'+codes[80:]
codes=codes+CODE24.encode()+b'\0'+b'fox\0'+CODE26.encode()+b'\0'
cost =rd(0x802ef460,48)+rd(0x802ef460+38,2)*3
t7   =rd(0x802f0214,168)+rd(0x802f0214+19*7,7)*3
words=rd(0x802f02bc,96)+rd(0x802f02bc+19*4,4)*3
jump =rd(0x8033bb8c,96)+rd(0x8033bb8c+19*4,4)*3
cgrp =rd(0x80300df0,120)+rd(0x80300df0+19*5,5)*3
HTAB =rd(0x803009d8,288)+bytes(36)
assert (len(codes),len(cost),len(t7),len(words),len(jump),len(cgrp),len(HTAB))==(NROW*4,NROW*2,NROW*7,NROW*4,NROW*4,NROW*5,NROW*12)
T={}
for nm,b in (('HT',HTAB),('t7',t7),('cgrp',cgrp),('codes',codes),('words',words),('jump',jump),('cost',cost)):
    T[nm]=alloc(len(b)); wr(T[nm],b)
repoint(0x80073784,0x8007378c,0x802ef490,T['codes'])
repoint(0x80073798,0x800737a0,0x802ef460,T['cost'])
repoint(0x800737b8,0x800737c0,0x802ef460,T['cost'])
repoint(0x8007364c,0x80073650,0x802f0214,T['t7'])
repoint(0x80073634,0x8007363c,0x802f02bc,T['words'])
repoint(0x800736e8,0x800736f0,0x8033bb8c,T['jump'])
for a,b in ((0x80095b0c,0x80095b18),(0x80098324,0x80098334),(0x800983ec,0x800983f8),(0x800984f8,0x80098504),(0x800985c4,0x800985d0),(0x8009867c,0x80098680)):
    repoint(a,b,0x80300df0,T['cgrp'])
for a,b in ((0x8008221c,0x80082224),(0x80082260,0x80082268),(0x800822a4,0x800822ac)):
    repoint(a,b,0x803009d8,T['HT'])
PATCH2.append((0x800736e0,0x28030017,0x2803001a))
stub(0x80076648,0x3b3e0044,lambda a:[I_lis(25,hi_lo(T['t7'])[0]),I_addi(25,25,hi_lo(T['t7'])[1]),
                                    I_lis(24,hi_lo(T['words'])[0]),I_addi(24,24,hi_lo(T['words'])[1]),I_b(a+16,0x80076650)],5)
BS=alloc(24); wr(BS,W([0x2c1b0000,0x40800008,0x3b600000,0x2c1b0080,br(BS+16,0x80198f98)]))
PATCH2.append((0x80198f94,0x2c1b0080,br(0x80198f94,BS)))
SB=0x803009d8
stubs=b''; sp=SB
def stub_r3(site,orig,rc):
    global stubs,sp
    w=[0x2c000018|(rc<<16),0x41800008,0x38000013|(rc<<21),orig,br(sp+16,site+4)]
    stubs+=W(w); PATCH2.append((site,orig,br(site,sp))); sp+=20
def stub_tmp(site,orig,K):
    global stubs,sp
    w=[0x2c1d0018,0x4080000c,orig,br(sp+12,site+4),0x38800013,0x1c840000|K,br(sp+24,site+4)]
    stubs+=W(w); PATCH2.append((site,orig,br(site,sp))); sp+=28
for site,orig,rc in ((0x80075abc,0x1c630034,3),(0x80075ae4,0x1c030034,3),(0x80075b04,0x1c630034,3),(0x80075b18,0x1c630034,3),
                     (0x80075b2c,0x1c630034,3),(0x80075b44,0x1c630034,3),(0x80075b64,0x1cc30034,3),(0x80075c04,0x1ca30034,3),(0x80075dbc,0x1c030034,3)):
    stub_r3(site,orig,rc)
stub_tmp(0x80075cb8,0x1c9d0034,52); stub_tmp(0x80075cd4,0x1c9d0048,72)
w=[0x2c040018,0x41800024,0x38000001,0x90030000,0x90030004,0x38000000,0x90030008,0x9003000c,0x90030010,BLR,0x9421ff20,br(sp+11*4,0x80193578)]
stubs+=W(w); PATCH2.append((0x80193574,0x9421ff20,br(0x80193574,sp))); sp+=4*len(w)
assert sp<=SB+288,hex(sp)
wr(SB,stubs)
def avail(site,cont):
    return stub(site,0x9421fff0,lambda a:[I_cmpwi(3,24),I_beq(a+4,a+16),I_cmpwi(3,26),I_bne(a+12,a+24),I_addi(3,0,1),BLR,0x9421fff0,I_b(a+28,cont)],8)
avail(0x80193908,0x8019390c)
CT=alloc(16); wr(CT,struct.pack('>IIII',24,0,0xFFFFFFFF,0))
CA=alloc(16); wr(CA,struct.pack('>iiii',48,-1,-1,-1)); CF=alloc(16); wr(CF,struct.pack('>iiii',49,51,-1,-1))
def f_sup(a):
    D=lambda ct,n:[0x38000000|n,0x90040000,I_lis(3,hi_lo(ct)[0]),I_addi(3,3,ct),BLR]
    w=[0x2c030018,0,0x2c030018,0,0x2c03001a,0]+D(CT+4,1)+D(CA,1)+D(CF,2)+[0x3ca0802f,0]
    iA=6+5; iF=iA+5; iO=iF+5
    w[1]=I_blt(a+4,a+4*iO); w[3]=I_beq(a+12,a+4*iA); w[5]=I_beq(a+20,a+4*iF); w[iO+1]=I_b(a+4*(iO+1),0x800737d0)
    return w
stub(0x800737cc,0x3ca0802f,f_sup,6+15+2)
for i,(c,t,f,old) in ((48,(b'ice\0',0,0,b'xpa\0')),(49,(b'han\0',2,0,b'xpb\0')),(51,(b'pol\0',1,0,b'zma\0'))):
    a=0x802ef508+12*i; assert rd(a,4)==old,hex(a); wr(a,c+struct.pack('>II',t,f))
SR=alloc(36); wr(SR,b'xpa\0'+struct.pack('>II',0,0)+b'xpb\0'+struct.pack('>II',1,0)+b'zma\0'+struct.pack('>II',0,0))
ST=alloc(64)
def _sr(a,k): return [I_lis(3,hi_lo(SR+12*k)[0]),I_addi(3,3,hi_lo(SR+12*k)[1]),BLR]
_w=[I_cmpwi(3,48),0,I_cmpwi(3,49),0,I_cmpwi(3,51),0,0]+_sr(0,0)+_sr(0,1)+_sr(0,2)
_w[1]=I_beq(ST+4,ST+4*7); _w[3]=I_beq(ST+12,ST+4*10); _w[5]=I_beq(ST+20,ST+4*13); _w[6]=I_b(ST+24,0x80073770)
wr(ST,W(_w)); PATCH2.append((0x80060d04,0x48012a6d,I_bl(0x80060d04,ST)))
stub(0x801bb978,0x807a0000,lambda a:[0x807a0000,I_cmpwi(3,49),I_beq(a+8,a+36),I_cmpwi(3,51),I_beq(a+16,a+36),I_bl(a+20,0x80193780),I_bl(a+24,0x80076f0c),I_b(a+28,0x801bb984),0x60000000,I_addi(3,0,1),I_b(a+40,0x801bb984)],11)
stub(0x801bb9b4,0x3bff0001,lambda a:[0x3bff0001,I_cmpwi(31,48),I_bne(a+8,a+16),0x3bff0001,I_cmpwi(31,51),bcc(a+20,a+28,0x41810000),I_b(a+24,0x801bb908),I_b(a+28,0x801bb9c0)],8)
A1=alloc(40)
wr(A1,W([0x2c130000,0x4082001c,0x2c1f0000,0x4082000c,0xc0020000|((-18132)&0xFFFF),br(A1+20,0x801bbd2c),0xc0020000|((-18128)&0xFFFF),br(A1+28,0x801bbd2c),0x7c17242e,br(A1+36,0x801bbd2c)]))
PATCH2.append((0x801bbd28,0x7c17242e,br(0x801bbd28,A1)))
A2=alloc(28)
wr(A2,W([0x2c130000,0x40820010,0xc003004c,0xec000828,br(A2+16,0x801bbd34),0xc003ff98,br(A2+24,0x801bbd34)]))
PATCH2.append((0x801bbd30,0xc003ff98,br(0x801bbd30,A2)))
A3=alloc(72)
w=[0x2c1d0000,0,br(0,0),0x2c1f0000,0,0xc0020000|((-18320)&0xFFFF),0,0xc0020000|((-18264)&0xFFFF),0xd0050048,
   0xc01c004c,0xc0620000|((-18196)&0xFFFF),0xec03002a,0xc0820000|((-18120)&0xFFFF),0xec04002a,0xd005004c,
   0xc0420000|((-18132)&0xFFFF),0xc0220000|((-18124)&0xFFFF),0]
w[1]=bcc(A3+4,A3+12,0x40810000); w[2]=br(A3+8,0x801bbe9c); w[4]=bcc(A3+16,A3+28,0x40820000); w[6]=br(A3+24,A3+32); w[17]=br(A3+68,0x801bbec0)
wr(A3,W(w)); PATCH2.append((0x801bbe98,0x4081005c,br(0x801bbe98,A3)))
FL=alloc(32); LF24,RDY24=FL,FL+16
BF=LF24-120
BR=RDY24-216
def crsite(site,reg):
    orig=0x2c000018|(reg<<16)
    stub(site,orig,lambda a:[I_cmpwi(reg,26),I_beq(a+4,a+16),I_cmpwi(reg,25),I_b(a+12,site+4),I_cmpwi(reg,27),I_b(a+20,site+4)],6)
for site,reg in ((0x801bd6f8,3),(0x801b4248,26),(0x801b5a28,4),(0x801b70f0,26),(0x801bd410,5),(0x801be43c,31),(0x801b307c,4)): crsite(site,reg)
PATCH2.append((0x801ba3c8,0x2c140018,0x2c14001b)); PATCH2.append((0x801c138c,0x2c1c0018,0x2c1c001b))
PATCH2.append((0x80318108+4*13,25,26)); PATCH2.append((0x80318108+4*20,26,25))
def hl(a): h,l=hi_lo(a); return h,l
stub(0x801ba294,0x7fbb0214,lambda a:[0x7fbb0214,I_cmpwi(28,24),I_blt(a+8,a+24),I_lis(29,BF>>16),I_ori(29,29,BF&0xFFFF),0x7fbd0214,I_b(a+24,0x801ba298)],7)
stub(0x801ba390,0x7c1ba82e,lambda a:[I_cmpwi(20,24),I_blt(a+4,a+24),I_lis(12,BF>>16),I_ori(12,12,BF&0xFFFF),0x7c0ca82e,I_b(a+20,0x801ba394),0x7c1ba82e,I_b(a+28,0x801ba394)],8)
stub(0x801ba3bc,0x7c1ba92e,lambda a:[I_cmpwi(20,24),I_blt(a+4,a+24),I_lis(12,BF>>16),I_ori(12,12,BF&0xFFFF),0x7c0ca92e,I_b(a+20,0x801ba3c0),0x7c1ba92e,I_b(a+28,0x801ba3c0)],8)
stub(0x801ba190,0x7c7e0214,lambda a:[0x7c7e0214,I_cmpwi(31,24),I_blt(a+8,a+24),I_lis(3,BR>>16),I_ori(3,3,BR&0xFFFF),0x7c630214,I_b(a+24,0x801ba194)],7)
stub(0x801b8018,0x7c650214,lambda a:[0x7c650214,I_cmpwi(22,24),I_blt(a+8,a+24),I_lis(3,BR>>16),I_ori(3,3,BR&0xFFFF),0x7c630214,I_b(a+24,0x801b801c)],7)
LFB=LF24-24
stub(0x801c1388,0x3bbd0004,lambda a:[0x3bbd0004,I_cmpwi(28,24),I_bne(a+8,a+20),I_lis(29,LFB>>16),I_ori(29,29,LFB&0xFFFF),I_b(a+20,0x801c138c)],6)
fh,fl=hl(FL)
def f_rs(a):
    w=[I_lis(12,fh),I_addi(0,0,0)]+[I_stw(0,fl+4*k,12) for k in range(8)]
    w+=[0x9421fff0,0x7c0802a6,0x90010014,I_addi(3,0,37),0,I_addi(3,0,39),0,0x80010014,0x7c0803a6,0x38210010,BLR]
    w[14]=I_bl(a+4*14,0x802cc228); w[16]=I_bl(a+4*16,0x802cc228)
    return w
RS=alloc(4*len(f_rs(0x80003de0))); wr(RS,W(f_rs(RS)))
for site,orig,cont in ((0x801c11f8,0x80010024,0x801c11fc),(0x801b99e4,0x807f00ec,0x801b99e8),(0x801c14b4,0x7fa3eb78,0x801c14b8)):
    stub(site,orig,lambda a,orig=orig,cont=cont:[I_bl(a,RS),orig,I_b(a+8,cont)],3)
a=alloc(36)
wr(a,W([0x38050056,I_cmpwi(5,24),I_bne(a+8,a+20),I_addi(0,0,216),BLR,I_cmpwi(5,26),0x4c820020,I_addi(0,0,217),BLR]))
for site in (0x801b2e5c,0x801b2fc8,0x801b74e8,0x801b8128): PATCH2.append((site,0x38050056,br(site,a)|1))
ES=alloc(72)
ws=[I_lwz(28,8,6),I_cmpwi(28,24),0x41800008,I_addi(28,0,19),
    I_lwz(27,12,6),I_cmpwi(27,24),0x41800008,I_addi(27,0,19),
    I_lwz(26,16,6),I_cmpwi(26,24),0x41800008,I_addi(26,0,19),
    I_lwz(25,20,6),I_cmpwi(25,24),0x41800008,I_addi(25,0,19),
    I_cmpwi(28,0)]
ws.append(br(ES+4*len(ws),0x80148640)); wr(ES,W(ws))
PATCH2.append((0x8014862c,0x83860008,br(0x8014862c,ES)))
PATCH2.append((0x8014985c,0x38000000,0x38000013)); PATCH2.append((0x8014987c,0x38000000,0x38000013))
ULT=alloc(8)
ROWS=alloc(24+16+16); kh,kl=hi_lo(ROWS)
nm24=(b'esoteric/'+CODE24.encode()).ljust(16,b'\0'); nm26=(b'esoteric/'+CODE26.encode()).ljust(16,b'\0')
wr(ROWS,struct.pack('>3I3I',ROWS+24,0,0,ROWS+40,0,0)+nm24+nm26)
uh,ul=hi_lo(ULT); assert ul<0x7ff8 or ul>=0x8000
stub(0x80149840,0x2c160018,lambda a:[I_lis(12,uh),I_stw(22,ul,12),I_stw(23,ul+4,12),0x2c160018,I_b(a+16,0x80149844)],5)
RW=alloc(4*13)
wr(RW,W([0x7ee02214,I_lis(12,uh),I_lwz(12,ul,12),I_cmpwi(12,24),I_bne(RW+16,RW+32),I_lis(23,kh),I_addi(23,23,kl),BLR,
         I_cmpwi(12,26),0x4c820020,I_lis(23,hi_lo(ROWS+12)[0]),I_addi(23,23,hi_lo(ROWS+12)[1]),BLR]))
for site in (0x801486dc,0x80148874): PATCH2.append((site,0x7ee02214,I_bl(site,RW)))
for a,o,n in ((0x80146054,0x2c040023,0x2c04003c),(0x80146058,0x40810008,0x4181ffe4),(0x8014605c,0x48000000,0x1c860034),
              (0x80146060,0x1c860034,0x3d040001),(0x80146064,0x390414fc,0x39087510),
              (0x801460f4,0x2c040087,0x2c0400ba),
              (0x80146124,0x3d040001,0x3d040002),(0x80146128,0x3908dbd0,0x39088ea0),
              (0x801461a4,0x2c040092,0x2c0400c8),(0x801461b4,0x3d040001,0x3d040002),(0x801461b8,0x39087510,0x3908c9b0),
              (0x801497dc,0x386c8ea0,0x386ced00),(0x801497ec,0x38848ea0,0x3884ed00),
              (0x80145d5c,0x388499fc,0x3884d428),
              (0x80145d64,0x3c7f0001,0x3c7f0002),(0x80145d6c,0x3863dbd0,0x38638ea0)):
    PATCH2.append((a,o,n))
KL=alloc(4*9)
wr(KL,W([0x7c05002e,I_lis(12,uh),I_lwz(12,ul,12),I_cmpwi(12,24),I_beq(KL+16,KL+28),I_cmpwi(12,26),0x4c820020,I_addi(0,0,6000),BLR]))
PATCH2.append((0x80149580,0x7c05002e,I_bl(0x80149580,KL)))
PATCH2.append((0x803482b0,9404,12800))
for _case,_cap,_cmp,_addi,_off in ((0x80145f70,8,0x2c040003,0x39040d5c,0x1ec20),(0x80145f90,8,0x2c040002,0x39040d74,0x1ec60)):
    _st=alloc(8); wr(_st,W([I_addi(8,8,_off-0x20000),I_b(_st+4,0x801461e8)]))
    PATCH2.append((_case+4,_cmp,I_cmpwi(4,_cap)))
    PATCH2.append((_case+0x14,_addi,I_addis(8,4,2)))
    PATCH2.append((_case+0x1c,struct.unpack('>I',rd(_case+0x1c,4))[0],I_b(_case+0x1c,_st)))
def f_line(a,wpo,kij,fox):
    s=lambda v:v-0x10000
    return [I_lwz(12,16,31),0x558c103a,I_addis(12,12,uh),I_lwz(12,ul,12),
            I_cmpwi(12,24),I_bne(a+20,a+32),I_addi(3,3,s(kij)),BLR,
            I_cmpwi(12,26),I_bne(a+36,a+48),I_addi(3,3,s(fox)),BLR,
            I_addi(3,3,s(wpo)),BLR]
for site,wpo,kij,fox in ((0x80142648,0x81d8,0x839c,0x839b),(0x80142680,0x8348,0x83b0,0x83af),(0x80142b9c,0x81ba,0x839a,0x8399)):
    assert struct.unpack('>I',rd(site,4))[0]==I_addi(3,3,wpo-0x10000)
    LS=alloc(4*14); wr(LS,W(f_line(LS,wpo,kij,fox))); PATCH2.append((site,I_addi(3,3,wpo-0x10000),I_bl(site,LS)))
ROWA=(71<<23)|0xc00
ROWF=(70<<23)|0xc60
for ent in (0x800ad3b4,0x800ad3c8,0x800ad3dc,0x800ad3f0,0x800ad41c,0x800ad438,0x800ad46c,0x800ad480,0x800ad494,0x800ad5c4,0x800ad8bc,0x800ad8d0):
    o=struct.unpack('>I',rd(ent,4))[0]
    if ent==0x800ad438:
        def f_vr(a):
            return [I_cmpwi(3,24),I_bne(a+4,a+20),I_lis(3,ROWA>>16),I_ori(3,3,ROWA&0xFFFF),BLR,
                    I_cmpwi(3,26),I_bne(a+24,a+40),I_lis(3,ROWF>>16),I_ori(3,3,ROWF&0xFFFF),BLR,o,I_b(a+44,ent+4)]
        stub(ent,o,f_vr,12); continue
    stub(ent,o,lambda a,o=o,ent=ent:[I_cmpwi(3,24),0x41800008,I_addi(3,0,19),o,I_b(a+16,ent+4)],5)
for site in (0x80095b34,0x80098348,0x80098414,0x80098510,0x800985dc,0x800363fc,0x80036420):
    o=struct.unpack('>I',rd(site,4))[0]; assert o>>26==7 and (o&0xffff)==720
    rD,rA=(o>>21)&31,(o>>16)&31
    if rD==rA: stub(site,o,lambda a,o=o,rA=rA,site=site:[I_cmpwi(rA,24),I_blt(a+4,a+12),I_addi(rA,0,19),o,I_b(a+16,site+4)],5)
    else:      stub(site,o,lambda a,o=o,rA=rA,rD=rD,site=site:[o,I_cmpwi(rA,24),I_blt(a+8,a+16),I_addi(rD,0,19*720),I_b(a+16,site+4)],5)
LOG=(EXTRA=='log')
for ent in (0x80232fc0,0x802326e0,0x80232710):
    o=struct.unpack('>I',rd(ent,4))[0]
    do_log=LOG and ent==0x80232fc0
    def f_se(a,o=o,ent=ent,do_log=do_log):
        w=[]
        if do_log:
            fmt=alloc(20); wr(fmt,b'SE %x %x %x %x %x\n\0'.ljust(20,b'\0')); fh_,fl_=hi_lo(fmt)
            w+=[0x9421ff70,0x7c0802a6,0x90010094,0xbc610010,0x7c000026,0x9001000c,0x7c641b78,0x80a10094,0x81210090,0x80c90004,0x81290000,0x80e90004,0x7f88e378,I_lis(3,fh_),I_addi(3,3,fl_),0x4cc63182,None,0x8001000c,0x7c0ff120,0xb8610010,0x80010094,0x7c0803a6,0x38210090]
            pos=a+4*w.index(None); w[w.index(None)]=I_bl(pos,0x801f7a10)
        w+=[0x5460cdfe,I_cmpwi(0,39),0x40820008,I_addi(3,3,32*128),I_cmpwi(0,38),0x40820008,I_addi(3,3,32*128),o]
        w.append(br(a+4*len(w),ent+4)); return w
    n=9+(23 if do_log else 0)
    stub(ent,o,f_se,n)
def mklog(ent,tag):
    o=struct.unpack('>I',rd(ent,4))[0]
    fmt=alloc(24); wr(fmt,(tag+b' %x %x %x %x %x\n\0').ljust(24,b'\0')); fh_,fl_=hi_lo(fmt)
    def f(a):
        w=[0x9421ff70,0x7c0802a6,0x90010094,0xbc610010,0x7c000026,0x9001000c,0x7c641b78,0x80a10014,0x80c10018,0x80e1001c,0x81010094,I_lis(3,fh_),I_addi(3,3,fl_),0x4cc63182,None,
           0x8001000c,0x7c0ff120,0xb8610010,0x80010094,0x7c0803a6,0x38210090,o]
        w[w.index(None)]=I_bl(a+4*w.index(None),0x801f7a10); w.append(br(a+4*len(w),ent+4)); return w
    stub(ent,o,f,23)
def mklog_s(ent,tag):
    o=struct.unpack('>I',rd(ent,4))[0]
    fmt=alloc(16); wr(fmt,(tag+b' %s\n\0').ljust(16,b'\0')); fh_,fl_=hi_lo(fmt)
    def f(a):
        w=[0x9421ff70,0x7c0802a6,0x90010094,0xbc610010,0x7c000026,0x9001000c,0x7c641b78,I_lis(3,fh_),I_addi(3,3,fl_),0x4cc63182,None,
           0x8001000c,0x7c0ff120,0xb8610010,0x80010094,0x7c0803a6,0x38210090,o]
        w[w.index(None)]=I_bl(a+4*w.index(None),0x801f7a10); w.append(br(a+4*len(w),ent+4)); return w
    stub(ent,o,f,19)
if EXTRA:
    for _a,_n in ((0x800037e0,204),(0x800038e0,204)):
        if rd(_a,_n)!=bytes(_n): sys.exit('extra diag space at %08X is not empty - wrong DOL?'%_a)
        REG.append([_a,_n,1])
if EXTRA=='reglog': mklog(0x80245eac,b'REG')
if EXTRA=='playlog': mklog(0x8023b1fc,b'PLAY')
if EXTRA=='filelog': mklog_s(0x80252dd4,b'OPEN')
def rename(old,new):
    global d
    assert len(old)==len(new); n=d.count(old)
    if n==0: sys.exit('string %r not found'%old)
    d=bytearray(bytes(d).replace(old,new)); print('renamed %r -> %r (%d places)'%(old,new,n))
P=list(PATCH2)
if SIDE:
    P.append((0x80252f98,0x38600000,br(0x80252f98,KC)))
    names={n for n,_,_ in ents}
    if 'char_sel_mai2.pac' in names: rename(b'char_sel_main.pac',b'char_sel_mai2.pac')
    if 'char_sel_suppor2.pac' in names: rename(b'char_sel_support.pac',b'char_sel_suppor2.pac')
    if 'char_sel_cos_dx2.pac' in names: rename(b'char_sel_cos_def.pac',b'char_sel_cos_dx2.pac')
if struct.unpack('>I',rd(0x800842d0,4))[0]==0x48019E55: P.append((0x800842d0,0x48019E55,0x60000000)); print('r113: freeze-shatter stage particle call nopped')
else: print('WARNING: freeze splash patch skipped (unexpected bytes at 800842d0)')
seen=set()
for a,e,n in P:
    assert a not in seen,hex(a); seen.add(a)
    cur=struct.unpack('>I',rd(a,4))[0]
    if cur!=e: sys.exit('MISMATCH at %08X: file has %08X, expected %08X (wrong DOL?)'%(a,cur,e))
    wr(a,struct.pack('>I',n))
print('%d patches; free space left: %s'%(len(P),', '.join('%08X+%d'%(f[0],f[1]) for f in REG if f[1])))
import foxyobj; d=foxyobj.apply(d,__import__('os').environ.get('GA_JP_DOL',r'GB_JP\sys\main.dol'))
import stagesel; d,KT=stagesel.apply(d,ktable if SIDE else b'')
if SIDE:
    kcode2,_=kijstub.build(KC,KT,ents,(CODE24,CODE26)); assert len(kcode2)==len(kcode); wr(KC,kcode2)
    print('side table: %d files at %08X'%(len(ents),KT))
import widescreen; d=widescreen.apply(d)
import jpstages; d=jpstages.apply(d)
import savefix; d=savefix.apply(d)
open(dst,'wb').write(d); print('wrote',dst)
