# Auldwyn Story Picker

Small desktop app: browse the Auldwyn story catalog, pick which ones you
want, plug in your Kobo or Kindle over USB, click Sync. No Calibre, no
KOReader required on the device.

No Kobo or Kindle? **Export EPUB…** downloads the plain `.epub` for
whatever's checked into a folder you pick — no device detection, no
USB required. That covers Apple Books (and anything else that isn't a
Kobo/Kindle mounted as a USB drive): there's no device-side hook to
auto-deliver into Books the way Sync does for a Kobo/Kindle, so the last
step is manual — drag the exported files into Books on a Mac, or AirDrop
them straight to an iPhone/iPad.

**Thin client, no local generation.** The
[Auldwyn Story Library](../auldwyn-story-library) already builds and
hosts EPUB/KEPUB/AZW3 server-side — this app just lists what's there and
downloads whichever file the detected device needs. That's the whole
reason it's this small: no `ebooklib`, no `Pillow`, no bundled
`kepubify`, no bundled Calibre. Just `PySide6` + `requests`, plus three
bundled images under `assets/`:
- `auldwyn-banner.png` — the header banner
- `auldwyn-a-mark.png` — square "A" mark, the window/taskbar icon at
  runtime (`gui.py`'s `ICON_PATH`)
- `auldwyn-desktop.ico` — the `.exe`'s own file icon (`auldwyn.spec`'s
  `icon=`) — not loaded at runtime, so it isn't one of the app's own
  `datas` entries. Hand-assembled (not Pillow's single-source
  `sizes=[...]` save) as a *mixed-source* multi-resolution icon: the
  16/24/32px frames come from `auldwyn-a-mark.png` (the banner's dense
  photographic detail turns to mush that small — a flat, high-contrast
  mark reads far better), the 48/64/128/256px frames from a square crop
  of the banner, where the fuller scene actually looks good

In particular, AZW3 conversion (Kindle) happens entirely on the library
side, once per story-edit, via a Calibre sidecar there — see that repo's
README, "AZW3 / Kindle support" — never in this app and never per-sync.

## Layout

- `catalog.py` — fetches `GET /api/stories` from the library's public
  API (`https://waffleserver1.tail04c8c3.ts.net:8443/library` by
  default; override with `AULDWYN_LIBRARY_URL`)
- `cover_cache.py` — downloads and locally caches cover thumbnails
  (`~/.cache/auldwyn-story-picker/covers/`), keyed by story id + updated
  timestamp so an edited story's new cover replaces the stale one
  automatically
- `device.py` — detects a mounted Kobo (`.kobo` folder signature,
  unchanged since the original prototype) or Kindle (`documents/` +
  `system/` folders — weaker signal, no single dedicated marker file
  exists for Kindle the way `.kobo` does for Kobo)
- `sync.py` — picks the right pre-built format for the detected device
  (`.kepub.epub`, falling back to plain `.epub`, for Kobo; `.azw3`,
  skipping the story if unavailable, for Kindle — a raw `.epub` isn't a
  usable fallback on Kindle) and copies it into an `Auldwyn/` folder on
  the device (`documents/Auldwyn/` on Kindle, so the device's own
  indexer finds it)
- `shelves.py` — after copying, tags every book currently in the
  `Auldwyn/` folder (not just ones from that run) into a device-native
  collection/shelf called "Auldwyn": writes directly into
  `.kobo/KoboReader.sqlite`'s `Shelf`/`ShelfContent` tables for Kobo, or
  `system/collections.json` for Kindle. Never fails the sync itself —
  any error here is logged and swallowed, since the books are already on
  the device by that point regardless.
- `export.py` — downloads the plain `.epub` for selected stories into a
  user-chosen folder, no device involved. What **Export EPUB…** calls.
- `gui.py` — the PySide6 window tying it together: **Detect eReader**,
  **Export EPUB…**, and **Sync to eReader** buttons, device kind shown in
  the status banner

## Running it

```bash
pip install -r requirements.txt
python3 gui.py
```

Plug in a Kobo or Kindle over USB and hit **Detect eReader**. To test
without real hardware, point the detector at a folder with the right
signature — same detection logic runs against a simulated folder as
against a real mount point, so it needs the same marker files/folders a
real device of that kind would have:

