#!/usr/bin/env python3
# TTS engine: edge-tts, gTTS, robot (espeak-ng)
# Usage:
#   python3 tts_engine.py "text" [--engine edge|gtts|robot] [--voice ID]
#       [--rate N] [--pitch N] [--volume N] [--lang CODE]
#       [--robot-speed N] [--robot-pitch N] [--robot-metal N]
#       [--save FILE] [--no-play]
import argparse
import base64
import asyncio
import json
import time
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import edge_tts
from gtts import gTTS

import efectos
from idioma import t
import piper_local
import platform_utils
from virtualmic import MIC_SINK

ROBOT_VOICE = "🤖 Robot Sound"
SAMPLE_RATE = 48000

# Known Spanish voices from edge-tts (friendly name, id, gender)
# Reduced subset: main countries
SPANISH_VOICES = [
    ("Alvaro — Spain (M)", "es-ES-AlvaroNeural", "Male"),
    ("Elvira — Spain (F)", "es-ES-ElviraNeural", "Female"),
    ("Elena — Argentina (F)", "es-AR-ElenaNeural", "Female"),
    ("Tomas — Argentina (M)", "es-AR-TomasNeural", "Male"),
    ("Catalina — Chile (F)", "es-CL-CatalinaNeural", "Female"),
    ("Lorenzo — Chile (M)", "es-CL-LorenzoNeural", "Male"),
    ("Gonzalo — Colombia (M)", "es-CO-GonzaloNeural", "Male"),
    ("Salome — Colombia (F)", "es-CO-SalomeNeural", "Female"),
    ("Dalia — Mexico (F)", "es-MX-DaliaNeural", "Female"),
    ("Jorge — Mexico (M)", "es-MX-JorgeNeural", "Male"),
    ("Alex — Peru (M)", "es-PE-AlexNeural", "Male"),
    ("Camila — Peru (F)", "es-PE-CamilaNeural", "Female"),
    ("Paola — Venezuela (F)", "es-VE-PaolaNeural", "Female"),
    ("Sebastian — Venezuela (M)", "es-VE-SebastianNeural", "Male"),
]


def _run(cmd, **kw):
    kw.pop("capture_output", None)
    kw.pop("stderr", None)
    kw.pop("stdout", None)
    return subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, **kw)


def _resource_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _find_bin(name):
    """Find an executable bundled with the app (bin/) or fall back to PATH."""
    exe = name + ".exe" if sys.platform.startswith("win") else name
    base = _resource_dir()
    for cand in (os.path.join(base, "bin", exe), os.path.join(base, exe)):
        if os.path.exists(cand):
            try:
                os.chmod(cand, 0o755)
            except OSError:
                pass
            return cand
    return shutil.which(name) or name


def ffmpeg_bin():
    """Path to ffmpeg: bundled with the app, imageio-ffmpeg or the system."""
    path = _find_bin("ffmpeg")
    if path != "ffmpeg":
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def espeak_bin():
    """Path to espeak-ng: bundled with the app or the system."""
    return _find_bin("espeak-ng")


def _espeak_env():
    """Prepare the environment if the app bundles espeak-ng and its data."""
    base = _resource_dir()
    bin_dir = os.path.join(base, "bin")
    data_parent = None
    for parent in (bin_dir, base):
        if os.path.isdir(os.path.join(parent, "espeak-ng-data")):
            data_parent = parent
            break
    if not data_parent and not os.path.isdir(bin_dir):
        return None
    env = dict(os.environ)
    env["ESPEAK_DATA_PATH"] = data_parent or base
    ld = os.environ.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = bin_dir + (":" + ld if ld else "")
    dy = os.environ.get("DYLD_LIBRARY_PATH", "")
    env["DYLD_LIBRARY_PATH"] = bin_dir + (":" + dy if dy else "")
    return env


CACHE_SECONDS = 24 * 60 * 60


def _edge_voice(raw):
    """Convert the service metadata to the common voice representation."""
    voice_id = raw["ShortName"]
    locale = raw.get("Locale") or "-".join(voice_id.split("-")[:2])
    parts = locale.split("-")
    language, country = parts[0], parts[-1] if len(parts) > 1 else ""
    name = raw.get("FriendlyName") or voice_id.split("-")[-1].removesuffix("Neural")
    gender = raw.get("Gender", "Unknown")
    legacy = next((label for label, vid, _ in SPANISH_VOICES if vid == voice_id), None)
    return {"id": voice_id, "label": legacy or f"{name} — {locale} ({gender})",
            "name": name, "language": language, "country": country,
            "locale": locale, "gender": gender, "engine": "edge"}


