# Third-party notices

The program code of Grand Adventure+ is under the GNU General Public License, version 3 ([LICENSE](LICENSE)). The parts below come from others or follow their work, and keep their own licenses.

## In the source code

| Part | Where | License |
|---|---|---|
| Vulkan headers, shortened. Copyright 2015-2026 The Khronos Group Inc. | `card_vk.h` | Apache-2.0 or MIT; used here under [MIT](licenses/Vulkan-Headers-MIT.txt) |
| XXH64 hash, after the algorithm by Yann Collet | `xxh64.h` | xxHash is [BSD 2-Clause](licenses/xxHash-BSD-2-Clause.txt) |
| Sound data layouts, after the [MusyX decompilation](https://github.com/AxioDL/musyx) | `audio.c` | CC0 1.0 |
| Names of library functions, in part from the signature database of the [Dolphin Emulator](https://github.com/dolphin-emu/dolphin) | `symbols.txt` | Dolphin is GPL-2.0-or-later |

## In the release zip only

| Part | Where | License |
|---|---|---|
| GCC 16.2.0 and GNU Binutils 2.47, from [WinLibs](https://winlibs.com) | `mingw64` | GPL-3.0; the runtime parts with the [GCC Runtime Library Exception 3.1](licenses/GCC-Runtime-Library-Exception.txt) |
| MinGW-w64 14.0.0 headers, libraries and winpthreads | `mingw64` | [ZPL 2.1 and others](licenses/MinGW-w64-COPYING.txt), [runtime](licenses/MinGW-w64-runtime.txt), [winpthreads](licenses/winpthreads-COPYING.txt) |
| GMP, MPFR, MPC | `mingw64` | [LGPL-3.0](licenses/LGPL-3.0.txt) or later |
| libiconv, gettext (libintl) | `mingw64` | [LGPL-2.1](licenses/LGPL-2.1.txt) or later |
| isl | `mingw64` | [MIT](licenses/isl-MIT.txt) |
| zstd | `mingw64` | [BSD 3-Clause](licenses/zstd-BSD-3-Clause.txt) |
| zlib | `mingw64` | [zlib license](licenses/zlib-LICENSE.txt) |
| Python 3.14 | inside `Grand Adventure+.exe` | [Python license and notices](licenses/Python-LICENSE.txt) |
| OpenSSL 3 | inside `Grand Adventure+.exe` | [Apache-2.0](licenses/OpenSSL-Apache-2.0.txt) |
| Tcl/Tk 9, with LibTomMath (public domain) | inside `Grand Adventure+.exe` | [Tcl/Tk license](licenses/Tcl-Tk-license.txt) |
| zlib | inside `Grand Adventure+.exe` | [zlib license](licenses/zlib-LICENSE.txt) |
| PyInstaller 6 start-up code | inside `Grand Adventure+.exe` | GPL-2.0-or-later with an exception for programs made with it |
| Python, OpenSSL, Tcl/Tk, zlib and PyInstaller, as above | inside `GA_Patcher.exe` | as above |
| libdeflate, with its Python module `deflate` | inside `GA_Patcher.exe` | [MIT](licenses/libdeflate-MIT.txt) |
| NumPy, with OpenBLAS and the libraries it names | inside `GA_Patcher.exe` | [BSD 3-Clause and others](licenses/NumPy-LICENSE.txt) |

Where to get the compiler's source code, and which versions were used, is in `mingw64/NOTICE.txt`.

## Not free software

- **Artwork and icons:** `gui_art.py`, `GA_Game.ico`, `GA_Plus.ico`, `mac/GA_Game.icns`. They show or are based on One Piece artwork, which belongs to its owners.
- **The mod's content:** the difference files of the patcher (`recipes`, `textures`, `.delta`, `.json`). They hold changes to the game and are of no use without your own discs.
- **Anime Colors:** `textures/anime_colors.bin` and `anime.bin`, differences to the game's textures, based on the texture mod by Remote_Performer2021 and shared here with their permission. That permission is for this project; ask them before using the file elsewhere. See `textures/CREDITS.txt`.
