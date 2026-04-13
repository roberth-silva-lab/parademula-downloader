from __future__ import annotations

from pathlib import Path


APP_NAME = "ParaDeMula Downloader"
APP_TAGLINE = "Para de mula guri, baixa logo!"
DEFAULT_AUDIO_FORMAT = "mp3"
DEFAULT_VIDEO_FORMAT = "mp4"
SUPPORTED_AUDIO_FORMATS = ("mp3", "m4a")
SUPPORTED_VIDEO_FORMATS = ("mp4", "webm")

BASE_DIR = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = BASE_DIR / "downloads"
AUDIO_DIR = DOWNLOAD_DIR / "audios"
VIDEO_DIR = DOWNLOAD_DIR / "videos"
CONVERTED_DIR = DOWNLOAD_DIR / "convertidos_mp3"


def ensure_directories() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    CONVERTED_DIR.mkdir(parents=True, exist_ok=True)
