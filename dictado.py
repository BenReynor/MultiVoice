"""Speak with the chosen voice: microphone → offline speech recognition → TTS.

Vosk recognises each spoken phrase on this computer (no internet once the
model is installed) and hands the text to a callback, which reads it with the
active profile's voice. Nothing here touches the interface.
"""
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import zipfile
from pathlib import Path

import piper_local
import virtualmic

URL = "https://alphacephei.com/vosk/models/"
RATE = 16000
CHUNK = 4000  # 0.125 s of 16-bit mono audio

# Small models (~40 MB): fast enough on any CPU and light on memory.
MODELOS = {
    "es": ("vosk-model-small-es-0.42", 39817833,
           "09b239888f633ef2f0b4e09736e3d9936acfd810bc65d53fad45261762c6511f"),
    "en": ("vosk-model-small-en-us-0.15", 41205931,
           "30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498"),
    "pt": ("vosk-model-small-pt-0.3", 32453112,
           "6e1ce909032e1afa7a88e68a3d628ecafff302bdf195befab308826c395e93b7"),
    "fr": ("vosk-model-small-fr-0.22", 42233323,
           "cabf6180e177eb9b3a9a9d43a437bd5e549f3a7d09525e5d69a3fed787be12ad"),
}


def disponible():
    """True when the Vosk package can be imported."""
    try:
        import vosk  # noqa: F401
    except ImportError:
        return False
    return True


def data_dir():
    return piper_local.data_dir().parent / "vosk"


def idioma_modelo(language):
    """Model language for a voice language code, or '' if there is none."""
    base = (language or "").split("-")[0].split("_")[0].lower()
    return base if base in MODELOS else ""


def model_path(language, root=None):
    """Installed model folder for this language, or None."""
    language = idioma_modelo(language)
    if not language:
        return None
    path = Path(root or data_dir()) / MODELOS[language][0]
    return path if (path / "am").is_dir() and (path / "conf").is_dir() else None


def _extract(archive, name, destination):
    """Extract only the model folder, refusing paths that escape it."""
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.namelist():
            parts = Path(member).parts
            if (not parts or parts[0] != name or Path(member).is_absolute()
                    or ".." in parts):
                raise ValueError(f"Unexpected file in the model archive: {member}")
        bundle.extractall(destination)


def install_model(language, *, cancel=None, progress=None, root=None, opener=None):
    """Download, verify and unpack the model; a failure leaves nothing half-installed."""
    language = idioma_modelo(language)
    if not language:
        raise ValueError("No speech recognition model for this language")
    name, _size, sha256 = MODELOS[language]
    root = Path(root or data_dir())
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, prefix=".install-") as tmp:
        archive = Path(tmp) / f"{name}.zip"
        piper_local.download(URL + name + ".zip", archive, sha256, cancel=cancel,
                             progress=progress, opener=opener)
        unpacked = Path(tmp) / "unpacked"
        _extract(archive, name, unpacked)
        target = root / name
        if target.exists():
            shutil.rmtree(target)
        os.replace(unpacked / name, target)
    return target


def comando(source, executable="ffmpeg"):
    """Capture the real microphone as 16 kHz mono PCM on stdout."""
    if not source or source == virtualmic.MIC_SOURCE or source.endswith(".monitor"):
        raise ValueError("Invalid microphone")
    return [executable, "-hide_banner", "-loglevel", "error", "-nostdin",
            "-fflags", "nobuffer", "-f", "pulse", "-fragment_size", "1024",
            "-i", source, "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]


def texto_final(result):
    """Text of a Vosk final result (JSON string), stripped."""
    import json
    try:
        return str(json.loads(result or "{}").get("text", "")).strip()
    except ValueError:
        return ""


class Dictado:
    """Run recognition in a thread; recognised phrases arrive in `self.frases`."""

    def __init__(self):
        self.process = None
        self.thread = None
        self.frases = queue.Queue()
        self._stop = threading.Event()

    def start(self, source, model_dir, paused=lambda: False, recognizer=None):
        self.stop()
        if recognizer is None:
            import vosk
            vosk.SetLogLevel(-1)
            recognizer = vosk.KaldiRecognizer(vosk.Model(str(model_dir)), RATE)
        self._stop = threading.Event()
        self.process = subprocess.Popen(comando(source), stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.thread = threading.Thread(target=self._run, daemon=True,
                                       args=(self.process, recognizer, paused, self._stop))
        self.thread.start()

    def _run(self, process, recognizer, paused, stop):
        was_paused = False
        while not stop.is_set():
            data = process.stdout.read(CHUNK)
            if not data:
                break
            # While MultiVoice speaks, the microphone may hear the speakers:
            # drop that audio so the voice never repeats itself.
            if paused():
                if not was_paused:
                    recognizer.Reset()
                was_paused = True
                continue
            was_paused = False
            if recognizer.AcceptWaveform(data):
                text = texto_final(recognizer.Result())
                if text:
                    self.frases.put(text)
        if not stop.is_set():
            text = texto_final(recognizer.FinalResult())
            if text:
                self.frases.put(text)

    def stop(self):
        process, self.process = self.process, None
        self._stop.set()
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        thread, self.thread = self.thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
