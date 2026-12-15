#!/usr/bin/env python3
# MultiVoice - interfaz CustomTkinter con pestañas, voces neuronales y sonido robot
# Uso: python3 multivoice.py

import json
import copy
import os
import queue
import re
import shutil
import sys
import tempfile
import socket
import threading
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from time import monotonic
from tkinter import filedialog, font as tkfont, ttk
from types import SimpleNamespace

import customtkinter as ctk

import actualizaciones
import accesibilidad
import atajo
import audio_cache
import flujo_audio
import etiquetas
import idioma
import instancia
import medidor
import pulsar_hablar
import temas
import tts_engine
from ajustes import ENGINES, AjustesMixin
from biblioteca import BibliotecaMixin, lib_tab
from cola import ColaVoz
from decir_rapido import DecirRapidoMixin
from panel_cola import ColaMixin
from pantalla_carga import PantallaCarga
from pack_ui import PackMixin
from perfiles import PerfilesMixin
import perfiles
import frases
from frases import FrasesMixin
import pronunciacion
import limpiar_texto
import traduccion
from pronunciacion import PronunciacionMixin
import soundboard
from soundboard import SoundboardMixin
import platform_utils as pu
from idioma import t
from selector_voz import SelectorVozMixin, VoiceButton
from piper_ui import PiperMixin
from virtualmic import setup_virtual_mic, teardown_virtual_mic
import dictado
import virtualmic
import voz_vivo

CONFIG_DIR = pu.config_dir()
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
ROBOT_VOICE = tts_engine.ROBOT_VOICE
PROBE_TEXTS = [
    "Hola, esta es tu nueva voz de prueba. ¿Cómo me escucho?",
    "Hoy hace un día perfecto para charlar con los amigos.",
    "Gracias por escucharme. ¡Nos vemos en la próxima partida!",
]

_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")
_HEX8 = re.compile(r"^#[0-9a-fA-F]{8}$")

DEFAULT_CONFIG = {
    "check_updates": True,
    "ignored_version": "",
    "language": idioma.POR_DEFECTO,
    "text_size": 100,
    "setup_complete": False,
    "theme": temas.TEMA_POR_DEFECTO,
    "theme_mode": None,
    "voice": "es-MX-JorgeNeural",
    "rate": 0, "pitch": 0, "volume": 0,
    "robot_metal": 70,
    "offline_fallback_voice": "robot",
    "auto_clear": True,
    "queue_enabled": True,
    "max_tabs": 5,
    "auto_save": False,
    "library_path": pu.default_library_dir(),
    "atajo_global": atajo.ATAJO_POR_DEFECTO,
    "atajo_callar": atajo.ATAJO_CALLAR_POR_DEFECTO,
    "normalize_audio": True,
    "include_real_mic": False,
    "real_mic_source": "",
    "real_mic_volume": 100,
    "ptt_key": "",
    "ptt_margin_ms": 150,
    "interpret_tags": True,
    "audio_cache_mb": 200,
}


def _mezclar(color, fondo):
    """Mezcla un #rrggbbaa sobre un #rrggbb y devuelve #rrggbb."""
    a = int(color[7:9], 16) / 255
    out = "#"
    for i in (1, 3, 5):
        f, b = int(color[i:i + 2], 16), int(fondo[i:i + 2], 16)
        out += f"{round(f * a + b * (1 - a)):02x}"
    return out


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        print(f"MultiVoice: se ignora config.json ilegible ({exc})",
              file=sys.stderr)
    perfiles.asegurar(cfg)
    frases.asegurar(cfg)
    pronunciacion.asegurar(cfg)
    soundboard.asegurar(cfg)
    return cfg


def save_config(cfg):
    tmp = CONFIG_PATH + ".tmp"
    try:
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)
    except OSError as exc:
        print(f"MultiVoice: no se pudo guardar config.json ({exc})",
              file=sys.stderr)



def preparar_texto(job, cfg):
    """Clean and apply pronunciation without modifying inline commands."""
    opts = job.get("opts", {})
    if job.get("chat"):
        cfg = dict(cfg, clean_links=False)
    language = job.get("voice_language") or opts.get("lang") or opts.get("voice") or cfg.get("language", "en")
    if language.startswith("🤖"):
        language = cfg.get("language", "en")
    # Split with captured tags, so dictionary rules cannot match inside them.
    parts = re.split("(" + limpiar_texto.TAG.pattern + ")", job["text"], flags=re.I)
    for i, part in enumerate(parts):
        if not limpiar_texto.TAG.fullmatch(part):
            part = limpiar_texto._clean_part(part, cfg, language.lower())
            if cfg.get("clean_spaces", True):
                part = re.sub(r"\s+", " ", part)
            parts[i] = pronunciacion.aplicar_cfg(part, cfg)
    result = "".join(parts)
    return result.strip() if cfg.get("clean_spaces", True) else result