def _fallback_voices():
    return [_edge_voice({"ShortName": vid, "Gender": gender})
            for _, vid, gender in SPANISH_VOICES]


def group_voices_by_language(voices):
    groups = {}
    for voice in voices:
        groups.setdefault(voice["language"], []).append(voice)
    return dict(sorted(groups.items()))


def _edge_voices(config_dir=None):
    path = os.path.join(config_dir or platform_utils.config_dir(), "edge_voices.json")
    cache = {}
    try:
        with open(path, encoding="utf-8") as f:
            cache = json.load(f)
        if not isinstance(cache, dict):
            cache = {}
    except (OSError, ValueError):
        pass
    raw = cache.get("voices", [])
    try:
        voices = [_edge_voice(v) for v in raw]
    except (TypeError, KeyError, AttributeError):
        voices = []
    now = time.time()
    try:
        age = now - float(cache.get("checked", 0))
    except (TypeError, ValueError):
        age = CACHE_SECONDS
    if 0 <= age < CACHE_SECONDS:
        return voices or _fallback_voices()
    try:
        async def fetch():
            return await asyncio.wait_for(edge_tts.list_voices(), timeout=10)
        fresh = asyncio.run(fetch())
        converted = [_edge_voice(v) for v in fresh]
        if converted:
            raw, voices = fresh, converted
    except Exception:
        pass
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # Atomic replacement keeps the previous catalogue if writing fails.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=os.path.dirname(path),
                                         delete=False) as f:
            temporary = f.name
            json.dump({"checked": now, "voices": raw if voices else []}, f)
        try:
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)
    except (OSError, TypeError, ValueError):
        pass
    return voices or _fallback_voices()


def find_voice(voices, value):
    """Resolve both legacy labels and saved service identifiers."""
    match = next((voice for voice in voices
                  if value in (voice["label"], voice["id"])), None)
    if match is None and any(v.get("engine") == "edge" for v in voices):
        match = next((v for v in _fallback_voices()
                      if value in (v["label"], v["id"])), None)
    return match


def _powershell_command(script):
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]


def _ps_value(value):
    encoded = base64.b64encode(str(value).encode("utf-8")).decode("ascii")
    return f"[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}'))"


