from __future__ import annotations

import ctypes
from pathlib import Path


class LocalAudioPlayer:
    def __init__(self) -> None:
        self._winmm = ctypes.WinDLL("winmm")
        self._alias = "parademula_player"
        self._current_file: Path | None = None
        self._is_open = False

    @property
    def current_file(self) -> Path | None:
        return self._current_file

    def _send(self, command: str) -> str:
        buffer = ctypes.create_unicode_buffer(512)
        result = self._winmm.mciSendStringW(command, buffer, len(buffer), None)
        if result != 0:
            error = ctypes.create_unicode_buffer(512)
            self._winmm.mciGetErrorStringW(result, error, len(error))
            raise RuntimeError(error.value or f"Erro MCI {result}")
        return buffer.value

    def load(self, file_path: Path) -> None:
        resolved = file_path.expanduser().resolve()
        if not resolved.exists():
            raise FileNotFoundError("Arquivo de audio nao encontrado.")

        self.close()
        self._send(f'open "{resolved}" type mpegvideo alias {self._alias}')
        self._current_file = resolved
        self._is_open = True

    def play(self, file_path: Path | None = None) -> None:
        if file_path is not None:
            self.load(file_path)
        if not self._is_open:
            raise RuntimeError("Nenhum audio carregado.")
        self._send(f"play {self._alias}")

    def pause(self) -> None:
        if self._is_open:
            self._send(f"pause {self._alias}")

    def resume(self) -> None:
        if self._is_open:
            self._send(f"resume {self._alias}")

    def stop(self) -> None:
        if self._is_open:
            self._send(f"stop {self._alias}")
            self._send(f"seek {self._alias} to start")

    def close(self) -> None:
        if self._is_open:
            try:
                self._send(f"close {self._alias}")
            finally:
                self._is_open = False
                self._current_file = None

    def status(self) -> str:
        if not self._is_open:
            return "stopped"
        return self._send(f"status {self._alias} mode") or "unknown"

    def position_ms(self) -> int:
        if not self._is_open:
            return 0
        value = self._send(f"status {self._alias} position")
        return int(value or 0)

    def length_ms(self) -> int:
        if not self._is_open:
            return 0
        value = self._send(f"status {self._alias} length")
        return int(value or 0)
