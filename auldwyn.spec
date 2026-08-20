# PyInstaller spec for Auldwyn Story Picker.
#
# Build locally with:
#   pyinstaller auldwyn.spec
#
# On CI (see .github/workflows/build-app.yml) this runs on all three of
# windows-latest, macos-latest, and ubuntu-latest -- PyInstaller only
# ever cross-*targets* the OS it's actually running on, never other
# OSes, so there's no way around a same-OS build for each. Produces:
#   - Windows: dist/Auldwyn Story Picker.exe (single file)
#   - macOS:   dist/Auldwyn Story Picker.app (a real double-clickable
#     bundle, via the BUNDLE() step below -- EXE() alone would produce
#     a bare Mach-O binary with no Info.plist/Dock icon/Finder metadata)
#   - Linux:   dist/Auldwyn Story Picker (single file, no extension)
#
# This spec file is itself executed as Python by PyInstaller, so a plain
# `import sys` + `sys.platform` check is enough to vary behavior by OS --
# no separate spec file needed per platform.
import sys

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
    # mark, large frames from a banner crop) -- see the README. Windows
    # only: PyInstaller's EXE() icon= wants an .ico specifically, and we
    # don't have a macOS .icns counterpart yet (Linux's EXE() has no
    # concept of an icon at all -- see the BUNDLE() note below for where
    # macOS's icon eventually plugs in instead).
    icon="assets/auldwyn-desktop.ico" if sys.platform == "win32" else None,
)

if sys.platform == "darwin":
    # Wraps the single-file EXE from above in a real .app bundle -- the
    # bare Mach-O executable EXE() already built still exists at
    # dist/Auldwyn Story Picker, but the .app is what Finder can actually
    # double-click, and what shows up correctly in the Dock.
    #
    # icon=None for now -- no .icns has been made yet (see README), so
    # the bundle gets Finder's generic app icon until one exists;
    # BUNDLE() tolerates that fine, it isn't a required field.
    app = BUNDLE(
        exe,
        name="Auldwyn Story Picker.app",
        icon=None,
        bundle_identifier="com.auldwyn.storypicker",
    )
