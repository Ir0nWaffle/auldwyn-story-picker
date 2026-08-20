"""Exports selected stories as plain .epub files to a folder on disk --
for Apple Books, or any other reader that isn't a Kobo/Kindle mounted
over USB. Unlike sync.py, there's no device to detect, no format to pick
between (.epub is Apple Books' own native format, so there's nothing to
fall back from), and no shelf/collection to tag -- just download each
selected story's .epub into the folder the user chose, so they can drag
it into Books on a Mac or AirDrop it to an iPhone/iPad themselves."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import requests

from catalog import Story

Logger = Callable[[str], None]


def export_stories(stories: list[Story], dest_dir: Path, log: Logger) -> int:
    dest_dir.mkdir(parents=True, exist_ok=True)
    exported = 0

    for story in stories:
        log(f"Downloading {story.title} ({story.epub_filename})…")
        try:
            resp = requests.get(story.epub_url, timeout=60)
            resp.raise_for_status()
        except requests.RequestException as e:
            log(f"  ✗ {story.title} — download failed: {e}")
            continue

        (dest_dir / story.epub_filename).write_bytes(resp.content)
        log(f"  ✓ {story.title} — by {story.author}")
        exported += 1

    log(f"Done. {exported} stor{'y' if exported == 1 else 'ies'} exported to {dest_dir}")
    return exported
