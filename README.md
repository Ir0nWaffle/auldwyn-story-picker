# Auldwyn Story Picker

Small desktop app: browse the Auldwyn story catalog, pick which ones you
want, plug in your Kobo or Kindle over USB, click Sync. No Calibre, no
KOReader required on the device.

**Thin client, no local generation.** The
[Auldwyn Story Library](../auldwyn-story-library) already builds and
hosts EPUB/KEPUB/AZW3 server-side — this app just lists what's there and
downloads whichever file the detected device needs. That's the whole
reason it's this small: no `ebooklib`, no `Pillow`, no bundled
`kepubify`, no bundled Calibre, no fonts/logo assets. Just `PySide6` +
`requests`. In particular, AZW3 conversion (Kindle) happens entirely on
the library side, once per story-edit, via a Calibre sidecar there — see
that repo's README, "AZW3 / Kindle support" — never in this app and
never per-sync.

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
- `gui.py` — the PySide6 window tying it together: one **Detect eReader**
  button, one **Sync to eReader** button, device kind shown in the status
  banner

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

**Not yet verified**: real Kindle hardware (the `documents/`+`system/`
signature is Amazon's documented USB layout, but hasn't been checked
against an actual device — a false-positive or false-negative here is
plausible enough to be worth a real-hardware check before relying on it)
— and, following on from that, a real sync of a real `.azw3` file onto a
real Kindle. See the story library's README for what's verified on the
AZW3-generation side.

## Packaging as a real .exe / app

[PyInstaller](https://pyinstaller.org/) turns this into a single
double-clickable file. Build **on the target OS** — a Windows .exe needs
to be built on Windows, a macOS .app on macOS:

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --onefile --name "AuldwynStoryPicker" gui.py
```

No `--add-data` needed anymore — there are no bundled assets left to
package, everything comes from the network at runtime.
