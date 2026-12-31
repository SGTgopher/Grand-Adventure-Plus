# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['patcher_gui.py'],
    pathex=[],
    binaries=[('zlib1.dll', '.')],
    datas=[('core', 'core'), ('kij10_art.delta', '.'), ('recipes', 'recipes'), ('textures', 'textures')],
    hiddenimports=['partsbuild', 'discname', 'gui_art', 'gui_icon', 'recipe', 'zcodecs', 'deflate', 'pdelta', 'voiceboost', 'bankalign', 'savecvt', 'collections', 'concurrent.futures', 'ctypes', 'gc', 'hashlib', 'io', 'json', 'math', 'mmap', 'multiprocessing', 'pickle', 'queue', 're', 'runpy', 'shutil', 'struct', 'threading', 'zlib', 'numpy'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PIL', 'scipy', 'yaml', 'cryptography', 'pytest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='GA_Patcher',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['GA_Patcher.ico'],
)
