import sys,struct,re
en_p,jp_p,out_p=sys.argv[1:4]
AL=0x800
def al(x): return (x+AL-1)//AL*AL
def toc(f):
    f.seek(0); h=f.read(8); assert h[:4]==b'AFS\0'; n=struct.unpack('<I',h[4:])[0]
    t=f.read(8*n+8); ents=[struct.unpack('<II',t[8*i:8*i+8]) for i in range(n)]; nt=struct.unpack('<II',t[8*n:8*n+8])
    f.seek(nt[0]); names=f.read(nt[1]); assert len(names)==48*n,(len(names),n)
    return n,ents,nt,names
EN=open(en_p,'rb'); JP=open(jp_p,'rb')
n,ents,nt,names=toc(EN); jn,jents,jnt,jnames=toc(JP)
assert n==878,('EN archive must be the stock oga_bgm.afs (878 files)',n)
assert jn==1528,('JP archive must be the Grand Battle oga_bgm.afs (1528 files)',jn)
first=ents[0][0]
pos=first
for i,(o,s) in enumerate(ents):
    assert o==pos,('stock archive is not contiguous at file',i,hex(o),hex(pos)); pos=al(o+s)
end_data=pos
print('stock: %d files, first file %#x, data ends %#x, name table at %#x'%(n,first,end_data,nt[0]))
assert nt[0]>=end_data
def jname(i): return jnames[48*i:48*i+32].split(b'\0')[0].decode('latin1')
sel=[i for i in range(jn) if re.search('kij|fox',jname(i),re.I)]
assert len(sel)==97,('expected 97 Aokiji/Foxy files in the JP archive, found',len(sel))
for k,v in {'be_fox_1':0x36e,'be_fox_2':0x36f,'be_fox_3':0x370,'be_fox_4':0x371,'be_kij_1':0x372,'be_kij_4':0x375,'bs_fox_1':0x376,'bs_kij_1':0x377,'bs_kij_4':0x37a,'bt_fox_1':0x37b,'bt_fox_2':0x37c,'bt_kij_1':0x37d,'bt_kij_3':0x37f,
            'fw_fox_1':0x398,'rt_fox_1':0x39d,'rt_kij_1':0x39e,'tw_fox_1':0x3a1,'tw_fox_2':0x3a2,'tw_kij_1':0x3a3,'we_fox_1':0x3a5,'we_fox_2':0x3a6,'we_kij_1':0x3a7,'we_kij_4':0x3aa,'ws_fox_1':0x3ab,'ws_kij_1':0x3ac,'ws_kij_3':0x3ae}.items():
    stems=[j for j,i in enumerate(sel) if jname(i).rsplit('.',1)[0].lower()==k]
    assert stems and n+stems[0]==v,('JP name %s should become EN file %#x'%(k,v),stems)
print('JP selection matches the ids used by addkij.py (%d files, EN numbers %d..%d)'%(len(sel),n,n+len(sel)-1))
nn=n+len(sel); hdr_end=8+8*nn+8
assert hdr_end<=first,('table does not fit before the first file',hex(hdr_end),hex(first))
newents=list(ents); pos=end_data; newdata=[]
for i in sel:
    o,s=jents[i]; JP.seek(o); d=JP.read(s); assert len(d)==s
    newents.append((pos,s)); newdata.append(d); pos=al(pos+s)
nt_off=pos
nname=names+b''.join(jnames[48*i:48*i+48] for i in sel)
assert len(nname)==48*nn
with open(out_p,'wb') as O:
    O.write(b'AFS\0'+struct.pack('<I',nn)+b''.join(struct.pack('<II',o,s) for o,s in newents)+struct.pack('<II',nt_off,len(nname)))
    O.write(bytes(first-O.tell()))
    EN.seek(first); rem=end_data-first
    while rem:
        b=EN.read(min(rem,1<<24)); assert b; O.write(b); rem-=len(b)
    for (o,s),d in zip(newents[n:],newdata):
        assert O.tell()==o; O.write(d); O.write(bytes(al(o+s)-(o+s)))
    assert O.tell()==nt_off
    O.write(nname); O.write(bytes(al(len(nname))-len(nname)))
    print('wrote %s: %d files, %d bytes (name table at %#x)'%(out_p,nn,O.tell(),nt_off))
    print('(the test session\'s archive was 365,451,264 bytes with the name table at 0x15c7a000)')
