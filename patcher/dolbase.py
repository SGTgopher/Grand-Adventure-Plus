import hashlib
PATCHES=[(573559, '84', '8a'), (1532902, '0258', '0001'), (1533023, '3c', '01'), (1533047, '88', '44'), (1533059, '3c', '01'), (1533291, '1e', '01'), (1533295, '88', '44'), (1533371, 'b4', '01'), (1533395, '88', '44'), (1533407, '3c', '01'), (1533563, '78', '01'), (1533607, '1e', '01'), (1533611, '88', '44'), (1533695, '78', '01'), (1533739, '88', '44'), (1533751, '3c', '01'), (1533839, '3c', '01'), (1533843, '88', '44'), (1533972, '8001', '3800'), (1533975, '14', '00'), (1534011, '3c', '01'), (1534623, '88', '44'), (1534635, 'ff', '00'), (1534691, '88', '44'), (1534731, '88', '44'), (1534743, 'ff', '00'), (1807352, '48', '60'), (1807354, '01', '00')]
STOCK_MD5='477f359686148070da544f37ee999acd'
RESULT_MD5='4b283e0b89308629d0ffcd7d796044ad'
def apply(stock_bytes):
    if hashlib.md5(stock_bytes).hexdigest()!=STOCK_MD5: raise ValueError('not the expected stock EN main.dol')
    d=bytearray(stock_bytes)
    for off,old,new in PATCHES:
        o=bytes.fromhex(old); n=bytes.fromhex(new)
        assert bytes(d[off:off+len(o)])==o
        d[off:off+len(n)]=n
    assert hashlib.md5(bytes(d)).hexdigest()==RESULT_MD5
    return bytes(d)
