"""
Auldwyn story catalog -- real network client.

Talks to the Auldwyn Story Library's public API (published via Tailscale
Funnel; see that repo's README "Public access"). The library already
builds and hosts the EPUB/KEPUB server-side, so this app never generates
anything locally -- it just lists what's available and downloads
whichever file the player picks. That's the whole reason this file got
much smaller than its original prototype version: no ebooklib, no
Pillow, no local kepubify. Just HTTP.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse

import requests

# The library's public URL. Overridable via env var for local dev/testing
# against a different deployment; defaults to the real, live one.
DEFAULT_API_URL = "https://waffleserver1.tail04c8c3.ts.net:8443/library"
API_URL = os.environ.get("AULDWYN_LIBRARY_URL", DEFAULT_API_URL).rstrip("/")


@dataclass
class Story:
    id: str
    title: str
    author: str
    summary: str
    updated: str
    cover_url: str  # absolute URL
    epub_url: str  # absolute URL
    kepub_url: str | None  # absolute URL, or None if the library has no kepub for this story
    azw3_url: str | None  # absolute URL, or None if the library has no azw3 for this story

    @property
    def epub_filename(self) -> str:
        safe = "".join(c if c.isalnum() or c in "-_ " else "" for c in self.title)
        return f"{safe.strip().replace(' ', '-') or self.id}.epub"

    @property
    def kepub_filename(self) -> str:
        safe = "".join(c if c.isalnum() or c in "-_ " else "" for c in self.title)
        return f"{safe.strip().replace(' ', '-') or self.id}.kepub.epub"

    @property
    def azw3_filename(self) -> str:
        safe = "".join(c if c.isalnum() or c in "-_ " else "" for c in self.title)
        return f"{safe.strip().replace(' ', '-') or self.id}.azw3"


def _origin(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def fetch_catalog() -> list[Story]:
    """Fetch the live story list from the library's public API.

    Raises requests.RequestException on network failure -- callers
    (the GUI) are expected to catch this and show it rather than crash,
    since this is the one call in the app that can fail for reasons
    outside its control (network down, library offline).
    """
    resp = requests.get(f"{API_URL}/api/stories", timeout=15)
    resp.raise_for_status()
    origin = _origin(API_URL)

    stories = []
    for entry in resp.json():
        stories.append(
            Story(
                id=entry["id"],
                title=entry["title"],
                author=entry["author"],
                summary=entry.get("summary", ""),
                updated=entry["updated"],
                cover_url=urljoin(origin, entry["cover_url"]),
                epub_url=urljoin(origin, entry["epub_url"]),
                kepub_url=urljoin(origin, entry["kepub_url"]) if entry.get("kepub_url") else None,
                azw3_url=urljoin(origin, entry["azw3_url"]) if entry.get("azw3_url") else None,
            )
        )
    return stories
