import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from downloader_app.config import AUDIO_DIR
from downloader_app.models import DownloadRequest
from downloader_app.services.youtube_audio import MediaService


def get_link() -> str:
    if len(sys.argv) > 1 and sys.argv[1].strip():
        return sys.argv[1].strip()

    typed_link = input("Cole o link do YouTube: ").strip()
    if not typed_link:
        raise ValueError("Nenhum link foi informado.")
    return typed_link


def cb(update):
    try:
        print("[UPDATE]", update.stage, f"{update.percent:.1f}%", update.message, update.downloaded_text or "")
    except Exception:
        print("[CALLBACK]", update)


if __name__ == "__main__":
    svc = MediaService(callback=cb)
    try:
        link = get_link()
        req = DownloadRequest(url=link, destination=AUDIO_DIR, media_type="audio", output_format="mp3")
        svc.download(req)
    except Exception as e:
        print("[ERROR]", e)
        sys.exit(1)
    print("[DONE]")
