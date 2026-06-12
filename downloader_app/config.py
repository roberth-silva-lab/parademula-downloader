from __future__ import annotations

from pathlib import Path
import os


APP_NAME = "ParaDeMula Downloader"
APP_TAGLINE = "Para de mula guri, baixa logo!"
DEFAULT_AUDIO_FORMAT = "mp3"
DEFAULT_VIDEO_FORMAT = "mp4"
SUPPORTED_AUDIO_FORMATS = ("mp3", "m4a")
SUPPORTED_VIDEO_FORMATS = ("mp4", "webm")

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DATA_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_NAME
DOWNLOAD_DIR = Path.home() / "Music" / APP_NAME
AUDIO_DIR = DOWNLOAD_DIR / "audios"
VIDEO_DIR = Path.home() / "Videos" / APP_NAME
CONVERTED_DIR = DOWNLOAD_DIR / "convertidos_mp3"


def ensure_directories() -> None:
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    CONVERTED_DIR.mkdir(parents=True, exist_ok=True)
