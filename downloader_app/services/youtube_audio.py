import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from yt_dlp import YoutubeDL

from downloader_app.models import ConversionRequest, DownloadRequest, ProgressUpdate, SearchResult


class MediaService:
    ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*m")

    def __init__(self, callback=None):
        self.callback = callback
        self.ffmpeg_executable, self.ffprobe_executable = self._ensure_ffmpeg()
    
    def _candidate_ffmpeg_dirs(self) -> list[Path]:
        candidates: list[Path] = []

        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
            candidates.extend([exe_dir, exe_dir / "_internal", Path(getattr(sys, "_MEIPASS", exe_dir))])
        else:
            project_root = Path(__file__).resolve().parents[2]
            candidates.extend(
                [
                    project_root / "ffmpeg",
                    project_root / "ffmpeg" / "bin",
                    Path.cwd(),
                    Path.cwd() / "ffmpeg",
                    Path.cwd() / "ffmpeg" / "bin",
                ]
            )

        fallback_dir = Path(r"C:\ffmpeg\bin")
        candidates.append(fallback_dir)

        unique_candidates: list[Path] = []
        seen: set[str] = set()
        for candidate in candidates:
            key = str(candidate).lower()
            if key not in seen:
                unique_candidates.append(candidate)
                seen.add(key)
        return unique_candidates

    def _ensure_ffmpeg(self) -> tuple[str, str]:
        ffmpeg_path = shutil.which("ffmpeg")
        ffprobe_path = shutil.which("ffprobe")
        if ffmpeg_path and ffprobe_path:
            return ffmpeg_path, ffprobe_path

        for candidate_dir in self._candidate_ffmpeg_dirs():
            ffmpeg_candidate = candidate_dir / "ffmpeg.exe"
            ffprobe_candidate = candidate_dir / "ffprobe.exe"
            if ffmpeg_candidate.exists() and ffprobe_candidate.exists():
                os.environ["PATH"] = str(candidate_dir) + os.pathsep + os.environ.get("PATH", "")
                return str(ffmpeg_candidate), str(ffprobe_candidate)

        if not ffmpeg_path or not ffprobe_path:
            raise RuntimeError("FFmpeg nao encontrado no PATH.")
        return ffmpeg_path, ffprobe_path

    def _clean_message(self, text: Any) -> str:
        return self.ANSI_ESCAPE_RE.sub("", str(text or "")).strip()

    def _normalize_url(self, raw_url: str) -> str:
        parsed = urlparse(raw_url.strip())
        host = (parsed.netloc or "").lower()
        query = parse_qs(parsed.query)

        if "youtu.be" in host and parsed.path.strip("/"):
            video_id = parsed.path.strip("/").split("/")[0]
            return f"https://www.youtube.com/watch?v={video_id}"

        if "youtube.com" not in host:
            return raw_url.strip()

        if parsed.path == "/watch" and query.get("v"):
            normalized_query = {"v": query["v"][0]}
            return urlunparse(
                (
                    parsed.scheme or "https",
                    "www.youtube.com",
                    "/watch",
                    "",
                    urlencode(normalized_query),
                    "",
                )
            )

        return raw_url.strip()

    def _detect_browser_for_cookies(self) -> str | None:
        candidates = (
            ("edge", "msedge"),
            ("chrome", "chrome"),
            ("brave", "brave"),
            ("firefox", "firefox"),
        )
        for browser_name, executable in candidates:
            if shutil.which(executable):
                return browser_name
        return None

    def _entry_url(self, entry: dict[str, Any]) -> str:
        raw_url = str(entry.get("webpage_url") or entry.get("url") or "").strip()
        if raw_url.startswith("http://") or raw_url.startswith("https://"):
            return self._normalize_url(raw_url)

        video_id = str(entry.get("id") or raw_url).strip()
        if video_id:
            return f"https://www.youtube.com/watch?v={video_id}"
        return ""

    def _entry_thumbnail(self, entry: dict[str, Any]) -> str:
        thumbnail = str(entry.get("thumbnail") or "").strip()
        if thumbnail:
            return thumbnail

        thumbnails = entry.get("thumbnails") or []
        if isinstance(thumbnails, list):
            for item in reversed(thumbnails):
                if isinstance(item, dict):
                    url = str(item.get("url") or "").strip()
                    if url:
                        return url
        return ""

    def search_youtube(self, query: str, limit: int = 10) -> tuple[SearchResult, ...]:
        clean_query = query.strip()
        if len(clean_query) < 2:
            return ()

        ydl_opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "skip_download": True,
            "noplaylist": True,
            "default_search": "ytsearch",
            "http_headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
                "Referer": "https://www.youtube.com/",
            },
            "extractor_args": {
                "youtube": {
                    "player_client": ["android", "web"],
                }
            },
        }

        with YoutubeDL(ydl_opts) as ydl:
            data = ydl.extract_info(f"ytsearch{limit}:{clean_query}", download=False)

        entries = data.get("entries", []) if isinstance(data, dict) else []
        results: list[SearchResult] = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue

            url = self._entry_url(entry)
            title = self._clean_message(entry.get("title") or "Sem titulo")
            if not url or not title:
                continue

            duration = entry.get("duration")
            if not isinstance(duration, int):
                duration = None

            channel = self._clean_message(
                entry.get("channel")
                or entry.get("uploader")
                or entry.get("creator")
                or ""
            )
            results.append(
                SearchResult(
                    title=title,
                    url=url,
                    channel=channel,
                    duration_seconds=duration,
                    thumbnail_url=self._entry_thumbnail(entry),
                )
            )

        return tuple(results)

    def _send_status(
        self,
        msg: str,
        *,
        stage: str = "processing",
        percent: float = 0.0,
        downloaded_text: str = "",
        speed_text: str = "",
        filename: str | None = None,
        final_path: Any = None,
    ) -> None:
        if not self.callback:
            return

        update = ProgressUpdate(
            stage=stage,
            message=self._clean_message(msg),
            percent=percent,
            filename=filename,
            speed_text=self._clean_message(speed_text),
            downloaded_text=self._clean_message(downloaded_text),
            final_path=final_path,
        )
        self.callback(update)

    def _progress_hook(self, data: dict[str, Any]) -> None:
        status = data.get("status")
        filename = data.get("filename")

        if status == "downloading":
            percent_raw = str(data.get("_percent_str", "0")).replace("%", "").strip()
            downloaded = str(data.get("_downloaded_bytes_str", "") or "").strip()
            total = str(data.get("_total_bytes_str", "") or data.get("_total_bytes_estimate_str", "") or "").strip()
            speed = str(data.get("_speed_str", "") or "").strip()

            try:
                percent = float(percent_raw)
            except ValueError:
                percent = 0.0

            downloaded_text = downloaded if not total else f"{downloaded} de {total}"
            self._send_status(
                "Baixando arquivo...",
                stage="downloading",
                percent=percent,
                downloaded_text=downloaded_text,
                speed_text=speed,
                filename=filename,
            )
        elif status == "finished":
            self._send_status(
                "Download concluido. Preparando arquivo final...",
                stage="processing",
                percent=95.0,
                filename=filename,
            )

    def _build_ydl_opts(
        self,
        output_template: str,
        media_type: str,
        output_format: str,
        *,
        player_clients: list[str],
        use_browser_cookies: bool = False,
    ) -> dict[str, Any]:
        if media_type == "video":
            format_selector = (
                f"bestvideo[ext={output_format}]+bestaudio[ext=m4a]/best[ext={output_format}]/best"
            )
            postprocessors: list[dict[str, Any]] = [
                {"key": "FFmpegMetadata"},
            ]
            merge_output_format = output_format
        else:
            format_selector = "bestaudio[ext=m4a]/bestaudio[acodec^=opus]/bestaudio/best"
            postprocessors = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": output_format,
                    "preferredquality": "0",
                }
            ]
            merge_output_format = None

        opts: dict[str, Any] = {
            "format": format_selector,
            "outtmpl": output_template,
            "postprocessors": postprocessors,
            "merge_output_format": merge_output_format,
            "writethumbnail": False,
            "embedthumbnail": False,
            "addmetadata": True,
            "http_headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
                "Referer": "https://www.youtube.com/",
            },
            "nocheckcertificate": True,
            "geo_bypass": True,
            "quiet": False,
            "no_warnings": False,
            "noplaylist": True,
            "retries": 10,
            "file_access_retries": 3,
            "fragment_retries": 10,
            "concurrent_fragment_downloads": 1,
            "extractor_args": {
                "youtube": {
                    "player_client": player_clients,
                }
            },
            "progress_hooks": [self._progress_hook],
        }

        node_exec = shutil.which("node")
        if node_exec:
            opts["js_runtimes"] = {"node": {"executable": node_exec}}

        if use_browser_cookies:
            browser_name = self._detect_browser_for_cookies()
            if browser_name:
                opts["cookiesfrombrowser"] = (browser_name,)

        return opts

    def _download_with_fallbacks(
        self,
        url: str,
        media_type: str,
        output_format: str,
        output_template: str,
    ) -> None:
        attempts = [
            {
                "label": "Tentando modo padrao...",
                "player_clients": ["android", "tv"],
                "use_browser_cookies": False,
            },
            {
                "label": "Tentando modo alternativo para evitar bloqueio 403...",
                "player_clients": ["tv_embedded", "android_sdkless", "web_safari"],
                "use_browser_cookies": False,
            },
            {
                "label": "Tentando novamente com cookies do navegador...",
                "player_clients": ["android", "web"],
                "use_browser_cookies": True,
            },
        ]

        last_error: Exception | None = None
        for index, attempt in enumerate(attempts):
            self._send_status(attempt["label"], stage="starting", percent=0.0)
            try:
                ydl_opts = self._build_ydl_opts(
                    output_template,
                    media_type,
                    output_format,
                    player_clients=attempt["player_clients"],
                    use_browser_cookies=attempt["use_browser_cookies"],
                )
                with YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                return
            except Exception as exc:
                last_error = exc
                message = self._clean_message(exc)
                if index < len(attempts) - 1 and "403" in message:
                    self._send_status(
                        "YouTube bloqueou esta tentativa. Vou tentar outro modo automaticamente.",
                        stage="processing",
                        percent=0.0,
                        downloaded_text=message,
                    )
                    continue
                raise

        if last_error:
            raise last_error

    def download(self, request: DownloadRequest) -> None:
        if not request.destination:
            raise ValueError("Pasta de destino nao informada.")

        normalized_url = self._normalize_url(request.url)
        os.makedirs(request.destination, exist_ok=True)
        self._send_status("Iniciando download...", stage="starting", percent=0.0, downloaded_text=normalized_url)

        output_template = os.path.join(str(request.destination), "%(artist)s - %(title)s.%(ext)s")

        try:
            self._download_with_fallbacks(
                normalized_url,
                request.media_type,
                request.output_format,
                output_template,
            )
            self._send_status("Download concluido.", stage="finished", percent=100.0, final_path=request.destination)
        except Exception as exc:
            self._send_status("Erro no download.", stage="error", percent=0.0, downloaded_text=self._clean_message(exc))
            raise

    def convert_to_mp3(self, request: ConversionRequest) -> Path:
        source_file = request.source_file.expanduser().resolve()
        destination = request.destination.expanduser().resolve()

        if not source_file.exists():
            raise FileNotFoundError("Arquivo selecionado nao foi encontrado.")

        destination.mkdir(parents=True, exist_ok=True)
        output_file = destination / f"{source_file.stem}.mp3"

        self._send_status("Iniciando conversao para MP3...", stage="starting", percent=0.0, filename=source_file.name)

        command = [
            self.ffmpeg_executable,
            "-y",
            "-i",
            str(source_file),
            "-vn",
            "-codec:a",
            "libmp3lame",
            "-q:a",
            "0",
            str(output_file),
        ]

        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

        if process.returncode != 0:
            error_text = self._clean_message(process.stderr or process.stdout)
            self._send_status("Erro na conversao.", stage="error", percent=0.0, downloaded_text=error_text)
            raise RuntimeError(error_text or "Falha ao converter o arquivo para MP3.")

        self._send_status(
            "Conversao concluida.",
            stage="finished",
            percent=100.0,
            filename=output_file.name,
            final_path=output_file,
        )
        return output_file