def windows_synth_command(text, voice, out_path, rate=0, volume=0):
    script = ("$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech; "
              "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"try {{ $s.SelectVoice({_ps_value(voice)}); "
              f"$s.Rate = {max(-10, min(10, round(int(rate) / 10)))}; "
              f"$s.Volume = {max(0, min(100, 100 + int(volume)))}; "
              f"$s.SetOutputToWaveFile({_ps_value(out_path)}); "
              f"$s.Speak({_ps_value(text)}); }} finally {{ $s.Dispose() }}")
    return _powershell_command(script)


def _windows_voices():
    if not sys.platform.startswith("win"):
        return []
    script = ("$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech; "
              "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "try { @($s.GetInstalledVoices() | Where-Object { $_.Enabled } | "
              "ForEach-Object { @{ Name=$_.VoiceInfo.Name; "
              "Culture=$_.VoiceInfo.Culture.Name; Gender=$_.VoiceInfo.Gender.ToString() } }) "
              "| ConvertTo-Json -Compress } finally { $s.Dispose() }")
    try:
        result = _run(_powershell_command(script), timeout=20)
        if result.returncode:
            return []
        data = json.loads(result.stdout.lstrip("\ufeff"))
        if isinstance(data, dict):
            data = [data]
        return [{"id": v["Name"], "label": f"{v['Name']} — {v['Culture']}",
                 "language": v["Culture"].split("-")[0], "locale": v["Culture"],
                 "gender": v["Gender"], "engine": "windows"} for v in data]
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return []


def _espeak_voices():
    original = {"label": ROBOT_VOICE, "id": ROBOT_VOICE, "gender": "Robot", "engine": "robot"}
    try:
        voices = _run([espeak_bin(), "--voices"], env=_espeak_env(), timeout=20)
        variants = _run([espeak_bin(), "--voices=variant"], env=_espeak_env(), timeout=20)
        if voices.returncode or variants.returncode:
            return [original]
        def rows(output):
            return [parts for line in output.splitlines()[1:]
                    if len(parts := line.split()) >= 5]
        bases = [row for row in rows(voices.stdout) if row[1] != "variant"]
        variants = [(row[4].removeprefix("!v/"), row[3]) for row in rows(variants.stdout)
                    if row[4].startswith("!v/")]
        result = [original]
        for row in bases:
            language, name, voice_id = row[1], row[3], row[4]
            for suffix, variant in [("", "")] + variants:
                identifier = voice_id + ("+" + suffix if suffix else "")
                result.append({"id": identifier, "label": f"{name} ({language})" +
                               (f" — {variant}" if variant else ""),
                               "language": language, "gender": row[2], "engine": "robot"})
        return result
    except (OSError, subprocess.TimeoutExpired):
        return [original]


def windows_synth(text, voice, rate, volume, out_path):
    if not sys.platform.startswith("win"):
        raise RuntimeError("Windows voices are only available on Windows")
    raw = out_path + ".raw.wav"
    try:
        result = _run(windows_synth_command(text, voice, raw, rate, volume), timeout=120)
        if result.returncode:
            raise RuntimeError(result.stderr or "Windows speech synthesis failed")
        return _final_audio(raw, out_path)
    finally:
        if os.path.exists(raw):
            os.remove(raw)


def list_voices(engine="edge", config_dir=None):
    """Return the list of available voices for the given engine."""
    if engine == "edge":
        voices = _edge_voices(config_dir)
        return [v for group in group_voices_by_language(voices).values() for v in group]
    elif engine == "gtts":
        # gTTS uses language codes, not specific voices
        return [
            {"label": "🌐 Google TTS — Spanish (es)", "id": "es", "gender": "—", "engine": "gtts"},
            {"label": "🌐 Google TTS — Spanish Mexico (es-mx)", "id": "es-mx", "gender": "—", "engine": "gtts"},
            {"label": "🌐 Google TTS — Spanish Spain (es-es)", "id": "es-es", "gender": "—", "engine": "gtts"},
            {"label": "🌐 Google TTS — English US (en)", "id": "en", "gender": "—", "engine": "gtts"},
            {"label": "🌐 Google TTS — English UK (en-uk)", "id": "en-uk", "gender": "—", "engine": "gtts"},
        ]
    elif engine == "robot":
        return _espeak_voices()
    elif engine == "windows":
        return _windows_voices()
    elif engine == "piper":
        return [dict(v, offline=True, language=v["id"].split("_")[0].lower())
                for v in piper_local.installed_voices()]
    return []


def _mp3_to_final(synth_mp3, out_path):
    """Run `synth_mp3(path)` and deliver the result as MP3 or WAV.

    A .mp3 out_path is left as is; anything else is converted to a 48 kHz
    stereo WAV next to out_path. Returns the final path.
    """
    if os.path.splitext(out_path)[1].lower() == ".mp3":
        synth_mp3(out_path)
        return out_path
    tmp_mp3 = out_path + ".mp3"
    try:
        synth_mp3(tmp_mp3)
        wav = os.path.splitext(out_path)[0] + ".wav"
        return _final_audio(tmp_mp3, wav)
    finally:
        if os.path.exists(tmp_mp3):
            os.remove(tmp_mp3)


def _final_audio(source, out_path, normalize=False):
    filters = ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"] if normalize else []
    result = _run([ffmpeg_bin(), "-y", "-i", source, *filters,
                   "-ar", str(SAMPLE_RATE), "-ac", "2", out_path], timeout=120)
    if result.returncode:
        raise RuntimeError(result.stderr or t("Audio conversion failed"))
    return out_path


def piper_config_compatible(config_path, tmp):
    """Config the bundled Piper (2023.11.14-2) can load, or None if it already can.

    Voices trained with Piper 1.5 map diphthongs such as "aɪ" to their own
    phoneme; the old runtime only accepts one codepoint per phoneme and aborts
    ("Phonemes must be one codepoint"). Without those entries it speaks each
    sound of the diphthong separately, which still sounds right.
    """
    try:
        with open(config_path, encoding="utf-8") as f:
            config = json.load(f)
        mapa = config["phoneme_id_map"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(mapa, dict) or all(len(k) == 1 for k in mapa):
        return None
    config["phoneme_id_map"] = {k: v for k, v in mapa.items() if len(k) == 1}
    path = os.path.join(tmp, "voice.onnx.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False)
    return path


def piper_synth(text, voice, out_path):
    model = Path(voice)
    if not model.is_absolute():
        model = piper_local.model_path(voice)
    if not piper_local.is_model(model):
        raise FileNotFoundError(t("The downloaded Piper model or its .onnx.json file is missing."))
    binary = piper_local.executable()
    if not binary:
        raise FileNotFoundError(t("Piper executable not found. Install Piper and add it to PATH."))

    env = os.environ.copy()
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
    with tempfile.TemporaryDirectory(prefix="multivoice-piper-") as tmp:
        raw = os.path.join(tmp, "speech.wav")
        # Older Piper releases consume one input line at a time.
        sentence = text.replace("\r", " ").replace("\n", " ") + "\n"
        command = [binary, "-m", str(model.resolve()), "-f", raw]
        compatible = piper_config_compatible(str(model.resolve()) + ".json", tmp)
        if compatible:
            command += ["-c", compatible]
        result = _run(
            command,
            input=sentence, encoding="utf-8", errors="replace", timeout=120, env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if platform_utils.IS_WIN else 0)
        if result.returncode:
            raise RuntimeError(result.stderr or t("Piper synthesis failed"))
        return _final_audio(raw, out_path)


def edge_synth(text, voice, rate, pitch, volume, out_path):
    """Synthesize with edge-tts. Returns the path to the final file."""
    async def _gen(path):
        com = edge_tts.Communicate(
            text,
            voice=voice,
            rate=f"{rate:+d}%",
            pitch=f"{pitch:+d}Hz",
            volume=f"{volume:+d}%",
            receive_timeout=30,
        )
        await com.save(path)

    return _mp3_to_final(lambda p: asyncio.run(_gen(p)), out_path)


def gtts_synth(text, lang, slow, out_path):
    """Synthesize with gTTS (Google TTS). Returns the path to the final file."""
    lang, domain = {"en-uk": ("en", "co.uk"), "es-mx": ("es", "com.mx"),
                    "es-es": ("es", "es")}.get(lang, (lang, "com"))
    return _mp3_to_final(
        lambda p: gTTS(text=text, lang=lang, tld=domain, slow=slow, timeout=(10, 30)).save(p), out_path)


def robot_synth(text, speed, pitch, volume, metal, out_path, voice=ROBOT_VOICE,
                *, apply_metal=True):
    """Synthesize with espeak-ng + ffmpeg effects (metallic robot voice)."""
    ext = os.path.splitext(out_path)[1].lower()
    final = out_path if ext == ".wav" else out_path + ".wav"
    raw = final + ".raw.wav"
    speed = max(40, min(450, int(speed)))
    pitch = max(1, min(99, int(pitch)))
    metal = max(0.0, min(1.0, float(metal)))

    _run([espeak_bin(), "-v", "es+m1" if voice == ROBOT_VOICE else voice, "-p", str(pitch), "-s", str(speed),
          "-a", "150", "-g", "12", "-w", raw, "--", text],
         env=_espeak_env())
    if not apply_metal:
        return raw

    af = efectos.metal(metal * 100) + f",volume={volume:+d}dB"
    _run([ffmpeg_bin(), "-y", "-i", raw, "-af", af,
          "-ar", str(SAMPLE_RATE), "-ac", "2", out_path])
    if os.path.exists(raw):
        os.remove(raw)
    return out_path


def get_default_sink():
    r = _run(["pactl", "get-default-sink"])
    return (r.stdout or "").strip() if r.returncode == 0 else ""


def _linux_player(target, wav_path=None):
    """Play a WAV file or read the continuous player's raw PCM from stdin."""
    if shutil.which("paplay"):
        command = ["paplay", "--device=" + target]
        if wav_path is None:
            command += ["--raw", "--format=s16le", "--rate=48000", "--channels=2"]
            return command
    else:
        command = ["pw-play", "--target=" + target]
        if wav_path is None:
            return command + ["--raw", "--format=s16", "--rate=48000", "--channels=2", "-"]
    return command + [os.fspath(wav_path)]


# Virtual cable names per system (substring, case-insensitive)
VIRTUAL_DEVICE_HINTS = {
    "win32": ["cable input", "vb-audio", "voicemeeter"],
}


def find_virtual_output():
    """Find a virtual output device (VB-CABLE, Voicemeeter...).

    Returns (index, name) or None. Windows only; on Linux the virtual
    mic is managed with pactl/PipeWire.
    """
    if sys.platform.startswith("linux"):
        return None
    try:
        import sounddevice as sd
    except Exception:
        return None
    hints = VIRTUAL_DEVICE_HINTS.get("win32", [])
    try:
        devices = sd.query_devices()
    except Exception:
        return None
    for idx, dev in enumerate(devices):
        if dev.get("max_output_channels", 0) <= 0:
            continue
        name = str(dev.get("name", ""))
        if any(h in name.lower() for h in hints):
            return idx, name
    return None


def find_vb_cable(refresh=False):
    """Find the VB-CABLE playback endpoint, optionally refreshing PortAudio."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import sounddevice as sd
        if refresh:
            # PortAudio snapshots devices at initialization; rebuild that snapshot
            # so a cable installed while MultiVoice is open can be found.
            sd._terminate()
            sd._initialize()
        devices = sd.query_devices()
        for index, device in enumerate(devices):
            name = str(device.get("name", ""))
            if device.get("max_output_channels", 0) > 0 and "cable input" in name.lower():
                return index, name
    except Exception:
        return None
    return None


class _SdPlayer:
    """sounddevice player with the same interface as subprocess.Popen."""

    def __init__(self, wav_path, device):
        self._stop = threading.Event()
        self._done = threading.Event()
        self._returncode = 0
        self.device = device
        self.thread = threading.Thread(target=self._run, args=(wav_path,),
                                       daemon=True)
        self.thread.start()

    def _run(self, wav_path):
        try:
            import sounddevice as sd
            import wave
            with wave.open(wav_path, "rb") as w:
                rate = w.getframerate()
                channels = w.getnchannels()
                width = w.getsampwidth()
                dtype = {1: "int8", 2: "int16", 4: "int32"}.get(width, "int16")
                with sd.RawOutputStream(samplerate=rate, channels=channels,
                                        dtype=dtype,
                                        device=self.device) as stream:
                    while not self._stop.is_set():
                        data = w.readframes(rate // 4)  # ~0.25 s
                        if not data:
                            break
                        stream.write(data)
        except Exception as exc:
            self._returncode = 1
            print(t("MultiVoice: playback error ({error})", error=exc),
                  file=sys.stderr)
        finally:
            self._done.set()

    def poll(self):
        return self._returncode if self._done.is_set() else None

    def terminate(self):
        self._stop.set()
        self._done.wait(2)


def plan_salidas(linux, hay_virtual, escuchar):
    """Salidas de audio donde suena un archivo: "virtual" y/o "normal".

    Siempre suena por el micrófono virtual si existe; por la salida normal
    solo si el usuario activó «Escucharme» o si no hay micrófono virtual (así
    no queda mudo, y nunca se duplica el audio por la misma salida)."""
    salidas = []
    if hay_virtual:
        salidas.append("virtual")
    if escuchar or not hay_virtual:
        salidas.append("normal")
    return salidas


def play_wav(wav_path, escuchar=True, hay_virtual=True, local_only=False):
    """Play the audio.

    Linux: to the virtual microphone (if it exists) and, if `escuchar`, to
    the speakers, through PulseAudio or PipeWire. Windows: to the virtual cable (if installed)
    and, if `escuchar`, to the speakers, with sounddevice.
    """
    if sys.platform.startswith("linux"):
        procs = []
        for salida in (["normal"] if local_only else plan_salidas(True, hay_virtual, escuchar)):
            if salida == "virtual":
                target = MIC_SINK
            else:
                target = get_default_sink()
                if not target:
                    continue
            procs.append(subprocess.Popen(
                _linux_player(target, wav_path),
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        return procs

    players = []
    virtual = None if local_only else find_virtual_output()
    for salida in plan_salidas(False, virtual is not None, escuchar):
        players.append(_SdPlayer(wav_path, virtual[0] if salida == "virtual"
                                 else None))
    return players


def synthesize(text, engine, args, out_path):
    effect_list = efectos.normalizar(getattr(args, "efectos", []))
    chain = efectos.cadena(effect_list)
    normalize = getattr(args, "normalize", True)
    if chain:
        with tempfile.TemporaryDirectory(prefix="multivoice-effects-") as tmp:
            replaces_metal = engine == "robot" and any(e["id"] == "robot" for e in effect_list)
            source = os.path.join(tmp, "speech.wav")
            destination = out_path
            filters = chain
            if replaces_metal:
                raw = _synthesize_raw(text, engine, args, source, apply_metal=False)
                filters += f",volume={int(args.volume):+d}dB"
                if normalize:
                    # Preserve the legacy 48 kHz stereo conversion before loudnorm.
                    destination = source
            else:
                raw = _synthesize_raw(text, engine, args, source)
                if normalize:
                    filters += ",loudnorm=I=-16:TP=-1.5:LRA=11"
            result = _run([ffmpeg_bin(), "-y", "-i", raw, "-af", filters,
                           "-ar", str(SAMPLE_RATE), "-ac", "2", destination], timeout=120)
            if result.returncode:
                raise RuntimeError(result.stderr or t("Audio conversion failed"))
            if replaces_metal and normalize:
                return _final_audio(destination, out_path, normalize=True)
            return out_path
    if not normalize:
        return _synthesize_raw(text, engine, args, out_path)
    with tempfile.TemporaryDirectory(prefix="multivoice-normalize-") as tmp:
        raw = _synthesize_raw(text, engine, args, os.path.join(tmp, "speech.wav"))
        return _final_audio(raw, out_path, normalize=True)


def _synthesize_raw(text, engine, args, out_path, *, apply_metal=True):
    if engine == "robot":
        return robot_synth(text, args.robot_speed, args.robot_pitch,
                           args.volume, args.robot_metal, out_path, getattr(args, "voice", ROBOT_VOICE),
                           apply_metal=apply_metal)
    elif engine == "windows":
        return windows_synth(text, args.voice, args.rate, args.volume, out_path)
    elif engine == "piper":
        return piper_synth(text, args.voice, out_path)
    elif engine == "gtts":
        return gtts_synth(text, args.lang, args.slow, out_path)
    return edge_synth(text, args.voice, args.rate, args.pitch, args.volume,
                      out_path)


def main():
    ap = argparse.ArgumentParser(description="MultiVoice speech engine")
    ap.add_argument("text", help="Text to speak")
    ap.add_argument("--engine", choices=["edge", "gtts", "robot", "windows"], default="edge")
    ap.add_argument("--voice", default="es-MX-JorgeNeural")
    ap.add_argument("--lang", default="es", help="Language code for gTTS (es, en, etc.)")
    ap.add_argument("--slow", action="store_true", help="Slow speech for gTTS")
    ap.add_argument("--rate", type=int, default=0)
    ap.add_argument("--pitch", type=int, default=0)
    ap.add_argument("--volume", type=int, default=0)
    ap.add_argument("--robot-speed", type=int, default=110)
    ap.add_argument("--robot-pitch", type=int, default=15)
    ap.add_argument("--robot-metal", type=float, default=0.7)
    ap.add_argument("--save", default=None, help="Save to a file and exit")
    ap.add_argument("--no-play", action="store_true", help="Do not play")
    args = ap.parse_args()
    if args.engine == "robot" and args.voice == "es-MX-JorgeNeural":
        args.voice = ROBOT_VOICE

    if args.save:
        synthesize(args.text, args.engine, args, args.save)
        return
    tmp_dir = tempfile.mkdtemp(prefix="multivoice_")
    try:
        wav = synthesize(args.text, args.engine, args,
                         os.path.join(tmp_dir, "speech.wav"))
        if not args.no_play:
            for p in play_wav(wav):
                p.wait()
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()


class ContinuousPlayer:
    """Keep outputs open while successive 48 kHz stereo WAVs arrive."""
    def __init__(self, escuchar, hay_virtual, local_only=False):
        self.outputs = []
        self.closed = False
        if sys.platform.startswith('linux'):
            for output in (['normal'] if local_only else plan_salidas(True, hay_virtual, escuchar)):
                target = MIC_SINK if output == 'virtual' else get_default_sink()
                if target:
                    self.outputs.append(subprocess.Popen(
                        _linux_player(target), stdin=subprocess.PIPE,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        else:
            import sounddevice as sd
            virtual = None if local_only else find_virtual_output()
            for output in plan_salidas(False, virtual is not None, escuchar):
                stream = sd.RawOutputStream(samplerate=48000, channels=2, dtype='int16',
                                            device=virtual[0] if output == 'virtual' else None)
                stream.start()
                self.outputs.append(stream)

    def write(self, path):
        import wave
        with wave.open(path, 'rb') as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (48000, 2, 2):
                raise ValueError('Unexpected audio format')
            while not self.closed:
                data = wav.readframes(4096)
                if not data:
                    break
                for output in self.outputs:
                    if sys.platform.startswith('linux'):
                        output.stdin.write(data)
                    else:
                        output.write(data)

    def terminate(self):
        self.closed = True
        for output in self.outputs:
            if sys.platform.startswith('linux'):
                output.terminate()
            else:
                output.abort()

    def close(self):
        for output in self.outputs:
            if sys.platform.startswith('linux'):
                try:
                    output.stdin.close()
                    output.wait()
                except (BrokenPipeError, OSError):
                    pass
            else:
                output.stop()
                output.close()
