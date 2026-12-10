"""Piper installation and voice selection for the desktop app."""
import queue
import threading
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

import piper_local as piper
from idioma import t


def primero_mi_idioma(voice, language):
    """Sort key: downloaded voices, then those in the app's language, then the rest.

    The list started with Afrikaans and that row was preselected, so pressing
    «Select voice» downloaded a 73 MB voice nobody asked for.
    """
    mine = voice["id"].split("_")[0].casefold() == str(language).split("-")[0].casefold()
    return (not piper.is_model(piper.model_path(voice["id"])), not mine, voice["label"])


class PiperMixin:
    _piper_cancel = None
    _piper_catalogue = None
    _piper_picker = None

    def _browse_piper(self):
        if self._piper_cancel is not None:
            return
        if self._piper_picker is not None and self._piper_picker.winfo_exists():
            self._piper_picker.lift()
            return
        parent = self.root.grab_current() or self.root
        if not piper.runtime_path().is_file():
            if piper.runtime_asset() is None:
                messagebox.showerror(t("Install Piper"),
                                     t("Piper is unavailable on this system."), parent=parent)
                return
            if not messagebox.askyesno(t("Install Piper"),
                                      t("Download and install Piper for offline speech?"),
                                      parent=parent):
                return
            self._piper_task(t("Installing Piper…"), piper.install_runtime,
                             lambda _: self._browse_piper())
            return
        if self._piper_catalogue is None:
            self._piper_task(t("Loading Piper voice catalogue…"), piper.load_catalogue,
                             self._show_piper_picker, self._piper_catalogue_failed)
        else:
            self._show_piper_picker(self._piper_catalogue)

    def _piper_catalogue_failed(self, error):
        self._show_piper_picker([], t("Could not load the online catalogue: {error}", error=error))

    def _piper_task(self, title, operation, done, failed=None):
        """Run downloads outside Tk and poll for progress and completion on Tk."""
        parent = self.root.grab_current()
        win = self._modal(title, 440, 175)
        if parent:
            win.transient(parent)
        self._s_titulo(win, title)
        bar = ctk.CTkProgressBar(win, mode="indeterminate", progress_color=self._col("--accent"))
        bar.pack(fill="x", padx=24, pady=8)
        bar.start()
        cancel = self._piper_cancel = threading.Event()
        cancel_button = self._btn(win, t("Cancel"), cancel.set)
        cancel_button.pack(side="right", padx=24, pady=12)
        win.protocol("WM_DELETE_WINDOW", cancel.set)
        win.bind("<Escape>", lambda _: cancel.set())
        results = queue.SimpleQueue()
        progress = (0, 0)

        def advance(count, total):
            nonlocal progress
            progress = count, total

        def run():
            try:
                result = operation(cancel=cancel, progress=advance)
            except Exception as exc:
                results.put((None, exc))
            else:
                results.put((result, None))

        def poll():
            try:
                result, error = results.get_nowait()
            except queue.Empty:
                count, total = progress
                if total and bar.cget("mode") == "indeterminate":
                    bar.stop()
                    bar.configure(mode="determinate")
                elif not total and bar.cget("mode") == "determinate":
                    bar.configure(mode="indeterminate")
                    bar.start()
                if total:
                    bar.set(min(count / total, 1))
                if cancel.is_set():
                    cancel_button.configure(state="disabled", text=t("Cancelling…"))
                win.after(50, poll)
                return

            bar.stop()
            win.destroy()
            self._piper_cancel = None
            if parent is not None:
                self._grab(parent)
            if error is None:
                done(result)
            elif isinstance(error, piper.Cancelled):
                self.set_status(t("Piper download cancelled."))
            elif failed is not None:
                failed(error)
            else:
                messagebox.showerror(title, str(error), parent=parent or self.root)

        threading.Thread(target=run, daemon=True).start()
        win.after(50, poll)

    def _show_piper_picker(self, catalogue, error=None):
        if error is None:
            self._piper_catalogue = catalogue
        installed = {v["id"]: v for v in piper.installed_voices()}
        voices = installed | {v["id"]: v for v in catalogue}
        parent = self.root.grab_current()
        win = self._piper_picker = self._modal(t("Piper voices"), 660, 480)
        if parent:
            win.transient(parent)

        def close():
            win.destroy()
            if parent is not None:
                self._grab(parent)

        win.protocol("WM_DELETE_WINDOW", close)
        win.bind("<Escape>", lambda _: close())
        self._s_titulo(win, t("Piper voices"))
        if error:
            self._s_etiqueta(win, error, ayuda=True)
        search = tk.StringVar(win)
        ctk.CTkLabel(win, text=t("Search voices"), font=self.font(),
                     text_color=self._col("--text")).pack(anchor="w", padx=24)
        entry = ctk.CTkEntry(win, textvariable=search, font=self.font(),
                             fg_color=self._col("--surface"), text_color=self._col("--text"))
        entry.pack(fill="x", padx=24, pady=(0, 8))
        frame = ctk.CTkFrame(win, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=24)
        rows = tk.Listbox(frame, exportselection=False, font=self.native_font,
                          bg=self._col("--surface"), fg=self._col("--text"),
                          highlightbackground=self._col("--border-strong"),
                          highlightcolor=self._col("--focus"), highlightthickness=2,
                          selectbackground=self._col("--accent"),
                          selectforeground=self._col("--accent-text"))
        scroll = ctk.CTkScrollbar(frame, command=rows.yview)
        scroll.pack(side="right", fill="y")
        rows.configure(yscrollcommand=scroll.set)
        rows.pack(side="left", fill="both", expand=True)

        shown = []

        def choose():
            indices = rows.curselection()
            if not indices or self._piper_cancel is not None:
                return
            voice = shown[indices[0]]

            def selected(_=None):
                self._reload_voices()
                self._on_engine_changed("piper")
                chosen = next((v for v in self.voices if v["id"] == voice["id"]), None)
                if chosen:
                    self.voice_combo.set(chosen["label"])
                self._on_voice_changed()
                self._refresh_installed_voices()
                self.set_status(t("Piper voice selected: {voice}", voice=voice["id"]))
                close()

            if voice["id"] in installed:
                selected()
            else:
                self._piper_task(t("Downloading Piper voice…"),
                                 lambda **kwargs: piper.install_voice(voice, **kwargs),
                                 selected)

        footer = ctk.CTkFrame(win, fg_color="transparent")
        footer.pack(fill="x", padx=24, pady=12)
        select = self._btn(footer, t("Select voice"), choose, accent=True)
        select.pack(side="right")

        def filter_voices(*_):
            query = search.get().casefold().split()
            rows.delete(0, tk.END)
            shown[:] = sorted((v for v in voices.values()
                               if all(word in v["label"].casefold() for word in query)),
                              key=lambda v: primero_mi_idioma(v, self.cfg.get("language", "")))
            for voice in shown:
                state = t("Downloaded") if voice["id"] in installed else t("Requires download")
                rows.insert(tk.END, f"{voice['label']}  ·  {state}")
            if shown:
                rows.selection_set(0)
                rows.activate(0)
            select.configure(state="normal" if shown else "disabled")

        search.trace_add("write", filter_voices)
        rows.bind("<Double-Button-1>", lambda _: choose())
        rows.bind("<Return>", lambda _: choose())
        entry.bind("<Return>", lambda _: choose())

        def focus_rows(_):
            rows.focus_set()
            return "break"

        entry.bind("<Down>", focus_rows)
        filter_voices()
        entry.focus_set()

    def _build_piper_settings(self, parent):
        self._s_titulo(parent, t("Local voices (Piper)"))
        button = self._btn(parent, t("Browse Piper voices"), self._browse_piper)
        button.pack(anchor="w", padx=24, pady=8)
        self.piper_voice_list = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        self.piper_voice_list.pack(fill="both", expand=True, padx=24)
        self._refresh_installed_voices()

    def _refresh_installed_voices(self):
        listing = getattr(self, "piper_voice_list", None)
        if listing is None or not listing.winfo_exists():
            return
        for child in listing.winfo_children():
            child.destroy()
        voices = piper.installed_voices()
        if not voices:
            self._s_etiqueta(listing, t("No Piper voices downloaded."), ayuda=True)
        for voice in voices:
            row = ctk.CTkFrame(listing, fg_color=self._col("--surface-2"))
            row.pack(fill="x", pady=3)
            self._btn(row, t("Delete"), lambda key=voice["id"]: self._delete_piper_voice(key)).pack(side="right")
            ctk.CTkLabel(row, text=voice["label"], text_color=self._col("--text"),
                         font=self.font()).pack(side="left", padx=8)

    def _delete_piper_voice(self, voice_id):
        if not self.confirmar(t("Delete Piper voice"), t("Delete {voice} from this device?", voice=voice_id)):
            self._grab(self.settings_win)
            return
        self._grab(self.settings_win)
        try:
            piper.delete_voice(voice_id)
        except OSError as exc:
            messagebox.showerror(t("Delete Piper voice"), str(exc), parent=self.settings_win)
            return
        if self.current_engine == "piper":
            self._reload_voices()
            self.voice_combo.set(self.voices[0]["label"])
            self._on_voice_changed()
        self._refresh_installed_voices()