```bash
# simulate a Kobo
mkdir -p /tmp/fake_kobo/.kobo
AULDWYN_SIMULATE_DEVICE=/tmp/fake_kobo python3 gui.py

# simulate a Kindle
mkdir -p /tmp/fake_kindle/documents /tmp/fake_kindle/system
AULDWYN_SIMULATE_DEVICE=/tmp/fake_kindle python3 gui.py
```

## Verified

Run for real against the live library (2026-08-17), not just against
local test fixtures:
- `catalog.fetch_catalog()` against the real public API — returned both
  real stories with correct, working absolute URLs.
- `cover_cache.get_cached_cover()` — downloaded both real covers, second
  call for the same story hit the cache instead of re-downloading
  (~0.0001s vs. a real HTTP round trip).
- `sync.sync_stories()` against a simulated device — downloaded the
  real, server-generated `.kepub.epub` for both stories (not
  locally-built ones) and copied them in; verified both are valid zip
  containers with the correct `application/epub+zip` mimetype.
- Full GUI, rendered for real via Qt's offscreen platform (not a mockup)
  — screenshot shows both real cover thumbnails loaded from the network,
  device detected, sync log showing real downloads completing.

**2026-08-18, Kindle support added** — `kobo_device.py` generalized into
`device.py`, `sync.py`/`gui.py` made device-kind-aware:
- `device.find_devices()` against both a simulated Kobo folder (`.kobo`)
  and a simulated Kindle folder (`documents/` + `system/`) — each
  correctly identified, no cross-detection.
- `device.auldwyn_target_dir()` — confirmed it creates and returns
  `documents/Auldwyn/` for a Kindle vs. the device root's `Auldwyn/` for
  a Kobo.
- `sync._pick_file()`'s all four branches — Kobo-with-kepub,
  Kobo-without-kepub (falls back to plain epub), Kindle-with-azw3,
  Kindle-without-azw3 (correctly skips rather than falling back to a
  plain epub, which wouldn't show up in a Kindle's library anyway).

**2026-08-18, Auldwyn collection/shelf tagging added** — `shelves.py`:
- Kobo: against a fixture `KoboReader.sqlite` seeded with the real
  `Shelf`/`ShelfContent` schema and an unrelated pre-existing shelf —
  creates the "Auldwyn" shelf once, tags books into it via `ContentId`s
  correctly anchored to Nickel's fixed `/mnt/onboard` prefix (not
  wherever the host happened to mount the drive), leaves the
  pre-existing shelf/content untouched, and is idempotent on a second
  run (no duplicate-key errors, no duplicate rows).
