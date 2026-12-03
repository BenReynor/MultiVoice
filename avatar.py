"""PNGTuber window driven by the same level as the queue meter."""
import base64
import io
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageDraw

from idioma import t
import perfiles


def mouth_level(level, previous, threshold=0.3, smoothing=0.5):
    """Return the filtered level and mouth state for a meter sample."""
    smoothing = max(0.0, min(0.95, float(smoothing)))
    value = smoothing * previous + (1 - smoothing) * max(0.0, min(1.0, level))
    return value, value >= max(0.0, min(1.0, threshold)) and value > 0


def example(open_mouth):
    image = Image.new("RGBA", (400, 400))
    draw = ImageDraw.Draw(image)
    draw.ellipse((60, 25, 340, 360), fill="#f2c9a4", outline="#303047", width=8)
    draw.ellipse((120, 145, 155, 185), fill="#303047")
    draw.ellipse((245, 145, 280, 185), fill="#303047")
    if open_mouth:
        draw.ellipse((160, 230, 240, 300), fill="#703247", outline="#303047", width=6)
    else:
        draw.arc((150, 220, 250, 270), 10, 170, fill="#303047", width=7)
    return image


class Avatar:
    def __init__(self, app):
        self.app = app
        self.level = 0.0
        self.key = None
        self.images = []
        self.win = tk.Toplevel(app.root)
        self.win.title(t("Avatar"))
        self.win.geometry("400x400")
        self.canvas = tk.Label(self.win, borderwidth=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.settings = ctk.CTkToplevel(app.root)
        self.settings.title(t("Avatar settings"))
        self.settings.geometry("420x410")
        ctk.CTkLabel(self.settings, text=t("Settings apply to the active profile")).pack(pady=8)
        for label, key in (("Closed mouth image", "closed"), ("Open mouth image", "open")):
            ctk.CTkButton(self.settings, text=t(label), command=lambda k=key: self.choose(k)).pack(pady=4)
        ctk.CTkButton(self.settings, text=t("Use example avatar"), command=self.reset).pack(pady=4)
        ctk.CTkButton(self.settings, text=t("Background color"), command=self.color).pack(pady=4)
        self.transparent = tk.BooleanVar()
        ctk.CTkCheckBox(self.settings, text=t("Transparent background (if supported)"),
                        variable=self.transparent, command=self.set_transparent).pack(pady=4)
        ctk.CTkLabel(self.settings, text=t("Mouth threshold")).pack()
        self.threshold = ctk.CTkSlider(self.settings, from_=0, to=1, command=self.update_threshold)
        self.threshold.pack(fill="x", padx=30)
        ctk.CTkLabel(self.settings, text=t("Smoothing")).pack()
        self.smoothing = ctk.CTkSlider(self.settings, from_=0, to=0.95, command=self.update_smoothing)
        self.smoothing.pack(fill="x", padx=30)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.settings.protocol("WM_DELETE_WINDOW", self.settings.withdraw)
        self.refresh()

    def config(self):
        name = self.app.cfg.get("active_profile", "")
        profiles = perfiles.asegurar(self.app.cfg)
        if name in profiles:
            return profiles[name].setdefault("avatar", {})
        return self.app.cfg.setdefault("avatar", {})

    def save(self, key, value):
        self.config()[key] = value
        self.app._save_soon()
        self.key = None

    def choose(self, key):
        path = filedialog.askopenfilename(parent=self.settings, filetypes=[("PNG / GIF", "*.png *.gif")])
        if path:
            try:
                with Image.open(path) as image:
                    image.verify()
            except (OSError, ValueError):
                messagebox.showerror(t("Avatar"), t("Could not open the image"), parent=self.settings)
                return
            self.save(key, path)

    def reset(self):
        self.save("closed", "")
        self.save("open", "")

    def color(self):
        color = colorchooser.askcolor(color=self.config().get("background", "#00ff00"), parent=self.settings)[1]
        if color:
            self.save("background", color)

    def set_transparent(self):
        self.save("transparent", self.transparent.get())

    def update_threshold(self, value):
        self.save("threshold", value)

    def update_smoothing(self, value):
        self.save("smoothing", value)

    def refresh(self):
        cfg = self.config()
        self.threshold.set(cfg.get("threshold", 0.3))
        self.smoothing.set(cfg.get("smoothing", 0.5))
        self.transparent.set(cfg.get("transparent", False))
        self.key = None

    def tick(self, level):
        if not self.win.winfo_exists():
            return
        cfg = self.config()
        profile = self.app.cfg.get("active_profile", "")
        if getattr(self, "profile", None) != profile:
            self.profile = profile
            self.refresh()
        key = (cfg.get("closed"), cfg.get("open"), cfg.get("background", "#00ff00"),
               cfg.get("transparent", False), self.win.winfo_width(), self.win.winfo_height())
        if key != self.key:
            self.key = key
            bg = key[2]
            try:
                self.win.attributes("-transparentcolor", bg if key[3] else "")
            except tk.TclError:
                if key[3]:
                    self.app.set_status(t("Transparent background is not supported; using a solid color"))
            self.images = []
            size = (max(1, key[4]), max(1, key[5]))
            for i, path in enumerate(key[:2]):
                try:
                    with Image.open(path) as source:
                        image = source.convert("RGBA")
                except (OSError, ValueError, AttributeError, TypeError):
                    image = example(i == 1)
                image.thumbnail(size, Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", size, bg)
                canvas.alpha_composite(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
                data = io.BytesIO()
                canvas.save(data, format="PNG")
                self.images.append(tk.PhotoImage(data=base64.b64encode(data.getvalue())))
        self.level, opened = mouth_level(level, self.level, cfg.get("threshold", 0.3), cfg.get("smoothing", 0.5))
        self.canvas.configure(image=self.images[int(opened)], bg=key[2])

    def close(self):
        self.settings.destroy()
        self.win.destroy()
