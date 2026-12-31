import struct
LOOKUP=0x80252dd4; EXIT=0x80252f9c
def hsh(name):
    h=0
    for c in name.encode(): h=(h*31+c)&0xFFFFFFFF
    return h
def build(code_addr,table_addr,entries,codes=('kjx','fxx')):
    if isinstance(codes,str): codes=(codes,)
    assert all(len(c)==3 for c in codes)
    L={}; out=[]
    def lab(n): L[n]=len(out)
    def i(*a): out.append(a)
    def addi(d,a,imm): return (14<<26)|(d<<21)|(a<<16)|(imm&0xFFFF)
    def addis(d,a,imm): return (15<<26)|(d<<21)|(a<<16)|(imm&0xFFFF)
    def ori(a,s,imm): return (24<<26)|(s<<21)|(a<<16)|(imm&0xFFFF)
    def lbz(d,off,a): return (34<<26)|(d<<21)|(a<<16)|(off&0xFFFF)
    def stb(s,off,a): return (38<<26)|(s<<21)|(a<<16)|(off&0xFFFF)
    def lwz(d,off,a): return (32<<26)|(d<<21)|(a<<16)|(off&0xFFFF)
    def stw(s,off,a): return (36<<26)|(s<<21)|(a<<16)|(off&0xFFFF)
    def cmpwi(a,imm): return (11<<26)|(a<<16)|(imm&0xFFFF)
    def cmplw(a,b): return 0x7C000040|(a<<16)|(b<<11)
    def mulli(d,a,imm): return (7<<26)|(d<<21)|(a<<16)|(imm&0xFFFF)
    def add(d,a,b): return 0x7C000214|(d<<21)|(a<<16)|(b<<11)
    def mr(a,s): return 0x7C000378|(s<<21)|(a<<16)|(s<<11)
    i('w',addi(7,1,8)); i('w',addi(5,0,0))
    lab('L1'); i('w',lbz(0,0,7)); i('w',cmpwi(0,0)); i('bc',12,2,'L3')
    i('w',addi(7,7,1)); i('w',cmpwi(0,0x2f)); i('bc',4,2,'L2')
    i('w',addi(5,0,0)); i('b','L1')
    lab('L2'); i('w',mulli(5,5,31)); i('w',add(5,5,0)); i('b','L1')
    lab('L3'); i('w',addis(6,0,table_addr>>16)); i('w',ori(6,6,table_addr&0xFFFF))
    lab('L4'); i('w',lwz(0,0,6)); i('w',cmpwi(0,0)); i('bc',12,2,'L6')
    i('w',cmplw(0,5)); i('bc',4,2,'L5')
    i('w',lwz(7,4,6)); i('w',stw(7,0,28)); i('w',lwz(7,8,6)); i('w',stw(7,0,29))
    i('w',lwz(4,-28620,13))
    lab('NL'); i('w',cmpwi(4,0)); i('bc',12,2,'NF')
    i('w',lwz(0,84,4)); i('w',cmpwi(0,0)); i('bc',12,2,'NG')
    i('w',lwz(4,4,4)); i('b','NL')
    lab('NG'); i('w',addi(4,4,8)); i('w',mr(8,27))
    lab('L7'); i('w',lbz(0,0,4)); i('w',stb(0,0,8)); i('w',addi(4,4,1)); i('w',addi(8,8,1)); i('w',cmpwi(0,0)); i('bc',4,2,'L7')
    i('w',addi(3,0,1)); i('b','EXIT')
    lab('L5'); i('w',addi(6,6,12)); i('b','L4')
    lab('L6'); i('w',addi(4,1,8))
    lab('L8'); i('w',lbz(0,0,4)); i('w',cmpwi(0,0)); i('bc',12,2,'NF')
    for k,code in enumerate(codes):
        nx='L9' if k==len(codes)-1 else 'C%d'%(k+1)
        if k: lab('C%d'%k); i('w',lbz(0,0,4))
        i('w',cmpwi(0,ord(code[0]))); i('bc',4,2,nx)
        i('w',lbz(0,1,4)); i('w',cmpwi(0,ord(code[1]))); i('bc',4,2,nx)
        i('w',lbz(0,2,4)); i('w',cmpwi(0,ord(code[2]))); i('bc',4,2,nx)
        if k!=len(codes)-1: i('b','RP')
    lab('RP')
    i('w',addi(0,0,0x77)); i('w',stb(0,0,4)); i('w',addi(0,0,0x70)); i('w',stb(0,1,4)); i('w',addi(0,0,0x6f)); i('w',stb(0,2,4))
    i('w',addi(3,1,8)); i('w',mr(4,27)); i('w',mr(5,28)); i('w',mr(6,29)); i('bl',LOOKUP); i('b','EXIT')
    lab('L9'); i('w',addi(4,4,1)); i('b','L8')
    lab('NF'); i('w',addi(3,0,0)); i('b','EXIT')
    words=[]
    for k,ins in enumerate(out):
        pc=code_addr+4*k
        if ins[0]=='w': words.append(ins[1])
        elif ins[0]=='b':
            t=EXIT if ins[1]=='EXIT' else code_addr+4*L[ins[1]]
            words.append((18<<26)|((t-pc)&0x03FFFFFC))
        elif ins[0]=='bl':
            words.append((18<<26)|((ins[1]-pc)&0x03FFFFFC)|1)
        elif ins[0]=='bc':
            t=code_addr+4*L[ins[3]]; words.append((16<<26)|(ins[1]<<21)|(ins[2]<<16)|((t-pc)&0xFFFC))
    code=b''.join(struct.pack('>I',w) for w in words)
    hs=[hsh(n) for n,_,_ in entries]
    assert len(set(hs))==len(hs) and 0 not in hs
    table=b''.join(struct.pack('>III',hsh(n),o,s) for n,o,s in entries)+bytes(12)
    return code,table
if __name__=='__main__':
    c,t=build(0x800048e0,0x80004ae0,[('char_sel_kij.pac',0x1a000000,89183)])
    print(len(c),len(t))