- Kindle: against a fixture `collections.json` with an unrelated
  pre-existing collection — adds a correctly-shaped `"Auldwyn@en-US"`
  entry, leaves the existing collection untouched, idempotent on a
  second run, and degrades gracefully (skips, doesn't crash) when
  `system/` doesn't exist at all.
- Full pipeline, real network: ran `sync.sync_stories()` against the
  live library and a simulated Kobo — real `.kepub.epub` files
  downloaded *and* automatically tagged into the shelf as part of the
  normal sync call, no separate step needed.

**Not yet verified**: real Kindle hardware (the `documents/`+`system/`
signature is Amazon's documented USB layout, but hasn't been checked
against an actual device — a false-positive or false-negative here is
plausible enough to be worth a real-hardware check before relying on it)
— and, following on from that, a real sync of a real `.azw3` file onto a
real Kindle. See the story library's README for what's verified on the
AZW3-generation side.

**Kindle collection tagging is unverified beyond the schema-level test
above.** The content-hash formula in `shelves.py` (`sha1` of
`"documents/Auldwyn/<filename>"`, `*`-prefixed) is the one most commonly
documented by community sideloading tools, but Amazon doesn't publish
it, and it hasn't been checked against a real device's actual behavior.
If it's wrong, books just silently fail to attach to the "Auldwyn"
collection — sync and the collections.json write both still succeed
either way, nothing breaks.

**2026-08-18, header banner + icons added** — confirmed by rendering the
real `AuldwynSync` widget via Qt's offscreen platform (not a mockup):
banner loads and displays at the top of the window; `QIcon(ICON_PATH)`
loads non-null at its native 752×752. **Not independently confirmed**:
what the window/taskbar icon or the `.exe`'s own file icon actually look
like on a real desktop — the offscreen platform renders widget content,
not window-manager chrome like title bars or Explorer thumbnails, so
that needs an eyeball check on the machine that built the exe.

**2026-08-18, per-story deselect fixed** — the story list's checkboxes
looked interactive but weren't: `setItemWidget()`'s custom row widget
covered the same area Qt draws its native checkbox decoration in, so
clicks landed on the (non-interactive) row widget instead of ever
reaching Qt's checkbox-toggle logic — confirmed via a simulated click at
the checkbox's exact position: `checkState()` before and after were
identical, `selected_stories()` still returned all 30 regardless. Fixed
by building a real `QCheckBox` into each row instead of relying on the
list item's own decoration, with selection state moved to a plain custom
data role (using `Qt.CheckStateRole` even without the interactivity flag
still triggered the same stale decoration paint, which then double-drew
alongside the new working checkbox). Verified via a real simulated click
directly on the checkbox widget: toggles the checkbox, updates
`selected_stories()` (30 → 29 → 30), and a story left unchecked is
confirmed absent from the returned list — plus a rendered screenshot
showing one clean indicator per row (filled gold when checked, outlined
when not), no leftover double-indicator.

**2026-08-20, Export EPUB… button added** (for Apple Books, which has no
USB mass-storage signature to detect the way Kobo/Kindle do — see
`device.py`'s docstring):
- `export.export_stories()` — run for real against the live library (31
  stories, not a fixture): downloaded all 31 into a temp folder, verified
  every file is a valid zip container with the `PK` magic bytes and a
  filename matching `Story.epub_filename`.
- Full GUI, rendered for real via Qt's offscreen platform: **Export
  EPUB…** sits next to **Detect eReader**, is enabled with zero eReader
  detected (unlike **Sync to eReader**, which stays correctly disabled
  until a device shows up) — confirmed via a rendered screenshot.
- **Not yet verified**: the actual folder-picker dialog and the
  post-export log tip pointing at Books/AirDrop — Qt's offscreen
  platform doesn't drive native file dialogs, so that needs an eyeball
  check on a real desktop session.

## Running from source on macOS / Linux

Nothing OS-specific here — `device.py`'s USB-mount detection already
branches on `platform.system()` (`/Volumes` on macOS, `/media`+`/run/media`
on Linux, drive letters on Windows), and both dependencies (`PySide6`,
`requests`) ship native wheels for all three. `pip install -r
requirements.txt && python3 gui.py` works the same everywhere.

## Packaging as a real .exe / .app / binary

[PyInstaller](https://pyinstaller.org/) turns this into a single
double-clickable file, built from `auldwyn.spec` (bundles
`assets/auldwyn-banner.png` — the header image — via its `datas` entry).
PyInstaller only ever builds for the OS it's actually running on, never
cross-compiles, so build **on the target OS**:

```bash
pip install pyinstaller
pyinstaller auldwyn.spec
```

- Windows → `dist/Auldwyn Story Picker.exe`, a single file.
- macOS → `dist/Auldwyn Story Picker.app`, a real bundle (the spec's
  `BUNDLE()` step, macOS-only, wraps the underlying single-file `EXE()`
  binary in one) — unsigned, so Gatekeeper blocks a plain double-click on
  first launch; right-click → Open once to get past it. Has no custom
  icon yet — no `.icns` counterpart to `assets/auldwyn-desktop.ico` has
  been made, so it takes Finder's generic app icon.
- Linux → `dist/Auldwyn Story Picker`, a single file with no extension
  (`chmod +x` it if the executable bit didn't survive however it got to
  you).

`.github/workflows/build-app.yml` builds all three, one job per OS
(`windows-latest` / `macos-latest` / `ubuntu-latest`) since there's no
way to produce more than one platform's build from a single runner, on
every push, and publishes all three to a GitHub Release when a `v*` tag
is pushed.

**Verified 2026-08-20**: `auldwyn.spec`'s modified onefile build actually
built and ran on this project's Linux dev box — not just inspected, a
real invocation of the produced binary (`QT_QPA_PLATFORM=offscreen`)
came up and stayed running. **Not yet verified**: the macOS `BUNDLE()`
path (this repo's dev environment is Linux, so `sys.platform ==
"darwin"` never triggers locally) and the Windows build — both need
either real hardware or a CI run to confirm rather than to just read.
