from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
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
from downloader_app.models import ConversionRequest, DownloadRequest, ProgressUpdate
from downloader_app.services.youtube_audio import MediaService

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

        self._queue: queue.Queue[ProgressUpdate] = queue.Queue()
        self._service = MediaService(self._queue.put)
        self._worker_thread: threading.Thread | None = None
        self._logo_image = None
        self._hero_glow_phase = 0

        self.mode_var = tk.StringVar(value="audio")
        self.url_var = tk.StringVar()
        self.audio_format_var = tk.StringVar(value=DEFAULT_AUDIO_FORMAT)
        self.video_format_var = tk.StringVar(value=DEFAULT_VIDEO_FORMAT)
        self.destination_var = tk.StringVar(value=str(AUDIO_DIR))
        self.local_file_var = tk.StringVar()
        self.convert_destination_var = tk.StringVar(value=str(CONVERTED_DIR))

        self.section_title_var = tk.StringVar()
        self.section_desc_var = tk.StringVar()
        self.primary_button_var = tk.StringVar()

        self.status_var = tk.StringVar(value="Escolha uma opcao acima para comecar.")
        self.details_var = tk.StringVar(value="O progresso do download e da conversao aparece nesta area.")
        self.progress_var = tk.DoubleVar(value=0.0)

        self._build_styles()
        self._build_layout()
        self._bind_shortcuts()
        self._sync_mode_ui()
        self._animate_hero()
        self.root.after(150, self._process_events)

    def run(self) -> None:
        self.root.mainloop()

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
        self._build_hero()
        self._build_content()
        self._build_status()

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

    def _build_hero(self) -> None:
        self.hero_frame = tk.Frame(self.outer, bg=self.HERO, bd=0, highlightthickness=1, highlightbackground=self.BORDER)
        self.hero_frame.grid(row=1, column=0, sticky="ew", pady=(16, 14))
        self.hero_frame.grid_columnconfigure((0, 1, 2), weight=1)

        top = tk.Frame(self.hero_frame, bg=self.HERO, padx=18, pady=16)
        top.grid(row=0, column=0, columnspan=3, sticky="ew")
        tk.Label(top, text="Escolha o que voce quer fazer", bg=self.HERO, fg=self.TEXT, font=("Arial", 20, "bold")).pack(anchor="w")
        self.hero_message = tk.Label(
            top,
            text="Baixe musica, baixe video ou converta arquivos para MP3 em poucos cliques.",
            bg=self.HERO,
            fg="#5e4937",
            font=("Arial", 11),
        )
        self.hero_message.pack(anchor="w", pady=(6, 0))

        self.mode_buttons: dict[str, tk.Button] = {}
        modes = [
            ("audio", "Baixar musica"),
            ("video", "Baixar video"),
            ("convert", "Converter para MP3"),
        ]
        for index, (mode, label) in enumerate(modes):
            button = tk.Button(
                self.hero_frame,
                text=label,
                font=("Arial", 12, "bold"),
                bg=self.SECONDARY,
                fg=self.TEXT,
                activebackground=self.SECONDARY_ACTIVE,
                activeforeground=self.TEXT,
                bd=0,
                padx=12,
                pady=14,
                cursor="hand2",
                command=lambda value=mode: self._set_mode(value),
            )
            button.grid(row=1, column=index, sticky="ew", padx=(18 if index == 0 else 6, 18 if index == 2 else 6), pady=(0, 18))
            self.mode_buttons[mode] = button

    def _build_content(self) -> None:
        self.content = tk.Frame(self.outer, bg=self.CARD, bd=0, highlightthickness=1, highlightbackground="#efe3d1", padx=18, pady=18)
        self.content.grid(row=2, column=0, sticky="ew")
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
        self.convert_frame = tk.Frame(self.content, bg=self.CARD)
        self.youtube_frame.grid(row=2, column=0, sticky="ew")
        self.convert_frame.grid(row=2, column=0, sticky="ew")

        self._build_youtube_form(self.youtube_frame)
        self._build_convert_form(self.convert_frame)

    def _build_status(self) -> None:
        self.status_card = tk.Frame(self.outer, bg=self.CARD, bd=0, highlightthickness=1, highlightbackground="#efe3d1", padx=18, pady=18)
        self.status_card.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        self.status_card.grid_columnconfigure(0, weight=1)

        tk.Label(self.status_card, text="Status do processo", bg=self.CARD, fg=self.TEXT, font=("Arial", 18, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(self.status_card, text="Acompanhe o andamento em tempo real logo abaixo.", bg=self.CARD, fg=self.MUTED, font=("Arial", 10)).grid(row=1, column=0, sticky="w", pady=(4, 12))

        ttk.Progressbar(self.status_card, style="Main.Horizontal.TProgressbar", maximum=100, variable=self.progress_var).grid(row=2, column=0, sticky="ew")
        tk.Label(self.status_card, textvariable=self.status_var, bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).grid(row=3, column=0, sticky="w", pady=(12, 2))
        tk.Label(self.status_card, textvariable=self.details_var, bg=self.CARD, fg=self.MUTED, font=("Arial", 10), justify="left", wraplength=840).grid(row=4, column=0, sticky="w")
        tk.Label(self.status_card, text="Historico", bg=self.CARD, fg=self.TEXT, font=("Arial", 15, "bold")).grid(row=5, column=0, sticky="w", pady=(16, 8))

        self.log = tk.Text(
            self.status_card,
            height=7,
            wrap="word",
            relief="flat",
            bg="#f8f3eb",
            fg=self.TEXT,
            insertbackground=self.TEXT,
            font=("Consolas", 10),
            padx=10,
            pady=10,
        )
        self.log.grid(row=6, column=0, sticky="ew")
        self.log.configure(state="disabled")

    def _build_youtube_form(self, parent: tk.Frame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_columnconfigure(1, weight=0)

        tk.Label(parent, text="Link do YouTube", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.url_entry = tk.Entry(parent, textvariable=self.url_var, relief="solid", bd=1, font=("Arial", 11), bg="white", fg=self.TEXT)
        self.url_entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 14), ipady=8)

        tk.Label(parent, text="Salvar em", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.destination_entry = tk.Entry(parent, textvariable=self.destination_var, relief="solid", bd=1, font=("Arial", 11), bg="white", fg=self.TEXT)
        self.destination_entry.grid(row=3, column=0, sticky="ew", padx=(0, 10), pady=(0, 14), ipady=8)
        tk.Button(parent, text="Escolher pasta", font=("Arial", 10, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=14, pady=10, cursor="hand2", command=self._choose_download_folder).grid(row=3, column=1, sticky="ew", pady=(0, 14))

        self.audio_options = tk.Frame(parent, bg=self.CARD)
        self.audio_options.grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 10))
        tk.Label(self.audio_options, text="Formato da musica", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).pack(anchor="w", pady=(0, 6))
        audio_choices = tk.Frame(self.audio_options, bg=self.CARD)
        audio_choices.pack(anchor="w")
        for index, audio_format in enumerate(SUPPORTED_AUDIO_FORMATS):
            label = "MP3 (padrao)" if audio_format == "mp3" else audio_format.upper()
            tk.Radiobutton(audio_choices, text=label, variable=self.audio_format_var, value=audio_format, bg=self.CARD, fg=self.TEXT, selectcolor="#f5e5d1", activebackground=self.CARD, font=("Arial", 10)).pack(side="left", padx=(0 if index == 0 else 14, 0))

        self.video_options = tk.Frame(parent, bg=self.CARD)
        self.video_options.grid(row=5, column=0, columnspan=2, sticky="w", pady=(0, 10))
        tk.Label(self.video_options, text="Formato do video", bg=self.CARD, fg=self.TEXT, font=("Arial", 11, "bold")).pack(anchor="w", pady=(0, 6))
        video_choices = tk.Frame(self.video_options, bg=self.CARD)
        video_choices.pack(anchor="w")
        for index, video_format in enumerate(SUPPORTED_VIDEO_FORMATS):
            label = "MP4 (padrao)" if video_format == "mp4" else video_format.upper()
            tk.Radiobutton(video_choices, text=label, variable=self.video_format_var, value=video_format, bg=self.CARD, fg=self.TEXT, selectcolor="#f5e5d1", activebackground=self.CARD, font=("Arial", 10)).pack(side="left", padx=(0 if index == 0 else 14, 0))

        self.youtube_hint = tk.Label(parent, text="Dica: pressione Enter para iniciar rapidamente.", bg=self.CARD, fg=self.HERO_ACCENT, font=("Arial", 10, "bold"))
        self.youtube_hint.grid(row=6, column=0, columnspan=2, sticky="w", pady=(4, 12))

        youtube_actions = tk.Frame(parent, bg=self.CARD)
        youtube_actions.grid(row=7, column=0, columnspan=2, sticky="ew")
        youtube_actions.grid_columnconfigure(0, weight=1)
        youtube_actions.grid_columnconfigure(1, weight=1)

        self.primary_download_button = tk.Button(
            youtube_actions,
            textvariable=self.primary_button_var,
            font=("Arial", 12, "bold"),
            bg=self.PRIMARY,
            fg="white",
            activebackground=self.PRIMARY_ACTIVE,
            activeforeground="white",
            bd=0,
            padx=16,
            pady=14,
            cursor="hand2",
            command=self._start_youtube_download,
        )
        self.primary_download_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        tk.Button(youtube_actions, text="Abrir pasta", font=("Arial", 11, "bold"), bg=self.SECONDARY, fg=self.TEXT, activebackground=self.SECONDARY_ACTIVE, activeforeground=self.TEXT, bd=0, padx=14, pady=14, cursor="hand2", command=self._open_download_destination).grid(row=0, column=1, sticky="ew")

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

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Return>", self._handle_enter_key)
        self.root.bind("<KP_Enter>", self._handle_enter_key)
        self.root.bind("<Escape>", lambda _event: self.root.focus_set())

    def _on_mousewheel(self, event) -> None:
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _handle_enter_key(self, _event=None) -> str:
        if self._worker_thread and self._worker_thread.is_alive():
            return "break"
        if self.mode_var.get() == "convert":
            self._start_local_conversion()
        else:
            self._start_youtube_download()
        return "break"

    def _animate_hero(self) -> None:
        colors = ["#5e4937", "#7a5634", "#9d5c2f", "#7a5634"]
        self.hero_message.configure(fg=colors[self._hero_glow_phase % len(colors)])
        self._hero_glow_phase += 1
        self.root.after(550, self._animate_hero)

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._sync_mode_ui()

    def _sync_mode_ui(self) -> None:
        mode = self.mode_var.get()
        mapping = {
            "audio": ("Baixar musica", "Cole o link do YouTube, escolha o formato de audio e inicie o download.", "Baixar musica agora", str(AUDIO_DIR)),
            "video": ("Baixar video", "Cole o link do YouTube, escolha o formato de video e salve o arquivo na pasta desejada.", "Baixar video agora", str(VIDEO_DIR)),
            "convert": ("Converter para MP3", "Selecione um arquivo do seu computador e gere uma versao MP3 com poucos cliques.", "Converter agora", str(CONVERTED_DIR)),
        }
        title, desc, primary_label, default_path = mapping[mode]
        self.section_title_var.set(title)
        self.section_desc_var.set(desc)
        self.primary_button_var.set(primary_label)

        self.youtube_frame.grid_remove()
        self.convert_frame.grid_remove()

        if mode == "convert":
            self.convert_destination_var.set(default_path)
            self.convert_frame.grid()
            self.local_file_entry.focus_set()
        else:
            self.destination_var.set(default_path)
            self.youtube_frame.grid()
            self.url_entry.focus_set()

        if mode == "audio":
            self.audio_options.grid()
            self.video_options.grid_remove()
        elif mode == "video":
            self.video_options.grid()
            self.audio_options.grid_remove()

        labels = {"audio": "Baixar musica", "video": "Baixar video", "convert": "Converter para MP3"}
        for key, button in self.mode_buttons.items():
            active = key == mode
            button.configure(
                text=f"> {labels[key]}" if active else labels[key],
                bg=self.PRIMARY if active else self.SECONDARY,
                fg="white" if active else self.TEXT,
                activebackground=self.PRIMARY_ACTIVE if active else self.SECONDARY_ACTIVE,
                activeforeground="white" if active else self.TEXT,
            )

    def _looks_like_youtube_url(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
        except Exception:
            return False
        host = (parsed.netloc or "").lower()
        return parsed.scheme in {"http", "https"} and any(domain in host for domain in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"))

    def _choose_download_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.destination_var.get() or str(AUDIO_DIR))
        if selected:
            self.destination_var.set(selected)

    def _choose_convert_folder(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.convert_destination_var.get() or str(CONVERTED_DIR))
        if selected:
            self.convert_destination_var.set(selected)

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
        self._open_folder(self.destination_var.get())

    def _open_convert_destination(self) -> None:
        self._open_folder(self.convert_destination_var.get())

    def _set_busy_state(self, message: str, details: str) -> None:
        self.progress_var.set(0)
        self.status_var.set(message)
        self.details_var.set(details)

    def _start_youtube_download(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            messagebox.showinfo(APP_NAME, "Ja existe um processo em andamento. Aguarde terminar.")
            return

        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning(APP_NAME, "Cole primeiro o link do YouTube.")
            self.url_entry.focus_set()
            return
        if not self._looks_like_youtube_url(url):
            messagebox.showwarning(APP_NAME, "Informe um link valido do YouTube.")
            self.url_entry.focus_set()
            return

        media_type = self.mode_var.get()
        output_format = self.audio_format_var.get() if media_type == "audio" else self.video_format_var.get()
        destination = Path(self.destination_var.get().strip() or str(AUDIO_DIR if media_type == "audio" else VIDEO_DIR)).expanduser()
        request = DownloadRequest(url=url, destination=destination, media_type=media_type, output_format=output_format)

        friendly_type = "musica" if media_type == "audio" else "video"
        self._set_busy_state("Iniciando download...", f"Preparando o download de {friendly_type}.")
        self._append_log(f"Novo download: {request.url}")
        self._append_log(f"Modo escolhido: {friendly_type}")
        self._append_log(f"Formato: {request.output_format.upper()}")
        self._append_log(f"Pasta de destino: {request.destination}")

        self._worker_thread = threading.Thread(target=self._download_worker, args=(request,), daemon=True)
        self._worker_thread.start()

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

    def _apply_update(self, update: ProgressUpdate) -> None:
        if update.stage == "error":
            self.progress_var.set(0)
            self.status_var.set(update.message)
            self.details_var.set(update.downloaded_text)
            self._append_log(f"Erro: {update.downloaded_text}")
            return

        self.progress_var.set(update.percent)
        self.status_var.set(update.message)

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

    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", f"{text}\n")
        self.log.see("end")
        self.log.configure(state="disabled")
