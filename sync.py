"""Orchestrates: selected stories -> downloaded from the library -> copied
onto the device. No local build step, no local conversion -- the library
already built EPUB, KEPUB, and (where the calibre_converter sidecar is
configured) AZW3 server-side; this just fetches whichever finished file
is right for the detected device kind and drops it in place."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import requests

from catalog import Story
from device import AULDWYN_FOLDER, DeviceKind, auldwyn_target_dir
from shelves import tag_collection

Logger = Callable[[str], None]


def _pick_file(story: Story, kind: DeviceKind) -> tuple[str | None, str | None, str]:
    """Returns (url, filename, label) for the best file this device kind
    can actually read. url is None when nothing usable is available yet
    -- the caller skips the story rather than copying something that
    won't show up in the device's own library."""
    if kind is DeviceKind.KOBO:
        if story.kepub_url:
            return story.kepub_url, story.kepub_filename, "kepub"
        return story.epub_url, story.epub_filename, "epub (no kepub available for this story)"
    if kind is DeviceKind.KINDLE:
        if story.azw3_url:
            return story.azw3_url, story.azw3_filename, "azw3"
        # Unlike Kobo, a plain .epub isn't a usable fallback here -- a
        # raw epub dropped over USB won't show up in a Kindle's library
        # at all, so there's nothing worth copying instead.
        return None, None, "no azw3 available for this story yet"
    return None, None, f"unrecognized device kind {kind!r}"


def sync_stories(
    stories: list[Story], device_root: Path, device_kind: DeviceKind, log: Logger
) -> int:
    target_dir = auldwyn_target_dir(device_root, device_kind)
    synced = 0

    for story in stories:
        url, filename, kind = _pick_file(story, device_kind)
        if url is None:
            log(f"  ✗ {story.title} — {kind}, skipping")
            continue

        log(f"Downloading {story.title} ({filename})…")
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
        except requests.RequestException as e:
            log(f"  ✗ {story.title} — download failed: {e}")
            continue

        (target_dir / filename).write_bytes(resp.content)
        log(f"  ✓ {story.title} — by {story.author} [{kind}]")
        synced += 1

    # Tag every file actually in the Auldwyn folder right now -- not just
    # what this run copied -- so books synced before this feature existed
    # get swept into the collection too. Both backends upsert, so this is
    # safe to redo on every sync.
    on_device = sorted(p.name for p in target_dir.iterdir() if p.is_file())
    if on_device:
        tag_collection(device_root, device_kind, AULDWYN_FOLDER, on_device, log)

    log(f"Done. {synced} stor{'y' if synced == 1 else 'ies'} synced to {target_dir}")
    return synced
