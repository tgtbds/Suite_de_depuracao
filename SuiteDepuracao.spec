# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

IS_WINDOWS = sys.platform.startswith("win")

datas = [('assets', 'assets'), ('config', 'config')]
if not IS_WINDOWS and Path('tools/gnirehtet/gnirehtet.apk').exists():
    datas.append(('tools/gnirehtet/gnirehtet.apk', 'tools/gnirehtet'))

binaries = []
hiddenimports = ['PIL._tkinter_finder']
if not IS_WINDOWS:
    hiddenimports.extend([
        'pystray._appindicator',
        'pystray._gtk',
        'pystray._xorg',
        'gi',
        'gi.repository.Gtk',
        'gi.repository.Gdk',
        'gi.repository.GLib',
        'gi.repository.AppIndicator3',
    ])

tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pystray')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['src/main.py'],
    pathex=['src'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SuiteDepuracao',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=IS_WINDOWS,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/icon.ico'] if IS_WINDOWS else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=IS_WINDOWS,
    upx_exclude=[],
    name='SuiteDepuracao',
)
