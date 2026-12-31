"""Make "Grand Adventure+.exe" (the launcher) in this folder.  Needs PyInstaller.

  python build_exe.py"""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'builds', 'pyinstaller')

subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed', '--name', 'Grand Adventure+',
                '--icon', os.path.join(HERE, 'GA_Plus.ico'), '--hidden-import', 'bisect', '--hidden-import', 'collections',
                '--exclude-module', 'PIL', '--exclude-module', 'numpy',
                '--distpath', HERE, '--workpath', WORK, '--specpath', WORK, os.path.join(HERE, 'launcher.py')], check=True, cwd=HERE)
