from __future__ import annotations

import os
import queue
import re
import threading
import tkinter as tk
import unicodedata
import urllib.request
from io import BytesIO
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.parse import urlparse

from downloader_app.config import (
    APP_NAME,
    APP_TAGLINE,
    AUDIO_DIR,
    BASE_DIR,
    CONVERTED_DIR,
    DEFAULT_AUDIO_FORMAT,
    DEFAULT_VIDEO_FORMAT,
    SUPPORTED_AUDIO_FORMATS,
    SUPPORTED_VIDEO_FORMATS,
    VIDEO_DIR,
)
from downloader_app.models import (
    ConversionRequest,
    DownloadQueueItem,
    DownloadRequest,
    ProgressUpdate,
    QueueItemUpdate,
    SearchResult,
    SearchUpdate,
)
from downloader_app.services.youtube_audio import MediaService
from downloader_app.services.local_player import LocalAudioPlayer
from downloader_app.services.app_state import AppState, AppStateStore, DownloadHistoryEntry

try:
    from PIL import Image, ImageTk
except Exception:
    Image = None
    ImageTk = None


class MainWindow:
    BG = "#f7efe0"
    PANEL = "#fff9f0"
    HERO = "#e7cfa8"
    HERO_ACCENT = "#9d5c2f"
    CARD = "#fffdf8"
    TEXT = "#2f2418"
    MUTED = "#6f5a45"
    PRIMARY = "#a85d33"
    PRIMARY_ACTIVE = "#c7713f"
    SECONDARY = "#eadbc5"
    SECONDARY_ACTIVE = "#f1e5d3"
    SUCCESS = "#6f9d6f"
    BORDER = "#dbc7a8"

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.geometry("920x680")
        self.root.minsize(780, 620)
        self.root.configure(bg=self.BG)

        self._queue: queue.Queue[ProgressUpdate | SearchUpdate | QueueItemUpdate] = queue.Queue()
        self._service = MediaService(self._queue.put)
        self._player = LocalAudioPlayer()
        self._state_store = AppStateStore()
        self._state: AppState = self._state_store.load()
        self._worker_thread: threading.Thread | None = None
        self._search_thread: threading.Thread | None = None
        self._logo_image = None
        self._hero_glow_phase = 0
        self._search_results: tuple[SearchResult, ...] = ()
        self._selected_result: SearchResult | None = None
        self._settings_window: tk.Toplevel | None = None
        self._result_cards: dict[str, tk.Frame] = {}
        self._result_buttons: dict[str, tk.Button] = {}
        self._result_subtitles: dict[str, tk.Label] = {}
        self._result_selected_vars: dict[str, tk.BooleanVar] = {}
        self._thumbnail_images: dict[str, object] = {}
        self._download_items: list[DownloadQueueItem] = []
        self._queue_cards: dict[str, tk.Frame] = {}
        self._queue_status_labels: dict[str, tk.Label] = {}
        self._queue_percent_labels: dict[str, tk.Label] = {}
        self._active_download_url: str = ""
        self._active_queue_item_id: str = ""
        self._library_files: list[Path] = []

        self.mode_var = tk.StringVar(value="download")
        self.download_kind_var = tk.StringVar(value=self._state.settings.download_kind)
        self.url_var = tk.StringVar()
        self.search_status_var = tk.StringVar(value="Pesquise uma musica ou cole um link do YouTube.")
        self.selected_result_var = tk.StringVar(value="")
        self.audio_format_var = tk.StringVar(value=self._state.settings.audio_format)
        self.video_format_var = tk.StringVar(value=self._state.settings.video_format)
        self.search_limit_var = tk.StringVar(value=str(self._state.settings.search_limit))
        self.audio_destination_var = tk.StringVar(value=self._state.settings.audio_dir)
        self.video_destination_var = tk.StringVar(value=self._state.settings.video_dir)
        self.destination_var = tk.StringVar(value=self._state.settings.audio_dir)
        self.local_file_var = tk.StringVar()
        self.convert_destination_var = tk.StringVar(value=self._state.settings.converted_dir)

        self.section_title_var = tk.StringVar()
        self.section_desc_var = tk.StringVar()
        self.primary_button_var = tk.StringVar()

        self.status_var = tk.StringVar(value="")
        self.details_var = tk.StringVar(value="")
        self.progress_var = tk.DoubleVar(value=0.0)
        self.player_title_var = tk.StringVar(value="Nenhuma musica tocando")
        self.player_status_var = tk.StringVar(value="Biblioteca vazia")
        self.player_progress_var = tk.DoubleVar(value=0.0)

        self._build_styles()
        self._build_layout()
        self._bind_shortcuts()
        self.section_title_var.set("Buscar e baixar")
        self.section_desc_var.set("Pesquise por nome ou cole um link do YouTube.")
        self.primary_button_var.set("Baixar selecionado")
        self._sync_download_options()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(150, self._process_events)

    def run(self) -> None:
        self.root.mainloop()

    def _on_close(self) -> None:
        try:
            self._save_settings()
        except Exception:
            pass
        try:
            self._player.close()
        except Exception:
            pass
        self.root.destroy()

    def _build_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Vertical.TScrollbar", troughcolor=self.BG, background=self.SECONDARY, arrowcolor=self.TEXT)
        style.configure("Main.Horizontal.TProgressbar", troughcolor="#eadfcd", background=self.SUCCESS, bordercolor="#eadfcd", lightcolor=self.SUCCESS, darkcolor=self.SUCCESS, thickness=18)

    def _load_logo(self, size: tuple[int, int]) -> object | None:
        logo_path = BASE_DIR / "docs" / "images" / "logo" / "logo.png"
        if not logo_path.exists():
            return None

        if Image is not None and ImageTk is not None:
            try:
                image = Image.open(logo_path).convert("RGBA")
                image.thumbnail(size)
                return ImageTk.PhotoImage(image)
            except Exception:
                pass

        try:
            image = tk.PhotoImage(file=str(logo_path))
            width = max(1, image.width())
            height = max(1, image.height())
            scale = max(1, round(max(width / size[0], height / size[1])))
            return image.subsample(scale, scale)
        except Exception:
            return None

    def _build_layout(self) -> None:
        self.canvas = tk.Canvas(self.root, bg=self.BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)
        self.outer = tk.Frame(self.canvas, bg=self.BG, padx=18, pady=18)

        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        canvas_window = self.canvas.create_window((0, 0), window=self.outer, anchor="nw")

        def _sync_scroll_region(_event=None) -> None:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))

        def _sync_window_width(event) -> None:
            self.canvas.itemconfigure(canvas_window, width=event.width)

        self.outer.bind("<Configure>", _sync_scroll_region)
        self.canvas.bind("<Configure>", _sync_window_width)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self.outer.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_content()

    def _build_header(self) -> None:
        header = tk.Frame(self.outer, bg=self.BG)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        self._logo_image = self._load_logo((72, 72))
        logo_box = tk.Frame(header, bg=self.BG, width=84, height=84)
        logo_box.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 14))
        logo_box.grid_propagate(False)

        if self._logo_image is not None:
            tk.Label(logo_box, image=self._logo_image, bg=self.BG, bd=0).place(relx=0.5, rely=0.5, anchor="center")
        else:
            tk.Label(logo_box, text="PM", bg=self.HERO, fg=self.TEXT, font=("Arial", 20, "bold"), width=4, height=2).place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(header, text=APP_NAME, bg=self.BG, fg=self.TEXT, font=("Arial", 28, "bold")).grid(row=0, column=1, sticky="w")
        tk.Label(header, text=APP_TAGLINE, bg=self.BG, fg=self.MUTED, font=("Arial", 12)).grid(row=1, column=1, sticky="w")
        tk.Button(
            header,
            text="⚙ Configuracoes",
            font=("Arial", 10, "bold"),
            bg=self.SECONDARY,
            fg=self.TEXT,
            activebackground=self.SECONDARY_ACTIVE,
            activeforeground=self.TEXT,
            bd=0,
            padx=14,
            pady=10,
            cursor="hand2",
            command=self._open_settings,
        ).grid(row=0, column=2, rowspan=2, sticky="e")

    def _build_content(self) -> None:
        self.content = tk.Frame(self.outer, bg=self.CARD, bd=0, highlightthickness=1, highlightbackground="#efe3d1", padx=18, pady=18)
        self.content.grid(row=1, column=0, sticky="ew", pady=(16, 0))
        self.content.grid_columnconfigure(0, weight=1)

        tk.Label(self.content, textvariable=self.section_title_var, bg=self.CARD, fg=self.TEXT, font=("Arial", 18, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(
            self.content,
            textvariable=self.section_desc_var,
            bg=self.CARD,
            fg=self.MUTED,
            font=("Arial", 10),
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(4, 14))

        self.youtube_frame = tk.Frame(self.content, bg=self.CARD)
        self.youtube_frame.grid(row=2, column=0, sticky="ew")

        self._build_youtube_form(self.youtube_frame)

    def _build_youtube_form(self, parent: tk.Frame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_columnconfigure(1, weight=0)

        tk.Label(parent, text="Buscar musica ou colar link do YouTube", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.url_entry = tk.Entry(parent, textvariable=self.url_var, relief="solid", bd=1, font=("Arial", 11), bg="white", fg=self.TEXT)
        self.url_entry.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(0, 8), ipady=8)
        self.search_button = tk.Button(parent, text="Pesquisar", font=("Arial", 10, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=14, pady=10, cursor="hand2", command=self._start_youtube_search)
        self.search_button.grid(row=1, column=1, sticky="ew", pady=(0, 8))

        tk.Label(parent, textvariable=self.search_status_var, bg=self.CARD, fg=self.MUTED, font=("Arial", 10), justify="left").grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))

        result_actions = tk.Frame(parent, bg=self.CARD)
        result_actions.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        result_actions.grid_columnconfigure(3, weight=1)
        tk.Button(result_actions, text="Selecionar todos", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=8, cursor="hand2", command=self._select_all_results).grid(row=0, column=0, sticky="w", padx=(0, 8))
        tk.Button(result_actions, text="Limpar selecao", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=8, cursor="hand2", command=self._clear_result_selection).grid(row=0, column=1, sticky="w", padx=(0, 8))
        tk.Button(result_actions, text="Baixar selecionadas", font=("Arial", 9, "bold"), bg=self.PRIMARY, fg="white", activebackground=self.PRIMARY_ACTIVE, activeforeground="white", bd=0, padx=12, pady=8, cursor="hand2", command=self._enqueue_selected_results).grid(row=0, column=2, sticky="w")

        self.results_frame = tk.Frame(parent, bg=self.CARD)
        self.results_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.results_frame.grid_columnconfigure(0, weight=1)

        self.selected_label = tk.Label(parent, textvariable=self.selected_result_var, bg=self.CARD, fg=self.HERO_ACCENT, font=("Arial", 10, "bold"), justify="left")
        self.selected_label.grid(row=5, column=0, columnspan=2, sticky="w", pady=(0, 10))

        self.youtube_hint = tk.Label(parent, text="Enter pesquisa; se for link, baixa direto com as configuracoes atuais.", bg=self.CARD, fg=self.HERO_ACCENT, font=("Arial", 10, "bold"))
        self.youtube_hint.grid(row=6, column=0, columnspan=2, sticky="w", pady=(2, 12))

        self.queue_frame = tk.Frame(parent, bg=self.CARD)
        self.queue_frame.grid(row=7, column=0, columnspan=2, sticky="ew")
        self.queue_frame.grid_columnconfigure(0, weight=1)

        self._build_player(parent, row=8)

    def _build_player(self, parent: tk.Frame, row: int) -> None:
        player = tk.Frame(parent, bg="#f8f3eb", bd=0, highlightthickness=1, highlightbackground="#eadbc5", padx=12, pady=12)
        player.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        player.grid_columnconfigure(0, weight=1)

        tk.Label(player, text="Player local", bg="#f8f3eb", fg=self.TEXT, font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(player, textvariable=self.player_title_var, bg="#f8f3eb", fg=self.TEXT, font=("Arial", 10, "bold"), anchor="w").grid(row=1, column=0, sticky="ew", pady=(8, 2))
        tk.Label(player, textvariable=self.player_status_var, bg="#f8f3eb", fg=self.MUTED, font=("Arial", 9), anchor="w").grid(row=2, column=0, sticky="ew")
        ttk.Progressbar(player, style="Main.Horizontal.TProgressbar", maximum=100, variable=self.player_progress_var).grid(row=3, column=0, sticky="ew", pady=(8, 8))

        controls = tk.Frame(player, bg="#f8f3eb")
        controls.grid(row=4, column=0, sticky="ew")
        tk.Button(controls, text="Pausar", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=7, cursor="hand2", command=self._pause_player).pack(side="left", padx=(0, 8))
        tk.Button(controls, text="Continuar", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=7, cursor="hand2", command=self._resume_player).pack(side="left", padx=(0, 8))
        tk.Button(controls, text="Parar", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=7, cursor="hand2", command=self._stop_player).pack(side="left", padx=(0, 8))
        tk.Button(controls, text="Atualizar biblioteca", font=("Arial", 9, "bold"), bg=self.PRIMARY, fg="white", activebackground=self.PRIMARY_ACTIVE, activeforeground="white", bd=0, padx=12, pady=7, cursor="hand2", command=self._refresh_library).pack(side="right")

        self.library_frame = tk.Frame(player, bg="#f8f3eb")
        self.library_frame.grid(row=5, column=0, sticky="ew", pady=(10, 0))
        self.library_frame.grid_columnconfigure(0, weight=1)
        self._refresh_library()

    def _build_convert_form(self, parent: tk.Frame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_columnconfigure(1, weight=0)

        tk.Label(parent, text="Arquivo do seu computador", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.local_file_entry = tk.Entry(parent, textvariable=self.local_file_var, relief="solid", bd=1, font=("Arial", 11), bg="white", fg=self.TEXT)
        self.local_file_entry.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(0, 14), ipady=8)
        tk.Button(parent, text="Escolher arquivo", font=("Arial", 10, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=14, pady=10, cursor="hand2", command=self._choose_local_file).grid(row=1, column=1, sticky="ew", pady=(0, 14))

        tk.Label(parent, text="Salvar MP3 em", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.convert_destination_entry = tk.Entry(parent, textvariable=self.convert_destination_var, relief="solid", bd=1, font=("Arial", 11), bg="white", fg=self.TEXT)
        self.convert_destination_entry.grid(row=3, column=0, sticky="ew", padx=(0, 10), pady=(0, 14), ipady=8)
        tk.Button(parent, text="Escolher pasta", font=("Arial", 10, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=14, pady=10, cursor="hand2", command=self._choose_convert_folder).grid(row=3, column=1, sticky="ew", pady=(0, 14))

        tk.Label(parent, text="Selecione um arquivo de audio ou video e gere um novo MP3 com poucos cliques.", bg=self.CARD, fg=self.MUTED, font=("Arial", 10), justify="left").grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 10))
        tk.Label(parent, text="Dica: pressione Enter para converter sem clicar no botao.", bg=self.CARD, fg=self.HERO_ACCENT, font=("Arial", 10, "bold")).grid(row=5, column=0, columnspan=2, sticky="w", pady=(0, 12))

        convert_actions = tk.Frame(parent, bg=self.CARD)
        convert_actions.grid(row=6, column=0, columnspan=2, sticky="ew")
        convert_actions.grid_columnconfigure(0, weight=1)
        convert_actions.grid_columnconfigure(1, weight=1)

        self.primary_convert_button = tk.Button(
            convert_actions,
            text="Converter para MP3",
            font=("Arial", 12, "bold"),
            bg=self.PRIMARY,
            fg="white",
            activebackground=self.PRIMARY_ACTIVE,
            activeforeground="white",
            bd=0,
            padx=16,
            pady=14,
            cursor="hand2",
            command=self._start_local_conversion,
        )
        self.primary_convert_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        tk.Button(convert_actions, text="Abrir pasta", font=("Arial", 11, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=14, pady=14, cursor="hand2", command=self._open_convert_destination).grid(row=0, column=1, sticky="ew")

    def _open_settings(self) -> None:
        if self._settings_window is not None and self._settings_window.winfo_exists():
            self._settings_window.lift()
            self._settings_window.focus_set()
            return

        settings = tk.Toplevel(self.root)
        self._settings_window = settings
        settings.title("Configuracoes")
        settings.geometry("760x560")
        settings.minsize(680, 500)
        settings.configure(bg=self.BG)
        settings.transient(self.root)

        container = tk.Frame(settings, bg=self.BG, padx=18, pady=18)
        container.pack(fill="both", expand=True)
        container.grid_columnconfigure(0, weight=1)

        tk.Label(container, text="Configuracoes", bg=self.BG, fg=self.TEXT, font=("Arial", 20, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(container, text="Defina como os downloads e conversoes devem ser salvos.", bg=self.BG, fg=self.MUTED, font=("Arial", 10)).grid(row=1, column=0, sticky="w", pady=(4, 14))

        download = tk.Frame(container, bg=self.CARD, bd=0, highlightthickness=1, highlightbackground="#efe3d1", padx=14, pady=14)
        download.grid(row=2, column=0, sticky="ew")
        download.grid_columnconfigure(1, weight=1)
        tk.Label(download, text="Download", bg=self.CARD, fg=self.TEXT, font=("Arial", 15, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))
        tk.Label(download, text="Baixa somente o arquivo final, sem salvar imagem/capa separada.", bg=self.CARD, fg=self.MUTED, font=("Arial", 9)).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 12))

        kind_choices = tk.Frame(download, bg=self.CARD)
        kind_choices.grid(row=2, column=0, sticky="w", padx=(0, 18), pady=(0, 12))
        tk.Label(kind_choices, text="Tipo", bg=self.CARD, fg=self.TEXT, font=("Arial", 10, "bold")).pack(anchor="w", pady=(0, 4))
        for index, (value, label) in enumerate((("audio", "Audio"), ("video", "Video"))):
            tk.Radiobutton(kind_choices, text=label, variable=self.download_kind_var, value=value, bg=self.CARD, fg=self.TEXT, selectcolor="#f5e5d1", activebackground=self.CARD, font=("Arial", 10), command=self._persist_and_refresh).pack(side="left", padx=(0 if index == 0 else 12, 0))

        self.audio_options = tk.Frame(download, bg=self.CARD)
        self.audio_options.grid(row=2, column=1, sticky="w", pady=(0, 12))
        tk.Label(self.audio_options, text="Formato", bg=self.CARD, fg=self.TEXT, font=("Arial", 10, "bold")).pack(anchor="w", pady=(0, 4))
        audio_choices = tk.Frame(self.audio_options, bg=self.CARD)
        audio_choices.pack(anchor="w")
        for index, audio_format in enumerate(SUPPORTED_AUDIO_FORMATS):
            label = "MP3 (padrao)" if audio_format == "mp3" else audio_format.upper()
            tk.Radiobutton(audio_choices, text=label, variable=self.audio_format_var, value=audio_format, bg=self.CARD, fg=self.TEXT, selectcolor="#f5e5d1", activebackground=self.CARD, font=("Arial", 10), command=self._persist_and_refresh).pack(side="left", padx=(0 if index == 0 else 14, 0))

        self.video_options = tk.Frame(download, bg=self.CARD)
        self.video_options.grid(row=2, column=1, sticky="w", pady=(0, 12))
        tk.Label(self.video_options, text="Formato", bg=self.CARD, fg=self.TEXT, font=("Arial", 10, "bold")).pack(anchor="w", pady=(0, 4))
        video_choices = tk.Frame(self.video_options, bg=self.CARD)
        video_choices.pack(anchor="w")
        for index, video_format in enumerate(SUPPORTED_VIDEO_FORMATS):
            label = "MP4 (padrao)" if video_format == "mp4" else video_format.upper()
            tk.Radiobutton(video_choices, text=label, variable=self.video_format_var, value=video_format, bg=self.CARD, fg=self.TEXT, selectcolor="#f5e5d1", activebackground=self.CARD, font=("Arial", 10), command=self._persist_and_refresh).pack(side="left", padx=(0 if index == 0 else 14, 0))

        search_choices = tk.Frame(download, bg=self.CARD)
        search_choices.grid(row=2, column=2, sticky="e", pady=(0, 12))
        tk.Label(search_choices, text="Resultados", bg=self.CARD, fg=self.TEXT, font=("Arial", 10, "bold")).pack(anchor="w", pady=(0, 4))
        search_limit = ttk.Combobox(search_choices, textvariable=self.search_limit_var, values=("10", "20", "30", "50"), width=8, state="readonly")
        search_limit.pack(anchor="w")
        search_limit.bind("<<ComboboxSelected>>", lambda _event: self._save_settings())

        tk.Label(download, text="Musicas", bg=self.CARD, fg=self.TEXT, font=("Arial", 10, "bold")).grid(row=3, column=0, sticky="w", pady=(4, 4))
        tk.Entry(download, textvariable=self.audio_destination_var, relief="solid", bd=1, font=("Arial", 10), bg="white", fg=self.TEXT).grid(row=3, column=1, sticky="ew", padx=(0, 10), pady=(4, 4), ipady=5)
        tk.Button(download, text="Pasta", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=7, cursor="hand2", command=self._choose_audio_folder).grid(row=3, column=2, sticky="ew", pady=(4, 4))

        tk.Label(download, text="Videos", bg=self.CARD, fg=self.TEXT, font=("Arial", 10, "bold")).grid(row=4, column=0, sticky="w", pady=4)
        tk.Entry(download, textvariable=self.video_destination_var, relief="solid", bd=1, font=("Arial", 10), bg="white", fg=self.TEXT).grid(row=4, column=1, sticky="ew", padx=(0, 10), pady=4, ipady=5)
        tk.Button(download, text="Pasta", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=7, cursor="hand2", command=self._choose_video_folder).grid(row=4, column=2, sticky="ew", pady=4)

        convert = tk.Frame(container, bg=self.CARD, bd=0, highlightthickness=1, highlightbackground="#efe3d1", padx=14, pady=14)
        convert.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        self._build_convert_form(convert)

        tk.Button(container, text="Fechar", font=("Arial", 11, "bold"), bg=self.PRIMARY, fg="white", activebackground=self.PRIMARY_ACTIVE, activeforeground="white", bd=0, padx=18, pady=11, cursor="hand2", command=settings.destroy).grid(row=4, column=0, sticky="e", pady=(14, 0))
        settings.protocol("WM_DELETE_WINDOW", settings.destroy)
        self._sync_download_options()

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Return>", self._handle_enter_key)
        self.root.bind("<KP_Enter>", self._handle_enter_key)
        self.root.bind("<Escape>", lambda _event: self.root.focus_set())

    def _on_mousewheel(self, event) -> None:
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _handle_enter_key(self, _event=None) -> str:
        if self.mode_var.get() == "convert":
            self._start_local_conversion()
        elif self._looks_like_youtube_url(self.url_var.get().strip()):
            self._start_youtube_download()
        else:
            self._start_youtube_search()
        return "break"

    def _looks_like_youtube_url(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
        except Exception:
            return False
        host = (parsed.netloc or "").lower()
        return parsed.scheme in {"http", "https"} and any(domain in host for domain in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"))

    def _sync_download_options(self) -> None:
        if not hasattr(self, "audio_options") or not hasattr(self, "video_options"):
            self.destination_var.set(str(self._download_destination_path()))
            self._refresh_downloaded_markers()
            return
        if not self.audio_options.winfo_exists() or not self.video_options.winfo_exists():
            self.destination_var.set(str(self._download_destination_path()))
            self._refresh_downloaded_markers()
            return

        if self.download_kind_var.get() == "video":
            self.video_options.grid()
            self.audio_options.grid_remove()
            self.destination_var.set(self.video_destination_var.get())
        else:
            self.audio_options.grid()
            self.video_options.grid_remove()
            self.destination_var.set(self.audio_destination_var.get())

        self._refresh_downloaded_markers()

    def _download_destination_path(self) -> Path:
        if self.download_kind_var.get() == "video":
            return Path(self.video_destination_var.get().strip() or str(VIDEO_DIR)).expanduser()
        return Path(self.audio_destination_var.get().strip() or str(AUDIO_DIR)).expanduser()

    def _download_output_format(self) -> str:
        if self.download_kind_var.get() == "video":
            return self.video_format_var.get()
        return self.audio_format_var.get()

    def _download_kind_label(self) -> str:
        return "video" if self.download_kind_var.get() == "video" else "musica"

    def _normalize_filename_text(self, text: str) -> str:
        normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
        return re.sub(r"[^a-z0-9]+", " ", normalized.lower()).strip()

    def _is_result_downloaded(self, result: SearchResult) -> bool:
        return self._downloaded_file_for_result(result) is not None

    def _downloaded_file_for_result(self, result: SearchResult) -> Path | None:
        history_file = self._history_file_for_result(result)
        if history_file is not None:
            return history_file

        destination = self._download_destination_path()
        if not destination.exists():
            return None

        title_key = self._normalize_filename_text(result.title)
        if not title_key:
            return None

        expected_ext = self._download_output_format().lower()
        for file_path in destination.glob("*"):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower().lstrip(".") != expected_ext:
                continue
            file_key = self._normalize_filename_text(file_path.stem)
            if title_key in file_key or file_key in title_key:
                return file_path
        return None

    def _history_file_for_result(self, result: SearchResult) -> Path | None:
        output_format = self._download_output_format()
        media_type = self.download_kind_var.get()
        for entry in reversed(self._state.downloads):
            if entry.url != result.url:
                continue
            if entry.media_type != media_type or entry.output_format != output_format:
                continue
            file_path = Path(entry.file_path)
            if file_path.exists():
                return file_path
        return None

    def _find_recent_downloaded_file(self, item: DownloadQueueItem) -> Path | None:
        destination = item.request.destination
        if not destination.exists():
            return None

        expected_ext = item.request.output_format.lower()
        files = [
            file_path
            for file_path in destination.glob("*")
            if file_path.is_file() and file_path.suffix.lower().lstrip(".") == expected_ext
        ]
        if not files:
            return None

        title_key = self._normalize_filename_text(item.result.title)
        matching = []
        for file_path in files:
            file_key = self._normalize_filename_text(file_path.stem)
            if title_key and (title_key in file_key or file_key in title_key):
                matching.append(file_path)
        candidates = matching or files
        return max(candidates, key=lambda path: path.stat().st_mtime)

    def _record_download_history(self, item: DownloadQueueItem) -> None:
        file_path = self._find_recent_downloaded_file(item)
        if file_path is None:
            return

        self._state.downloads = [
            entry
            for entry in self._state.downloads
            if not (
                entry.url == item.result.url
                and entry.media_type == item.request.media_type
                and entry.output_format == item.request.output_format
            )
        ]
        self._state.downloads.append(
            DownloadHistoryEntry(
                url=item.result.url,
                title=item.result.title,
                media_type=item.request.media_type,
                output_format=item.request.output_format,
                file_path=str(file_path),
            )
        )
        self._state_store.save(self._state)

    def _refresh_downloaded_markers(self) -> None:
        for result in self._search_results:
            button = self._result_buttons.get(result.url)
            subtitle = self._result_subtitles.get(result.url)
            if not button:
                continue

            queued_item = next((item for item in self._download_items if item.result.url == result.url and item.status in {"waiting", "downloading"}), None)
            if queued_item:
                button.configure(text="Na fila" if queued_item.status == "waiting" else f"{int(queued_item.percent)}%", bg=self.SECONDARY, state="disabled")
                if subtitle and result.url != self._active_download_url:
                    subtitle.configure(text=queued_item.message)
                continue

            if self._is_result_downloaded(result):
                downloaded_file = self._downloaded_file_for_result(result)
                if self.download_kind_var.get() == "audio" and downloaded_file is not None:
                    button.configure(text="Tocar", bg=self.SUCCESS, state="normal", command=lambda path=downloaded_file: self._play_audio_file(path))
                    if subtitle and result.url != self._active_download_url:
                        subtitle.configure(text="Ja baixada - pronta para tocar.")
                else:
                    button.configure(text="Baixado", bg=self.SUCCESS, state="normal", command=self._open_current_download_destination)
                    if subtitle and result.url != self._active_download_url:
                        subtitle.configure(text="Ja existe na pasta escolhida.")
            else:
                button.configure(text="Baixar", bg=self.PRIMARY, state="normal", command=lambda item=result: self._download_search_result(item))
                if subtitle and result.url != self._active_download_url:
                    details = " - ".join(part for part in (result.channel, self._format_duration(result.duration_seconds)) if part)
                    subtitle.configure(text=details or "YouTube")

    def _format_duration(self, total_seconds: int | None) -> str:
        if not total_seconds:
            return "--:--"
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:02d}"

    def _search_limit(self) -> int:
        try:
            return max(1, min(50, int(self.search_limit_var.get())))
        except ValueError:
            return 10

    def _save_settings(self) -> None:
        self._state.settings.audio_format = self.audio_format_var.get()
        self._state.settings.video_format = self.video_format_var.get()
        self._state.settings.download_kind = self.download_kind_var.get()
        self._state.settings.search_limit = self._search_limit()
        self._state.settings.audio_dir = self.audio_destination_var.get()
        self._state.settings.video_dir = self.video_destination_var.get()
        self._state.settings.converted_dir = self.convert_destination_var.get()
        self._state_store.save(self._state)

    def _persist_and_refresh(self) -> None:
        self._save_settings()
        self._sync_download_options()

    def _start_youtube_search(self) -> None:
        if self._search_thread and self._search_thread.is_alive():
            return

        query = self.url_var.get().strip()
        if not query:
            messagebox.showwarning(APP_NAME, "Digite o nome da musica ou cole um link do YouTube.")
            self.url_entry.focus_set()
            return
        if self._looks_like_youtube_url(query):
            self._start_youtube_download()
            return

        self._selected_result = None
        self.selected_result_var.set("")
        self._render_search_results(())
        self.search_status_var.set("Pesquisando no YouTube...")
        self.search_button.configure(state="disabled", text="Buscando...")
        self._append_log(f"Busca: {query}")

        self._search_thread = threading.Thread(target=self._search_worker, args=(query, self._search_limit()), daemon=True)
        self._search_thread.start()

    def _search_worker(self, query: str, limit: int) -> None:
        try:
            results = self._service.search_youtube(query, limit=limit)
            self._queue.put(SearchUpdate(stage="finished", message="Busca concluida.", query=query, results=results))
        except Exception as exc:
            self._queue.put(SearchUpdate(stage="error", message=str(exc), query=query))

    def _render_search_results(self, results: tuple[SearchResult, ...]) -> None:
        for child in self.results_frame.winfo_children():
            child.destroy()
        self._result_cards = {}
        self._result_buttons = {}
        self._result_subtitles = {}
        self._result_selected_vars = {}
        self._thumbnail_images = {}
        self._search_results = results

        for index, result in enumerate(results):
            card = tk.Frame(self.results_frame, bg="#f8f3eb", bd=0, highlightthickness=1, highlightbackground="#eadbc5", padx=10, pady=10)
            card.grid(row=index, column=0, sticky="ew", pady=(0, 8))
            card.grid_columnconfigure(2, weight=1)
            self._result_cards[result.url] = card

            selected_var = tk.BooleanVar(value=False)
            self._result_selected_vars[result.url] = selected_var
            check = tk.Checkbutton(card, variable=selected_var, bg="#f8f3eb", activebackground="#f8f3eb", selectcolor="#f5e5d1")
            check.grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 8))

            image_label = tk.Label(card, text="IMG", bg="#eadbc5", fg=self.MUTED, font=("Arial", 9, "bold"), width=9, height=4)
            image_label.grid(row=0, column=1, rowspan=2, sticky="n", padx=(0, 12))

            title = tk.Label(card, text=result.title, bg="#f8f3eb", fg=self.TEXT, font=("Arial", 11, "bold"), anchor="w", justify="left", wraplength=560)
            title.grid(row=0, column=2, sticky="ew")

            details = " - ".join(part for part in (result.channel, self._format_duration(result.duration_seconds)) if part)
            subtitle = tk.Label(card, text=details or "YouTube", bg="#f8f3eb", fg=self.MUTED, font=("Arial", 10), anchor="w", justify="left")
            subtitle.grid(row=1, column=2, sticky="ew", pady=(5, 0))
            self._result_subtitles[result.url] = subtitle

            button = tk.Button(card, text="Baixar", font=("Arial", 10, "bold"), bg=self.PRIMARY, fg="white", activebackground=self.PRIMARY_ACTIVE, activeforeground="white", bd=0, padx=14, pady=8, cursor="hand2", command=lambda item=result: self._download_search_result(item))
            button.grid(row=0, column=3, rowspan=2, sticky="e", padx=(12, 0))
            self._result_buttons[result.url] = button

            for widget in (card, image_label, title, subtitle):
                widget.bind("<Button-1>", lambda _event, item=result: self._select_search_result(item))

            self._load_thumbnail_async(result, image_label)

        self._refresh_downloaded_markers()

    def _select_search_result(self, result: SearchResult) -> None:
        self._selected_result = result
        self.url_var.set(result.url)
        self.selected_result_var.set(f"Selecionado: {result.title}")
        for url, card in self._result_cards.items():
            active = url == result.url
            card.configure(highlightbackground=self.PRIMARY if active else "#eadbc5", bg="#fff7ea" if active else "#f8f3eb")
            for child in card.winfo_children():
                if isinstance(child, tk.Label):
                    child.configure(bg="#fff7ea" if active else "#f8f3eb")

    def _download_search_result(self, result: SearchResult) -> None:
        self._select_search_result(result)
        self._enqueue_download_result(result)

    def _select_all_results(self) -> None:
        for result in self._search_results:
            if not self._is_result_downloaded(result):
                selected_var = self._result_selected_vars.get(result.url)
                if selected_var:
                    selected_var.set(True)

    def _clear_result_selection(self) -> None:
        for selected_var in self._result_selected_vars.values():
            selected_var.set(False)

    def _selected_results(self) -> list[SearchResult]:
        results: list[SearchResult] = []
        for result in self._search_results:
            selected_var = self._result_selected_vars.get(result.url)
            if selected_var and selected_var.get():
                results.append(result)
        return results

    def _enqueue_selected_results(self) -> None:
        selected = self._selected_results()
        if not selected:
            messagebox.showinfo(APP_NAME, "Selecione pelo menos uma musica para baixar.")
            return

        added = 0
        skipped = 0
        for result in selected:
            if self._is_result_downloaded(result):
                skipped += 1
                continue
            if self._enqueue_download_result(result, start_worker=False):
                added += 1
        self._clear_result_selection()
        self._render_download_queue()
        self._ensure_queue_worker()

        if added:
            self.search_status_var.set(f"{added} item(ns) adicionados a fila.")
        elif skipped:
            self.search_status_var.set("Os itens selecionados ja estao baixados.")

    def _queue_item_id(self, result: SearchResult) -> str:
        output_format = self._download_output_format()
        return f"{result.url}|{self.download_kind_var.get()}|{output_format}"

    def _build_download_request(self, result: SearchResult) -> DownloadRequest:
        return DownloadRequest(
            url=result.url,
            destination=self._download_destination_path(),
            media_type=self.download_kind_var.get(),
            output_format=self._download_output_format(),
        )

    def _enqueue_download_result(self, result: SearchResult, *, start_worker: bool = True) -> bool:
        if self._is_result_downloaded(result):
            self._open_current_download_destination()
            return False

        item_id = self._queue_item_id(result)
        existing = next((item for item in self._download_items if item.id == item_id and item.status in {"waiting", "downloading"}), None)
        if existing:
            self.search_status_var.set("Esse item ja esta na fila.")
            return False

        item = DownloadQueueItem(id=item_id, result=result, request=self._build_download_request(result))
        self._download_items.append(item)
        self._render_download_queue()
        if start_worker:
            self._ensure_queue_worker()
        return True

    def _ensure_queue_worker(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            return
        self._worker_thread = threading.Thread(target=self._download_queue_worker, daemon=True)
        self._worker_thread.start()

    def _download_queue_worker(self) -> None:
        for item in self._download_items:
            if item.status != "waiting":
                continue

            self._queue.put(QueueItemUpdate(item_id=item.id, url=item.result.url, stage="downloading", message="Preparando download.", percent=0.0))
            try:
                self._service.download(item.request)
            except Exception as exc:
                self._queue.put(QueueItemUpdate(item_id=item.id, url=item.result.url, stage="error", message=str(exc), percent=0.0))
                continue
            self._queue.put(QueueItemUpdate(item_id=item.id, url=item.result.url, stage="finished", message="Download concluido.", percent=100.0))

    def _render_download_queue(self) -> None:
        if not hasattr(self, "queue_frame"):
            return

        for child in self.queue_frame.winfo_children():
            child.destroy()
        self._queue_cards = {}
        self._queue_status_labels = {}
        self._queue_percent_labels = {}

        if not self._download_items:
            return

        header = tk.Frame(self.queue_frame, bg=self.CARD)
        header.grid(row=0, column=0, sticky="ew", pady=(10, 8))
        header.grid_columnconfigure(0, weight=1)
        tk.Label(header, text="Fila de downloads", bg=self.CARD, fg=self.TEXT, font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w")
        tk.Button(header, text="Limpar concluidos", font=("Arial", 9, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=12, pady=7, cursor="hand2", command=self._clear_finished_queue_items).grid(row=0, column=1, sticky="e")

        for index, item in enumerate(self._download_items, start=1):
            card = tk.Frame(self.queue_frame, bg="#f8f3eb", bd=0, highlightthickness=1, highlightbackground="#eadbc5", padx=10, pady=9)
            card.grid(row=index, column=0, sticky="ew", pady=(0, 7))
            card.grid_columnconfigure(0, weight=1)
            self._queue_cards[item.id] = card

            tk.Label(card, text=item.result.title, bg="#f8f3eb", fg=self.TEXT, font=("Arial", 10, "bold"), anchor="w", justify="left", wraplength=650).grid(row=0, column=0, sticky="ew")
            status = tk.Label(card, text=item.message, bg="#f8f3eb", fg=self.MUTED, font=("Arial", 9), anchor="w")
            status.grid(row=1, column=0, sticky="ew", pady=(4, 0))
            self._queue_status_labels[item.id] = status

            percent = tk.Label(card, text=f"{int(item.percent)}%", bg="#f8f3eb", fg=self.TEXT, font=("Arial", 10, "bold"), width=8)
            percent.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0))
            self._queue_percent_labels[item.id] = percent

    def _clear_finished_queue_items(self) -> None:
        self._download_items = [item for item in self._download_items if item.status not in {"finished", "error", "skipped"}]
        self._render_download_queue()

    def _set_active_result_progress(self, update: ProgressUpdate) -> None:
        if not self._active_download_url:
            return

        button = self._result_buttons.get(self._active_download_url)
        subtitle = self._result_subtitles.get(self._active_download_url)
        if not button and not subtitle:
            return

        if update.stage == "error":
            if button:
                button.configure(text="Erro", state="normal", bg=self.PRIMARY)
            if subtitle:
                subtitle.configure(text="Erro no download.")
            return

        if update.stage == "finished":
            if button:
                result = next((item for item in self._search_results if item.url == self._active_download_url), None)
                downloaded_file = self._downloaded_file_for_result(result) if result else None
                if self.download_kind_var.get() == "audio" and downloaded_file is not None:
                    button.configure(text="Tocar", state="normal", bg=self.SUCCESS, command=lambda path=downloaded_file: self._play_audio_file(path))
                else:
                    button.configure(text="Baixado", state="normal", bg=self.SUCCESS, command=self._open_current_download_destination)
            if subtitle:
                subtitle.configure(text="Download concluido.")
            self._active_download_url = ""
            return

        percent = max(0, min(100, int(round(update.percent))))
        if button:
            button.configure(text=f"{percent}%", state="disabled", bg=self.SECONDARY)
        if subtitle:
            subtitle.configure(text=update.message or "Baixando...")

    def _load_thumbnail_async(self, result: SearchResult, image_label: tk.Label) -> None:
        if not result.thumbnail_url or Image is None or ImageTk is None:
            return

        def _worker() -> None:
            try:
                request = urllib.request.Request(
                    result.thumbnail_url,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(request, timeout=8) as response:
                    raw = response.read()
                self.root.after(0, lambda: self._apply_thumbnail(result.url, image_label, raw))
            except Exception:
                return

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_thumbnail(self, result_url: str, image_label: tk.Label, raw: bytes) -> None:
        if not image_label.winfo_exists():
            return
        try:
            image = Image.open(BytesIO(raw)).convert("RGB")
            image.thumbnail((72, 72))
            photo = ImageTk.PhotoImage(image)
            self._thumbnail_images[result_url] = photo
            image_label.configure(image=photo, text="", width=72, height=72, bg="#eadbc5")
        except Exception:
            return

    def _audio_extensions(self) -> tuple[str, ...]:
        return (".mp3", ".wav", ".m4a", ".aac")

    def _scan_audio_library(self) -> list[Path]:
        destination = Path(self.audio_destination_var.get().strip() or str(AUDIO_DIR)).expanduser()
        if not destination.exists():
            return []

        files: list[Path] = []
        for file_path in destination.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in self._audio_extensions():
                files.append(file_path)
        return sorted(files, key=lambda path: path.stat().st_mtime, reverse=True)

    def _refresh_library(self) -> None:
        if not hasattr(self, "library_frame"):
            return

        for child in self.library_frame.winfo_children():
            child.destroy()

        self._library_files = self._scan_audio_library()
        if not self._library_files:
            self.player_status_var.set("Nenhuma musica encontrada na pasta de musicas.")
            return

        self.player_status_var.set(f"{len(self._library_files)} musica(s) na biblioteca.")
        for index, file_path in enumerate(self._library_files[:6]):
            row = tk.Frame(self.library_frame, bg="#fffdf8", bd=0, highlightthickness=1, highlightbackground="#eadbc5", padx=8, pady=7)
            row.grid(row=index, column=0, sticky="ew", pady=(0, 6))
            row.grid_columnconfigure(1, weight=1)
            tk.Label(row, text="♪", bg="#eadbc5", fg=self.HERO_ACCENT, font=("Arial", 18, "bold"), width=3, height=2).grid(row=0, column=0, rowspan=2, sticky="n", padx=(0, 10))
            tk.Label(row, text=file_path.stem, bg="#fffdf8", fg=self.TEXT, font=("Arial", 9, "bold"), anchor="w").grid(row=0, column=1, sticky="ew")
            size_mb = file_path.stat().st_size / (1024 * 1024)
            tk.Label(row, text=f"{file_path.suffix.upper().lstrip('.')} - {size_mb:.1f} MB", bg="#fffdf8", fg=self.MUTED, font=("Arial", 8), anchor="w").grid(row=1, column=1, sticky="ew", pady=(3, 0))
            tk.Button(row, text="Tocar", font=("Arial", 9, "bold"), bg=self.SUCCESS, fg="white", activebackground=self.SUCCESS, activeforeground="white", bd=0, padx=10, pady=5, cursor="hand2", command=lambda path=file_path: self._play_audio_file(path)).grid(row=0, column=2, rowspan=2, sticky="e", padx=(8, 0))

    def _play_audio_file(self, file_path: Path) -> None:
        try:
            self._player.play(file_path)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Nao foi possivel tocar a musica:\n{exc}")
            return

        self.player_title_var.set(file_path.stem)
        self.player_status_var.set("Tocando")
        self._update_player_progress()

    def _pause_player(self) -> None:
        try:
            self._player.pause()
            self.player_status_var.set("Pausado")
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Nao foi possivel pausar:\n{exc}")

    def _resume_player(self) -> None:
        try:
            self._player.resume()
            self.player_status_var.set("Tocando")
            self._update_player_progress()
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Nao foi possivel continuar:\n{exc}")

    def _stop_player(self) -> None:
        try:
            self._player.stop()
            self.player_status_var.set("Parado")
            self.player_progress_var.set(0)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Nao foi possivel parar:\n{exc}")

    def _format_player_time(self, milliseconds: int) -> str:
        total_seconds = max(0, milliseconds // 1000)
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:02d}"

    def _update_player_progress(self) -> None:
        try:
            mode = self._player.status()
            length = self._player.length_ms()
            position = self._player.position_ms()
        except Exception:
            return

        if length > 0:
            self.player_progress_var.set(min(100, (position / length) * 100))
            if mode == "playing":
                self.player_status_var.set(f"Tocando - {self._format_player_time(position)} / {self._format_player_time(length)}")
        if mode == "playing":
            self.root.after(500, self._update_player_progress)
        elif mode == "stopped" and position >= length and length > 0:
            self.player_status_var.set("Finalizado")
            self.player_progress_var.set(0)

    def _choose_download_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=str(self._download_destination_path()))
        if selected:
            if self.download_kind_var.get() == "video":
                self.video_destination_var.set(selected)
            else:
                self.audio_destination_var.set(selected)
            self._persist_and_refresh()
            self._refresh_library()

    def _choose_audio_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.audio_destination_var.get() or str(AUDIO_DIR))
        if selected:
            self.audio_destination_var.set(selected)
            self._persist_and_refresh()
            self._refresh_library()

    def _choose_video_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.video_destination_var.get() or str(VIDEO_DIR))
        if selected:
            self.video_destination_var.set(selected)
            self._persist_and_refresh()

    def _choose_convert_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.convert_destination_var.get() or str(CONVERTED_DIR))
        if selected:
            self.convert_destination_var.set(selected)
            self._save_settings()

    def _choose_local_file(self) -> None:
        filetypes = [("Arquivos de midia", "*.mp4 *.mkv *.webm *.avi *.mov *.mp3 *.m4a *.wav *.aac *.flac *.ogg"), ("Todos os arquivos", "*.*")]
        selected = filedialog.askopenfilename(filetypes=filetypes)
        if selected:
            self.local_file_var.set(selected)

    def _open_folder(self, raw_path: str) -> None:
        path = Path(raw_path).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"Nao foi possivel abrir a pasta:\n{exc}")

    def _open_download_destination(self) -> None:
        self._open_folder(str(self._download_destination_path()))

    def _open_current_download_destination(self) -> None:
        self._open_download_destination()

    def _open_convert_destination(self) -> None:
        self._open_folder(self.convert_destination_var.get())

    def _set_busy_state(self, message: str, details: str) -> None:
        self.progress_var.set(0)
        self.status_var.set(message)
        self.details_var.set(details)

    def _start_youtube_download(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning(APP_NAME, "Digite o nome da musica ou cole um link do YouTube.")
            self.url_entry.focus_set()
            return
        if not self._looks_like_youtube_url(url):
            self._start_youtube_search()
            return

        if url not in self._result_cards:
            direct_result = SearchResult(title="Link do YouTube", url=url, channel="Download direto")
            self._render_search_results((direct_result,))
            self._select_search_result(direct_result)

        result = next((item for item in self._search_results if item.url == url), None)
        if result is None:
            result = SearchResult(title="Link do YouTube", url=url, channel="Download direto")
        self._enqueue_download_result(result)

    def _start_local_conversion(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            messagebox.showinfo(APP_NAME, "Ja existe um processo em andamento. Aguarde terminar.")
            return

        source_file = self.local_file_var.get().strip()
        if not source_file:
            messagebox.showwarning(APP_NAME, "Escolha primeiro um arquivo do seu computador.")
            self.local_file_entry.focus_set()
            return

        request = ConversionRequest(
            source_file=Path(source_file),
            destination=Path(self.convert_destination_var.get().strip() or str(CONVERTED_DIR)).expanduser(),
            output_format="mp3",
        )

        self._set_busy_state("Iniciando conversao...", "Extraindo o audio do arquivo selecionado para MP3.")
        self._append_log(f"Arquivo local: {request.source_file}")
        self._append_log(f"Pasta de destino do MP3: {request.destination}")

        self._worker_thread = threading.Thread(target=self._convert_worker, args=(request,), daemon=True)
        self._worker_thread.start()

    def _download_worker(self, request: DownloadRequest) -> None:
        try:
            self._service.download(request)
        except Exception as exc:
            self._queue.put(ProgressUpdate(stage="error", percent=0, message="Erro no download.", downloaded_text=str(exc)))

    def _convert_worker(self, request: ConversionRequest) -> None:
        try:
            self._service.convert_to_mp3(request)
        except Exception as exc:
            self._queue.put(ProgressUpdate(stage="error", percent=0, message="Erro na conversao.", downloaded_text=str(exc)))

    def _process_events(self) -> None:
        try:
            while True:
                update = self._queue.get_nowait()
                self._apply_update(update)
        except queue.Empty:
            pass
        finally:
            self.root.after(150, self._process_events)

    def _apply_update(self, update: ProgressUpdate | SearchUpdate | QueueItemUpdate) -> None:
        if isinstance(update, QueueItemUpdate):
            self._apply_queue_item_update(update)
            return

        if isinstance(update, SearchUpdate):
            self._apply_search_update(update)
            return

        if update.stage == "error":
            self.progress_var.set(0)
            self.status_var.set(update.message)
            self.details_var.set(update.downloaded_text)
            self._append_log(f"Erro: {update.downloaded_text}")
            self._set_active_result_progress(update)
            self._set_active_queue_progress(update)
            return

        self.progress_var.set(update.percent)
        self.status_var.set(update.message)
        self._set_active_result_progress(update)
        self._set_active_queue_progress(update)

        parts = [f"{update.percent:.1f}%"]
        if update.downloaded_text:
            parts.append(update.downloaded_text)
        if update.speed_text:
            parts.append(update.speed_text)
        if update.filename:
            parts.append(update.filename)
        self.details_var.set(" | ".join(parts))

        if update.stage in {"starting", "processing"}:
            self._append_log(update.message)
        elif update.stage == "finished":
            if update.final_path:
                self._append_log(f"Arquivo final salvo em: {update.final_path}")
            self._append_log("Processo finalizado com sucesso.")

    def _apply_search_update(self, update: SearchUpdate) -> None:
        self.search_button.configure(state="normal", text="Pesquisar")

        if update.stage == "error":
            self.search_status_var.set("Nao foi possivel buscar agora.")
            self._render_search_results(())
            self._append_log(f"Erro na busca: {update.message}")
            return

        self._render_search_results(update.results)
        total = len(update.results)
        if total == 0:
            self.search_status_var.set("Nenhum resultado encontrado.")
            self._append_log("Busca sem resultados.")
            return

        self.search_status_var.set(f"{total} resultado(s) encontrados. Escolha uma musica para baixar.")
        self._append_log(f"Busca concluida: {total} resultado(s).")

    def _apply_queue_item_update(self, update: QueueItemUpdate) -> None:
        item = next((queue_item for queue_item in self._download_items if queue_item.id == update.item_id), None)
        if item is None:
            return

        item.status = update.stage
        item.percent = update.percent
        item.message = update.message

        if update.stage == "downloading":
            self._active_queue_item_id = update.item_id
            self._active_download_url = update.url
            self._set_active_result_progress(ProgressUpdate(stage="starting", percent=update.percent, message=update.message))
        elif update.stage in {"finished", "error"}:
            if self._active_queue_item_id == update.item_id:
                self._active_queue_item_id = ""
                self._active_download_url = update.url
            self._set_active_result_progress(ProgressUpdate(stage=update.stage, percent=update.percent, message=update.message, downloaded_text=update.message))
            if update.stage == "finished":
                self._record_download_history(item)
                self._active_download_url = ""
                if item.request.media_type == "audio":
                    self._refresh_library()

        self._update_queue_card(item)
        self._refresh_downloaded_markers()

    def _set_active_queue_progress(self, update: ProgressUpdate) -> None:
        if not self._active_queue_item_id:
            return

        item = next((queue_item for queue_item in self._download_items if queue_item.id == self._active_queue_item_id), None)
        if item is None:
            return

        item.status = update.stage if update.stage != "processing" else "downloading"
        item.percent = update.percent
        item.message = update.message
        self._update_queue_card(item)

    def _update_queue_card(self, item: DownloadQueueItem) -> None:
        status_label = self._queue_status_labels.get(item.id)
        percent_label = self._queue_percent_labels.get(item.id)
        card = self._queue_cards.get(item.id)

        if status_label and status_label.winfo_exists():
            status_label.configure(text=item.message)
        if percent_label and percent_label.winfo_exists():
            percent_label.configure(text=f"{int(round(item.percent))}%")
        if card and card.winfo_exists():
            if item.status == "finished":
                card.configure(highlightbackground=self.SUCCESS)
            elif item.status == "error":
                card.configure(highlightbackground=self.PRIMARY)
            elif item.status in {"downloading", "processing"}:
                card.configure(highlightbackground=self.HERO_ACCENT)

    def _append_log(self, text: str) -> None:
        if not hasattr(self, "log"):
            return
        self.log.configure(state="normal")
        self.log.insert("end", f"{text}\n")
        self.log.see("end")
        self.log.configure(state="disabled")
