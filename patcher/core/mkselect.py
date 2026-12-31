import struct,zlib,os
from fsmlib import *
def tex19(raw,idx=19):
    t=tpl_parse(raw)[idx]; img,pal=tpl_tex_data(raw,t); return t,img,pal
def load_fxx(path):
    """parts/fxx_tex.bin (made by mk_foxy_art.py): {tag: (img, pal)} for icon (40x47 C8), strp (80x26 C8), name (80x51 C4, 16 colours), pic (256x372 C8)"""
    b=open(path,'rb').read(); p=0; out={}
    while p<len(b):
        tag=b[p:p+4].decode().strip(); n,m=struct.unpack('>II',b[p+4:p+12]); p+=12
        out[tag]=(b[p:p+n],b[p+n:p+n+m]); p+=n+m
    return out
def build_csm(S,K,FX,SA=None,NP=None):
    fs=Fsm(S); fk=Fsm(K)
    ic_s,_=member(S,fs,'CHAR_SEL.TPL'); ic_k,_=member(K,fk,'CHAR_SEL.TPL')
    nm_k,_=member(K,fk,'C16.TPL'); nm_s,_=member(S,fs,'C16.TPL')
    to_s,_=member(S,fs,'TOUR_ICON.TPL'); to_k,_=member(K,fk,'TOUR_ICON.TPL')
    ic=bytearray(ic_s); tk,img,pal=tex19(ic_k)
    for ti,(im,pa) in ((25,(img,pal)),(27,FX['icon'])):
        ts=tpl_parse(ic_s)[ti]
        assert (ts['w'],ts['h'],ts['fmt'],ts['n'])==(tk['w'],tk['h'],tk['fmt'],tk['n'])==(40,47,9,256) and len(im)==len(img) and len(pa)==len(pal)
        ic[ts['dp']:ts['dp']+len(im)]=im; ic[ts['pd']:ts['pd']+len(pa)]=pa
    tss=tpl_parse(ic_s); src={26:tss[25],28:tss[26]}
    for ti,ts0 in src.items():
        im0,pa0=tpl_tex_data(ic_s,ts0); ts=tss[ti]
        assert len(im0)==ts['dlen'] and len(pa0)==ts['n']*2
        ic[ts['dp']:ts['dp']+len(im0)]=im0; ic[ts['pd']:ts['pd']+len(pa0)]=pa0
    ta,ia,pa_=tex19(to_k); tb,ib,pb=tex19(nm_k)
    _kn=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'parts','kjx_name.bin'),'rb').read(); _n,_m=struct.unpack('>II',_kn[:8]); ib,pb=_kn[8:8+_n],_kn[8+_n:8+_n+_m]
    tse=tpl_parse(nm_s)[19]; assert (tse['w'],tse['h'],tse['fmt'],tse['n'])==(80,51,8,16)==(tb['w'],tb['h'],tb['fmt'],tb['n'])
    to=tpl_append(to_s,[(ta['imghdr'],ta['palhdr'],ia,pa_),(ta['imghdr'],ta['palhdr'],ia,pa_),(ta['imghdr'],ta['palhdr'],FX['strp'][0],FX['strp'][1]),
                        (tb['imghdr'],tb['palhdr'],ib,pb),(tb['imghdr'],tb['palhdr'],FX['name'][0],FX['name'][1])])
    st={'CHAR_SEL.TPL':zmember(ic),'TOUR_ICON.TPL':zmember(to)}
    if SA or NP:
        c16=bytearray(nm_s); tt=tpl_parse(nm_s)
        for ti,tag in ((95,'l95'),(96,'l96'),(98,'l98')) if SA else ():
            ts=tt[ti]; im,pa=SA[tag]; assert (ts['fmt'],ts['n'])==(8,16) and len(im)==ts['dlen'] and len(pa)==32,(ti,len(im),ts['dlen'])
            c16[ts['dp']:ts['dp']+len(im)]=im; c16[ts['pd']:ts['pd']+len(pa)]=pa
        for ti,tag in ((6,'n006'),(1,'n001'),(17,'n017'),(82,'n082'),(92,'n092')) if NP else ():
            ts=tt[ti]; im=NP[tag][0]; assert ts['fmt']==8 and len(im)==ts['dlen'],(ti,len(im),ts['dlen'])
            c16[ts['dp']:ts['dp']+len(im)]=im
        for tag in sorted(t for t in (NP or {}) if len(t)==4 and t[0]=='l' and t[1:].isdigit()):
            ts=tt[int(tag[1:])]; im=NP[tag][0]; assert ts['fmt']==8 and len(im)==ts['dlen'],(tag,len(im),ts['dlen'])
            c16[ts['dp']:ts['dp']+len(im)]=im
        st['C16.TPL']=zmember(c16)
    return fsm_build(S,Fsm(S).dir,st)
def build_cos(S,K,FX):
    fs=Fsm(S); fk=Fsm(K)
    cs,_=member(S,fs,'CHAR_SEL_COS_DEF.TPL'); ck,_=member(K,fk,'CHAR_SEL_COS_DEF.TPL')
    t,img,pal=tex19(ck)
    assert len(FX['pic'][0])==len(img) and len(FX['pic'][1])==len(pal)
    new=tpl_append(cs,[(t['imghdr'],t['palhdr'],img,pal),(t['imghdr'],t['palhdr'],img,pal),(t['imghdr'],t['palhdr'],FX['pic'][0],FX['pic'][1])])
    return fsm_build(S,fs.dir,{'CHAR_SEL_COS_DEF.TPL':zmember(new)})
def fix_pac_id(P,newid):
    f=Fsm(P); d=bytearray(f.dir); rec=f.records(); assert len(rec)==1
    i=rec[0][1]; assert struct.unpack('<II',d[i+12:i+20])==(0x21,19)
    struct.pack_into('<I',d,i+16,newid)
    return fsm_build(P,bytes(d),{})

def build_sup(P,SA):
    """CHAR_SEL_SUPPORT pack with SUPPORT.TPL textures 51..53 appended (160x122 C8 busts of the three summon NPCs: support ids 51 ice/bicycle, 52 pol/Porche, 53 han/Hamburg)"""
    f=Fsm(P); raw,_=member(P,f,'SUPPORT.TPL'); t=tpl_parse(raw); assert len(t)==51 and (t[0]['w'],t[0]['h'],t[0]['fmt'],t[0]['n'])==(160,122,9,256)
    new=[(t[0]['imghdr'],t[0]['palhdr'],SA[k][0],SA[k][1]) for k in ('p53','p51','p52')]
    assert all(len(a[2])==t[0]['dlen'] and len(a[3])==512 for a in new)
    raw=bytearray(raw)
    for ti,k in ((48,'p48'),(49,'p49')):
        ts=t[ti]; im,pa=SA[k]; assert len(im)==ts['dlen'] and len(pa)==512
        raw[ts['dp']:ts['dp']+len(im)]=im; raw[ts['pd']:ts['pd']+512]=pa
    return fsm_build(P,f.dir,{'SUPPORT.TPL':zmember(tpl_append(bytes(raw),new))})
