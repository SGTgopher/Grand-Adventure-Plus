"""make_folder.py FOLDER: the sources of the iPhone picture test, and nothing of the game: no translated code, no pictures.  Build it on a Mac: ios/build.sh"""
import os, shutil, sys
L = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); out = sys.argv[1]
if os.path.isdir(out) and os.listdir(out) and not os.path.exists(os.path.join(out, 'ios', 'picture.c')): sys.exit(out + ' holds something else')
def put(name, text): p = os.path.join(out, name); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8', newline='\n').write(text)
for f in ('gpu.c card_vulkan.c card_posix.h card_vk.h card_spirv.h card.h ppc.h devices.h input.h player_gl.h plat.h interp.h mesh.h special.h texpack.h diffs.h xxh64.h '
          'mac/plat_posix.c mac/plat_posix.h ios/picture.c ios/picture.h ios/gl_none.c ios/main.m ios/Info.plist ios/build.sh ios/add_picture.py').split():
    put(f, open(os.path.join(L, f), encoding='utf-8').read())
put('out/funcs.h', '/* in the game this names the translated functions; the picture test has none */\n#include "../ppc.h"\n')
print(sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs) // 1024, 'KB in', out)
