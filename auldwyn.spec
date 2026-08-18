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
    # (source, destination-folder-within-the-bundle) -- gui.py resolves
    # these back out via sys._MEIPASS at runtime, see BANNER_PATH and
    # ICON_PATH there. auldwyn-desktop.ico is NOT listed here -- it's
    # not read at runtime at all, only baked into the .exe itself via
    # EXE()'s `icon=` below.
    datas=[
        ("assets/auldwyn-banner.png", "assets"),
        ("assets/auldwyn-a-mark.png", "assets"),
    ],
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
    # The .exe's own icon -- what shows up in Explorer, the taskbar
    # (before launch), and a desktop shortcut. Hand-assembled,
    # mixed-source multi-resolution .ico (small frames from the flat "A"
    # mark, large frames from a banner crop) -- see the README.
    icon="assets/auldwyn-desktop.ico",
)
