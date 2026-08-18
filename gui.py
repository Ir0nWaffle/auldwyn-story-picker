from __future__ import annotations

from pathlib import Path

import requests
from PySide6.QtCore import Qt, QSize, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QPlainTextEdit,
)

from catalog import API_URL, Story, fetch_catalog
from cover_cache import get_cached_cover
from device import DeviceKind, find_devices
from sync import sync_stories

INK = "#171310"
PANEL = "#231d18"
GOLD = "#c8a35a"
CREAM = "#ece3d2"
MUTED = "#8b7f6c"
ACCENT = "#2f2820"


class CatalogWorker(QThread):
    """Fetches the story list and warms the local cover-image cache off
    the GUI thread -- same reasoning as SyncWorker below. get_cached_cover()
    does plain HTTP + disk IO, no Qt objects, so it's safe to run here;
    by the time loaded fires and the GUI thread builds the QPixmaps in
    _populate_list(), every cover is already on disk and that call is
    just a cache hit rather than a network round-trip."""

    log_message = Signal(str)
    loaded = Signal(list)
    failed = Signal(str)

    def run(self):
        try:
            stories = fetch_catalog()
        except requests.RequestException as e:
            self.failed.emit(str(e))
            return
        self.log_message.emit(
            f"Loaded {len(stories)} stor{'y' if len(stories) == 1 else 'ies'}."
        )
        for story in stories:
            try:
                get_cached_cover(story)
            except requests.RequestException:
                pass  # _story_row falls back to a blank cover, same as before
        self.loaded.emit(stories)


class SyncWorker(QThread):
    """Runs sync_stories() off the GUI thread so downloading a handful of
    ebooks over HTTP doesn't block Qt's event loop -- without this, the
    whole window stops repainting/responding for as long as the sync
    takes (looks frozen, but is really just the GUI thread stuck inside
    requests.get()).

    log_message is emitted instead of calling the GUI's log directly --
    Qt widgets aren't safe to touch from a non-GUI thread, but a queued
    signal connection back to the main thread is."""

    log_message = Signal(str)
    finished_ok = Signal(int)
    failed = Signal(str)

    def __init__(self, stories: list[Story], device_root: Path, device_kind: DeviceKind):
        super().__init__()
        self.stories = stories
        self.device_root = device_root
        self.device_kind = device_kind

    def run(self):
        try:
            count = sync_stories(
                self.stories, self.device_root, self.device_kind, self.log_message.emit
            )
        except Exception as e:  # pragma: no cover - surfaced to user in log
            self.failed.emit(str(e))
            return
        self.finished_ok.emit(count)


