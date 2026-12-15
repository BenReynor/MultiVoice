"""Perfiles de voz: motor, voz, velocidad, tono, volumen y metal con un nombre.

La lógica (guardar, renombrar, borrar) trabaja sobre el dict de configuración
(`cfg["profiles"]`) y no usa la interfaz, así se prueba sin pantalla.
`PerfilesMixin` añade el desplegable y los botones a la barra de voz.
"""
import copy
from tkinter import simpledialog

import customtkinter as ctk

import efectos
from idioma import t
from tts_engine import ROBOT_VOICE

CAMPOS = ("engine", "voice", "rate", "pitch", "volume", "metal")

PERFILES_EJEMPLO = {
    "Robot": {"engine": "robot", "voice": ROBOT_VOICE, "rate": -15,
              "pitch": -25, "volume": 0, "metal": 85,
              "efectos": [{"id": "robot", "intensidad": 85}]},
    "Narrador": {"engine": "edge", "voice": "es-MX-JorgeNeural", "rate": -5,
                 "pitch": -10, "volume": 0, "metal": 0, "efectos": []},
}


def sin_perfil():
    """Texto del desplegable cuando no hay perfil activo (según el idioma)."""
    return t("— No profile —")


def ejemplos():
    return copy.deepcopy(PERFILES_EJEMPLO)


def _entero(valor, defecto, lo, hi):
    try:
        v = int(round(float(valor)))
    except (TypeError, ValueError):
        v = defecto
    return max(lo, min(hi, v))


def normalizar(datos):
    """Devuelve un perfil completo y con valores en rango."""
    datos = datos if isinstance(datos, dict) else {}
    resultado = {
        "engine": str(datos.get("engine") or "edge"),
        "voice": str(datos.get("voice") or ""),
        "rate": _entero(datos.get("rate"), 0, -50, 100),
        "pitch": _entero(datos.get("pitch"), 0, -50, 50),
        "volume": _entero(datos.get("volume"), 0, -50, 50),
        "metal": _entero(datos.get("metal"), 0, 0, 100),
    }
    if datos.get("translate_to"):
        resultado["translate_to"] = str(datos["translate_to"]).strip().lower()
    if isinstance(datos.get("avatar"), dict):
        resultado["avatar"] = copy.deepcopy(datos["avatar"])
    if "efectos" in datos:
        resultado["efectos"] = efectos.normalizar(datos["efectos"])
    # Older versions also offered this robot voice under the other engines.
    elif "metal" in datos and (resultado["engine"] == "robot" or resultado["voice"] == ROBOT_VOICE):
        resultado["efectos"] = [{"id": "robot", "intensidad": resultado["metal"]}]
    else:
        resultado["efectos"] = []
    if isinstance(datos.get("push_to_talk_key"), str):
        resultado["push_to_talk_key"] = datos["push_to_talk_key"].strip()
    if datos.get("live_mode") == "dictado":
        resultado["live_mode"] = "dictado"
    return resultado


def asegurar(cfg):
    """Garantiza cfg["profiles"]. Un config.json antiguo, sin la clave, recibe
    los perfiles de ejemplo; si la clave existe (aunque vacía) se respeta."""
    perfiles = cfg.get("profiles")
    if not isinstance(perfiles, dict):
        cfg["profiles"] = ejemplos()
    else:
        cfg["profiles"] = {str(n): normalizar(p) for n, p in perfiles.items()
                           if str(n).strip()}
    return cfg["profiles"]


def nombres(cfg):
    return list(asegurar(cfg))


def cargar(cfg, nombre):
    """Copia del perfil, o None si no existe."""
    p = asegurar(cfg).get(nombre)
    return copy.deepcopy(p) if p else None


def guardar(cfg, nombre, datos):
    """Crea o sobrescribe un perfil. Devuelve el nombre limpio."""
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError(t("The profile needs a name"))
    asegurar(cfg)[nombre] = normalizar(datos)
    return nombre


def renombrar(cfg, viejo, nuevo):
    nuevo = (nuevo or "").strip()
    perfiles = asegurar(cfg)
    if viejo not in perfiles:
        raise KeyError(viejo)
    if not nuevo:
        raise ValueError(t("The profile needs a name"))
    if nuevo != viejo and nuevo in perfiles:
        raise ValueError(t("A profile «{name}» already exists", name=nuevo))
    cfg["profiles"] = {(nuevo if n == viejo else n): p
                       for n, p in perfiles.items()}
    if cfg.get("active_profile") == viejo:
        cfg["active_profile"] = nuevo
    return nuevo


