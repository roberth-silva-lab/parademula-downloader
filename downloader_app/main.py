from __future__ import annotations

from pathlib import Path
import tkinter as tk

from downloader_app.config import BASE_DIR, ensure_directories
from downloader_app.ui.main_window import MainWindow

try:
    from PIL import Image, ImageTk
except Exception:
    Image = None
    ImageTk = None


SPLASH_BG = "#e6d5b8"
SPLASH_SIZE = (500, 300)
SPLASH_DURATION_MS = 3000
LOGO_PATH = BASE_DIR / "docs" / "images" / "logo" / "logo.png"


def _center_window(window: tk.Tk, width: int, height: int) -> None:
    screen_width = window.winfo_screenwidth()
    screen_height = window.winfo_screenheight()
    pos_x = (screen_width - width) // 2
    pos_y = (screen_height - height) // 2
    window.geometry(f"{width}x{height}+{pos_x}+{pos_y}")


def _load_logo(master: tk.Misc) -> object | None:
    if not LOGO_PATH.exists():
        return None

    if Image is not None and ImageTk is not None:
        try:
            image = Image.open(LOGO_PATH)
            image = image.convert("RGBA")
            image.thumbnail((150, 150))
            return ImageTk.PhotoImage(image, master=master)
        except Exception:
            pass

    try:
        image = tk.PhotoImage(file=str(LOGO_PATH), master=master)
        width = max(1, image.width())
        height = max(1, image.height())
        scale = max(1, round(max(width / 150, height / 150)))
        return image.subsample(scale, scale)
    except Exception:
        return None


def _apply_fade_in(window: tk.Tk, current_alpha: float = 0.0, target_alpha: float = 1.0, step: float = 0.08) -> None:
    next_alpha = min(target_alpha, current_alpha + step)
    window.attributes("-alpha", next_alpha)
    if next_alpha < target_alpha:
        window.after(40, lambda: _apply_fade_in(window, next_alpha, target_alpha, step))


def show_splash_screen() -> None:
    splash = tk.Tk()
    splash.overrideredirect(True)
    splash.configure(bg=SPLASH_BG)
    splash.attributes("-alpha", 0.0)

    width, height = SPLASH_SIZE
    _center_window(splash, width, height)

    container = tk.Frame(splash, bg=SPLASH_BG)
    container.pack(fill="both", expand=True)

    logo_image = _load_logo(splash)
    if logo_image is not None:
        logo_label = tk.Label(container, image=logo_image, bg=SPLASH_BG, bd=0)
        logo_label.image = logo_image
        logo_label.pack(pady=(30, 12))
    else:
        spacer = tk.Frame(container, width=150, height=150, bg=SPLASH_BG)
        spacer.pack(pady=(30, 12))

    tk.Label(
        container,
        text="ParaDeMula Downloader",
        bg=SPLASH_BG,
        fg="#2d2418",
        font=("Arial", 20, "bold"),
    ).pack()

    tk.Label(
        container,
        text="Para de mula guri, baixa logo!",
        bg=SPLASH_BG,
        fg="#4b3d2d",
        font=("Arial", 12),
    ).pack(pady=(8, 0))

    _apply_fade_in(splash)
    splash.after(SPLASH_DURATION_MS, splash.destroy)
    splash.mainloop()


def open_main_window() -> None:
    window = MainWindow()
    window.run()


def run() -> None:
    ensure_directories()
    show_splash_screen()
    open_main_window()
