from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from downloader_app.config import (
    APP_DATA_DIR,
    AUDIO_DIR,
    CONVERTED_DIR,
    DEFAULT_AUDIO_FORMAT,
    DEFAULT_VIDEO_FORMAT,
    VIDEO_DIR,
)


@dataclass(slots=True)
class AppSettings:
    audio_format: str = DEFAULT_AUDIO_FORMAT
    video_format: str = DEFAULT_VIDEO_FORMAT
    download_kind: str = "audio"
    search_limit: int = 10
    audio_dir: str = str(AUDIO_DIR)
    video_dir: str = str(VIDEO_DIR)
    converted_dir: str = str(CONVERTED_DIR)


@dataclass(slots=True)
class DownloadHistoryEntry:
    url: str
    title: str
    media_type: str
    output_format: str
    file_path: str


@dataclass(slots=True)
class AppState:
    settings: AppSettings = field(default_factory=AppSettings)
    downloads: list[DownloadHistoryEntry] = field(default_factory=list)


class AppStateStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or APP_DATA_DIR / "state.json"

    def load(self) -> AppState:
        if not self.path.exists():
            return AppState()

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return AppState()

        settings = self._load_settings(raw.get("settings", {}))
        downloads = self._load_downloads(raw.get("downloads", []))
        return AppState(settings=settings, downloads=downloads)

    def save(self, state: AppState) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "settings": asdict(state.settings),
            "downloads": [asdict(item) for item in state.downloads],
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _load_settings(self, raw: Any) -> AppSettings:
        if not isinstance(raw, dict):
            return AppSettings()

        defaults = AppSettings()
        return AppSettings(
            audio_format=str(raw.get("audio_format") or defaults.audio_format),
            video_format=str(raw.get("video_format") or defaults.video_format),
            download_kind=str(raw.get("download_kind") or defaults.download_kind),
            search_limit=self._coerce_limit(raw.get("search_limit"), defaults.search_limit),
            audio_dir=str(raw.get("audio_dir") or defaults.audio_dir),
            video_dir=str(raw.get("video_dir") or defaults.video_dir),
            converted_dir=str(raw.get("converted_dir") or defaults.converted_dir),
        )

    def _load_downloads(self, raw: Any) -> list[DownloadHistoryEntry]:
        if not isinstance(raw, list):
            return []

        downloads: list[DownloadHistoryEntry] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            file_path = str(item.get("file_path") or "").strip()
            if not url or not file_path:
                continue
            downloads.append(
                DownloadHistoryEntry(
                    url=url,
                    title=str(item.get("title") or "Sem titulo"),
                    media_type=str(item.get("media_type") or "audio"),
                    output_format=str(item.get("output_format") or "mp3"),
                    file_path=file_path,
                )
            )
        return downloads

    def _coerce_limit(self, value: Any, default: int) -> int:
        try:
            return max(1, min(50, int(value)))
        except (TypeError, ValueError):
            return default
