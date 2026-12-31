@echo off
rem Builds dist\GA_Patcher.exe. Run on Windows with Python 3.10+ installed (python.org, tick "Add to PATH").
rem The core scripts are run from data files (runpy), so every standard-library module they import is listed as a hidden import.
rem r160b: zlib1.dll = classic zlib (Git for Windows ucrt64 build) and the deflate package (libdeflate) rebuild packs made with those.
rem numpy: for the two Grand Battle! 3 stages (core\gb3stages, 0.170).
cd /d "%~dp0"
py -m pip install pyinstaller deflate==0.9.0
py -m PyInstaller --noconfirm --noupx --onefile --windowed --name GA_Patcher --icon GA_Patcher.ico ^
  --add-data "core;core" --add-data "kij10_art.delta;." --add-data "recipes;recipes" --add-data "textures;textures" --add-binary "zlib1.dll;." ^
  --hidden-import partsbuild --hidden-import discname --hidden-import gui_art --hidden-import gui_icon --hidden-import recipe --hidden-import zcodecs --hidden-import deflate --hidden-import pdelta --hidden-import voiceboost --hidden-import bankalign --hidden-import savecvt ^
  --hidden-import collections --hidden-import concurrent.futures --hidden-import ctypes --hidden-import gc --hidden-import hashlib ^
  --hidden-import io --hidden-import json --hidden-import math --hidden-import mmap --hidden-import multiprocessing ^
  --hidden-import pickle --hidden-import queue --hidden-import re --hidden-import runpy --hidden-import shutil ^
  --hidden-import struct --hidden-import threading --hidden-import zlib --hidden-import numpy ^
  --exclude-module PIL --exclude-module scipy --exclude-module yaml --exclude-module cryptography --exclude-module pytest ^
  patcher_gui.py
echo.
echo Done. The program is dist\GA_Patcher.exe
pause

