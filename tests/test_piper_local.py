import hashlib
import io
import json
import os
import sys
import tarfile
import threading
import wave
import zipfile
from types import SimpleNamespace

import pytest

import piper_local as piper
import tts_engine

VOICE = "en_US-amy-low"
MODEL = f"en/en_US/amy/low/{VOICE}.onnx"


class Response(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("voice_id", [VOICE, "pt_PT-tugão-medium"])
def test_catalogue_cache(tmp_path, monkeypatch, voice_id):
    model = f"voices/{voice_id}.onnx"
    data = {voice_id: {"language": {"name_english": "English", "code": "en_US"},
                       "quality": "low", "files": {model: {"size_bytes": 42},
                                                   model + ".json": {"size_bytes": 2}}}}
    seen = []

    def catalogue(url, timeout):
        seen.append(url)
        return Response(json.dumps(data).encode())

    monkeypatch.setattr(piper, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(piper.urllib.request, "urlopen", catalogue)
    voices = piper.load_catalogue()
    assert voices == piper.load_catalogue()
    assert seen == [piper.CATALOGUE]
    assert voices[0]["size"] == 44
    assert voices[0]["language"] == "English"
    assert voices[0]["locale"] == "en_US"
    assert voices[0]["quality"] == "low"
    assert voices[0]["model"] == model
    assert piper.model_path(voice_id).name == voice_id + ".onnx"


def test_download_sha_and_cancel(tmp_path):
    data = b"model"
    target = tmp_path / "model"
    progress = []
    piper.download("url", target, sha(data),
                   progress=lambda *args: progress.append(args),
                   opener=lambda *a, **k: Response(data))
    assert target.read_bytes() == data and progress == [(5, 5)]
    with pytest.raises(ValueError, match="SHA-256"):
        piper.download("url", target, "0" * 64, opener=lambda *a, **k: Response(b"bad"))
    assert target.read_bytes() == data
    cancel = threading.Event()
    with pytest.raises(piper.Cancelled):
        piper.download("url", target, sha(data), cancel,
                       progress=lambda *_: cancel.set(), opener=lambda *a, **k: Response(data))
    assert target.read_bytes() == data
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("result", ["ok", "wrong-model", "wrong-config", "cancel"])
def test_install_voice_as_a_pair(tmp_path, monkeypatch, result):
    assets = tmp_path / "assets"
    assets.mkdir()
    config_hash = "0" * 64 if result == "wrong-config" else sha(b"{}")
    (assets / "piper-config-sha256.json").write_text(json.dumps({VOICE: config_hash}))
    import piper_checksums
    monkeypatch.setattr(piper_checksums, "CONFIG_SHA256", {VOICE: config_hash})
    root = tmp_path / "data"
    voice = {"id": VOICE, "model": MODEL, "size": 7, "language": "English", "quality": "low"}
    model_hash = "0" * 64 if result == "wrong-model" else sha(b"model")
    cancel = threading.Event()
    sizes = []

    def opener(url, timeout):
        if "/api/models/" in url:
            assert url.endswith("/en/en_US/amy/low")
            return Response(json.dumps([{"path": MODEL, "lfs": {"oid": model_hash}}]).encode())
        if url == piper.BASE + MODEL:
            return Response(b"model")
        assert url == piper.BASE + MODEL + ".json"
        return Response(b"{}")

    def progress(count, total):
        sizes.append((count, total))
        if result == "cancel" and count == total:
            cancel.set()

    if result != "ok":
        exception = piper.Cancelled if result == "cancel" else ValueError
        with pytest.raises(exception):
            piper.install_voice(voice, root=root, opener=opener, cancel=cancel, progress=progress)
        assert list((root / "voices").iterdir()) == []
        assert piper.installed_voices(root) == []
        return

    piper.install_voice(voice, root=root, opener=opener, cancel=cancel, progress=progress)
    assert sizes == [(5, 7), (7, 7)]
    model = piper.model_path(VOICE, root)
    assert model.read_bytes() == b"model"
    assert model.with_suffix(".onnx.json").read_bytes() == b"{}"
    assert [(v["id"], v["size"]) for v in piper.installed_voices(root)] == [(VOICE, 7)]
    monkeypatch.setattr(piper, "data_dir", lambda: root)
    assert any(v["id"] == VOICE for v in tts_engine.list_voices("piper"))
    piper.delete_voice(VOICE, root)
    assert piper.installed_voices(root) == []
    assert not tts_engine.list_voices("piper")
    assert not model.exists()


@pytest.mark.parametrize(("system", "machine", "filename"), [
    ("linux", "x86_64", "piper_linux_x86_64.tar.gz"),
    ("linux", "arm64", "piper_linux_aarch64.tar.gz"),
    ("win32", "x86_64", "piper_windows_amd64.zip"),
])
def test_install_runtime(tmp_path, monkeypatch, system, machine, filename):
    assert piper.runtime_asset(system, machine)[0] == filename
    assert piper.runtime_asset("darwin", machine) is None
    win = system == "win32"
    archive = io.BytesIO()
    if win:
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("piper/piper.exe", b"fake")
            bundle.writestr("piper/voices.dat", b"bundle")
    else:
        with tarfile.open(fileobj=archive, mode="w:gz") as bundle:
            for path, contents in (("piper/piper", b"fake"), ("piper/voices.dat", b"bundle")):
                member = tarfile.TarInfo(path)
                member.size = len(contents)
                member.mode = 0o755
                bundle.addfile(member, io.BytesIO(contents))
    data = archive.getvalue()
    monkeypatch.setattr(piper.platform_utils, "IS_WIN", win)
    monkeypatch.setattr(piper, "runtime_asset", lambda: (filename, sha(data)))

    def opener(url, timeout):
        assert url == piper.RELEASE + filename
        return Response(data)

    binary = piper.install_runtime(root=tmp_path, opener=opener)
    assert binary == piper.runtime_path(tmp_path)
    assert binary.read_bytes() == b"fake"
    assert (binary.parent / "voices.dat").read_bytes() == b"bundle"
    if not win and os.name != "nt":
        assert os.access(binary, os.X_OK)
    assert piper.install_runtime(root=tmp_path, opener=None) == binary


@pytest.mark.skipif(os.name == "nt", reason="POSIX fake executable")
def test_fake_piper_synthesis(tmp_path, monkeypatch):
    monkeypatch.setattr(piper, "data_dir", lambda: tmp_path)
    model = piper.model_path(VOICE)
    model.parent.mkdir(parents=True)
    model.write_bytes(b"model")
    model.with_suffix(".onnx.json").write_text("{}")
    binary = piper.runtime_path()
    binary.parent.mkdir(parents=True)
    binary.write_text(f"#!{sys.executable}\n" + r'''
import sys
import wave
from pathlib import Path
assert sys.stdin.buffer.read().decode("utf-8") == "Hola, María segunda línea\n"
assert Path(sys.argv[sys.argv.index("-m") + 1]).read_bytes() == b"model"
with wave.open(sys.argv[sys.argv.index("-f") + 1], "wb") as audio:
    audio.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
    audio.writeframes(b"\0" * 4410)
''', encoding="utf-8")
    binary.chmod(0o755)
    out = str(tmp_path / "final.wav")
    args = SimpleNamespace(voice=VOICE)
    assert tts_engine.synthesize("Hola, María\nsegunda línea", "piper", args, out) == out
    with wave.open(out) as audio:
        assert audio.getframerate() == 48000
        assert audio.getnchannels() == 2
        assert audio.getnframes() > 0
