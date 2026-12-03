import base64
import json
from types import SimpleNamespace

import tts_engine as engine


def test_windows_command_encodes_values_safely():
    command = engine.windows_synth_command("hello '; exit", "Voice's name", "C:/a b.wav", 20, -20)
    assert command[:4] == ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand"]
    script = base64.b64decode(command[4]).decode("utf-16le")
    assert "System.Speech" in script and "SetOutputToWaveFile" in script
    assert "SelectVoice" in script and ".Speak(" in script
    assert "hello '; exit" not in script
    assert base64.b64encode(b"hello '; exit").decode() in script


def test_windows_catalog_and_synthesis(monkeypatch, tmp_path):
    monkeypatch.setattr(engine.sys, "platform", "win32")
    calls = []
    def run(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps([
            {"Name": "Test", "Culture": "en-US", "Gender": "Female"}]))
    monkeypatch.setattr(engine, "_run", run)
    monkeypatch.setattr(engine, "ffmpeg_bin", lambda: "ffmpeg")
    assert engine.list_voices("windows")[0]["id"] == "Test"
    target = str(tmp_path / "out.wav")
    assert engine.windows_synth("hi", "Test", 0, 0, target) == target
    assert calls[-1][0] == "ffmpeg" and calls[-1][-1] == target


def test_no_windows_catalog_on_linux(monkeypatch):
    monkeypatch.setattr(engine.sys, "platform", "linux")
    monkeypatch.setattr(engine, "_run", lambda *a, **kw: (_ for _ in ()).throw(AssertionError()))
    assert engine.list_voices("windows") == []


def test_espeak_catalog_and_variant_selection(monkeypatch, tmp_path):
    calls = []
    def run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[-1] == "--voices":
            output = "Pty Language Gender VoiceName File\n 5 en --/M English gmw/en\n 5 es --/M Spanish roa/es\n"
        elif cmd[-1] == "--voices=variant":
            output = ("Pty Language Gender VoiceName File\n 5 variant --/M whisper !v/whisper\n"
                      " 5 variant --/M croak !v/croak\n")
        else:
            output = ""
        return SimpleNamespace(returncode=0, stdout=output, stderr="")
    monkeypatch.setattr(engine, "_run", run)
    voices = engine.list_voices("robot")
    assert voices[0]["id"] == engine.ROBOT_VOICE
    assert {"gmw/en+whisper", "roa/es+croak"} <= {v["id"] for v in voices}
    engine.robot_synth("hi", 120, 30, 0, .5, str(tmp_path / "a.wav"), "roa/es+croak")
    assert calls[-2][calls[-2].index("-v") + 1] == "roa/es+croak"
