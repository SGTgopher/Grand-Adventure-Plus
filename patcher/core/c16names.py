import struct
from fsmlib import *
PACKS=[(0x1B77800,387072,{3:'n001',8:'n006',19:'n017'}),(0xE8E800,2521088,{9:'n001',14:'n006',25:'n017'})]
def patch(b,mapping,NP):
    fs=Fsm(b); c,_=member(b,fs,'C16.TPL'); t=tpl_parse(c); c=bytearray(c)
    for ti,tag in mapping.items():
        ts=t[ti]; im=NP[tag][0]
        assert ts['fmt']==8 and len(im)==ts['dlen'],(ti,len(im),ts['dlen'])
        c[ts['dp']:ts['dp']+len(im)]=im
    new=fsm_build(b,fs.dir,{'C16.TPL':zmember(c)})
    assert len(new)<=len(b),'patched pack grew (%d > %d)'%(len(new),len(b))
    new=new+bytes(len(b)-len(new))
    return new
