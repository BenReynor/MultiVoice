import json

import frases
import perfiles
import tts_engine as engine


VOICES = [
    {"ShortName": "en-US-JennyNeural", "Locale": "en-US", "Gender": "Female", "FriendlyName": "Jenny"},
    {"ShortName": "ja-JP-NanamiNeural", "Locale": "ja-JP", "Gender": "Female", "FriendlyName": "Nanami"},
    {"ShortName": "es-MX-JorgeNeural", "Locale": "es-MX", "Gender": "Male", "FriendlyName": "Jorge"},
]


def test_catalogue_grouping_and_legacy_profile(monkeypatch, tmp_path):
    async def fetch():
        return VOICES

    monkeypatch.setattr(engine.edge_tts, "list_voices", fetch)
    monkeypatch.setattr(engine.platform_utils, "config_dir", lambda: str(tmp_path))
    voices = engine.list_voices()
    assert list(engine.group_voices_by_language(voices)) == ["en", "es", "ja"]
    assert (voices[0]["name"], voices[0]["country"], voices[0]["gender"]) == ("Jenny", "US", "Female")
    old = engine.find_voice(voices, "Jorge — Mexico (M)")
    assert old["id"] == "es-MX-JorgeNeural"
    profile = perfiles.normalizar({"engine": "edge", "voice": old["id"]})
    assert frases.job_desde_perfil("hi", profile)["opts"]["voice"] == old["id"]


def test_cache_fresh_expired_and_offline(monkeypatch, tmp_path):
    calls = []
    async def fetch():
        calls.append(1)
        return VOICES

    monkeypatch.setattr(engine.edge_tts, "list_voices", fetch)
    monkeypatch.setattr(engine.time, "time", lambda: 1000000)
    assert len(engine.list_voices("edge", str(tmp_path))) == 3
    assert len(engine.list_voices("edge", str(tmp_path))) == 3
    assert len(calls) == 1
    monkeypatch.setattr(engine.time, "time", lambda: 1000000 + engine.CACHE_SECONDS)
    async def offline():
        calls.append(1)
        raise OSError("offline")
    monkeypatch.setattr(engine.edge_tts, "list_voices", offline)
    assert len(engine.list_voices("edge", str(tmp_path))) == 3
    assert len(engine.list_voices("edge", str(tmp_path))) == 3
    assert len(calls) == 2
    assert len(json.loads((tmp_path / "edge_voices.json").read_text())["voices"]) == 3


def test_offline_without_cache_uses_legacy(monkeypatch, tmp_path):
    async def offline():
        raise OSError("offline")
    monkeypatch.setattr(engine.edge_tts, "list_voices", offline)
    voices = engine.list_voices("edge", str(tmp_path))
    assert len(voices) == 14
    assert engine.find_voice(voices, "Alvaro — Spain (M)")["id"] == "es-ES-AlvaroNeural"


def test_expired_cache_refreshes(monkeypatch, tmp_path):
    now = [2000000]
    monkeypatch.setattr(engine.time, "time", lambda: now[0])
    async def first():
        return VOICES[:1]
    monkeypatch.setattr(engine.edge_tts, "list_voices", first)
    assert len(engine.list_voices("edge", str(tmp_path))) == 1
    now[0] += engine.CACHE_SECONDS
    async def refreshed():
        return VOICES
    monkeypatch.setattr(engine.edge_tts, "list_voices", refreshed)
    assert len(engine.list_voices("edge", str(tmp_path))) == 3
    assert engine.find_voice(engine.list_voices("edge", str(tmp_path)),
                             "Alvaro — Spain (M)")["id"] == "es-ES-AlvaroNeural"