class SpeechWorker:
    """Cola de síntesis y reproducción, con posibilidad de detener."""

    def __init__(self, status_cb, on_clear=None, on_save=None, on_change=None,
                 pronunciar=None, salidas=None, fallback_config=None):
        # status_cb, on_clear, on_save, on_change must be scheduled via root.after
        self.cola = ColaVoz()
        self.on_change = on_change
        self.pronunciar = pronunciar or (lambda t: t)
        # () -> (escuchar, hay_virtual) en el momento de reproducir
        self.salidas = salidas or (lambda: (True, True))
        self.fallback_config = fallback_config or (lambda: {})
        self.cache = audio_cache.AudioCache(os.path.join(CONFIG_DIR, "audio_cache"))
        self._sin_red_hasta = 0.0
        self.traductor = traduccion.Traductor()
        self._translation_warned = False
        # cada trabajo encolado deja una ficha aquí; el trabajo real vive en
        # self.cola (así se puede quitar un elemento que aún espera)
        self.q = queue.Queue()
        self.lock = threading.Lock()
        self.procs = []
        self.running = True
        self.stop_requested = False
        self.generation = 0
        self.busy = False
        self.status_cb = status_cb
        self.on_clear = on_clear
        self.on_save = on_save
        self.cancel_event = threading.Event()
        self.ptt = pulsar_hablar.PulsarHablar()
        threading.Thread(target=self._run, daemon=True).start()

    SIN_RED_SEGUNDOS = 120

    def sin_red_reciente(self):
        """True while a recent online failure says to use the local voice."""
        return time.monotonic() < self._sin_red_hasta

    def marcar_sin_red(self):
        self._sin_red_hasta = time.monotonic() + self.SIN_RED_SEGUNDOS

    @staticmethod
    def hay_red(timeout=0.8):
        """Quick check that the online voice services can be reached."""
        for host in ("speech.platform.bing.com", "translate.google.com"):
            try:
                socket.create_connection((host, 443), timeout=timeout).close()
                return True
            except OSError:
                continue
        return False

    def _respaldo_en_cache(self, selected, cfg, opciones, texto):
        """True if the local fallback voice already has this phrase cached."""
        engine, args, _label = self._fallback_voice(selected, cfg)
        args.efectos = getattr(opciones, "efectos", [])
        args.normalize = cfg.get("normalize_audio", True)
        return self.cache.contiene(engine, dict(vars(args)), texto)

    def _run(self):
        try:
            self._drain_queue()
        finally:
            with self.lock:
                self.ptt.release()

    def _drain_queue(self):
        while self.running:
            job = self.q.get()
            if job is None:
                break
            item = self.cola.avanzar()
            if item is None:           # lo quitaron de la cola antes de tocarle
                with self.lock:
                    if self.q.empty():
                        self.ptt.release()
                continue
            job = item.job
            generation = job["_generation"]
            completado = False
            fallback_job = None
            tag_warnings = []
            translation_warning = False
            tmp_dir = None
            margin = 0
            try:
                self.busy = True
                self._changed()
                self.status_cb(t("🔊 Speaking..."))
                tmp_dir = tempfile.mkdtemp(prefix="multivoice_")
                cfg = self.fallback_config()
                stream = None
                if job.get("translate_to") and job["engine"] != soundboard.MOTOR:
                    try:
                        translated = self.traductor.traducir(job["text"], job["translate_to"], cfg)
                    except Exception:
                        if not self._translation_warned:
                            self.status_cb(t("Translation failed; reading the original text"))
                            self._translation_warned = True
                            translation_warning = True
                    else:
                        favorites = cfg.get("favorite_voices", [])
                        engines = [engine for engine in ENGINES if favorites and engine != "edge"] + ["edge"]
                        voices = (voice for engine in engines for voice in tts_engine.list_voices(engine)
                                  if voice["engine"] == engine)
                        job = traduccion.elegir_voz(dict(job, text=translated), job["translate_to"],
                                                    voices, favorites, cfg)
                if job["engine"] == soundboard.MOTOR:
                    parts = [("file", job["opts"]["file"], None, None)]
                else:
                    tag_text = limpiar_texto.quitar_enlaces_markdown(job["text"], cfg)
                    tagged = cfg.get("interpret_tags", True) and bool(etiquetas.PATRON.search(tag_text))
                    if tagged:
                        segments, tag_warnings = etiquetas.analizar(tag_text)
                    else:
                        segments = [("text", job["text"], None, None)]
                    parts = []
                    for kind, value, voice, effect in segments:
                        if kind == "text":
                            parts.extend((kind, sentence, voice, effect) for sentence in flujo_audio.frases(value))
                        else:
                            parts.append((kind, value, voice, effect))

                def synth_segment(texto, engine, opciones, destino, cfg=cfg, generation=generation, job=job):
                    nonlocal fallback_job
                    cleaned = preparar_texto({"text": texto, "opts": vars(opciones)}, cfg)
                    self.cache.max_bytes = max(0, int(cfg.get("audio_cache_mb", 200))) * 1024 * 1024
                    options = dict(vars(opciones))
                    if self.cache.get(engine, options, cleaned, destino):
                        return destino
                    selected = cfg.get("offline_fallback_voice", "robot")
                    usa_respaldo = engine in ("edge", "gtts") and selected != "disabled"
                    try:
                        # After an online failure, go straight to the local voice
                        # for a while: no wait for a timeout on every phrase, and
                        # a cached local phrase sounds at once.
                        if usa_respaldo and (self.sin_red_reciente()
                                             or (self._respaldo_en_cache(selected, cfg, opciones, cleaned)
                                                 and not self.hay_red())):
                            raise OSError("no connection for the online engine")
                        result = tts_engine.synthesize(cleaned, engine, opciones, destino)
                    except Exception:
                        if generation != self.generation or not usa_respaldo:
                            raise
                        self.marcar_sin_red()
                        local_engine, local_args, label = self._fallback_voice(selected, cfg)
                        local_args.efectos = getattr(opciones, "efectos", [])
                        local_args.normalize = cfg.get("normalize_audio", True)
                        fallback_job = dict(job, engine=local_engine, opts=vars(local_args), voice_label=label)
                        local_options = dict(vars(local_args))
                        if self.cache.get(local_engine, local_options, cleaned, destino):
                            return destino
                        result = tts_engine.synthesize(cleaned, local_engine, local_args, destino)
                        self.cache.put(local_engine, local_options, cleaned, result)
                        return result
                    self.cache.put(engine, options, cleaned, result)
                    return result

                counter = iter(range(len(parts)))
                def render(part, tmp_dir=tmp_dir, counter=counter, job=job, cfg=cfg,
                           tag_warnings=tag_warnings, synth_segment=synth_segment):
                    if part[0] == "file":
                        return part[1]
                    path = os.path.join(tmp_dir, f"part{next(counter)}.wav")
                    result, warnings = etiquetas.preparar_tramo(
                        part, job, cfg, path, synth_segment, soundboard.carpeta(CONFIG_DIR))
                    tag_warnings.extend(warnings)
                    return result

                def cancelled(generation=generation):
                    return generation != self.generation
                audio = flujo_audio.producir(parts, render, cancelled)
                first = next(audio, None)
                if first is None or cancelled():
                    audio.close()
                    if tag_warnings and not cancelled():
                        self.status_cb(t("Tag warning: {tags}", tags=", ".join(tag_warnings)))
                    continue
                if fallback_job is not None:
                    self.status_cb(t("Offline: using a local voice"))
                duracion, niveles = medidor.envolvente(first)
                escuchar, hay_virtual = self.salidas()
                with self.lock:
                    if cancelled():
                        audio.close()
                        continue
                    self.cancel_event.clear()
                    pressed = self.ptt.press(cfg.get("ptt_key", "")) if not job.get("preview") else False
                    margin = max(0, min(2000, int(cfg.get("ptt_margin_ms", 150)))) / 1000
                if pressed and self.cancel_event.wait(margin):
                    audio.close()
                    continue
                self.cola.iniciar_audio(duracion, niveles)
                try:
                    if len(parts) == 1:
                        with self.lock:
                            if cancelled():
                                continue
                            procs = (tts_engine.play_wav(first, local_only=True) if job.get("preview")
                                     else tts_engine.play_wav(first, escuchar, hay_virtual))
                            self.procs = procs
                        self._wait_procs(procs)
                        if not cancelled():
                            for proc in procs:
                                code = proc.poll()
                                if code not in (0, None):
                                    raise RuntimeError(f"Audio player exited with code {code}")
                    else:
                        with self.lock:
                            if cancelled():
                                continue
                            stream = tts_engine.ContinuousPlayer(escuchar, hay_virtual, bool(job.get("preview")))
                            self.procs = [stream]
                        stream.write(first)
                        for wav in audio:
                            if cancelled():
                                break
                            stream.write(wav)
                finally:
                    audio.close()
                    if stream is not None:
                        stream.close()
                    with self.lock:
                        self.procs = []
                if generation == self.generation:
                    completado = True
                    if job.get("clear_after") and self.on_clear:
                        self.on_clear(job.get("widget"))
                    if job.get("widget") is not None and self.on_save:
                        self.on_save(fallback_job or job)
                    if tag_warnings:
                        self.status_cb(t("Tag warning: {tags}", tags=", ".join(dict.fromkeys(tag_warnings))))
                    elif fallback_job is None and not translation_warning:
                        self.status_cb(t("✅ Done"))
            except Exception as e:
                if generation == self.generation:
                    self.status_cb(t("⚠️ Error: {error}", error=e))
            finally:
                if completado and self.ptt.key is not None:
                    self.cancel_event.wait(margin)
                with self.lock:
                    self.procs = []
                    if not completado or self.q.empty():
                        self.ptt.release()
                if tmp_dir is not None:
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                self.cola.terminar(completado)
                self.busy = False
                self._changed()

    @staticmethod
    def _fallback_voice(selected, cfg):
        if isinstance(selected, str) and selected.startswith("piper:"):
            voice = selected.removeprefix("piper:")
            return "piper", SimpleNamespace(voice=voice), f"Piper — {os.path.basename(voice)}"
        args = SimpleNamespace(
            voice=ROBOT_VOICE,
            robot_speed=cfg.get("robot_speed", 135) or 135,
            robot_pitch=cfg.get("robot_pitch", 30) or 30,
            volume=cfg.get("robot_volume", 0),
            robot_metal=float(cfg.get("robot_metal", 70)) / 100)
        return "robot", args, ROBOT_VOICE

    def _changed(self):
        if self.on_change:
            self.on_change()

    def _wait_procs(self, procs):
        while any(p.poll() is None for p in procs):
            if self.cancel_event.wait(0.1):
                for p in procs:
                    try:
                        p.terminate()
                    except Exception:
                        pass
                return

    def pregenerar(self, jobs, cfg):
        """Warm the same per-sentence cache without blocking the interface."""
        cfg = copy.deepcopy(cfg)
        jobs = copy.deepcopy(jobs)
        self.cache.max_bytes = max(0, int(cfg.get("audio_cache_mb", 200))) * 1024 * 1024
        self.cache.trim()
        def run():
            with tempfile.TemporaryDirectory(prefix="multivoice-warm-") as directory:
                for job in jobs:
                    if job.get("translate_to"):
                        continue
                    text = limpiar_texto.quitar_enlaces_markdown(job["text"], cfg)
                    if cfg.get("interpret_tags", True) and etiquetas.PATRON.search(text):
                        segments, _ = etiquetas.analizar(text)
                    else:
                        segments = [("text", text, None, None)]
                    def synth(texto, engine, opciones, destino):
                        cleaned = preparar_texto({"text": texto, "opts": vars(opciones)}, cfg)
                        options = dict(vars(opciones))
                        if not self.cache.get(engine, options, cleaned, destino):
                            result = tts_engine.synthesize(cleaned, engine, opciones, destino)
                            self.cache.put(engine, options, cleaned, result)
                        return destino
                    for kind, value, voice, effect in segments:
                        if kind != "text":
                            continue
                        for sentence in flujo_audio.frases(value):
                            try:
                                etiquetas.preparar_tramo((kind, sentence, voice, effect), job, cfg,
                                                          os.path.join(directory, "warm.wav"), synth, "")
                            except Exception:
                                continue
        threading.Thread(target=run, daemon=True).start()

    def enqueue(self, job):
        with self.lock:
            active = self.busy or bool(self.procs) or self.cola.hay_actividad()
        if active and not job.get("queue"):
            self.stop()
        self.stop_requested = False
        with self.lock:
            job = dict(job, _generation=self.generation)
            self.cola.encolar(job)
            self.q.put(True)
        self._changed()

    def stop(self):
        if getattr(self, "chat_clear", None):
            self.chat_clear()
        self.status_cb(t("⏹ Stopped"))
        with self.lock:
            self.generation += 1
            self.cancel_event.set()
            self.ptt.release()
            for p in self.procs:
                try:
                    p.terminate()
                except Exception:
                    pass
            self.procs = []
            self.stop_requested = True
            while True:
                try:
                    self.q.get_nowait()
                except queue.Empty:
                    break
            self.cola.vaciar()
        self._changed()


