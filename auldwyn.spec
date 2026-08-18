# PyInstaller spec for Auldwyn Story Picker.
#
# Build locally with:
#   pyinstaller auldwyn.spec
#
# On CI (see .github/workflows/build-exe.yml) this runs on windows-latest
# to produce dist/Auldwyn Story Picker.exe -- a single-file, windowed
# (no console) build.

block_cipher = None

a = Analysis(
    ["gui.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="Auldwyn Story Picker",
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
)
