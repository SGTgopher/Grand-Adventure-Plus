"""Make "Grand Adventure+.exe" (the launcher) in this folder.  Needs PyInstaller.

  python build_exe.py [folder]"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'builds', 'pyinstaller')
PATCHER = next(os.path.abspath(p) for p in (os.path.join(HERE, '..', '..', 'Patcher_source', 'patcher'), os.path.join(HERE, '..', 'patcher'), os.path.join(HERE, 'patcher', 'source'))
               if os.path.isfile(os.path.join(p, 'core', 'stagesel.py')))                     # its modules that features.py uses, and the zlib they compress with
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else HERE                             # another folder: the program here may be open
CORE = os.path.join(PATCHER, 'core')

subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--windowed', '--name', 'Grand Adventure+',
                '--icon', os.path.join(HERE, 'GA_Plus.ico'), '--hidden-import', 'bisect', '--hidden-import', 'collections',
                '--exclude-module', 'PIL', '--exclude-module', 'numpy',
                '--paths', CORE, '--paths', os.path.join(CORE, 'gb3stages'), '--paths', PATCHER, '--add-binary', os.path.join(PATCHER, 'zlib1.dll') + ';.',
                '--distpath', OUT, '--workpath', WORK, '--specpath', WORK, os.path.join(HERE, 'launcher.py')], check=True, cwd=HERE)
