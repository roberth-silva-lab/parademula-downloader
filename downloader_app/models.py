from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(slots=True)
class DownloadRequest:
    url: str
    destination: Path
    media_type: str = "audio"
    output_format: str = "mp3"


@dataclass(slots=True)
class ConversionRequest:
    source_file: Path
    destination: Path
    output_format: str = "mp3"


@dataclass(slots=True)
class ProgressUpdate:
    stage: str
    message: str
    percent: float = 0.0
    filename: Optional[str] = None
    speed_text: str = ""
    downloaded_text: str = ""
    final_path: Optional[Path] = None