def borrar(cfg, nombre):
    """Quita el perfil; devuelve True si existía."""
    existia = asegurar(cfg).pop(nombre, None) is not None
    if cfg.get("active_profile") == nombre:
        cfg["active_profile"] = ""
    return existia


class PerfilesMixin:
    """Desplegable de perfiles y botones de crear/renombrar/borrar."""

    def _build_perfiles(self, parent):
        h = self._px("--control-h", 36)
        self.lbl_profile = ctk.CTkLabel(
            parent, text=t("Profile"), font=self.font(self._px("--fs-md", 13), True))
        self.lbl_profile.pack(side="left", padx=(0, 8))
        self.profile_menu = ctk.CTkOptionMenu(
            parent, values=[sin_perfil()], width=150, height=h,
            corner_radius=self._px("--radius", 8), font=self.font(),
            dropdown_font=self.font(), command=self._on_profile_selected)
        self.profile_menu.pack(side="left")
        self.profile_buttons = []
        for texto, cmd, nombre in (("＋", self.profile_save_new, t("New profile")),
                                   ("💾", self.profile_update, t("Update profile")),
                                   ("✎", self.profile_rename, t("Rename profile")),
                                   ("🗑", self.profile_delete, t("Delete profile"))):
            b = self._btn(parent, texto, cmd, height=h, tooltip=nombre)
            b.configure(width=h)
            b.pack(side="left", padx=(4, 0))
            self.profile_buttons.append(b)
        self._reg(self.lbl_profile,
                  lambda w: w.configure(text_color=self._col("--text")))
        self._reg(self.profile_menu, self._paint_menu)
        # Voice lab and Avatar at the right of the Engine row, which has room
        # even with a large text size: a row of their own made the voice panel
        # taller and left little room for the editor.
        inner = self.engine_menu.master
        tools = ctk.CTkFrame(inner, fg_color="transparent")
        tools.grid(row=0, column=1, columnspan=2, sticky="e", pady=(0, 6))
        self.voice_lab_button = self._btn(tools, t("Voice lab"), self.open_voice_lab)
        self.voice_lab_button.pack(side="left", padx=(6, 0))
        self.avatar_button = self._btn(tools, t("Avatar"), self.open_avatar)
        self.avatar_button.pack(side="left", padx=(6, 0))
        self.live_voice_button = self._btn(tools, "", self.toggle_live_voice,
                                           tooltip=t("Your microphone with effects, in real time"))
        self.live_voice_button.pack(side="left", padx=(6, 0))
        self._reg(self.live_voice_button, lambda w: self._paint_live_voice_button())
        self.live_voice_var.trace_add("write", lambda *_: self._paint_live_voice_button())
        self._btn(parent, t("Translate to…"), self._profile_translation).pack(side="left", padx=4)
        self._refresh_profiles()

    def _profile_translation(self):
        name = self.cfg.get("active_profile", "")
        profile = cargar(self.cfg, name)
        if not profile:
            self.set_status(t("Select a profile first"))
            return
        value = simpledialog.askstring(t("Translate to…"), t("Target language code (empty to disable):"),
                                       initialvalue=profile.get("translate_to", ""), parent=self.root)
        if value is None:
            return
        profile["translate_to"] = value
        guardar(self.cfg, name, profile)
        self._save_soon()

    def open_avatar(self):
        from avatar import Avatar
        avatar = getattr(self, "avatar", None)
        if avatar and avatar.win.winfo_exists():
            avatar.win.lift()
            avatar.settings.deiconify()
            avatar.settings.lift()
        else:
            self.avatar = Avatar(self)

    def open_voice_lab(self):
        from voice_lab import VoiceLab
        lab = getattr(self, "voice_lab", None)
        if lab and lab.win and lab.win.winfo_exists():
            lab.win.lift()
            return
        self.voice_lab = VoiceLab(self)

    def _refresh_profiles(self):
        activo = self.cfg.get("active_profile", "")
        lista = nombres(self.cfg)
        self.profile_menu.configure(values=lista or [sin_perfil()])
        self.profile_menu.set(activo if activo in lista else sin_perfil())

    def _profile_snapshot(self):
        v = self.current_voice()
        anterior = cargar(self.cfg, self.cfg.get("active_profile", "")) or {}
        return {
            **({"avatar": anterior["avatar"]} if "avatar" in anterior else {}),
            **({"efectos": anterior["efectos"]} if "efectos" in anterior else {}),
            **({"live_mode": anterior["live_mode"]} if "live_mode" in anterior else {}),
            "engine": self.current_engine, "voice": v["label"],
            "rate": self.sliders["rate"].get(),
            "pitch": self.sliders["pitch"].get(),
            "volume": self.sliders["volume"].get(),
            "metal": self.metal_slider.get(),
            "push_to_talk_key": anterior.get("push_to_talk_key", ""),
            "translate_to": anterior.get("translate_to", ""),
        }

    def apply_profile(self, nombre):
        p = cargar(self.cfg, nombre)
        if p is None:
            return False
        self._on_engine_changed(p["engine"] if p["engine"] in self.engines_ids()
                                else None)
        import tts_engine
        voice = tts_engine.find_voice(self.voices, p["voice"])
        if voice:
            if voice not in self.voices:
                self.voices.insert(0, voice)
                self.voice_combo.configure(values=[v["label"] for v in self.voices])
            self.voice_combo.set(voice["label"])
        for key in ("rate", "pitch", "volume"):
            self._set_slider(key, p[key])
        self.metal_slider.set(p["metal"])
        self._on_metal(p["metal"])
        self._on_voice_changed()
        self.cfg["active_profile"] = nombre
        self._save_soon()
        import frases
        jobs = []
        for group in frases.asegurar(self.cfg).values():
            for phrase in group:
                profile = cargar(self.cfg, phrase["profile"]) if phrase["profile"] else None
                try:
                    jobs.append(frases.job_desde_perfil(phrase["text"], profile) if profile
                                else self.build_job(phrase["text"]))
                except (KeyError, TypeError):
                    continue
        self.worker.pregenerar(jobs, self.cfg)
        self.set_status(t("🎭 Profile «{name}» applied", name=nombre))
        return True

    @staticmethod
    def engines_ids():
        from ajustes import ENGINES
        return list(ENGINES)

    def _on_profile_selected(self, nombre):
        if nombre == sin_perfil():
            self.cfg["active_profile"] = ""
            self._save_soon()
        else:
            self.apply_profile(nombre)

    def _pedir_nombre(self, titulo, texto, inicial=""):
        dlg = ctk.CTkInputDialog(title=titulo, text=texto)
        if inicial:
            try:
                dlg._entry.insert(0, inicial)
            except Exception:
                pass
        return (dlg.get_input() or "").strip()

    def profile_save_new(self):
        nombre = self._pedir_nombre(t("New profile"), t("Profile name:"))
        if not nombre:
            return
        guardar(self.cfg, nombre, self._profile_snapshot())
        self.cfg["active_profile"] = nombre
        self._save_soon()
        self._refresh_profiles()
        self.set_status(t("🎭 Profile «{name}» saved", name=nombre))

    def profile_update(self):
        nombre = self.profile_menu.get()
        if nombre == sin_perfil():
            return self.profile_save_new()
        guardar(self.cfg, nombre, self._profile_snapshot())
        self._save_soon()
        self.set_status(t("🎭 Profile «{name}» updated", name=nombre))

    def profile_rename(self):
        viejo = self.profile_menu.get()
        if viejo == sin_perfil():
            return
        nuevo = self._pedir_nombre(t("Rename profile"), t("New name:"), viejo)
        if not nuevo or nuevo == viejo:
            return
        try:
            renombrar(self.cfg, viejo, nuevo)
        except ValueError as exc:
            self.set_status(f"⚠ {exc}")
            return
        self._save_soon()
        self._refresh_profiles()
        self.set_status(t("🎭 Profile renamed to «{name}»", name=nuevo))

    def profile_delete(self):
        nombre = self.profile_menu.get()
        if nombre == sin_perfil() or not borrar(self.cfg, nombre):
            return
        self._save_soon()
        self._refresh_profiles()
        self.set_status(t("🎭 Profile «{name}» deleted", name=nombre))
