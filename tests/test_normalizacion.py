import types

import tts_engine


def test_filtro_normalizacion_y_desactivado(monkeypatch):
    calls = []
    monkeypatch.setattr(tts_engine, "_run", lambda cmd, **kw: (
        calls.append(cmd) or types.SimpleNamespace(returncode=0, stderr="")))
    tts_engine._final_audio("input.wav", "output.wav", normalize=True)
    assert calls[-1][calls[-1].index("-af") + 1] == "loudnorm=I=-16:TP=-1.5:LRA=11"
    tts_engine._final_audio("input.wav", "output.wav", normalize=False)
    assert "-af" not in calls[-1]


def test_sintesis_normaliza_por_defecto_y_permite_desactivar(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(tts_engine, "_synthesize_raw", lambda text, engine, args, path: path)
    monkeypatch.setattr(tts_engine, "_final_audio", lambda src, dst, normalize: (
        calls.append((src, dst, normalize)) or dst))
    out = str(tmp_path / "out.wav")
    assert tts_engine.synthesize("x", "edge", types.SimpleNamespace(), out) == out
    assert calls[-1][2] is True
    calls.clear()
    assert tts_engine.synthesize("x", "edge", types.SimpleNamespace(normalize=False), out) == out
    assert not calls