class AuldwynSync(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Auldwyn Library Sync")
        self.resize(760, 640)
        self.setStyleSheet(f"background-color: {INK}; color: {CREAM};")

        self.stories: list[Story] = []
        self.device_root: Path | None = None
        self.device_kind: DeviceKind | None = None
        self._sync_thread: SyncWorker | None = None
        self._catalog_thread: CatalogWorker | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(16)

        # --- header (text-only wordmark -- no bundled font/logo assets;
        # this app is a thin network client now, see module docstrings) ---
        header = QHBoxLayout()
        wordmark = QLabel("AULDWYN")
        wordmark.setStyleSheet(
            f"color: {GOLD}; font-size: 28px; font-weight: 700; letter-spacing: 4px;"
        )
        header.addWidget(wordmark)
        header.addStretch()
        refresh_catalog_btn = QPushButton("↻ Refresh")
        refresh_catalog_btn.setCursor(Qt.PointingHandCursor)
        refresh_catalog_btn.setStyleSheet(
            f"QPushButton {{ background-color: transparent; color: {MUTED}; border: none; }}"
            f"QPushButton:hover {{ color: {CREAM}; }}"
        )
        refresh_catalog_btn.clicked.connect(self.reload_catalog)
        header.addWidget(refresh_catalog_btn)
        root.addLayout(header)

        subtitle = QLabel("Pick which stories to send to your eReader, then sync.")
        subtitle.setStyleSheet(f"color: {MUTED}; font-size: 13px;")
        root.addWidget(subtitle)

        # --- device status ---
        self.device_banner = QLabel()
        self.device_banner.setStyleSheet(
            f"background-color: {ACCENT}; color: {CREAM}; padding: 10px 14px;"
            f"border-radius: 6px; font-size: 13px;"
        )
        root.addWidget(self.device_banner)

        # --- story list ---
        self.list_widget = QListWidget()
        self.list_widget.setSpacing(6)
        self.list_widget.setStyleSheet(
            f"""
            QListWidget {{
                background-color: {PANEL};
                border: 1px solid {ACCENT};
                border-radius: 8px;
                padding: 6px;
            }}
            QListWidget::item {{
                background-color: transparent;
                border-bottom: 1px solid {ACCENT};
            }}
            QListWidget::item:selected {{ background-color: {ACCENT}; }}
            """
        )
        root.addWidget(self.list_widget, stretch=1)

        # --- buttons ---
        btn_row = QHBoxLayout()
        self.refresh_btn = QPushButton("Detect eReader")
        self.sync_btn = QPushButton("Sync to eReader")
        for b in (self.refresh_btn, self.sync_btn):
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(38)
        self.refresh_btn.setStyleSheet(
            f"QPushButton {{ background-color: {ACCENT}; color: {CREAM}; "
            f"border: 1px solid {GOLD}; border-radius: 6px; padding: 0 16px; }}"
            f"QPushButton:hover {{ background-color: #3a3024; }}"
        )
        self.sync_btn.setStyleSheet(
            f"QPushButton {{ background-color: {GOLD}; color: {INK}; "
            f"border: none; border-radius: 6px; padding: 0 16px; font-weight: 600; }}"
            f"QPushButton:hover {{ background-color: #d8b876; }}"
            f"QPushButton:disabled {{ background-color: #55503f; color: #221d16; }}"
        )
        self.refresh_btn.clicked.connect(self.detect_device)
        self.sync_btn.clicked.connect(self.do_sync)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.sync_btn)
        root.addLayout(btn_row)

        # --- log ---
        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setFixedHeight(120)
        self.log_box.setStyleSheet(
            f"background-color: {PANEL}; color: {MUTED}; border: 1px solid {ACCENT};"
            f"border-radius: 6px; font-family: monospace; font-size: 12px;"
        )
        root.addWidget(self.log_box)

        self.reload_catalog()
        self.detect_device()

    def reload_catalog(self):
        self._log(f"Fetching catalog from {API_URL}…")
        self.refresh_btn.setEnabled(False)

        self._catalog_thread = CatalogWorker()
        self._catalog_thread.log_message.connect(self._log)
        self._catalog_thread.loaded.connect(self._on_catalog_loaded)
        self._catalog_thread.failed.connect(self._on_catalog_failed)
        self._catalog_thread.start()

    def _on_catalog_loaded(self, stories: list[Story]):
        self.stories = stories
        self._populate_list()
        self.refresh_btn.setEnabled(True)

    def _on_catalog_failed(self, message: str):
        self.stories = []
        self._log(f"✗ Could not reach the library: {message}")
        self.list_widget.clear()
        self.refresh_btn.setEnabled(True)

    def _populate_list(self):
        self.list_widget.clear()
        for story in self.stories:
            item = QListWidgetItem()
            item.setSizeHint(QSize(0, 96))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            item.setData(Qt.UserRole, story)
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, self._story_row(story))

    def _story_row(self, story: Story) -> QWidget:
        row = QWidget()
        row.setStyleSheet("background: transparent;")
        h = QHBoxLayout(row)
        h.setContentsMargins(6, 6, 10, 6)

        cover = QLabel()
        try:
            cover_path = get_cached_cover(story)
            pixmap = QPixmap(str(cover_path)).scaledToHeight(84, Qt.SmoothTransformation)
        except requests.RequestException:
            pixmap = QPixmap()  # blank -- cover fetch failed, don't block the row on it
        cover.setPixmap(pixmap)
        cover.setFixedWidth(58)
        cover.setFixedHeight(84)
        cover.setScaledContents(False)
        cover.setAlignment(Qt.AlignCenter)
        cover.setStyleSheet(f"background-color: {ACCENT}; border-radius: 3px;")
        h.addWidget(cover)

        text_col = QVBoxLayout()
        title = QLabel(story.title)
        title.setStyleSheet(f"color: {CREAM}; font-size: 15px; font-weight: 600;")
        author = QLabel(f"by {story.author}  ·  updated {story.updated[:10]}")
        author.setStyleSheet(f"color: {GOLD}; font-size: 12px;")
        summary = QLabel(story.summary)
        summary.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        summary.setWordWrap(True)
        text_col.addWidget(title)
        text_col.addWidget(author)
        text_col.addWidget(summary)
        text_col.addStretch()
        h.addLayout(text_col, stretch=1)
        return row

    def _log(self, msg: str):
        self.log_box.appendPlainText(msg)

    def detect_device(self):
        devices = find_devices()
        if devices:
            # If more than one is plugged in at once, just take the
            # first -- picking between simultaneous devices isn't a
            # case worth a chooser UI for yet.
            self.device_root, self.device_kind = devices[0]
            self.device_banner.setText(
                f"✓ {self.device_kind.label} detected at {self.device_root}"
            )
            self.device_banner.setStyleSheet(
                f"background-color: #2b3a2a; color: {CREAM}; padding: 10px 14px;"
                f"border-radius: 6px; font-size: 13px;"
            )
            self.sync_btn.setEnabled(True)
        else:
            self.device_root = None
            self.device_kind = None
            self.device_banner.setText(
                "✕ No eReader detected — plug in your Kobo or Kindle over USB "
                "and click Detect eReader"
            )
            self.device_banner.setStyleSheet(
                f"background-color: #3a2a2a; color: {CREAM}; padding: 10px 14px;"
                f"border-radius: 6px; font-size: 13px;"
            )
            self.sync_btn.setEnabled(False)

    def selected_stories(self) -> list[Story]:
        selected = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item.checkState() == Qt.Checked:
                selected.append(item.data(Qt.UserRole))
        return selected

    def do_sync(self):
        if not self.device_root or not self.device_kind:
            return
        stories = self.selected_stories()
        if not stories:
            self._log("Nothing selected.")
            return
        # Detect eReader is disabled too while a sync is in flight --
        # re-detecting mid-sync could swap device_root/device_kind out
        # from under the running thread's own (already-captured) copies,
        # which would leave the banner pointing somewhere the sync isn't
        # actually writing to.
        self.sync_btn.setEnabled(False)
        self.refresh_btn.setEnabled(False)

        self._sync_thread = SyncWorker(stories, self.device_root, self.device_kind)
        self._sync_thread.log_message.connect(self._log)
        self._sync_thread.finished_ok.connect(self._on_sync_finished)
        self._sync_thread.failed.connect(self._on_sync_failed)
        self._sync_thread.start()

    def _on_sync_finished(self, count: int):
        self.sync_btn.setEnabled(True)
        self.refresh_btn.setEnabled(True)

    def _on_sync_failed(self, message: str):
        self._log(f"Error: {message}")
        self.sync_btn.setEnabled(True)
        self.refresh_btn.setEnabled(True)


def main():
    import sys

    app = QApplication(sys.argv)
    win = AuldwynSync()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
