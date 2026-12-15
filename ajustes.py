"""Ventana modal de Ajustes y diálogos modales (mezcla para TTSApp).

Estilo Discord: columna de secciones a la izquierda, contenido a la derecha.
Todos los colores salen de la paleta del tema (`self._col`).
"""
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

import atajo
import idioma
import perfiles
import piper_local
import pulsar_hablar
import virtualmic
import voz_vivo
import platform_utils as pu
from idioma import t

ENGINES = {"edge": "Microsoft Edge", "gtts": "Google TTS",
           "robot": "Sonido robot", "piper": "Piper (offline)"}
if sys.platform.startswith("win"):
    ENGINES["windows"] = "Windows voices"
# Las claves identifican la sección; el texto mostrado sale de `_titulo_seccion`.
SECCIONES = ("General", "Audio", "Sonido robot", "Atajos", "Use in other apps", "Voices", "Mobile")


VOCES_DE_EJEMPLO = 12


def voces_de_ejemplo(voices, limite=VOCES_DE_EJEMPLO):
    """A few voice names for the chat reader, not all of them.

    Listing every voice (14,806 with the robot engine) made a label so tall
    that X refused to draw it and the app closed when opening Settings.
    """
    nombres = ", ".join(v["label"] for v in voices[:limite])
    if len(voices) > limite:
        return t("Available voices: {voices}… and {count} more (see the voice picker)",
                 voices=nombres, count=len(voices) - limite)
    return t("Available voices: {voices}", voices=nombres)


def _titulo_seccion(clave):
    """Nombre traducido de una sección (se evalúa al construir la ventana)."""
    return {"General": t("General"), "Audio": t("Audio"),
            "Sonido robot": t("Robot sound"), "Atajos": t("Shortcuts"),
            "Use in other apps": t("Use in other apps"), "Voices": t("Voices"),
            "Mobile": t("Mobile")}[clave]


def app_guides():
    return (
            ("Discord", t("Settings → Voice & Video → Input Device. Push-to-talk is available under Input Mode.")),
            ("Telegram Desktop", t("Settings → Advanced → Calls → Input device (or call settings). Push-to-talk is available in voice chats; check their settings.")),  # noqa: E501
            ("WhatsApp Desktop", t("In a call, open the microphone/device menu and choose the input. Push-to-talk is not available for calls.")),  # noqa: E501
            ("WhatsApp Web", t("In the browser's site permissions choose the microphone and allow access. Calling availability depends on the browser and WhatsApp version; push-to-talk is not available for calls.")),  # noqa: E501
            ("Zoom", t("Settings → Audio → Microphone. Hold Space to temporarily unmute when muted; this is not a configurable push-to-talk mode.")),  # noqa: E501
            ("Google Meet", t("More options → Settings → Audio → Microphone, and allow microphone access in the browser. Hold Space to temporarily unmute.")),  # noqa: E501
            ("Microsoft Teams", t("Settings → Devices → Audio settings → Microphone, or Device settings during a call. Ctrl+Space temporarily unmutes where supported.")),  # noqa: E501
            ("OBS", t("Settings → Audio → Mic/Auxiliary Audio, or add an Audio Input Capture source. Push-to-talk can be enabled in Settings → Audio and assigned in Hotkeys.")),  # noqa: E501
            (t("Games with voice chat"), t("Open the game's audio or voice chat settings and select the input device; if absent, set the system default microphone. Push-to-talk availability and key depend on the game.")),  # noqa: E501
    )


