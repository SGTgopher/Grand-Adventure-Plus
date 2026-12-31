"""add_picture.py picture.ipa picture.bin[.gz] OUT.ipa   puts a recorded picture into the app.  The result holds game data: only for your own phone."""
import gzip, sys, zipfile
app, pic, out = sys.argv[1:4]
data = (gzip.open if pic.endswith('.gz') else open)(pic, 'rb').read()
if data[:6] != b'GAPIC1': sys.exit('that is not a recorded picture')
with zipfile.ZipFile(app) as a, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as o:
    name = next(n for n in a.namelist() if n.endswith('.app/Info.plist'))
    for i in a.infolist():
        if not i.filename.endswith('/picture.bin'): o.writestr(i, a.read(i), zipfile.ZIP_DEFLATED)       # keeps what may be run
    o.writestr(name.replace('Info.plist', 'picture.bin'), data)
print(out, 'is ready')
