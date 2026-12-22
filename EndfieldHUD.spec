# Build via tools/build.ps1. Never collect the checkout's data or browser profile.
from pathlib import Path
from importlib.metadata import distribution
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct,
    VarFileInfo, VarStruct,
)
from app import __version__

version = tuple(map(int, __version__.split('.'))) + (0,)
strings = {'CompanyName': 'T-Announcement', 'ProductName': 'ENDFIELD HUD',
           'FileDescription': 'ENDFIELD HUD', 'FileVersion': __version__,
           'ProductVersion': __version__, 'OriginalFilename': 'EndfieldHUD.exe'}
info = VSVersionInfo(ffi=FixedFileInfo(filevers=version, prodvers=version),
    kids=[StringFileInfo([StringTable('040904B0', [StringStruct(k, v) for k, v in strings.items()])]),
          VarFileInfo([VarStruct('Translation', [1033, 1200])])])
licenses = []
for package in ('psutil','soundcard','numpy','cffi','pycparser','pyinstaller'):
    dist = distribution(package)
    for item in dist.files:
        if '.dist-info/' in str(item) and ('license' in item.name.lower() or item.name == 'COPYING.txt'):
            licenses.append((str(dist.locate_file(item)), str(Path('licenses') / item.parent)))
a = Analysis(
    ['launch.pyw'], pathex=[],
    binaries=[('work/native/WebView2Loader.dll','tools/panel'),
              ('work/native/panel.dll','tools/panel')],
    datas=[('web','web'), ('config-public.json','.'),
           ('work/native/LICENSE.txt','tools/panel'), ('work/native/NOTICE.txt','tools/panel'),
           ('work/sdk/MicrosoftEdgeWebview2Setup.exe','tools/panel')] + licenses,
    hiddenimports=['soundcard'], hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=['tkinter','unittest','pydoc','test'], noarchive=False, optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True,
    name='EndfieldHUD', icon='assets/endfield.ico', version=info,
    debug=False, strip=False, upx=False, console=False,
    disable_windowed_traceback=False, bootloader_ignore_signals=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="EndfieldHUD")
