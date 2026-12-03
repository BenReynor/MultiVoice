"""Keyboard accessible voice picker."""
import os
import shutil
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

import platform_utils
import tts_engine
from ajustes import ENGINES
from idioma import t


class VoiceButton(ctk.CTkButton):
    def get(self):
        return self.cget("text")

    def set(self, value):
        self.configure(text=value)

    def configure(self, **kwargs):
        kwargs.pop("values", None)
        return super().configure(**kwargs)


class SelectorVozMixin:
    def open_voice_selector(self):
        old = getattr(self, "voice_selector", None)
        if old is not None and old.winfo_exists():
            old.lift()
            return
        win = self.voice_selector = ctk.CTkToplevel(self.root)
        win.title(t("Choose a voice"))
        win.geometry("760x580")
        win.minsize(580, 400)
        win.configure(fg_color=self._col("--bg"))
        win.transient(self.root)
        win.bind("<Escape>", lambda event: win.destroy())
        self.selector_voices = []
        for engine in ENGINES:
            voices = (self.voices if engine == self.current_engine else
                      tts_engine.list_voices(engine, platform_utils.config_dir()))
            for voice in voices:
                if voice.get("engine") != engine:
                    continue
                voice = dict(voice)
                if engine in ("robot", "windows"):
                    voice["offline"] = True
                if engine == "robot":
                    binary = tts_engine.espeak_bin()
                    voice["requires_download"] = not (os.path.isfile(binary) or shutil.which(binary))
                    if voice["id"] == tts_engine.ROBOT_VOICE:
                        voice.setdefault("language", "es")
                self.selector_voices.append(voice)
        self.selector_language = tk.StringVar(value=self.cfg.get("language", "en"))
        self.selector_engine = tk.StringVar(value=t("All engines"))
        self.selector_search = tk.StringVar()
        bar = ctk.CTkFrame(win, fg_color=self._col("--surface"))
        bar.pack(fill="x", padx=12, pady=12)
        langs = sorted({self._voice_language(v) for v in self.selector_voices} - {""})
        for label, variable, values, attr in (
            (t("Language"), self.selector_language, [t("All languages")] + langs, "selector_language_menu"),
            (t("Engine"), self.selector_engine, [t("All engines")] + list(ENGINES.values()), "selector_engine_menu"),
        ):
            col = ctk.CTkFrame(bar, fg_color="transparent")
            col.pack(side="left", padx=8, pady=8)
            ctk.CTkLabel(col, text=label, text_color=self._col("--text")).pack(anchor="w")
            menu = ttk.Combobox(col, textvariable=variable, values=values, state="readonly", width=17, takefocus=True)
            menu.pack()
            menu.bind("<Up>", lambda e, m=menu: self._selector_cycle(m, -1))
            menu.bind("<Down>", lambda e, m=menu: self._selector_cycle(m, 1))
            setattr(self, attr, menu)
        col = ctk.CTkFrame(bar, fg_color="transparent")
        col.pack(side="left", fill="x", expand=True, padx=8, pady=8)
        ctk.CTkLabel(col, text=t("Search name, language or country"), text_color=self._col("--text")).pack(anchor="w")
        self.selector_entry = ctk.CTkEntry(col, textvariable=self.selector_search, fg_color=self._col("--surface"),
                                           text_color=self._col("--text"), border_color=self._col("--border-strong"))
        self.selector_entry.pack(fill="x")
        ctk.CTkLabel(win, text=t("Up/Down: select · Space: preview · F: favorite · Enter: choose · Esc: cancel"),
                     text_color=self._col("--text-2")).pack(anchor="w", padx=12)
        frame = ctk.CTkFrame(win, fg_color=self._col("--surface"))
        frame.pack(fill="both", expand=True, padx=12, pady=8)
        self.selector_list = tk.Listbox(frame, exportselection=False, takefocus=True, activestyle="none",
                                        bg=self._col("--surface-2"), fg=self._col("--text"),
                                        selectbackground=self._col("--accent"),
                                        selectforeground=self._col("--accent-text"),
                                        highlightbackground=self._col("--border-strong"),
                                        highlightcolor=self._col("--accent"),
                                        highlightthickness=2, borderwidth=0, font=self.font())
        scrollbar = tk.Scrollbar(frame, command=self.selector_list.yview)
        self.selector_list.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.selector_list.pack(side="left", fill="both", expand=True)
        self.selector_list.bind("<space>", lambda e: self._selector_action("preview"))
        self.selector_list.bind("<KeyPress-f>", lambda e: self._selector_action("favorite"))
        self.selector_list.bind("<KeyPress-F>", lambda e: self._selector_action("favorite"))
        self.selector_list.bind("<Return>", lambda e: self._selector_action("choose"))
        self.selector_list.bind("<Double-Button-1>", lambda e: self._selector_action("choose"))
        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=(0, 12))
        ctk.CTkButton(actions, text=t("Browse Piper voices"), command=self._browse_piper,
                      fg_color=self._col("--surface-2"), hover_color=self._col("--surface-hover"),
                      text_color=self._col("--text")).pack(side="right")
        for label, action in (("☆", "favorite"), ("▶", "preview"), (t("Choose a voice"), "choose")):
            ctk.CTkButton(actions, text=label, command=lambda a=action: self._selector_action(a),
                          fg_color=self._col("--surface-2"), hover_color=self._col("--surface-hover"),
                          text_color=self._col("--text")).pack(side="left", padx=(0, 6))
        for var in (self.selector_language, self.selector_engine, self.selector_search):
            var.trace_add("write", lambda *_: self._render_voice_selector())
        self._render_voice_selector()
        win.after(100, self.selector_language_menu.focus_set)

    @staticmethod
    def _selector_cycle(menu, step):
        values = menu.cget("values")
        index = menu.current()
        menu.current(max(0, min(len(values) - 1, index + step)))
        return "break"

    @staticmethod
    def _voice_language(voice):
        return (voice.get("language") or voice.get("id", "").split("-")[0]).lower()

    def _render_voice_selector(self):
        selected = self._selector_selected()
        self.selector_list.delete(0, "end")
        favorites = self.cfg.get("favorite_voices", [])
        if not isinstance(favorites, list):
            favorites = []
        lang, engine = self.selector_language.get(), self.selector_engine.get()
        query = self.selector_search.get().casefold().strip()
        voices = sorted(self.selector_voices, key=lambda v: (v["id"] not in favorites, v["label"].casefold()))
        self.selector_results = []
        for voice in voices:
            if lang != t("All languages") and self._voice_language(voice) != lang:
                continue
            if engine != t("All engines") and ENGINES.get(voice["engine"]) != engine:
                continue
            searchable = " ".join(str(voice.get(k, "")) for k in
                                  ("label", "name", "language", "country", "locale", "id"))
            if query and query not in searchable.casefold():
                continue
            self.selector_results.append(voice)
            labels = ["★" if voice["id"] in favorites else "☆", voice["label"], ENGINES[voice["engine"]]]
            if voice.get("offline"):
                labels.append(t("Offline"))
            if voice.get("requires_download"):
                labels.append(t("Requires download"))
            self.selector_list.insert("end", "  ·  ".join(labels))
        if self.selector_results:
            index = next((i for i, v in enumerate(self.selector_results) if v is selected), 0)
            self.selector_list.selection_set(index)
            self.selector_list.activate(index)
            self.selector_list.see(index)

    def _selector_selected(self):
        indices = self.selector_list.curselection()
        results = getattr(self, "selector_results", [])
        return results[indices[0]] if indices and indices[0] < len(results) else None

    def _selector_action(self, action):
        voice = self._selector_selected()
        if voice is None:
            return "break"
        if action == "favorite":
            favorites = self.cfg.get("favorite_voices")
            if not isinstance(favorites, list):
                favorites = self.cfg["favorite_voices"] = []
            if voice["id"] in favorites:
                favorites.remove(voice["id"])
            else:
                favorites.append(voice["id"])
            self._save_soon()
            self._render_voice_selector()
        elif not voice.get("requires_download"):
            if action == "preview":
                job = self._build_job(t("Hello, this is a preview of my voice."), voice=voice)
                job.update(voice_label=voice["label"], queue=True, local_only=True)
                self.worker.enqueue(job)
            else:
                self._on_engine_changed(voice["engine"])
                if not any(v["id"] == voice["id"] for v in self.voices):
                    self.voices.insert(0, voice)
                self.voice_combo.set(voice["label"])
                self._on_voice_changed()
                self.voice_selector.destroy()
        return "break"
