#!/bin/bash
# Makes picture.ipa, unsigned and without a recorded picture (add_picture.py puts that in on the PC).  On a Mac with Xcode (not only the Command Line Tools):
#   bash ios/build.sh /path/to/MoltenVK        (the unpacked MoltenVK-ios.tar of github.com/KhronosGroup/MoltenVK/releases)
cd "$(dirname "$0")/.." || exit 1                # the sources; ios/ lies in them
SDK=$(xcrun --sdk iphoneos --show-sdk-path) || { echo "STOPPED: no iPhone SDK: install Xcode, open it once, then: sudo xcode-select -s /Applications/Xcode.app"; exit 1; }
LIB=$(find "$1" -name libMoltenVK.a -path '*ios-arm64/*' | head -1)
[ -f "$LIB" ] || { echo "STOPPED: no libMoltenVK.a for the iPhone under '$1'"; exit 1; }
B=ios/build; rm -rf $B; mkdir -p "$B/Payload/Picture.app"
CC="xcrun --sdk iphoneos clang -arch arm64 -miphoneos-version-min=16.0 -isysroot $SDK"
F="-DPLAT -DVULKAN -O2 -g0 -fbracket-depth=4096 -fno-strict-aliasing -w -Wno-error=implicit-function-declaration -Wno-error=int-conversion -Wno-error=incompatible-function-pointer-types -I. -Iios -Imac"
one() { $CC $F $2 -c $1 -o $B/$(basename $1).o || { echo "STOPPED: $1 does not compile"; exit 1; }; }
one ios/picture.c "-O3 -ffast-math" && one card_vulkan.c && one ios/gl_none.c && one mac/plat_posix.c && one ios/main.m "-fobjc-arc" || exit 1
$CC $B/*.o "$LIB" -o $B/Payload/Picture.app/picture -lc++ -framework UIKit -framework Foundation -framework QuartzCore -framework Metal -framework IOSurface -framework CoreGraphics || { echo "STOPPED: linking failed"; exit 1; }
cp ios/Info.plist $B/Payload/Picture.app/
codesign --force -s - $B/Payload/Picture.app     # a stand-in: Sideloadly signs it for your phone
(cd $B && zip -qr ../picture.ipa Payload) && echo "Done: ios/picture.ipa"