class AjustesMixin:
    settings_win = None

    # ---------- Modales ----------
    def _modal(self, titulo, ancho, alto):
        """Ventana modal propia, centrada sobre la principal; Escape la cierra."""
        win = ctk.CTkToplevel(self.root)
        win.title(titulo)
        win.configure(fg_color=self._col("--bg"))
        win.resizable(False, False)
        win.transient(self.root)
        try:
            x = self.root.winfo_rootx() + (self.root.winfo_width() - ancho) // 2
            y = self.root.winfo_rooty() + (self.root.winfo_height() - alto) // 2
        except tk.TclError:
            x = y = 100
        win.geometry(f"{ancho}x{alto}+{max(x, 0)}+{max(y, 0)}")
        win.bind("<Escape>", lambda e: win.destroy())
        win.after(150, lambda: self._grab(win))
        return win

    def confirmar(self, titulo, mensaje, texto_ok=None):
        """Diálogo modal Cancelar / confirmar. Devuelve True si se confirma."""
        win = self._modal(titulo, 420, 190)
        texto_ok = texto_ok or t("Delete")
        res = {"ok": False}
        ctk.CTkLabel(win, text=titulo, anchor="w",
                     font=self.font(self._px("--fs-lg", 16), True),
                     text_color=self._col("--text")).pack(
            fill="x", padx=20, pady=(18, 4))
        ctk.CTkLabel(win, text=mensaje, anchor="w", justify="left",
                     wraplength=380, font=self.font(),
                     text_color=self._col("--text-2")).pack(
            fill="x", padx=20)
        barra = ctk.CTkFrame(win, fg_color="transparent")
        barra.pack(side="bottom", fill="x", padx=20, pady=16)

        def cerrar(ok):
            res["ok"] = ok
            win.destroy()

        ok = ctk.CTkButton(barra, text=texto_ok, command=lambda: cerrar(True),
                           height=self._px("--control-h", 36),
                           font=self.font(bold=True))
        self._paint_button(ok, True)
        ok.configure(fg_color=self._col("--danger"),
                     hover_color=self._col("--danger"),
                     text_color="#ffffff")
        ok.pack(side="right")
        cancel = ctk.CTkButton(barra, text=t("Cancel"),
                               command=lambda: cerrar(False),
                               height=self._px("--control-h", 36),
                               font=self.font())
        self._paint_button(cancel, False)
        cancel.pack(side="right", padx=(0, 8))
        cancel.focus_set()
        self.root.wait_window(win)
        return res["ok"]

    @staticmethod
    def _grab(win):
        try:
            if win.winfo_exists():
                win.grab_set()
        except tk.TclError:
            pass  # sin foco o sin pantalla: el diálogo sigue siendo usable

    # ---------- Ajustes ----------
    def open_settings(self, seccion="General"):
        """Ventana modal de Ajustes: General, Audio, Sonido robot y Atajos."""
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.lift()
            self._show_section(seccion)
            return
        c = self._col
        win = self._modal(t("MultiVoice Settings"), 820, 620)
        win.resizable(True, True)
        win.minsize(700, 380)
        self.settings_win = win

        nav = ctk.CTkScrollableFrame(win, width=160, corner_radius=0,
                                     fg_color=c("--surface-2"))
        nav.pack(side="left", fill="y")
        ctk.CTkLabel(nav, text=t("SETTINGS"), anchor="w",
                     font=self.font(self._px("--fs-xs", 11), True),
                     text_color=c("--text-3")).pack(fill="x", padx=16,
                                                    pady=(18, 6))
        self._nav_btns = {}
        for nombre in SECCIONES:
            b = ctk.CTkButton(
                nav, text=_titulo_seccion(nombre), anchor="w", height=32, corner_radius=4,
                font=self.font(), fg_color="transparent",
                hover_color=c("--surface-hover"), text_color=c("--text-2"),
                command=lambda n=nombre: self._show_section(n))
            b.pack(fill="x", padx=8, pady=1)
            self._nav_btns[nombre] = b

        cuerpo = ctk.CTkFrame(win, corner_radius=0, fg_color=c("--surface"))
        cuerpo.pack(side="left", fill="both", expand=True)
        self._sections = {nombre: ctk.CTkScrollableFrame(cuerpo, fg_color="transparent")
                          for nombre in SECCIONES}
        pie = ctk.CTkFrame(cuerpo, fg_color="transparent")
        pie.pack(side="bottom", fill="x", padx=16, pady=12)
        cerrar = ctk.CTkButton(pie, text=t("Close"), command=win.destroy,
                               height=self._px("--control-h", 36),
                               font=self.font())
        self._paint_button(cerrar, True)
        cerrar.pack(side="right")
        ctk.CTkLabel(pie, text=t("Esc to close"), font=self.font(),
                     text_color=c("--text-3")).pack(side="left")

        self._build_piper_settings(self._sections["Voices"])
        self._build_general(self._sections["General"])
        self.audio_settings = self._sections["Audio"]
        self._build_audio(self.audio_settings)
        self._build_robot(self._sections["Sonido robot"])
        self._build_atajos(self._sections["Atajos"])
        self._build_other_apps(self._sections["Use in other apps"])
        self._build_mobile(self._sections["Mobile"])
        self._show_section(seccion)
        tk.Misc.focus_set(self._nav_btns[seccion])

    def _build_mobile(self, parent):
        self._s_titulo(parent, t("Mobile"))
        self._s_etiqueta(parent, t("Allow devices on your local network to control MultiVoice. Share the address only with people you trust."), True)  # noqa: E501
        self._s_etiqueta(parent, t("Port"))
        self.mobile_port = ctk.CTkEntry(parent, width=130)
        self.mobile_port.insert(0, str(self.cfg.get("mobile_port", 8765)))
        self.mobile_port.pack(anchor="w", padx=24, pady=4)
        self.mobile_button = ctk.CTkButton(parent, text=t("Stop mobile server") if self.mobile_server else t("Start mobile server"), command=self._mobile_toggle)  # noqa: E501
        self.mobile_button.pack(anchor="w", padx=24, pady=8)
        self.mobile_info = self._s_etiqueta(parent, "")
        self.mobile_regenerate = ctk.CTkButton(parent, text=t("Regenerate access code"), command=self._mobile_regenerate)  # noqa: E501
        self.mobile_regenerate.pack(anchor="w", padx=24, pady=8)
        self._s_titulo(parent, t("Chat reader"))
        cfg = self.cfg.get("chat", {})
        self.chat_vars = {}
        for key, label, default in (("enabled", "Enable chat reader", False),
                                    ("announce", "Say author before message", False),
                                    ("remove_links", "Remove links", True),
                                    ("remove_emoji", "Remove emojis", True)):
            var = tk.BooleanVar(value=cfg.get(key, default))
            self.chat_vars[key] = var
            ctk.CTkCheckBox(parent, text=t(label), variable=var).pack(anchor="w", padx=24, pady=4)
        self.chat_entries = {}
        for key, label, default in (("max_length", "Maximum message length", "500"),
                                    ("max_queue", "Maximum queued chat messages", "10"),
                                    ("voices", "Voice labels or IDs (comma separated; empty uses profile)", ""),
                                    ("blocked", "Blocked words (comma separated)", ""),
                                    ("ignored", "Ignored authors (comma separated)", "")):
            self._s_etiqueta(parent, t(label))
            entry = ctk.CTkEntry(parent, width=400)
            value = cfg.get(key, default)
            entry.insert(0, ", ".join(value) if isinstance(value, list) else str(value))
            entry.pack(anchor="w", padx=24, pady=4)
            self.chat_entries[key] = entry
        ctk.CTkButton(parent, text=t("Save chat settings"), command=self._save_chat).pack(anchor="w", padx=24, pady=8)
        self.chat_dropped_label = self._s_etiqueta(
            parent, t("Chat messages dropped: {count}", count=self.chat_reader.dropped))
        self._s_etiqueta(parent, voces_de_ejemplo(self.voices), True)
        self.chat_example = self._s_etiqueta(parent, "", True)
        self._mobile_display()

    def _save_chat(self):
        try:
            length = int(self.chat_entries["max_length"].get())
            maximum = int(self.chat_entries["max_queue"].get())
            if not 1 <= length <= 2000 or not 1 <= maximum <= 1000:
                raise ValueError()
        except ValueError:
            self.chat_dropped_label.configure(text=t("Enter a length from 1 to 2000 and a queue limit from 1 to 1000."))
            return
        cfg = {key: var.get() for key, var in self.chat_vars.items()}
        cfg.update(max_length=length, max_queue=maximum)
        for key in ("voices", "blocked", "ignored"):
            cfg[key] = [part.strip() for part in self.chat_entries[key].get().split(",") if part.strip()]
        cfg["voice_specs"] = {
            key: dict(voice) for key in cfg["voices"] for voice in self.voices
            if key in (voice["label"], voice["id"])
        }
        self.cfg["chat"] = cfg
        self.chat_reader.configure(cfg)
        self._save_soon()

    def _mobile_display(self):
        import movil
        server = self.mobile_server
        if server:
            address = f"http://{movil.direccion_local()}:{server.puerto}/?code={server.codigo}"
            self.mobile_info.configure(text=t("Address: {address}\nAccess code: {code}", address=address, code=server.codigo))  # noqa: E501
        else:
            self.mobile_info.configure(text=t("Mobile server is off"))
        code = server.codigo if server else "ACCESS_CODE"
        port = server.puerto if server else self.cfg.get("mobile_port", 8765)
        self.chat_example.configure(text=(
            f"curl -X POST http://127.0.0.1:{port}/api/chat -H 'X-Access-Code: {code}' "
            "-H 'Content-Type: application/json' -d '{\"author\":\"Alice\",\"text\":\"Hello\"}'"))
        self.mobile_regenerate.configure(state="normal" if server else "disabled")

    def _mobile_toggle(self):
        import movil
        if self.mobile_server:
            self.mobile_server.cerrar()
            self.mobile_server = None
            while not self.mobile_commands.empty():
                self.mobile_commands.get_nowait()
            self.mobile_button.configure(text=t("Start mobile server"))
        else:
            try:
                port = int(self.mobile_port.get())
                if not 1 <= port <= 65535:
                    raise ValueError()
                self.mobile_server = movil.ServidorMovil(lambda action, value: self.mobile_commands.put((action, value)), self.cfg.get("language", "en"), puerto=port, chat=self.chat_reader)  # noqa: E501
                self.cfg["mobile_port"] = port
                self._save_soon()
                self.mobile_button.configure(text=t("Stop mobile server"))
            except (ValueError, OSError):
                self.mobile_info.configure(text=t("Could not start the server. Check the port and try again."))
                return
        self._mobile_display()

    def _mobile_regenerate(self):
        if self.mobile_server:
            self.mobile_server.regenerar()
            self._mobile_display()

    def _show_section(self, nombre):
        c = self._col
        for n, fr in self._sections.items():
            fr.pack_forget()
            activo = n == nombre
            self._nav_btns[n].configure(
                fg_color=c("--accent-soft") if activo else "transparent",
                text_color=c("--text") if activo else c("--text-2"))
        if nombre == "Use in other apps":
            import perfiles
            profile = perfiles.cargar(self.cfg, self.cfg.get("active_profile", "")) or {}
            self.ptt_profile_entry.delete(0, "end")
            self.ptt_profile_entry.insert(0, profile.get("push_to_talk_key", ""))
            self.ptt_profile_status.configure(text="")
        self._sections[nombre].pack(fill="both", expand=True)
        self.settings_section = nombre

    # -- piezas
    def _s_titulo(self, parent, txt):
        ctk.CTkLabel(parent, text=txt, anchor="w",
                     font=self.font(self._px("--fs-xl", 20), True),
                     text_color=self._col("--text")).pack(
            fill="x", padx=24, pady=(20, 8))

    def _s_etiqueta(self, parent, txt, ayuda=False):
        label = ctk.CTkLabel(parent, text=txt, anchor="w", justify="left",
                             wraplength=420, font=self.font(),
                             text_color=self._col("--text-3" if ayuda else "--text-2"))
        label.pack(fill="x", padx=24, pady=(10, 2))

        def wrap(event):
            width = max(1, int(event.width / label._get_widget_scaling()))
            if label.cget("wraplength") != width:
                label.configure(wraplength=width)

        tk.Misc.bind(label, "<Configure>", wrap, add="+")
        return label

    def _s_check(self, parent, txt, var, key):
        def cambio():
            self.cfg[key] = var.get()
            self._save_soon()
        cb = ctk.CTkCheckBox(parent, text=txt, variable=var, font=self.font(),
                             command=cambio)
        self._paint_check(cb)
        cb.pack(anchor="w", padx=24, pady=4)

    def _s_slider(self, parent, txt, key, lo, hi, unit="", default=0):
        c = self._col
        cur = int(self.cfg.get(key, default))
        fr = ctk.CTkFrame(parent, fg_color="transparent")
        fr.pack(fill="x", padx=24, pady=5)
        ctk.CTkLabel(fr, text=txt, width=150, anchor="w", font=self.font(),
                     text_color=c("--text")).pack(side="left")
        val = ctk.CTkLabel(fr, text=f"{cur}{unit}", width=60, anchor="e",
                           font=self.font(), text_color=c("--text-2"))
        val.pack(side="right")

        def cambio(v):
            v = int(round(float(v)))
            val.configure(text=f"{v}{unit}")
            self.cfg[key] = v
            if key == "audio_cache_mb":
                self.worker.cache.max_bytes = v * 1024 * 1024
                self.worker.cache.trim()
            if key == "text_size":
                self._apply_text_size(v)
            if key == "real_mic_volume" and self.real_mic_id is not None:
                try:
                    virtualmic.set_real_mic_volume(self.real_mic_id, v)
                except (OSError, RuntimeError, ValueError):
                    self._apply_real_mic()
            if key == "robot_metal":
                self.metal_slider.set(v)
                self._on_metal(v)
            self._save_soon()

        s = ctk.CTkSlider(fr, from_=lo, to=hi, number_of_steps=hi - lo, command=cambio)
        self._paint_slider(s)
        s.set(cur)
        s.pack(side="left", fill="x", expand=True, padx=8)

    # -- secciones
    def _build_general(self, p):
        self._s_titulo(p, t("General"))
        self._s_slider(p, t("Text size"), "text_size", 90, 150, "%", 100)
        check_updates = tk.BooleanVar(value=self.cfg["check_updates"])
        self._s_check(p, t("Check for updates at startup"), check_updates, "check_updates")
        self._s_etiqueta(p, t("Voice engine"))
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=24)
        actual = ENGINES.get(self.current_engine, ENGINES["edge"])
        self.settings_engine_menu = ctk.CTkOptionMenu(
            fila, values=list(ENGINES.values()), width=220,
            height=self._px("--control-h", 36), font=self.font(),
            dropdown_font=self.font(), command=self._on_engine_selected)
        self._paint_menu(self.settings_engine_menu)
        self.settings_engine_menu.set(actual)
        self.settings_engine_menu.pack(side="left")
        self._s_etiqueta(p, t("Edge and Google need internet; the robot "
                              "sound works offline."), ayuda=True)
        self._s_etiqueta(p, t("Maximum number of text tabs"))
        self._s_slider(p, t("Tabs"), "max_tabs", 1, 10, default=5)
        self._s_etiqueta(p, t("Library folder"))
        ctk.CTkLabel(p, text=self._get_library_dir(), anchor="w",
                     font=ctk.CTkFont(family=pu.MONO_FONT, size=12),
                     text_color=self._col("--text")).pack(fill="x", padx=24)
        self._s_etiqueta(p, t("The theme is chosen in the main window."),
                         ayuda=True)
        self._s_etiqueta(p, t("Language / Idioma"))
        fila_idioma = ctk.CTkFrame(p, fg_color="transparent")
        fila_idioma.pack(fill="x", padx=24)
        aviso_idioma = ctk.CTkLabel(p, text="", anchor="w", justify="left",
                                    wraplength=420, font=self.font(),
                                    text_color=self._col("--text-2"))

        def elegir_idioma(nombre):
            codigo = next(c for c, n in idioma.IDIOMAS.items() if n == nombre)
            self.cfg["language"] = codigo
            self._save_soon()
            aviso_idioma.configure(
                text=t("The language changes when you restart MultiVoice."))

        self.settings_language_menu = ctk.CTkOptionMenu(
            fila_idioma, values=list(idioma.IDIOMAS.values()), width=220,
            height=self._px("--control-h", 36), font=self.font(),
            dropdown_font=self.font(), command=elegir_idioma)
        self._paint_menu(self.settings_language_menu)
        self.settings_language_menu.set(
            idioma.IDIOMAS.get(self.cfg.get("language"),
                               idioma.IDIOMAS[idioma.POR_DEFECTO]))
        self.settings_language_menu.pack(side="left")
        aviso_idioma.pack(fill="x", padx=24, pady=(4, 0))
        btn = ctk.CTkButton(p, text=t("Run setup again"), command=self.open_setup, font=self.font())
        self._paint_button(btn, True)
        btn.pack(anchor="w", padx=24, pady=8)

    def _build_audio(self, p):
        self._s_titulo(p, t("Audio"))
        self._s_etiqueta(p, t("Text cleanup"))
        self.cleanup_vars = {}
        for key, label, default in (
            ("clean_links", t("Replace links"), True),
            ("clean_repetitions", t("Shorten repetitions"), True),
            ("clean_formatting", t("Remove chat formatting and mentions"), True),
            ("clean_spaces", t("Collapse whitespace"), True),
            ("remove_emoji", t("Remove emojis instead of reading their names"), False),
        ):
            var = tk.BooleanVar(value=self.cfg.get(key, default))
            self.cleanup_vars[key] = var
            self._s_check(p, label, var, key)
        self._s_etiqueta(p, t("After speaking"))
        self._s_check(p, t("Clear the text after speaking"), self.auto_clear_var,
                      "auto_clear")
        self._s_check(p, t("Interpret tags"), self.tags_var, "interpret_tags")
        self._s_etiqueta(p, t("Playback"))
        self._s_check(p, t("Queue audio (do not interrupt)"), self.queue_var,
                      "queue_enabled")
        self._s_check(p, t("Normalize volume"), self.normalize_var, "normalize_audio")
        self._s_slider(p, t("Audio cache limit"), "audio_cache_mb", 0, 1000, " MB", 200)
        self._btn(p, t("Clear audio cache"), self.worker.cache.clear).pack(anchor="w", padx=24, pady=4)
        self._build_push_to_talk(p)
        self._build_translation_settings(p)
        self._build_offline_fallback(p)
        self._build_real_mic(p)
        self._build_live_voice(p)
        self._s_etiqueta(p, t("Library"))
        self._s_check(p, t("Save every spoken audio"), self.auto_save_var,
                      "auto_save")

    def _build_real_mic(self, p):
        frame = ctk.CTkFrame(p, fg_color="transparent")
        frame.pack(fill="x")
        p = frame
        self._s_etiqueta(p, t("Include my real microphone"))
        if sys.platform.startswith("win"):
            self._s_etiqueta(p, t("In Windows Sound settings, open your microphone properties, select Listen, "
                                  "enable Listen to this device and choose CABLE Input. Adjust its level in "
                                  "Windows. Disable listening there to stop mixing."), ayuda=True)
            status = ctk.CTkLabel(p, text="", anchor="w", font=self.font(),
                                  text_color=self._col("--text-2"))
            status.pack(fill="x", padx=24)

            def refresh():
                state = virtualmic.windows_listen_status()
                status.configure(text=(t("VB-CABLE listening is active") if state is True else
                                       t("Microphone unavailable") if state == "unavailable" else
                                       t("VB-CABLE listening is not active") if state is False else
                                       t("Could not detect VB-CABLE listening")))

            button = ctk.CTkButton(p, text=t("Refresh status"), command=refresh)
            self._paint_button(button, False)
            button.pack(anchor="w", padx=24, pady=4)
            refresh()
            return
        if not sys.platform.startswith("linux"):
            self._s_etiqueta(p, t("Microphone mixing is unavailable on this system."), ayuda=True)
            return
        sources = virtualmic.list_real_microphones()
        selected = self.cfg.get("real_mic_source", "")
        if selected and selected not in sources:
            sources.append(selected)
        if not selected and sources:
            selected = virtualmic.default_microphone(sources)
            self.cfg["real_mic_source"] = selected
        variable = tk.BooleanVar(value=self.cfg.get("include_real_mic", False))
        self.real_mic_var = variable
        status = ctk.CTkLabel(p, text="", anchor="w", font=self.font(),
                              text_color=self._col("--text-2"))

        def apply():
            self._apply_real_mic()
            status.configure(text=t("Could not include the real microphone. Check the device and audio server.")
                             if self.real_mic_error else "")
            self._save_soon()

        def toggle():
            self.cfg["include_real_mic"] = variable.get()
            if variable.get():
                self.stop_live_voice()
            apply()

        check = ctk.CTkCheckBox(p, text=t("Include my real microphone"),
                                variable=variable, command=toggle, font=self.font())
        self._paint_check(check)
        check.pack(anchor="w", padx=24, pady=4)
        self._s_etiqueta(p, t("Microphone"))

        def select(source):
            self.stop_live_voice()
            self.cfg["real_mic_source"] = source
            apply()

        menu = ctk.CTkOptionMenu(p, values=sources or [t("No microphones found")],
                                 command=select, font=self.font())
        self._paint_menu(menu)
        menu.set(selected or t("No microphones found"))
        menu.pack(anchor="w", padx=24, pady=4)
        self._s_slider(p, t("Microphone volume"), "real_mic_volume", 0, 100, "%", 100)
        status.pack(fill="x", padx=24)
        if self.real_mic_error:
            status.configure(text=t("Could not include the real microphone. Check the device and audio server."))

    def _build_live_voice(self, p):
        warning = voz_vivo.aviso(self.mic_ids)
        if not warning and not virtualmic.list_real_microphones():
            warning = t("No microphones found")

        def toggle():
            if self.live_voice_var.get():
                self.start_live_voice()
            else:
                self.stop_live_voice()

        self._s_titulo(p, t("Live voice"))
        self._s_etiqueta(p, t("Your real microphone goes through the effects and into MultiVoice's "
                              "virtual microphone while you talk. In Discord or another app, choose "
                              "the MultiVoice microphone. Without your own effects it uses the active "
                              "profile's. You can also turn it on with the 🎙 button in the main window."),
                         ayuda=True)
        check = ctk.CTkCheckBox(p, text=t("Turn on live voice"), variable=self.live_voice_var,
                                command=toggle, font=self.font())
        self._paint_check(check)
        check.pack(anchor="w", padx=24, pady=4)
        if warning:
            check.configure(state="disabled")
            self._s_etiqueta(p, warning, ayuda=True)
            return

        def edit():
            from voice_lab import VoiceLab
            VoiceLab(self, live_button=edit_button)

        edit_button = self._btn(p, t("Edit live effects"), edit)
        edit_button.pack(anchor="w", padx=24, pady=4)
        self._build_live_mode(p)
        listen = tk.BooleanVar(value=bool(self.cfg.get("live_listen", False)))

        def toggle_listen():
            self.cfg["live_listen"] = listen.get()
            self._save_soon()
            if self.live_voice_var.get():
                self.start_live_voice()

        listen_check = ctk.CTkCheckBox(p, text=t("Hear myself (effects mode)"), variable=listen,
                                       command=toggle_listen, font=self.font())
        self._paint_check(listen_check)
        listen_check.pack(anchor="w", padx=24, pady=4)
        self._s_etiqueta(p, t("Plays your changed voice on your speakers or headphones as well. "
                              "Use headphones so the microphone does not pick it up. In "
                              "«speak with the profile's voice» mode use «Hear myself» in the main "
                              "window instead."), ayuda=True)
        status = ctk.CTkLabel(p, textvariable=self.live_voice_status, anchor="w",
                              justify="left", wraplength=420, font=self.font(),
                              text_color=self._col("--text-2"))
        status.pack(fill="x", padx=24)

    def _build_live_mode(self, p):
        """Live voice mode of the active profile, and its speech recognition model."""
        import dictado
        import traduccion
        modes = {"efectos": t("Change my voice with effects"),
                 "dictado": t("Speak with the profile's voice (speech to text)")}
        self._s_etiqueta(p, t("Mode (saved in the active profile)"))
        name = self.cfg.get("active_profile", "")
        status = ctk.CTkLabel(p, text="", anchor="w", justify="left", wraplength=420,
                              font=self.font(), text_color=self._col("--text-2"))

        def refresh():
            if not dictado.disponible():
                status.configure(text=t("Speech recognition is not installed (Python package «vosk»)."))
                download.configure(state="disabled")
                return
            language = dictado.idioma_modelo(traduccion.idioma_voz(self.current_voice()))
            if not language:
                status.configure(text=t("There is no speech recognition model for this voice's language."))
                download.configure(state="disabled")
            elif dictado.model_path(language):
                status.configure(text=t("Speech recognition model installed ({language}).",
                                        language=language))
                download.configure(state="disabled")
            else:
                size = dictado.MODELOS[language][1] // 1_000_000
                status.configure(text=t("Speech recognition model needed ({language}, {size} MB).",
                                        language=language, size=size))
                download.configure(state="normal")

        def choose(label):
            mode = next(key for key, text in modes.items() if text == label)
            profile = perfiles.cargar(self.cfg, self.cfg.get("active_profile", ""))
            if profile is None:
                menu.set(modes["efectos"])
                status.configure(text=t("Select a profile first"))
                return
            if mode == "dictado":
                profile["live_mode"] = "dictado"
            else:
                profile.pop("live_mode", None)
            perfiles.guardar(self.cfg, self.cfg["active_profile"], profile)
            self._save_soon()
            if self.live_voice_var.get():
                self.start_live_voice()

        def install():
            language = dictado.idioma_modelo(traduccion.idioma_voz(self.current_voice()))
            if not language:
                return
            download.configure(state="disabled")
            results = queue.Queue()

            def progress(count, total):
                results.put(("progress", count * 100 // total if total else 0))

            def run():
                try:
                    dictado.install_model(language, progress=progress)
                    results.put(("done", ""))
                except Exception as error:  # shown to the user, never raised in the UI thread
                    results.put(("error", str(error)))

            def poll():
                if not status.winfo_exists():
                    return
                while not results.empty():
                    kind, value = results.get_nowait()
                    if kind == "progress":
                        status.configure(text=t("Downloading… {percent}%", percent=value))
                    elif kind == "done":
                        refresh()
                        return
                    else:
                        status.configure(text=t("Download failed: {error}", error=value))
                        download.configure(state="normal")
                        return
                status.after(150, poll)

            threading.Thread(target=run, daemon=True).start()
            poll()

        menu = ctk.CTkOptionMenu(p, values=list(modes.values()), command=choose, font=self.font())
        self._paint_menu(menu)
        profile = perfiles.cargar(self.cfg, name) or {}
        menu.set(modes["dictado" if profile.get("live_mode") == "dictado" else "efectos"])
        menu.pack(anchor="w", padx=24, pady=4)
        self._s_etiqueta(p, t("With speech to text, MultiVoice listens to each phrase you say and "
                              "reads it with the profile's voice (1–2 seconds later). It works "
                              "offline once the model is downloaded."), ayuda=True)
        download = self._btn(p, t("Download speech recognition model"), install)
        download.pack(anchor="w", padx=24, pady=4)
        status.pack(fill="x", padx=24)
        refresh()

    def _build_push_to_talk(self, p):
        self._s_etiqueta(p, t("Push-to-talk key"))
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=4)
        available = pulsar_hablar.disponible()
        button = ctk.CTkButton(row, text=self.cfg.get("ptt_key") or t("Press a key…"),
                               font=self.font(), state="normal" if available else "disabled")
        self._paint_button(button, True)
        button.pack(side="left")

        def capture():
            previous = self.cfg.get("ptt_key") or t("Press a key…")
            button.configure(text=t("Press a key…"))
            button.focus_set()
            def receive(event):
                button.unbind("<KeyPress>")
                # Esc cancels the capture and Tab keeps moving the focus:
                # neither can become the push-to-talk key.
                if event.keysym == "Escape":
                    button.configure(text=previous)
                    return "break"
                if event.keysym in ("Tab", "ISO_Left_Tab"):
                    button.configure(text=previous)
                    return None
                key = pulsar_hablar.tecla_tk(event)
                self.cfg["ptt_key"] = key
                button.configure(text=key)
                self._save_soon()
                return "break"
            button.bind("<KeyPress>", receive)

        def clear():
            button.unbind("<KeyPress>")
            self.cfg["ptt_key"] = ""
            button.configure(text=t("Press a key…"))
            self._save_soon()

        button.configure(command=capture)
        self.ptt_key_button = button
        clear_button = ctk.CTkButton(row, text=t("Clear"), command=clear, width=80,
                                     font=self.font(),
                                     state="normal" if available else "disabled")
        self._paint_button(clear_button, False)
        clear_button.pack(side="left", padx=8)
        if not available:
            self._s_etiqueta(p, t("Wayland does not allow simulated keys. Use voice detection in your calling app."),
                             ayuda=True)
        else:
            self._s_slider(p, t("Push-to-talk margin"), "ptt_margin_ms", 0, 1000,
                           unit=" ms", default=150)

    def _build_translation_settings(self, p):
        self._s_etiqueta(p, t("Translation service"))
        self._s_etiqueta(p, t("Leave the URL empty to use Google Translate."), ayuda=True)
        for label, key in ((t("LibreTranslate server URL"), "libretranslate_url"),
                           (t("LibreTranslate API key"), "libretranslate_key")):
            row = ctk.CTkFrame(p, fg_color="transparent")
            row.pack(fill="x", padx=24, pady=4)
            ctk.CTkLabel(row, text=label, font=self.font()).pack(side="left", padx=(0, 8))
            entry = ctk.CTkEntry(row, width=300, font=self.font(), show="*" if key.endswith("key") else "")
            entry.insert(0, self.cfg.get(key, ""))
            entry.pack(side="left", fill="x", expand=True)
            def save(_event, widget=entry, config_key=key):
                self.cfg[config_key] = widget.get().strip()
                self._save_soon()
            entry.bind("<FocusOut>", save)
            entry.bind("<Return>", save)

    def _build_offline_fallback(self, p):
        self._s_etiqueta(p, t("Offline fallback voice"))
        options = {t("Robot"): "robot", t("Disabled"): "disabled"}
        selected = self.cfg.get("offline_fallback_voice", "robot")
        browse = t("Choose a downloaded Piper model…")

        def add_model(model):
            value = "piper:" + str(model)
            label = f"Piper — {model.stem}"
            if label in options and options[label] != value:
                label = f"{label} ({model.parent})"
            options[label] = value
            return label

        for model in piper_local.installed_models():
            add_model(model)
        if isinstance(selected, str) and selected.startswith("piper:"):
            add_model(Path(selected.removeprefix("piper:")))

        def menu_values():
            return [*options, browse]

        def show_selected():
            current = self.cfg.get("offline_fallback_voice", "robot")
            menu.set(next((label for label, value in options.items() if value == current),
                          t("Robot")))

        def select_fallback(label):
            if label == browse:
                path = filedialog.askopenfilename(
                    parent=self.settings_win, title=browse,
                    filetypes=[(t("Piper models"), "*.onnx")])
                if not path or not piper_local.is_model(Path(path)):
                    if path:
                        messagebox.showerror(browse, t("The Piper model needs its .onnx.json file."),
                                             parent=self.settings_win)
                    show_selected()
                    return
                label = add_model(Path(path))
                menu.configure(values=menu_values())
            self.cfg["offline_fallback_voice"] = options[label]
            menu.set(label)
            self._save_soon()

        menu = ctk.CTkOptionMenu(p, values=menu_values(), font=self.font(),
                                 command=select_fallback)
        self._paint_menu(menu)
        show_selected()
        menu.pack(anchor="w", padx=24, pady=4)

    def _build_robot(self, p):
        self._s_titulo(p, t("Robot sound"))
        self._s_slider(p, t("Speed (wpm)"), "robot_speed", 40, 450,
                       default=135)
        self._s_slider(p, t("espeak pitch"), "robot_pitch", 1, 99, default=30)
        self._s_slider(p, t("Metal (distortion)"), "robot_metal", 0, 100, "%",
                       default=70)
        self._s_slider(p, t("Volume (dB)"), "robot_volume", -50, 50, "dB")

    def _build_other_apps(self, p):
        self._s_titulo(p, t("Use in other apps"))
        self._s_etiqueta(p, t("Discord, Telegram, WhatsApp and any app that lets you pick a microphone"))
        self._s_etiqueta(p, t("Select 🎤 on Linux or CABLE Output on Windows as the microphone. MultiVoice must stay open. Calls on a mobile phone cannot use this computer's virtual microphone."), ayuda=True)  # noqa: E501  # noqa: E501
        guides = app_guides()
        for name, description in guides:
            self._s_etiqueta(p, name)
            self._s_etiqueta(p, description, ayuda=True)
        self._s_etiqueta(p, t("Push-to-talk key for the active profile"))
        self._s_etiqueta(p, t("Save the key you configured in the other app as a reminder."), ayuda=True)  # noqa: E501
        self.ptt_profile_entry = ctk.CTkEntry(p, width=200, font=self.font())
        self.ptt_profile_entry.pack(anchor="w", padx=24, pady=4)
        import perfiles
        profile = perfiles.cargar(self.cfg, self.cfg.get("active_profile", "")) or {}
        self.ptt_profile_entry.insert(0, profile.get("push_to_talk_key", ""))
        self.ptt_profile_status = ctk.CTkLabel(p, text="", font=self.font(),
                                                text_color=self._col("--text-2"))

        def save_key():
            name = self.cfg.get("active_profile", "")
            profile = perfiles.cargar(self.cfg, name)
            if profile is None:
                self.ptt_profile_status.configure(text=t("Select or create a profile first."))
                return
            profile["push_to_talk_key"] = self.ptt_profile_entry.get().strip()
            perfiles.guardar(self.cfg, name, profile)
            self._save_soon()
            self.ptt_profile_status.configure(text=t("Saved"))

        button = ctk.CTkButton(p, text=t("Save"), command=save_key, font=self.font())
        self._paint_button(button, True)
        button.pack(anchor="w", padx=24, pady=4)
        self.ptt_profile_save = button
        self.ptt_profile_status.pack(anchor="w", padx=24)

    def _build_atajos(self, p):
        self._s_titulo(p, t("Shortcuts"))
        self._s_etiqueta(p, t("Inline tags: [voice:Profile] changes voice; [pause:seconds] adds silence; [sound:name] inserts a soundboard sound; [effect:id]text[/effect] applies an effect. Spanish names voz, pausa, sonido and efecto also work. Effects cannot be nested."), ayuda=True)  # noqa: E501
        for k, v in (
                (f"{pu.MOD_LABEL}+Enter", t("Speak the current tab")),
                ("Enter", t("Speak from the editor")),
                (f"{pu.MOD_LABEL}+T", t("New tab")),
                (f"{pu.MOD_LABEL}+W", t("Close tab")),
                ("F5", t("Test the chosen voice")),
                ("Ctrl+Shift+V", t("Choose a voice")),
                ("Ctrl+1…9", t("Speak quick phrase 1–9")),
                ("Ctrl+Shift+1…9", t("Select profile 1–9"))):
            fila = ctk.CTkFrame(p, fg_color="transparent")
            fila.pack(fill="x", padx=24, pady=4)
            ctk.CTkLabel(fila, text=k, width=140, anchor="w",
                         font=self.font(bold=True),
                         text_color=self._col("--accent")).pack(side="left")
            ctk.CTkLabel(fila, text=v, font=self.font(),
                         text_color=self._col("--text-2")).pack(side="left")
        self._s_etiqueta(p, t("For Stream Deck, system shortcuts or scripts, run these commands. "
                              "Use the path to multivoice.exe on Windows. Quote text and profile "
                              "names containing spaces."), ayuda=True)
        self._s_etiqueta(p, 'multivoice --decir "Hello there"\nmultivoice --frase 1\n'
                         'multivoice --perfil "Narrador"\nmultivoice --callar', ayuda=True)
        self._s_etiqueta(p, t("Say text directly, play a quick phrase (1–9), select a saved "
                              "profile by name, or stop playback and clear the queue. "
                              "MultiVoice opens if it is not running."), ayuda=True)
        self._build_atajo_global(p)
        self._build_atajo_callar(p)

    def _build_atajo_global(self, p):
        """Atajo para hablar desde cualquier app (`multivoice --decir`)."""
        self._s_etiqueta(p, t("Global shortcut to speak"))
        if pu.IS_WIN:
            self._s_etiqueta(
                p, t("Opens an always-on-top box where you type and Enter "
                     "says it. Format: ctrl+alt+h."), ayuda=True)
            fila = ctk.CTkFrame(p, fg_color="transparent")
            fila.pack(fill="x", padx=24, pady=4)
            ent = ctk.CTkEntry(fila, width=200, font=self.font())
            ent.insert(0, self.cfg.get("atajo_global",
                                       atajo.ATAJO_POR_DEFECTO))
            ent.pack(side="left")
            aviso = ctk.CTkLabel(fila, text="", font=self.font(),
                                 text_color=self._col("--text-2"))

            def guardar():
                txt = ent.get().strip().lower()
                if atajo.a_pynput(txt) is None:
                    aviso.configure(text=t("Invalid shortcut"))
                    return
                self.cfg["atajo_global"] = txt
                self._save_soon()
                ok = self.registrar_atajo_global()
                aviso.configure(text=t("Saved") if ok else t("Could not register"))

            b = ctk.CTkButton(fila, text=t("Save"), width=90, command=guardar,
                              height=self._px("--control-h", 36),
                              font=self.font())
            self._paint_button(b, True)
            b.pack(side="left", padx=8)
            aviso.pack(side="left")
            return
        self._s_etiqueta(
            p, t("On Linux (Wayland) apps cannot register global "
                     "shortcuts. Assign the command «multivoice --decir» to a "
                     "key in your system settings (Keyboard → Custom "
                     "shortcuts) and it will open an always-on-top box where "
                     "you type and Enter says it."), ayuda=True)
        ctk.CTkLabel(p, text=atajo.comando_decir(), anchor="w",
                     font=ctk.CTkFont(family=pu.MONO_FONT, size=12),
                     text_color=self._col("--text")).pack(fill="x", padx=24)
        if not atajo.es_gnome():
            return
        fila = ctk.CTkFrame(p, fg_color="transparent")
        fila.pack(fill="x", padx=24, pady=8)
        aviso = ctk.CTkLabel(p, text="", anchor="w", justify="left",
                             wraplength=420, font=self.font(),
                             text_color=self._col("--text-2"))

        def crear():
            txt = self.cfg.get("atajo_global", atajo.ATAJO_POR_DEFECTO)
            try:
                tecla = atajo.crear_atajo_gnome(txt)
                aviso.configure(text=t("Created in GNOME: {key}", key=tecla))
            except RuntimeError as exc:
                aviso.configure(text=t("Could not create it: {error}", error=exc))

        b = ctk.CTkButton(fila, text=t("Create shortcut in GNOME"), command=crear,
                          height=self._px("--control-h", 36),
                          font=self.font())
        self._paint_button(b, True)
        b.pack(side="left")
        ctk.CTkLabel(fila, text=f"({self.cfg.get('atajo_global', atajo.ATAJO_POR_DEFECTO)})",
                     font=self.font(), text_color=self._col("--text-3")
                     ).pack(side="left", padx=8)
        aviso.pack(fill="x", padx=24)

    def _build_atajo_callar(self, p):
        self._s_etiqueta(p, t("Global shortcut to stop"))
        if pu.IS_WIN:
            fila = ctk.CTkFrame(p, fg_color="transparent")
            fila.pack(fill="x", padx=24, pady=4)
            ent = ctk.CTkEntry(fila, width=200, font=self.font())
            ent.insert(0, self.cfg.get("atajo_callar", atajo.ATAJO_CALLAR_POR_DEFECTO))
            ent.pack(side="left")
            aviso = ctk.CTkLabel(fila, text="", font=self.font())

            def guardar():
                txt = ent.get().strip().lower()
                if atajo.a_pynput(txt) is None or txt == self.cfg.get("atajo_global", atajo.ATAJO_POR_DEFECTO):
                    aviso.configure(text=t("Invalid shortcut"))
                    return
                self.cfg["atajo_callar"] = txt
                self._save_soon()
                aviso.configure(text=t("Saved") if self.registrar_atajo_global()
                                else t("Could not register"))

            b = ctk.CTkButton(fila, text=t("Save"), width=90, command=guardar,
                              height=self._px("--control-h", 36), font=self.font())
            self._paint_button(b, True)
            b.pack(side="left", padx=8)
            aviso.pack(side="left")
            return
        self._s_etiqueta(p, t("Assign multivoice --callar to a system shortcut to "
                              "stop playback and clear the queue."), ayuda=True)
        ctk.CTkLabel(p, text=atajo.comando_callar(), anchor="w",
                     font=ctk.CTkFont(family=pu.MONO_FONT, size=12),
                     text_color=self._col("--text")).pack(fill="x", padx=24)
        if atajo.es_gnome():
            fila = ctk.CTkFrame(p, fg_color="transparent")
            fila.pack(fill="x", padx=24, pady=8)
            aviso = ctk.CTkLabel(p, text="", anchor="w", font=self.font(),
                                 text_color=self._col("--text-2"))

            def crear():
                try:
                    tecla = atajo.crear_atajo_gnome(
                        self.cfg.get("atajo_callar", atajo.ATAJO_CALLAR_POR_DEFECTO), callar=True)
                    aviso.configure(text=t("Created in GNOME: {key}", key=tecla))
                except RuntimeError as exc:
                    aviso.configure(text=t("Could not create it: {error}", error=exc))

            b = ctk.CTkButton(fila, text=t("Create shortcut in GNOME"), command=crear,
                              height=self._px("--control-h", 36), font=self.font())
            self._paint_button(b, True)
            b.pack(side="left")
            ctk.CTkLabel(fila, text=f"({self.cfg.get('atajo_callar', atajo.ATAJO_CALLAR_POR_DEFECTO)})",
                         font=self.font(), text_color=self._col("--text-3")).pack(side="left", padx=8)
            aviso.pack(fill="x", padx=24)