class TTSApp(PiperMixin, SelectorVozMixin, PackMixin, AjustesMixin, BibliotecaMixin, ColaMixin, PerfilesMixin,
             FrasesMixin, PronunciacionMixin, SoundboardMixin,
             DecirRapidoMixin):
    def __init__(self, root, progreso=None):
        self.root = root
        avance = progreso or (lambda texto, fraccion: None)
        self.cfg = load_config()
        idioma.set_idioma(self.cfg.get("language"))
        accesibilidad.instalar(self)
        avance(t("Reading your settings…"), 0.05)
        self._save_job = None
        self.mobile_server = None
        import chat
        self.chat_reader = chat.LectorChat(
            lambda: sum(bool(el.job.get("chat")) for el in self.worker.cola.instantanea()[1]))
        self.chat_reader.configure(self.cfg.get("chat", {}))
        self.mobile_commands = queue.Queue()
        self._mobile_timer = self.root.after(200, self._mobile_poll)
        self._update_poll_job = None
        self.theme, self.mode = temas.traducir_nombre(
            self.cfg.get("theme"), self.cfg.get("theme_mode"))
        if self.mode is None and temas.modos(self.theme):
            self.mode = temas.modos(self.theme)[0]
        self.p = temas.paleta(self.theme, self.mode)

        self.current_engine = self.cfg.get("engine", "edge")
        if self.current_engine not in ENGINES:
            self.current_engine = "edge"
        avance(t("Loading voices…"), 0.12)
        self._reload_voices()

        self.tab_texts = {}
        self.tab_counter = 0
        self._paints = []

        avance(t("Creating the virtual microphone…"), 0.25)
        self.mic_ids = setup_virtual_mic()
        self.real_mic_id = None
        self.real_mic_error = False
        self.live_voice = voz_vivo.VozVivo()
        self.dictation = dictado.Dictado()
        self.live_voice_var = tk.BooleanVar(master=root, value=False)
        self.live_voice_status = tk.StringVar(master=root)
        self.live_effects = None
        if sys.platform.startswith("linux") and self.cfg.get("include_real_mic"):
            self._apply_real_mic()

        self.worker = SpeechWorker(
            lambda msg: self.root.after(0, self.set_status, msg),
            on_clear=lambda w: self.root.after(0, self._safe_clear, w),
            on_save=lambda job: self.root.after(0, self.maybe_auto_save, job),
            on_change=lambda: self.root.after(0, self._refresh_cola),
            pronunciar=lambda t: pronunciacion.aplicar_cfg(t, self.cfg),
            salidas=lambda: (bool(self.cfg.get("listen_self", False)),
                             self._hay_virtual()),
            fallback_config=lambda: self.cfg)
        self.worker.chat_clear = self.chat_reader.clear

        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.native_font = tkfont.Font(root)
        self._apply_text_size(self.cfg.get("text_size", 100))
        avance(t("Preparing the window…"), 0.4)
        self._build_ui()
        self.add_tab()
        avance(t("Loading quick phrases…"), 0.55)
        self._build_frases_tab()
        avance(t("Loading the dictionary…"), 0.63)
        self._build_pronunciacion_tab()
        avance(t("Loading the soundboard…"), 0.7)
        self._build_soundboard_tab()
        avance(t("Loading the library…"), 0.78)
        self._build_library_tab()
        avance(t("Applying the theme…"), 0.88)
        self.apply_theme()
        self._cleanup_library()

        self.bind_shortcuts()
        labels = [v["label"] for v in self.voices]
        saved_voice = self.cfg.get("voice", "")
        saved = tts_engine.find_voice(self.voices, saved_voice)
        if saved and saved["label"] not in labels:
            self.voices.insert(0, saved)
            self.voice_combo.configure(values=[v["label"] for v in self.voices])
        self.voice_combo.set(saved["label"] if saved else labels[0])
        self.engine_menu.set(ENGINES[self.current_engine])
        self._set_slider("rate", self.cfg.get("rate", 0))
        self._set_slider("pitch", self.cfg.get("pitch", 0))
        self._set_slider("volume", self.cfg.get("volume", 0))
        self.metal_slider.set(self.cfg.get("robot_metal", 70))
        self._on_metal(self.cfg.get("robot_metal", 70))
        self._on_voice_changed()
        self.set_status(t("✅ Ready: pick an engine and a voice"))
        self._announce_virtual_device()
        avance(t("Ready"), 1.0)
        if self.cfg.get("check_updates", True):
            self._start_update_check()
        if not self.cfg.get("setup_complete"):
            self.root.after(500, self._first_setup)

    def _start_update_check(self):
        results = queue.SimpleQueue()

        def check():
            results.put(actualizaciones.check_latest())

        # Socket timeouts do not cover a stalled DNS lookup. Bound the wait
        # on the Tk side as well and let the daemon exit independently.
        deadline = monotonic() + actualizaciones.REQUEST_TIMEOUT + 1
        threading.Thread(target=check, daemon=True).start()
        self._update_poll_job = self.root.after(100, self._poll_update, results, deadline)

    def _poll_update(self, results, deadline):
        self._update_poll_job = None
        try:
            release = results.get_nowait()
        except queue.Empty:
            if monotonic() < deadline and self.cfg["check_updates"]:
                self._update_poll_job = self.root.after(100, self._poll_update, results, deadline)
            return
        if (release and self.cfg["check_updates"]
                and release["version"] != self.cfg["ignored_version"]):
            self._show_update(release)

    def _show_update(self, release):
        banner = self._reg(ctk.CTkFrame(self.root), self._paint_card)
        banner.pack(fill="x", padx=12, pady=(6, 0), before=self.tabview)
        title = ctk.CTkLabel(
            banner, text=t("A new version is available: {version}", version=release["version"]),
            font=self.font(bold=True))
        self._reg(title, lambda w: w.configure(text_color=self._col("--text")))
        title.pack(anchor="w", padx=8)
        notes = ctk.CTkTextbox(banner, height=75, wrap="word", font=self.font())
        self._reg(notes, self._paint_text)
        notes.pack(fill="x", padx=8, pady=4)
        notes.insert("1.0", release["notes"] or t("No release notes provided."))
        notes.configure(state="disabled")
        buttons = ctk.CTkFrame(banner, fg_color="transparent")
        buttons.pack(fill="x", padx=8, pady=(0, 6))

        self._btn(buttons, t("Download update"),
                  lambda: webbrowser.open(release["url"])).pack(side="left", padx=(0, 6))

        def ignore():
            self.cfg["ignored_version"] = release["version"]
            self._save_soon()
            banner.destroy()

        self._btn(buttons, t("Ignore this version"), ignore).pack(side="left")
        self._btn(buttons, t("Close"), banner.destroy).pack(side="right")

    def _first_setup(self):
        if not self.cfg.get("setup_complete"):
            self.open_setup()

    def open_setup(self):
        from setup_wizard import SetupWizard
        if getattr(self, "setup_wizard", None) and self.setup_wizard.win.winfo_exists():
            self.setup_wizard.win.lift()
            return
        if self.settings_win is not None and self.settings_win.winfo_exists():
            self.settings_win.destroy()
        self.setup_wizard = SetupWizard(self)

    def _save_soon(self):
        """Debounced config write: sliders fire dozens of events per drag."""
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(400, self._flush_config)

    def _flush_config(self):
        if self._save_job is not None:
            self.root.after_cancel(self._save_job)
            self._save_job = None
        save_config(self.cfg)

    def _hay_virtual(self):
        """¿Hay micrófono virtual donde sonar? Linux: el que creó la app."""
        if sys.platform.startswith("linux"):
            return bool(self.mic_ids)
        return tts_engine.find_virtual_output() is not None

    def _announce_virtual_device(self):
        """Offer setup when Windows has no VB-CABLE playback endpoint."""
        if not sys.platform.startswith("win"):
            return
        found = tts_engine.find_vb_cable()
        if found:
            self.set_status(t("🎤 Virtual cable: {name}", name=found[1]))
        else:
            self.set_status(t("No virtual cable: install VB-CABLE"))
            self.root.after(250, self.open_vb_cable_guide)

    def open_vb_cable_guide(self):
        from vb_cable_guide import VBCableGuide
        guide = getattr(self, "vb_cable_guide", None)
        if guide and guide.win.winfo_exists():
            guide.win.lift()
        else:
            self.vb_cable_guide = VBCableGuide(self)

    def _reload_voices(self):
        """Reload the voice list for the current engine."""
        self.voices = tts_engine.list_voices(self.current_engine, CONFIG_DIR)
        if self.current_engine == "robot":
            # For the robot, make sure it is in the list
            labels = [v["label"] for v in self.voices]
            if ROBOT_VOICE not in labels:
                self.voices.insert(0, {"label": ROBOT_VOICE, "id": ROBOT_VOICE, "gender": "Robot", "engine": "robot"})
        else:
            # Add the robot as a final option for other engines
            self.voices.append({"label": ROBOT_VOICE, "id": ROBOT_VOICE, "gender": "Robot", "engine": "robot"})

    # ---------- Paleta ----------
    def _col(self, key, fallback="#808080"):
        """Color #rrggbb de un token; los #rrggbbaa se mezclan sobre --surface."""
        v = self.p.get(key, "")
        if _HEX6.match(v):
            return v
        if _HEX8.match(v):
            base = self.p.get("--surface", "")
            return _mezclar(v, base if _HEX6.match(base) else fallback)
        return fallback

    def _px(self, key, default):
        m = re.match(r"\s*(\d+)", self.p.get(key, ""))
        return int(m.group(1)) if m else default

    def font(self, size=None, bold=False):
        return ctk.CTkFont(family=pu.UI_FONT,
                           size=size or self._px("--fs-md", 13),
                           weight="bold" if bold else "normal")

    def _apply_text_size(self, size):
        try:
            size = max(90, min(150, int(size)))
        except (TypeError, ValueError, OverflowError):
            size = 100
        self.cfg["text_size"] = size
        scale = size / 100
        ctk.set_widget_scaling(scale)
        native_scale = scale * self.root._get_window_scaling()
        self.native_font.configure(family=pu.UI_FONT,
                                   size=-round(self._px("--fs-md", 13) * native_scale))
        self.style.configure("Voice.TCombobox", font=self.native_font,
                             arrowsize=round(14 * native_scale), padding=round(4 * native_scale))
        selector_list = getattr(self, "selector_list", None)
        if selector_list is not None and selector_list.winfo_exists():
            selector_list.configure(highlightthickness=round(2 * native_scale))
        if hasattr(self, "voice_controls"):
            self.root.after_idle(self._fit_voice_controls)

    def _reg(self, widget, fn):
        """Registra cómo se pinta un widget con la paleta (ver apply_theme) y lo
        pinta ya: los widgets creados después de aplicar el tema (filas de
        frases, reglas…) salían con el azul por defecto de CustomTkinter."""
        self._paints.append((widget, fn))
        if getattr(self, "p", None):
            try:
                fn(widget)
            except (tk.TclError, AttributeError, KeyError):
                pass   # p. ej. el tabview antes de tener pestañas: apply_theme lo pinta luego
        return widget

    # ---------- UI ----------
    def _build_ui(self):
        self.root.title("MultiVoice")
        # Taller when the screen allows it, so the editor has room to write.
        alto = max(760, min(900, self.root.winfo_screenheight() - 120))
        self.root.geometry(f"1120x{alto}")
        # Con menos alto, los paneles de voz dejaban el cuadro de texto sin sitio.
        self.root.minsize(960, 720)
        r = self._px("--radius", 8)
        rl = self._px("--radius-lg", 12)
        h = self._px("--control-h", 36)
        fs = self._px("--fs-md", 13)

        # ---- Cabecera ----
        self.top = ctk.CTkFrame(self.root, corner_radius=0,
                                height=max(self._px("--header-h", 48), 48))
        self.top.pack(fill="x")
        self.top.pack_propagate(False)
        self.title_label = ctk.CTkLabel(self.top, text="🎙 MultiVoice",
                                        font=self.font(fs + 5, True))
        self.title_label.pack(side="left", padx=16)
        self.lbl_theme = ctk.CTkLabel(self.top, text=t("Theme"), font=self.font())
        self.theme_entries = self._theme_entries()
        self.theme_menu = ctk.CTkOptionMenu(
            self.top, values=[e[0] for e in self.theme_entries], width=115, height=h,
            corner_radius=r, font=self.font(), dropdown_font=self.font(),
            command=self._on_theme_selected)
        # Exporting and importing packs is rare: one «Packs» menu instead of two
        # buttons competing with Settings in the header.
        self.btn_packs = self._btn(self.top, t("📦 Packs"), lambda: self.open_packs_menu(),
                                   tooltip=t("Export or import a pack"))
        self.btn_settings = self._btn(self.top, t("⚙ Settings"), self.open_settings)
        self.btn_settings.configure(width=95)
        self.btn_settings.pack(side="right", padx=(6, 16), pady=6)
        self.btn_packs.configure(width=100)
        self.btn_packs.pack(side="right", padx=3)
        self.theme_menu.pack(side="right", pady=6)
        self.lbl_theme.pack(side="right", padx=(0, 8))
        self._reg(self.top, lambda w: w.configure(fg_color=self._col("--surface")))
        self._reg(self.title_label, lambda w: w.configure(
            text_color=self._col("--text")))
        self._reg(self.lbl_theme, lambda w: w.configure(
            text_color=self._col("--text-2")))
        self._reg(self.theme_menu, self._paint_menu)

        # ---- Barra de estado ----
        self.status = ctk.CTkLabel(self.root, text="", anchor="w",
                                   corner_radius=0, height=26,
                                   font=self.font(fs - 1))
        self.status.pack(fill="x", side="bottom")
        self._reg(self.status, lambda w: w.configure(
            fg_color=self._col("--surface-2"), text_color=self._col("--text-2")))

        # Keep the editor visible when a large text size needs more space for controls.
        self.voice_controls = ctk.CTkScrollableFrame(self.root, fg_color="transparent",
                                                     height=260)
        self.voice_controls._scrollbar.configure(height=0)
        self.voice_controls.pack(fill="x", padx=12, pady=(10, 0))
        self._reg(self.voice_controls, lambda w: w.configure(
            scrollbar_button_color=self._col("--border-strong"),
            scrollbar_button_hover_color=self._col("--accent")))
        # ---- Barra de motor y voz ----
        self.voice_card = ctk.CTkFrame(self.voice_controls, corner_radius=rl)
        self.voice_card.pack(fill="x")
        self._reg(self.voice_card, self._paint_card)
        inner = ctk.CTkFrame(self.voice_card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=(10, 8))
        inner.grid_columnconfigure(1, weight=1)
        self.lbl_engine = ctk.CTkLabel(inner, text=t("Engine"),
                                       font=self.font(fs, True))
        self.lbl_engine.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.engine_menu = ctk.CTkOptionMenu(
            inner, values=list(ENGINES.values()), width=150, height=h,
            corner_radius=r, font=self.font(), dropdown_font=self.font(),
            command=self._on_engine_selected)
        self.engine_menu.grid(row=0, column=1, sticky="w", pady=(0, 6))
        self.lbl_voice = ctk.CTkLabel(inner, text=t("Voice"), font=self.font(fs, True))
        self.lbl_voice.grid(row=1, column=0, sticky="w", padx=(0, 8))
        self.voice_combo = VoiceButton(inner, text="", height=h, corner_radius=r,
                                       font=self.font(), anchor="w",
                                       command=self.open_voice_selector)
        self.btn_probe = self._btn(inner, t("👂 Test"), self.probe_voice)
        self.btn_probe.configure(width=90)
        self.voice_combo.grid(row=1, column=1, sticky="ew")
        self.btn_probe.grid(row=1, column=2, padx=(10, 0))
        # Perfil en su propia fila: en la misma línea que la voz quedaba fuera
        # de la ventana con anchos pequeños.
        fila_perfil = ctk.CTkFrame(self.voice_card, fg_color="transparent")
        fila_perfil.pack(fill="x", padx=14, pady=(0, 10))
        self._build_perfiles(fila_perfil)
        for lbl in (self.lbl_engine, self.lbl_voice):
            self._reg(lbl, lambda w: w.configure(text_color=self._col("--text")))
        self._reg(self.engine_menu, self._paint_menu)
        self._reg(self.voice_combo, lambda w: self._paint_button(w, False))

        # ---- Ajuste de voz (solo los controles del motor elegido) ----
        self.cfg_frame = ctk.CTkFrame(self.voice_controls, corner_radius=rl)
        self.cfg_frame.pack(fill="x", pady=(8, 0))
        self._reg(self.cfg_frame, self._paint_card)
        self.cfg_inner = ctk.CTkFrame(self.cfg_frame, fg_color="transparent")
        self.cfg_inner.pack(fill="x", padx=14, pady=10)

        self.sliders = {}
        self.slider_labels = {}
        self.slider_rows = {}
        # (clave, título, mínimo, máximo)
        for key, name, lo, hi in (("rate", t("Speed"), -50, 100),
                                  ("pitch", t("Pitch"), -50, 50),
                                  ("volume", t("Volume"), -50, 50),
                                  ("metal", t("Metal"), 0, 100)):
            self._slider_row(key, name, lo, hi)
        self.metal_slider = self.sliders.pop("metal")
        self.metal_value = self.slider_labels.pop("metal")
        self.robot_row = self.slider_rows.pop("metal")

        self.hint = ctk.CTkLabel(self.cfg_inner, text="", anchor="w",
                                 font=self.font(fs - 1))
        self.hint.pack(fill="x", pady=(4, 0))

        # ---- Editor con pestañas ----
        self.tabview = ctk.CTkTabview(self.root, corner_radius=rl,
                                      command=self.on_tab_changed)
        self.tabview.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        self._reg(self.tabview, self._paint_tabview)

        # ---- Barra inferior ----
        self.bottom = ctk.CTkFrame(self.root, fg_color="transparent")
        # Abajo y colocada antes que las pestañas: Tk reparte el espacio en el
        # orden de colocación, así Hablar nunca se aplasta ni desaparece.
        self.bottom.pack(fill="x", padx=12, pady=(8, 4), side="bottom",
                         before=self.tabview)
        self.tags_var = tk.BooleanVar(value=self.cfg.get("interpret_tags", True))
        self.normalize_var = tk.BooleanVar(value=self.cfg.get("normalize_audio", True))
        self.auto_clear_var = tk.BooleanVar(value=self.cfg.get("auto_clear", True))
        self.queue_var = tk.BooleanVar(value=self.cfg.get("queue_enabled", True))
        self.auto_save_var = tk.BooleanVar(value=self.cfg.get("auto_save", False))
        self.listen_var = tk.BooleanVar(value=self.cfg.get("listen_self", False))
        # Las casillas van en su propia fila: junto a Nueva/Cerrar no cabían
        # y «Escucharme» quedaba fuera de la ventana.
        # New/Close tab as icon buttons at the start of the options row: their
        # own row took height from the editor. The tooltip names them.
        checks = ctk.CTkFrame(self.bottom, fg_color="transparent")
        checks.pack(fill="x")
        self.btn_add = self._btn(checks, "＋", self.add_tab, tooltip=t("New text tab (Ctrl+T)"))
        self.btn_add.configure(width=h)
        self.btn_add.pack(side="left", padx=(0, 4))
        self.btn_del = self._btn(checks, "✕", self.delete_current_tab,
                                 tooltip=t("Close this text tab (Ctrl+W)"))
        self.btn_del.configure(width=h)
        self.btn_del.pack(side="left", padx=(0, 14))
        for text, var in ((t("Auto-clear"), self.auto_clear_var),
                          (t("Queue audio"), self.queue_var),
                          (t("Auto-save"), self.auto_save_var),
                          (t("Hear myself"), self.listen_var)):
            cb = ctk.CTkCheckBox(checks, text=text, variable=var, font=self.font(),
                                 command=self._persist_flags)
            cb.pack(side="left", padx=(0, 10))
            self._reg(cb, self._paint_check)

        actions = ctk.CTkFrame(self.bottom, fg_color="transparent")
        actions.pack(fill="x", pady=(8, 0))
        self.btn_speak = self._btn(actions, t("🔊 Speak"), self.speak_current,
                                   accent=True, height=h + 16, big=True,
                                   tooltip=t("Speak the current tab (Ctrl+Enter)"))
        self.btn_speak.pack(side="left", fill="x", expand=True)
        self.btn_stop = self._btn(actions, t("⏹ Stop"),
                                  self.callar, height=h + 16)
        self.btn_stop.pack(side="left", padx=(8, 0))
        self.btn_save = self._btn(actions, t("💾 Save"), self.save_audio,
                                  height=h + 16)
        self.btn_save.pack(side="left", padx=(8, 0))
        self._reg(self.hint, lambda w: self._paint_hint())

        # Place the sidebar on the right while keeping it after the editor in Tab order.
        self._build_cola_panel()
        for widget in (self.top, self.bottom, self.status, self.voice_controls):
            tk.Misc.bind(widget, "<Configure>", self._schedule_voice_controls_fit, add="+")
        self.root.bind("<Configure>", self._schedule_voice_controls_fit, add="+")

    def _schedule_voice_controls_fit(self, event):
        if event.widget in (self.root, self.top, self.bottom, self.status, self.voice_controls):
            self.root.after_idle(self._fit_voice_controls)

    def _fit_voice_controls(self):
        scale = self.voice_controls._get_widget_scaling()
        remaining = self.root.winfo_height() - sum(
            widget.winfo_height() for widget in (self.top, self.bottom, self.status))
        # The editor is what people came for: keep it at least ~250px (with
        # its tabs) and let the voice controls scroll when there is no room.
        available = max(100, remaining - 250 - round(35 * scale))
        height = round(min(available, self.voice_controls.winfo_reqheight()) / scale)
        if self.voice_controls.cget("height") != height:
            self.voice_controls.configure(height=height)

    def _slider_row(self, key, name, lo, hi):
        fs = self._px("--fs-md", 13)
        row = ctk.CTkFrame(self.cfg_inner, fg_color="transparent")
        lab = ctk.CTkLabel(row, text=name, width=90, anchor="w",
                           font=self.font(fs))
        lab.pack(side="left")
        val = ctk.CTkLabel(row, text="+0", width=60, anchor="e",
                           font=self.font(fs))
        val.pack(side="right")
        s = ctk.CTkSlider(row, from_=lo, to=hi,
                          command=lambda v, k=key: self._on_slider(k, v))
        s.set(0)
        s.pack(side="left", fill="x", expand=True, padx=8)
        s.bind("<ButtonRelease-1>", lambda e: self._persist_sliders())
        self.sliders[key] = s
        self.slider_labels[key] = val
        self.slider_rows[key] = row
        self._reg(lab, lambda w: w.configure(text_color=self._col("--text")))
        self._reg(val, lambda w: w.configure(text_color=self._col("--text-2")))
        self._reg(s, self._paint_slider)

    def _btn(self, parent, text, command, accent=False, height=None, big=False, tooltip=None):
        btn = ctk.CTkButton(
            parent, text=text, command=command, cursor="hand2",
            height=height or self._px("--control-h", 36),
            corner_radius=self._px("--radius", 8),
            font=self.font(self._px("--fs-md", 13) + (3 if big else 0), accent))
        self._reg(btn, lambda w, a=accent: self._paint_button(w, a))
        if tooltip:
            accesibilidad.tooltip(btn, tooltip, self.native_font)
        return btn

    # ---------- Pintado ----------
    def _paint_button(self, w, accent):
        if accent:
            w.configure(fg_color=self._col("--accent"),
                        hover_color=self._col("--accent-hover"),
                        text_color=self._col("--accent-text"),
                        border_width=0)
        else:
            w.configure(fg_color=self._col("--surface-2"),
                        hover_color=self._col("--surface-hover"),
                        text_color=self._col("--text"),
                        border_color=self._col("--border-strong"),
                        border_width=min(self._px("--border-w", 1), 3))
        w.configure(corner_radius=self._px("--radius", 8))

    def _paint_card(self, w):
        w.configure(fg_color=self._col("--surface"),
                    corner_radius=self._px("--radius-lg", 12))

    def _paint_menu(self, w):
        kw = dict(fg_color=self._col("--surface-2"),
                  text_color=self._col("--text"),
                  button_color=self._col("--surface-hover"),
                  button_hover_color=self._col("--accent"),
                  dropdown_fg_color=self._col("--surface"),
                  dropdown_hover_color=self._col("--surface-hover"),
                  dropdown_text_color=self._col("--text"),
                  corner_radius=self._px("--radius", 8))
        if isinstance(w, ctk.CTkComboBox):
            kw["border_color"] = self._col("--border-strong")
        w.configure(**kw)

    def _paint_slider(self, w):
        w.configure(fg_color=self._col("--border-strong"),
                    progress_color=self._col("--accent"),
                    button_color=self._col("--accent"),
                    button_hover_color=self._col("--accent-hover"))

    def _paint_check(self, w):
        w.configure(fg_color=self._col("--accent"),
                    hover_color=self._col("--accent-hover"),
                    border_color=self._col("--border-strong"),
                    checkmark_color=self._col("--accent-text"),
                    text_color=self._col("--text"))

    def _paint_tabview(self, w):
        w.configure(fg_color=self._col("--surface"),
                    corner_radius=self._px("--radius-lg", 12),
                    segmented_button_fg_color=self._col("--surface-2"),
                    segmented_button_selected_color=self._col("--accent"),
                    segmented_button_selected_hover_color=self._col("--accent-hover"),
                    segmented_button_unselected_color=self._col("--surface-2"),
                    segmented_button_unselected_hover_color=self._col("--surface-hover"),
                    text_color=self._col("--text"))
        # la pestaña activa lleva el texto del acento, el resto el texto normal
        try:
            actual = w.get()
            for name, btn in w._segmented_button._buttons_dict.items():
                btn.configure(text_color=self._col(
                    "--accent-text" if name == actual else "--text"))
        except (AttributeError, tk.TclError):
            pass

    def _paint_text(self, w):
        w.configure(fg_color=self._col("--surface-2"),
                    text_color=self._col("--text"),
                    border_color=self._col("--border-strong"),
                    scrollbar_button_color=self._col("--border-strong"),
                    corner_radius=self._px("--radius", 8))
        try:
            w._textbox.configure(insertbackground=self._col("--text"),
                                 selectbackground=self._col("--accent"),
                                 selectforeground=self._col("--accent-text"))
        except (AttributeError, tk.TclError):
            pass

    def _paint_hint(self):
        robot = self._effective_engine() == "robot"
        self.hint.configure(text_color=self._col(
            "--accent" if robot else "--text-2"))

    # ---------- Tema ----------
    def _theme_entries(self):
        """(etiqueta, tema, modo) de cada tema elegible."""
        out = []
        for tema, nombre in temas.lista_temas():
            ms = temas.modos(tema)
            if ms:
                out += [(f"{nombre} · {m}", tema, m) for m in ms]
            else:
                out.append((nombre, tema, None))
        return out

    def _theme_label(self):
        for label, tema, m in self.theme_entries:
            if (tema, m) == (self.theme, self.mode):
                return label
        return self.theme_entries[0][0]

    def _on_theme_selected(self, label):
        for lab, tema, m in self.theme_entries:
            if lab == label:
                self.set_theme(tema, m)
                return

    def set_theme(self, tema, modo=None):
        self.theme, self.mode = temas.traducir_nombre(tema, modo)
        if self.mode is None and temas.modos(self.theme):
            self.mode = temas.modos(self.theme)[0]
        self.cfg["theme"] = self.theme
        self.cfg["theme_mode"] = self.mode
        self._save_soon()
        self.apply_theme()

    def apply_theme(self):
        self.p = temas.paleta(self.theme, self.mode)
        ctk.set_appearance_mode("light" if self.p.get("color-scheme") == "light"
                                else "dark")
        self.root.configure(fg_color=self._col("--bg"))
        self.theme_menu.set(self._theme_label())
        vivos = []
        for widget, fn in self._paints:
            try:
                if widget.winfo_exists():
                    fn(widget)
                    vivos.append((widget, fn))
            except tk.TclError:
                pass
        self._paints = vivos   # las filas que se recrean no se acumulan
        for text in self.tab_texts.values():
            self._paint_text(text)
        self._style_library()
        self._refresh_frases()
        self._refresh_cola(forzar=True)

    # ---------- Sliders ----------
    def _on_slider(self, key, value):
        v = int(round(float(value)))
        self.slider_labels[key].configure(
            text=f"{v:+d} dB" if key == "volume" else f"{v:+d}")
        self.cfg[key] = v
        self._save_soon()

    def _set_slider(self, key, value):
        self.sliders[key].set(value)
        self._on_slider(key, value)

    def _on_metal(self, value):
        v = int(round(float(value)))
        self.metal_value.configure(text=f"{v}%")
        self.cfg["robot_metal"] = v
        self._save_soon()

    def _persist_sliders(self):
        for key in ("rate", "pitch", "volume"):
            self.cfg[key] = int(round(float(self.sliders[key].get())))
        self.cfg["robot_metal"] = int(round(float(self.metal_slider.get())))
        self._save_soon()

    def _persist_flags(self):
        self.cfg["auto_clear"] = self.auto_clear_var.get()
        self.cfg["queue_enabled"] = self.queue_var.get()
        self.cfg["auto_save"] = self.auto_save_var.get()
        self.cfg["listen_self"] = self.listen_var.get()
        self._save_soon()

    def _on_engine_selected(self, label):
        for eid, name in ENGINES.items():
            if name == label:
                self._on_engine_changed(eid)
                if eid == "piper":
                    self._browse_piper()
                return

    def _on_engine_changed(self, new_engine=None):
        """Change the TTS engine and reload the voices."""
        if new_engine is None or new_engine == self.current_engine:
            return
        self.current_engine = new_engine
        self.cfg["engine"] = new_engine
        self._save_soon()
        self._reload_voices()
        self.voice_combo.configure(values=[v["label"] for v in self.voices])
        self.engine_menu.set(ENGINES[new_engine])
        menu = getattr(self, "settings_engine_menu", None)
        if menu is not None and menu.winfo_exists():
            menu.set(ENGINES[new_engine])
        # Select the first available voice
        if self.voices:
            self.voice_combo.set(self.voices[0]["label"])
        self._on_voice_changed()

    # ---------- Voz ----------
    def _effective_engine(self):
        label = self.voice_combo.get()
        if label == ROBOT_VOICE:
            return "robot"
        info = next((v for v in self.voices if v["label"] == label), {})
        return info.get("engine", self.current_engine)

    def _refresh_voice_panel(self):
        """Muestra solo los controles del motor de la voz elegida."""
        engine = self._effective_engine()
        for row in list(self.slider_rows.values()) + [self.robot_row]:
            row.pack_forget()
        self.hint.pack_forget()
        if engine in ("edge", "robot"):
            for key in ("rate", "pitch", "volume"):
                self.slider_rows[key].pack(fill="x", pady=3)
        if engine == "robot":
            self.robot_row.pack(fill="x", pady=3)
        self.hint.pack(fill="x", pady=(4, 0))
        return engine

    def _on_voice_changed(self, event=None):
        engine = self._refresh_voice_panel()
        if engine == "robot":
            if self.sliders["rate"].get() == 0:
                self._set_slider("rate", -15)
            if self.sliders["pitch"].get() == 0:
                self._set_slider("pitch", -25)
            self.hint.configure(text=t("🤖 Robot sound: deep, robotic voice. "
                                       "Raise «Metal» for more distortion."))
        elif engine == "edge":
            self.hint.configure(text=t("✨ Neural voices (need internet). "
                                       "Microsoft Edge: {count} voices.",
                                       count=sum(v["engine"] == "edge" for v in self.voices)))
        elif engine == "gtts":
            self.hint.configure(text=t("🌐 Google TTS (needs internet). "
                                       "Several languages; no voice settings."))
        else:
            self.hint.configure(text=t("✨ Voices available."))
        self._paint_hint()
        self.cfg["voice"] = self.voice_combo.get()
        self._leave_profile_if_voice_differs()
        self._save_soon()

    def _leave_profile_if_voice_differs(self):
        """Picking another voice by hand leaves the active profile.

        Its effects used to stay on: a «Robot» profile (robot effect at 85 %)
        made any newly chosen voice sound extremely deep.
        """
        nombre = self.cfg.get("active_profile", "")
        if not nombre:
            return
        perfil = perfiles.cargar(self.cfg, nombre)
        voz = tts_engine.find_voice(self.voices, perfil["voice"]) if perfil else None
        if voz is not None and voz["label"] == self.voice_combo.get():
            return
        self.cfg["active_profile"] = ""
        if hasattr(self, "profile_menu"):
            self._refresh_profiles()
        if hasattr(self, "status_var") or hasattr(self, "set_status"):
            try:
                self.set_status(t("Profile «{name}» deactivated: you chose another voice",
                                  name=nombre))
            except (AttributeError, tk.TclError):
                pass

    def current_voice(self):
        label = self.voice_combo.get()
        for v in self.voices:
            if v["label"] == label:
                return v
        for v in self.voices:
            if v["engine"] != "robot":
                return v
        return self.voices[0]

    def build_job(self, text, widget=None, clear_after=None):
        job = self._build_job(text, widget, clear_after)
        perfil = perfiles.cargar(self.cfg, self.cfg.get("active_profile", "")) or {}
        job["opts"]["efectos"] = perfil.get("efectos", [])
        job["voice_label"] = self.current_voice()["label"]
        job["voice_language"] = traduccion.idioma_voz(self.current_voice())
        job["translate_to"] = perfil.get("translate_to", "")
        return job

    def _build_job(self, text, widget=None, clear_after=None, voice=None):
        voice = voice or self.current_voice()
        rate = int(round(float(self.sliders["rate"].get())))
        pitch = int(round(float(self.sliders["pitch"].get())))
        volume = int(round(float(self.sliders["volume"].get())))
        engine = voice.get("engine", self.current_engine)
        if engine == "robot" or voice["id"] == ROBOT_VOICE:
            speed = max(40, min(450, int(self.cfg.get("robot_speed", 0))
                                or round(80 + (rate + 50) * 1.1)))
            rpitch = max(1, min(99, int(self.cfg.get("robot_pitch", 0))
                                or round(30 + pitch * 0.6)))
            rvol = int(self.cfg.get("robot_volume", 0))
            volume = rvol if rvol else volume
            metal = float(self.metal_slider.get()) / 100.0
            opts = {
                "robot_speed": speed, "robot_pitch": rpitch,
                "volume": volume, "robot_metal": metal, "voice": voice["id"],
            }
            return {"text": text, "engine": "robot", "opts": opts,
                    "widget": widget, "clear_after": clear_after}
        elif engine == "gtts":
            opts = {"lang": voice["id"], "slow": False}
            return {"text": text, "engine": "gtts", "opts": opts,
                    "widget": widget, "clear_after": clear_after}
        # edge by default
        opts = {"voice": voice["id"], "rate": rate, "pitch": pitch,
                "volume": volume}
        return {"text": text, "engine": engine, "opts": opts,
                "widget": widget, "clear_after": clear_after}

    # ---------- Acciones ----------
    def probe_voice(self):
        phrase = PROBE_TEXTS[(self.tab_counter - 1) % len(PROBE_TEXTS)]
        job = self.build_job(phrase)
        job["queue"] = self.queue_var.get()
        self.worker.enqueue(job)

    def speak_current(self):
        text_widget = self.get_current_text()
        if not text_widget:
            return
        self.speak(text_widget)

    def speak(self, text_widget):
        text = text_widget.get("1.0", tk.END).strip()
        if not text:
            self.set_status(t("⚠️ Type something before speaking"))
            return
        clear = self.auto_clear_var.get()
        job = self.build_job(text, widget=text_widget, clear_after=clear)
        job["queue"] = self.queue_var.get()
        self.worker.enqueue(job)
        # the worker clears the widget via on_clear when it finishes

    def _safe_clear(self, widget):
        try:
            if widget and widget.winfo_exists():
                widget.delete("1.0", tk.END)
        except tk.TclError:
            pass

    def save_audio(self, auto=False, job=None):
        """Save the audio. `job` (auto-save) fixes text/voice at speak time."""
        if job is None:
            text_widget = self.get_current_text()
            if not text_widget:
                return
            text = text_widget.get("1.0", tk.END).strip()
            if not text:
                if not auto:
                    self.set_status(t("⚠️ There is nothing to save"))
                return
            job = self.build_job(text)
        text = job["text"]
        ext = "wav" if job["engine"] in ("robot", "windows", "piper") else "mp3"

        if auto:
            # Auto-save to library folder with timestamp
            lib_dir = self.cfg.get("library_path", DEFAULT_CONFIG["library_path"])
            os.makedirs(lib_dir, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            path = os.path.join(lib_dir, f"voz_{ts}.{ext}")
        else:
            path = filedialog.asksaveasfilename(
                title=t("Save audio"),
                defaultextension=f".{ext}",
                filetypes=[(f"Audio ({ext})", f"*.{ext}")],
                initialfile=f"multivoice_{self.tab_counter}.{ext}")
            if not path:
                return

        def run():
            try:
                args = SimpleNamespace(**job["opts"])
                args.normalize = self.cfg.get("normalize_audio", True)
                tts_engine.synthesize(preparar_texto(job, self.cfg),
                                      job["engine"], args, path)
                # Save metadata sidecar
                meta = {
                    "text": text,
                    "engine": job["engine"],
                    "voice": job.get("voice_label", ""),
                    "opts": job["opts"],
                    "created": datetime.now().isoformat(),
                }
                with open(path + ".json", "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False, indent=2)
                self.root.after(0, lambda: self.set_status(
                    t("✅ Saved: {name}", name=os.path.basename(path))))
            except Exception as exc:
                msg = str(exc)
                self.root.after(0, lambda: self.set_status(t("⚠️ Error: {error}", error=msg)))

        threading.Thread(target=run, daemon=True).start()
        if not auto:
            self.set_status(t("💾 Saving..."))

    # Auto-save trigger (called after speak finishes)
    def maybe_auto_save(self, job):
        if self.cfg.get("auto_save", False):
            self.save_audio(auto=True, job=job)

    # ---------- Pestañas ----------
    def add_tab(self):
        if len(self.tab_texts) >= self.cfg.get("max_tabs", 5):
            self.set_status(t("⚠️ Maximum number of tabs reached"))
            return
        self.tab_counter += 1
        name = t("Voice {n}", n=self.tab_counter)
        tab = self.tabview.add(name)
        text = ctk.CTkTextbox(tab, wrap="word", border_width=1,
                              font=ctk.CTkFont(family=pu.TEXT_FONT, size=15),
                              undo=True)
        text.pack(fill="both", expand=True, padx=4, pady=4)
        text._textbox.tag_configure("inline_tag", foreground=self._col("--accent"))
        def color_tags(event=None):
            widget = text._textbox
            widget.tag_remove("inline_tag", "1.0", "end")
            for match in etiquetas.PATRON.finditer(widget.get("1.0", "end-1c")):
                widget.tag_add("inline_tag", f"1.0+{match.start()}c", f"1.0+{match.end()}c")
        text.bind("<KeyRelease>", color_tags, add="+")
        text.bind("<<Paste>>", lambda event: text.after_idle(color_tags), add="+")
        text.bind("<Return>", lambda e: (self.speak(text), "break")[1])
        text.bind(f"<{pu.MOD}-Return>", lambda e: (self.speak(text), "break")[1])
        text.bind("<Tab>", lambda e: accesibilidad.move_focus(e.widget.tk_focusNext()))
        text.bind("<<PrevWindow>>", lambda e: accesibilidad.move_focus(e.widget.tk_focusPrev()))
        self.tab_texts[name] = text
        self._paint_text(text)
        self.tabview.set(name)
        self._paint_tabview(self.tabview)
        text.focus_set()

    def delete_current_tab(self):
        if len(self.tab_texts) <= 1:
            return
        name = self.tabview.get()
        if name not in self.tab_texts:
            return
        self.tab_texts.pop(name)
        self.tabview.delete(name)
        self.tabview.set(next(iter(self.tab_texts)))
        self.on_tab_changed()

    def on_tab_changed(self, event=None):
        name = self.tabview.get()
        self._paint_tabview(self.tabview)
        if name == lib_tab():
            self._refresh_library()
        elif name in self.tab_texts:
            self.tab_texts[name].focus_set()

    def get_current_text(self):
        return self.tab_texts.get(self.tabview.get())

    # ---------- Estado / atajos ----------
    def set_status(self, msg):
        self.status.configure(text="  " + msg)

    def bind_shortcuts(self):
        self.root.bind(f"<{pu.MOD}-Return>", lambda e: self.speak_current())
        self.root.bind(f"<{pu.MOD}-t>", lambda e: (self.add_tab(), "break")[1])
        self.root.bind(f"<{pu.MOD}-w>",
                       lambda e: (self.delete_current_tab(), "break")[1])
        self.root.bind("<F5>", lambda e: self.probe_voice())
        self.root.bind(f"<{pu.MOD}-Shift-V>", lambda e: (self.open_voice_selector(), "break")[1])
        for n in range(1, frases.MAX_ATAJOS + 1):
            self.root.bind(f"<{pu.MOD}-Key-{n}>",
                           lambda e, n=n: (self.decir_numero(n), "break")[1])
            self.root.bind(f"<Control-Shift-Key-{n}>", self._atajo_perfil)
        self.root.bind("<Control-Shift-KeyPress>", self._atajo_perfil)
        self.root.bind("<Escape>", lambda e: self.on_close())
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _atajo_perfil(self, event):
        # X11 reports physical row keycodes 10–18; Windows uses virtual keys 49–57.
        inicio = 49 if sys.platform.startswith("win") else 10
        numero = event.keycode - inicio + 1
        if 1 <= numero <= 9:
            self.seleccionar_perfil_numero(numero)
            return "break"
        return None

    def _apply_real_mic(self):
        if self.real_mic_id is not None:
            teardown_virtual_mic([self.real_mic_id])
            self.real_mic_id = None
        self.real_mic_error = False
        if not self.cfg.get("include_real_mic"):
            return
        try:
            if len(self.mic_ids) < 2:
                raise RuntimeError("Virtual microphone unavailable")
            source = self.cfg.get("real_mic_source", "") or virtualmic.default_microphone()
            self.real_mic_id = virtualmic.setup_real_mic(source, self.cfg.get("real_mic_volume", 100))
        except (OSError, ValueError, RuntimeError):
            self.real_mic_error = True

    def _mobile_poll(self):
        import frases
        import soundboard
        server = self.mobile_server
        if server:
            phrases = [(cat, i, item["text"]) for cat, group in frases.asegurar(self.cfg).items() for i, item in enumerate(group)]  # noqa: E501
            profiles = perfiles.nombres(self.cfg)
            sounds = soundboard.sonidos(self.cfg)
            server.actualizar({"phrases": [p[2] for p in phrases], "profiles": profiles,
                               "sounds": [s["name"] for s in sounds],
                               "active": self.cfg.get("active_profile", "")})
            while not self.mobile_commands.empty():
                action, value = self.mobile_commands.get_nowait()
                if action == "speak":
                    job = self.build_job(value)
                    job["queue"] = self.queue_var.get()
                    self.worker.enqueue(job)
                elif action == "stop":
                    self.callar()
                elif action == "phrase" and value < len(phrases):
                    self.decir_frase(*phrases[value][:2])
                elif action == "profile" and value < len(profiles):
                    self.apply_profile(profiles[value])
                    self._refresh_profiles()
                elif action == "sound" and value < len(sounds):
                    self.sb_reproducir(value)
        def say_chat(author, text):
            import chat
            cfg = self.chat_reader.config
            if cfg.get("announce", False):
                text = t("{author} says: {text}", author=author, text=text)
            selected = chat.voz_autor(author, cfg.get("voices", []))
            voice = cfg.get("voice_specs", {}).get(selected) or next(
                (v for v in self.voices if v["label"] == selected or v["id"] == selected), None)
            job = self.build_job(text)
            if voice:
                base = self._build_job(text, voice=voice)
                base["opts"]["efectos"] = job["opts"].get("efectos", [])
                base["voice_label"] = voice["label"]
                job = base
            job.update(queue=True, chat=True)
            self.worker.enqueue(job)
        self.chat_reader.drain(say_chat)
        label = getattr(self, "chat_dropped_label", None)
        if label is not None and label.winfo_exists():
            label.configure(text=t("Chat messages dropped: {count}", count=self.chat_reader.dropped))
        self._mobile_timer = self.root.after(200, self._mobile_poll)

    def callar(self):
        self.worker.stop()
        self.stop_live_voice()

    def live_voice_effects(self):
        if self.live_effects is not None:
            return self.live_effects
        profile = perfiles.cargar(self.cfg, self.cfg.get("active_profile", "")) or {}
        return voz_vivo.cadena_compatible(profile.get("efectos", []))

    def live_mode(self):
        """'dictado' reads what you say with the profile's voice; 'efectos' changes your voice."""
        profile = perfiles.cargar(self.cfg, self.cfg.get("active_profile", "")) or {}
        return "dictado" if profile.get("live_mode") == "dictado" else "efectos"

    def _dictation_model(self):
        """Installed speech model for the active voice's language (or an error message)."""
        if not dictado.disponible():
            return None, t("Speech recognition is not installed (Python package «vosk»).")
        language = dictado.idioma_modelo(traduccion.idioma_voz(self.current_voice()))
        if not language:
            return None, t("There is no speech recognition model for this voice's language.")
        path = dictado.model_path(language)
        if path is None:
            return None, t("Download the speech recognition model in Settings → Live voice.")
        return path, ""

    def start_live_voice(self):
        sources = virtualmic.list_real_microphones()
        if not sources:
            self.stop_live_voice()
            self.live_voice_status.set(t("No microphones found"))
            return
        source = self.cfg.get("real_mic_source")
        if source not in sources:
            source = virtualmic.default_microphone(sources)
        dictation = self.live_mode() == "dictado"
        model = None
        if dictation:
            model, error = self._dictation_model()
            if model is None:
                self.stop_live_voice()
                self.live_voice_status.set(error)
                return
        raw_mic = self.cfg.get("include_real_mic", False)
        self.cfg["include_real_mic"] = False
        self._apply_real_mic()
        try:
            if dictation:
                self.live_voice.stop()
                self.dictation.start(source, model, paused=self._dictation_paused)
            else:
                self.dictation.stop()
                self.live_voice.start(source, self.live_voice_effects(),
                                      self.cfg.get("real_mic_volume", 100),
                                      listen=self.cfg.get("live_listen", False))
        except (OSError, ValueError, RuntimeError):
            self.stop_live_voice()
            self.cfg["include_real_mic"] = raw_mic
            self._apply_real_mic()
            self.live_voice_status.set(t("Could not start live voice. Check FFmpeg and the audio server."))
            return

        self.cfg["real_mic_source"] = source
        # Only exists once Settings has been opened (the main window button can start it first).
        if getattr(self, "real_mic_var", None) is not None:
            self.real_mic_var.set(False)
        self.live_voice_var.set(True)
        self.live_voice_status.set("")
        self._save_soon()
        self._poll_live_voice(self.dictation.process if dictation else self.live_voice.process)

    def _dictation_paused(self):
        """Ignore the microphone while MultiVoice speaks through the speakers (no echo loops)."""
        worker = self.worker
        return bool(self.cfg.get("listen_self", False) and (worker.busy or worker.procs))

    def toggle_live_voice(self):
        """Main window button: turn live voice on or off without opening Settings."""
        if self.live_voice_var.get():
            self.stop_live_voice()
            self.set_status(t("Live voice off"))
            return
        warning = voz_vivo.aviso(self.mic_ids)
        if warning:
            self.set_status(warning)
            return
        self.start_live_voice()
        on_message = (t("Live voice on: what you say is read with the profile's voice")
                      if self.live_mode() == "dictado"
                      else t("Live voice on: speak into your microphone"))
        self.set_status(on_message if self.live_voice_var.get() else self.live_voice_status.get())

    def _paint_live_voice_button(self):
        button = getattr(self, "live_voice_button", None)
        if button is None or not button.winfo_exists():
            return
        on = self.live_voice_var.get()
        button.configure(text=t("🎙 Live voice: on") if on else t("🎙 Live voice"))
        self._paint_button(button, on)

    def _poll_live_voice(self, process):
        if process is None or process not in (self.live_voice.process, self.dictation.process):
            return
        while process is self.dictation.process:
            try:
                text = self.dictation.frases.get_nowait()
            except queue.Empty:
                break
            job = self.build_job(text)
            job["queue"] = True
            self.worker.enqueue(job)
            self.set_status(t("🗣 «{text}»", text=text))
        if process.poll() is None:
            self.root.after(200 if process is self.dictation.process else 500,
                            self._poll_live_voice, process)
            return
        self.stop_live_voice()
        message = t("Live voice stopped. Check FFmpeg and the audio server.")
        self.live_voice_status.set(message)
        self.set_status(message)

    def stop_live_voice(self):
        live = getattr(self, "live_voice", None)
        if live:
            live.stop()
        dictation = getattr(self, "dictation", None)
        if dictation:
            dictation.stop()
        variable = getattr(self, "live_voice_var", None)
        if variable:
            variable.set(False)
        status = getattr(self, "live_voice_status", None)
        if status:
            status.set("")


    def on_close(self):
        TTSApp.stop_live_voice(self)
        if getattr(self, "_mobile_timer", None) is not None:
            self.root.after_cancel(self._mobile_timer)
        if getattr(self, "mobile_server", None):
            self.mobile_server.cerrar()
            self.mobile_server = None
        self._stop_cola_timer()
        if self._update_poll_job is not None:
            self.root.after_cancel(self._update_poll_job)
        self._flush_config()
        self.worker.stop()
        self.worker.running = False
        self.worker.q.put(None)
        if self.real_mic_id is not None:
            teardown_virtual_mic([self.real_mic_id])
            self.real_mic_id = None
        teardown_virtual_mic(self.mic_ids)
        if self.servidor is not None:
            self.servidor.cerrar()
        if self._ordenes_timer is not None:
            self.root.after_cancel(self._ordenes_timer)
        if self.atajo_win is not None:
            self.atajo_win.detener()
        if self.atajo_callar_win is not None:
            self.atajo_callar_win.detener()
        self.root.destroy()


def mostrar_sin_parpadeo(root, carga, pasadas=6):
    """Show the main window only once it is fully drawn.

    customtkinter draws its widgets when the window is mapped, so a plain
    deiconify showed the controls appearing one by one. The window is mapped
    transparent while the loading screen stays on top, drawn, and then shown.
    """
    try:
        root.attributes("-alpha", 0.0)
        transparente = True
    except tk.TclError:
        transparente = False
    root.deiconify()
    for _ in range(pasadas):
        root.update_idletasks()
        root.update()
    if transparente:
        try:
            root.attributes("-alpha", 1.0)
        except tk.TclError:
            pass
    carga.cerrar()
    root.lift()
    root.focus_force()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    # Instancia única: si ya hay una abierta se le avisa y se sale
    orden_inicial = instancia.comando_de_args(argv)
    pendientes = queue.Queue()
    if orden_inicial != instancia.CMD_MOSTRAR:
        pendientes.put(orden_inicial)
    servidor, avisada = instancia.arrancar(argv, pendientes.put)
    if servidor is None:
        if not avisada:
            print("MultiVoice: ya hay una instancia abierta, pero no responde.",
                  file=sys.stderr)
        return
    idioma.set_idioma(load_config().get("language"))  # antes de todo widget
    root = ctk.CTk()
    # La ventana se construye oculta; mientras, la pantalla de carga muestra
    # el avance (antes se veía aparecer cada control).
    root.withdraw()
    carga = PantallaCarga(root)
    app = TTSApp(root, progreso=carga.paso)
    mostrar_sin_parpadeo(root, carga)
    app.iniciar_instancia(servidor, pendientes)
    root.mainloop()


if __name__ == "__main__":
    main()
