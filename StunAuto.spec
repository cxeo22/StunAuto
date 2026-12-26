# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import copy_metadata

datas = [('stun_city/city.mmdb', '.'), ('stun_city/50m_admin_0_countries.json', '.'), ('stun_city/atlas.json', '.')]
datas += copy_metadata('maxminddb')
datas += copy_metadata('dpkt')


a = Analysis(
    ['StunGlass.py'],
    pathex=['stun_lib','stun_city'],
    binaries=[],
    datas=datas,
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='StunAuto',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
