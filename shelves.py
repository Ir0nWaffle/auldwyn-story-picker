"""Tags every book in the Auldwyn/ folder into a device-native
collection/shelf, so they group and sort together on the device instead
of sitting loose in the general library. Two completely different
mechanisms per device kind -- see each function's docstring.

Called after sync.sync_stories() has finished copying files, against
*every* file currently in the Auldwyn folder (not just ones copied this
run) -- so books synced before this feature existed get swept in too,
and re-running it is always safe (both backends upsert).

Never allowed to fail the sync itself: any error here is logged and
swallowed by the caller, since the actual books are already safely on
the device by the time this runs -- shelving them is a nice-to-have on
top, not something worth losing a successful sync over.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from device import DeviceKind

Logger = Callable[[str], None]

COLLECTION_NAME = "Auldwyn"


def tag_collection(
    device_root: Path, kind: DeviceKind, folder_name: str, filenames: list[str], log: Logger
) -> None:
    if kind is DeviceKind.KOBO:
        _tag_kobo_shelf(device_root, folder_name, filenames, log)
    elif kind is DeviceKind.KINDLE:
        _tag_kindle_collection(device_root, folder_name, filenames, log)


# --- Kobo: a real on-device feature (Nickel's "Shelves"), backed by a
# SQLite database that's just sitting on the USB drive -- same approach
# Calibre's own Kobo driver uses to manage shelves. ---

_KOBO_DB_REL = Path(".kobo") / "KoboReader.sqlite"
# Nickel always resolves paths against its own fixed mount point,
# regardless of where the drive happens to be mounted on whatever
# computer is doing the syncing (/media/user/KOBOeaReader on Linux,
# a drive letter on Windows, etc) -- so ContentId has to be built from
# this fixed prefix, not from device_root.
_KOBO_ONBOARD_PREFIX = "file:///mnt/onboard"


def _tag_kobo_shelf(device_root: Path, folder_name: str, filenames: list[str], log: Logger) -> None:
    db_path = device_root / _KOBO_DB_REL
    if not db_path.exists():
        log(f"  (no {_KOBO_DB_REL} found -- skipping '{COLLECTION_NAME}' shelf)")
        return

    now = datetime.now(timezone.utc).isoformat()
    try:
        con = sqlite3.connect(str(db_path))
        try:
            cur = con.cursor()
            cur.execute("SELECT 1 FROM Shelf WHERE Name = ?", (COLLECTION_NAME,))
            if cur.fetchone() is None:
                cur.execute(
                    "INSERT INTO Shelf "
                    "(CreationDate, Id, InternalName, LastModified, Name, Type, "
                    " _IsDeleted, _IsVisible, _IsSynced) "
                    "VALUES (?, ?, ?, ?, ?, 'UserTag', 0, 1, 0)",
                    (now, str(uuid.uuid4()), COLLECTION_NAME, now, COLLECTION_NAME),
                )

            for fname in filenames:
                content_id = f"{_KOBO_ONBOARD_PREFIX}/{folder_name}/{fname}"
                # INSERT OR IGNORE: (ShelfName, ContentId) is the primary
                # key, so a book already on the shelf from a previous
                # sync is a silent no-op rather than a constraint error.
                cur.execute(
                    "INSERT OR IGNORE INTO ShelfContent "
                    "(ShelfName, ContentId, DateModified, _IsDeleted, _IsSynced) "
                    "VALUES (?, ?, ?, 0, 0)",
                    (COLLECTION_NAME, content_id, now),
                )
            con.commit()
            log(f"  ✓ tagged {len(filenames)} book(s) into the '{COLLECTION_NAME}' shelf")
        finally:
            con.close()
    except sqlite3.Error as e:
        log(f"  ✗ could not update Kobo shelves: {e}")


# --- Kindle: no equivalent "just write some rows" mechanism -- Amazon's
# Collections feature is driven by system/collections.json, keyed by a
# content hash computed from the book's on-device path. The formula
# below (sha1 of "documents/<relative path>", "*"-prefixed) is the one
# most commonly documented by community sideloading tools, but -- same
# caveat as the rest of this project's Kindle support (see README) --
# it has NOT been verified against a real device. If it's wrong, the
# item just silently fails to attach to the collection; it won't corrupt
# anything or break the sync. ---


def _kindle_hash(relative_path: str) -> str:
    return "*" + hashlib.sha1(relative_path.encode("utf-8")).hexdigest()


def _tag_kindle_collection(
    device_root: Path, folder_name: str, filenames: list[str], log: Logger
) -> None:
    collections_path = device_root / "system" / "collections.json"
    if not collections_path.parent.is_dir():
        log("  (no system/ folder found -- skipping Auldwyn collection)")
        return

    try:
        data = json.loads(collections_path.read_text()) if collections_path.exists() else {}
    except (json.JSONDecodeError, OSError) as e:
        log(f"  ✗ could not read existing collections.json: {e}")
        return

    # "@en-US" is the locale suffix Amazon's own UI uses for collection
    # keys on an English-locale device -- also unverified beyond that
    # common case, see module docstring.
    key = f"{COLLECTION_NAME}@en-US"
    entry = data.get(key, {"items": [], "lastAccess": 0})
    items = set(entry.get("items", []))

    for fname in filenames:
        items.add(_kindle_hash(f"documents/{folder_name}/{fname}"))

    entry["items"] = sorted(items)
    entry["lastAccess"] = int(datetime.now(timezone.utc).timestamp() * 1000)
    data[key] = entry

    try:
        tmp = collections_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2))
        os.replace(tmp, collections_path)
    except OSError as e:
        log(f"  ✗ could not write collections.json: {e}")
        return

    log(
        f"  ✓ tagged {len(filenames)} book(s) into the '{COLLECTION_NAME}' collection "
        f"(unverified against real Kindle hardware -- see README)"
    )
