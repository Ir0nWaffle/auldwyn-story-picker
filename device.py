"""
eReader USB device detection.

Two device kinds recognized, each identified by a marker unique to that
device's own on-disk layout -- no special driver, no MTP, no vendor SDK,
they just show up as plain USB drives:

  - Kobo: a hidden `.kobo` directory at the root -- that's Nickel's own
    config/db folder, stable across every Kobo model. (Unchanged from
    the original prototype.)
  - Kindle: a `documents/` folder alongside a `system/` folder at the
    root -- Amazon's own USB layout, present on every Kindle model that
    exposes USB mass storage. Weaker signal than Kobo's `.kobo` marker
    (no single dedicated marker file exists for Kindle), so this checks
    two folders together rather than one, to cut down on false
    positives from some unrelated drive that happens to have a
    `documents` folder. Not yet verified against real Kindle hardware --
    see this project's README.

An env var (AULDWYN_SIMULATE_DEVICE) lets the picker app -- and this
prototype's tests -- point at an arbitrary folder as a stand-in for real
hardware, so the sync flow can be exercised without physical hardware.
Detection runs the exact same marker checks against it as a real mount
point, so a simulated folder needs the same on-disk signature a real
device of that kind would have (e.g. a `.kobo` subdirectory to simulate
a Kobo, or `documents/` + `system/` subdirectories to simulate a
Kindle) -- no separate "which kind am I pretending to be" flag needed.
"""
from __future__ import annotations

import os
import platform
from enum import Enum
from pathlib import Path

KOBO_MARKER = ".kobo"
KINDLE_MARKERS = ("documents", "system")
AULDWYN_FOLDER = "Auldwyn"


class DeviceKind(Enum):
    KOBO = "Kobo"
    KINDLE = "Kindle"

    @property
    def label(self) -> str:
        return self.value


def _candidate_roots() -> list[Path]:
    system = platform.system()
    candidates: list[Path] = []

    simulated = os.environ.get("AULDWYN_SIMULATE_DEVICE")
    if simulated:
        candidates.append(Path(simulated))

    if system == "Linux":
        user = os.environ.get("USER", "")
        for base in (f"/media/{user}", f"/run/media/{user}", "/media", "/mnt"):
            p = Path(base)
            if p.is_dir():
                candidates.extend(p.iterdir())
    elif system == "Darwin":
        p = Path("/Volumes")
        if p.is_dir():
            candidates.extend(p.iterdir())
    elif system == "Windows":
        import string

        for letter in string.ascii_uppercase:
            drive = Path(f"{letter}:/")
            if drive.exists():
                candidates.append(drive)

    return candidates


def _kind_of(root: Path) -> DeviceKind | None:
    try:
        if (root / KOBO_MARKER).is_dir():
            return DeviceKind.KOBO
        if all((root / marker).is_dir() for marker in KINDLE_MARKERS):
            return DeviceKind.KINDLE
    except (PermissionError, OSError):
        pass
    return None


def find_devices() -> list[tuple[Path, DeviceKind]]:
    """Return (mount_path, kind) for every mount point that looks like a
    recognized eReader. Kobo checked first per root in _kind_of, so a
    device that somehow satisfied both signatures (shouldn't happen in
    practice -- Nickel doesn't create a `documents`+`system` pair)
    resolves as Kobo rather than Kindle."""
    found = []
    for root in _candidate_roots():
        kind = _kind_of(root)
        if kind is not None:
            found.append((root, kind))
    return found


def auldwyn_target_dir(device_root: Path, kind: DeviceKind) -> Path:
    """Where on the device we drop synced books, kept in our own folder
    so we never touch anything else the reader already manages. Kindle
    only indexes documents actually inside `documents/`, so the Auldwyn
    folder has to live under there rather than at the device root the
    way it does for Kobo (assumed recursive indexing of subfolders under
    documents/ -- true on modern firmware, not independently verified
    here against real hardware)."""
    base = device_root / "documents" if kind is DeviceKind.KINDLE else device_root
    target = base / AULDWYN_FOLDER
    target.mkdir(parents=True, exist_ok=True)
    return target
