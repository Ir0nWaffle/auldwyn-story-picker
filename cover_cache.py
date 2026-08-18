"""Downloads and locally caches cover thumbnails for GUI display, so the
app isn't re-downloading every cover on every launch. Keyed by story id +
updated timestamp, so an edited story's new cover replaces the stale
cached one automatically instead of needing manual invalidation."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import requests

CACHE_DIR = Path(os.environ.get("AULDWYN_CACHE_DIR", Path.home() / ".cache" / "auldwyn-story-picker" / "covers"))


def get_cached_cover(story) -> Path:
    """Return a local path to `story`'s cover, downloading it first if not
    already cached (or if the story's `updated` timestamp changed since
    the cached copy was fetched)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{story.id}:{story.updated}".encode()).hexdigest()[:16]
    cache_path = CACHE_DIR / f"{story.id}-{key}.png"

    if not cache_path.exists():
        resp = requests.get(story.cover_url, timeout=15)
        resp.raise_for_status()
        cache_path.write_bytes(resp.content)

    return cache_path
