"""Dialogs for exporting and importing portable packs."""

import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

import packs
from idioma import t


class PackMixin:
    def open_packs_menu(self):
        """Small menu under the «Packs» button: export or import."""
        menu = tk.Menu(self.root, tearoff=0,
                       bg=self._col("--surface"), fg=self._col("--text"),
                       activebackground=self._col("--accent"),
                       activeforeground=self._col("--accent-text"),
                       font=(self.native_font.cget("family"), self._px("--fs-md", 13)),
                       relief="flat", borderwidth=1)
        menu.add_command(label=t("Export pack…"), command=self.export_pack_dialog)
        menu.add_command(label=t("Import pack…"), command=self.import_pack_dialog)
        boton = self.btn_packs
        x, y = boton.winfo_rootx(), boton.winfo_rooty() + boton.winfo_height()
        try:
            menu.tk_popup(x, y, 0)  # entry 0 active: arrows and Enter work at once
        finally:
            menu.grab_release()
        self.packs_menu = menu
        return menu

    def export_pack_dialog(self):
        win = ctk.CTkToplevel(self.root)
        win.title(t("Export pack"))
        win.geometry("430x480")
        win.transient(self.root)
        ctk.CTkLabel(win, text=t("Choose profiles to include")).pack(pady=10)
        listing = ctk.CTkScrollableFrame(win)
        listing.pack(fill="both", expand=True, padx=12)
        choices = {}
        for name in self.cfg.get("profiles", {}):
            var = tk.BooleanVar(value=True)
            choices[name] = var
            ctk.CTkCheckBox(listing, text=name, variable=var).pack(anchor="w", pady=3)
        include = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(win, text=t("Include soundboard sounds"), variable=include).pack(pady=10)

        def save():
            path = filedialog.asksaveasfilename(
                parent=win,
                title=t("Export pack"),
                defaultextension=".mvpack",
                filetypes=[("MultiVoice pack", "*.mvpack")],
            )
            if not path:
                return
            try:
                packs.export_pack(
                    path, self.cfg, [n for n, v in choices.items() if v.get()], self._sb_dir(), include.get()
                )
            except (OSError, ValueError) as exc:
                messagebox.showerror(t("Pack error"), str(exc), parent=win)
                return
            win.destroy()
            self.set_status(t("Pack exported"))

        self._btn(win, t("Export pack"), save).pack(pady=10)

    def import_pack_dialog(self):
        path = filedialog.askopenfilename(
            parent=self.root, title=t("Import pack"), filetypes=[("MultiVoice pack", "*.mvpack")]
        )
        if not path:
            return
        try:
            pack = packs.read_pack(path)
        except ValueError as exc:
            messagebox.showerror(t("Pack error"), str(exc), parent=self.root)
            return
        data = pack[0]
        clashes = packs.conflicts(self.cfg, data)
        win = ctk.CTkToplevel(self.root)
        win.title(t("Import pack"))
        win.geometry("540x560")
        win.transient(self.root)
        box = ctk.CTkTextbox(win, wrap="word")
        box.pack(fill="both", expand=True, padx=12, pady=12)
        for label, items, key in (
            (t("Profiles"), list(data["profiles"]), "profiles"),
            (t("Phrase categories"), list(data["phrases"]), "phrases"),
            (t("Dictionary entries"), [r["text"] for r in data["dictionary"]], "dictionary"),
            (t("Sounds"), [s["name"] for s in data["sounds"]], "sounds"),
        ):
            box.insert("end", label + ":\n")
            for item in items:
                box.insert("end", "  " + item + ("  " + t("(name conflict)") if item in clashes[key] else "") + "\n")
            if key == "phrases":
                for category, phrases in data["phrases"].items():
                    for phrase in phrases:
                        box.insert("end", f"    {category}: {phrase['text']}\n")
            if key == "dictionary":
                for rule in data["dictionary"]:
                    box.insert("end", f"    {rule['text']} → {rule['say']}\n")
            box.insert("end", "\n")
        box.configure(state="disabled")
        ctk.CTkLabel(win, text=t("When names conflict:")).pack()
        policy = tk.StringVar(value="rename")
        for value, label in (
            ("rename", t("Rename incoming")),
            ("replace", t("Replace existing")),
            ("skip", t("Skip incoming")),
        ):
            ctk.CTkRadioButton(win, text=label, variable=policy, value=value).pack(anchor="w", padx=20, pady=2)

        def apply():
            try:
                packs.import_pack(self.cfg, pack, self._sb_dir(), policy.get())
            except (ValueError, OSError) as exc:
                messagebox.showerror(t("Pack error"), str(exc), parent=win)
                return
            self._save_soon()
            self._refresh_profiles()
            self._refresh_frases()
            self._refresh_pronunciacion()
            self._refresh_soundboard()
            win.destroy()
            self.set_status(t("Pack imported"))

        self._btn(win, t("Import pack"), apply).pack(pady=10)
