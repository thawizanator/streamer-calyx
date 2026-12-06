# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

datas = (
    ([('icon.ico', '.')] if os.path.exists('icon.ico') else [])
    + [
        ('icon.png', '.'),
        ('splash-image.png', '.'),
        ('context_help.json', '.'),
    ]
    + ([('config.example.json', '.')] if os.path.exists('config.example.json') else [])
    + ([('plugins', 'plugins')] if os.path.isdir('plugins') else [])
    + ([('build_meta.json', '.')] if os.path.exists('build_meta.json') else [])
    + collect_data_files('aiortc')
)

hidden_imports = [
    'platform_utils',
    'PyQt6.QtGui',
    'PyQt6.QtWebSockets',
    'splash_screen',
    'director_tab',
    'director_panel',
    'lan_video_bridge',
    'streamlabs_client',
    'director_security',
    'webrtc_p2p',
    'cryptography',
    'pylibsrtp',
    'input_manager',
    'hotkey_tab',
    'PyQt6.QtMultimedia',
    'PyQt6.QtMultimediaWidgets',
    'numpy',
    'soundboard_engine',
    'soundboard_tab',
    'soundboard_spam_guard',
    'soundboard_lan_bridge',
    'auto_clip_engine',
    'autoclip_tab',
    'clip_vault',
    'audio_diagnostics',
    'audio_tab',
    'setup_wizard',
    'context_help',
    'moments_logger',
    'about_tab',
    'stream_launch_tab',
    'deorbit_engine',
    'logs_tab',
    'beta_telemetry_dialog',
    'debug_logger',
    'platform_gateway',
    'gateway_tab',
    'discord_webhook',
    'plugin_engine',
    'builtin_plugins',
    'plugins_tab',
    'twitch_eventsub',
] + collect_submodules('aiortc') + collect_submodules('aioice')

excluded_modules = [
    'PyQt6.QtQml',
    'PyQt6.QtQuick',
    'PyQt6.QtQuickWidgets',
    'PyQt6.QtQuick3D',
    'PyQt6.QtQuick3DRuntimeRender',
    'PyQt6.QtDesigner',
    'PyQt6.QtPdf',
    'PyQt6.QtPdfWidgets',
    'PyQt6.QtVirtualKeyboard',
    'PyQt6.QtBluetooth',
    'PyQt6.QtNfc',
    'PyQt6.QtPositioning',
    'PyQt6.QtSensors',
    'PyQt6.QtSerialPort',
    'PyQt6.QtWebChannel',
    'PyQt6.QtSql',
    'PyQt6.QtTest',
    'scipy',
    'matplotlib',
    'pandas',
    'setuptools',
    'pkg_resources',
    'tkinter',
    'unittest',
    'distutils',
    'keyboard',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    noarchive=False,
    optimize=0,
)

# Debloat: Filter heavy unused dynamic libraries
EXCLUDED_DLLS = {
    'opengl32sw.dll',
    'qt6qml.dll',
    'qt6qmlmodels.dll',
    'qt6quick.dll',
    'qt6quickwidgets.dll',
    'qt6quick3d.dll',
    'qt6quick3druntimerender.dll',
    'qt6designer.dll',
    'qt6pdf.dll',
    'qt6pdfwidgets.dll',
    'qt6virtualkeyboard.dll',
    'qt6bluetooth.dll',
    'qt6nfc.dll',
    'qt6positioning.dll',
    'qt6sensors.dll',
    'qt6serialport.dll',
    'qt6webchannel.dll',
    'qt6sql.dll',
    'qt6test.dll',
}

def is_excluded_binary(bin_tuple):
    name = os.path.basename(bin_tuple[0]).lower()
    return name in EXCLUDED_DLLS

if sys.platform == 'win32':
    a.binaries = [b for b in a.binaries if not is_excluded_binary(b)]

pyz = PYZ(a.pure)

_exe_kwargs = {
    'version': 'version_info.txt',
    'icon': ['icon.ico'],
} if sys.platform == 'win32' else {
    'icon': ['icon.png'],
}

# 1. Onedir target for Windows NSIS Installer & Linux Fedora tarball (sub-second launch)
exe_app = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='StreamerCalyx',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    **_exe_kwargs,
)

coll = COLLECT(
    exe_app,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='StreamerCalyx_app',
)

# 2. Onefile target for Local Dev Portable — discontinued for public/GitHub releases
if os.environ.get("CALYX_BUILD_PORTABLE", "").strip() == "1":
    exe_portable = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        name='StreamerCalyx_Portable',
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        **_exe_kwargs,
    )
