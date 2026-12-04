import threading

import pytest

import multivoice


@pytest.mark.parametrize("engine", ["edge", "gtts"])
@pytest.mark.parametrize("fallback", ["robot", "piper", "disabled"])
def test_online_failure_fallback_and_queue(monkeypatch, tmp_path, engine, fallback):
    calls, statuses, played, saved = [], [], [], []
    finished = threading.Event()

    def synth(text, selected, args, path):
        calls.append((text, selected, args))
        if selected in ("edge", "gtts"):
            raise RuntimeError("network down")
        return path

    monkeypatch.setattr(multivoice.tts_engine, "synthesize", synth)
    monkeypatch.setattr(multivoice.tts_engine, "play_wav",
                        lambda *args: played.append(args[0]) or [])
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda path: (0, []))

    def status(message):
        statuses.append(message)
        if message == "✅ Done":
            finished.set()

    model = str(tmp_path / "es_ES-voice-medium.onnx")
    selection = f"piper:{model}" if fallback == "piper" else fallback
    cfg = {"offline_fallback_voice": selection}
    worker = multivoice.SpeechWorker(status, on_save=saved.append, fallback_config=lambda: cfg)
    worker.enqueue({"text": "hello", "engine": engine, "opts": {}, "queue": True,
                    "widget": object()})
    worker.enqueue({"text": "next", "engine": "robot", "opts": {}, "queue": True})
    try:
        assert finished.wait(3)
        enabled = fallback != "disabled"
        assert [call[1] for call in calls] == ([engine, fallback, "robot"] if enabled
                                             else [engine, "robot"])
        assert statuses.count("Offline: using a local voice") == int(enabled)
        assert any("network down" in message for message in statuses) is not enabled
        assert len(played) == (2 if enabled else 1)
        if enabled:
            assert calls[1][0] == "hello"
            voice = model if fallback == "piper" else multivoice.ROBOT_VOICE
            assert calls[1][2].voice == voice
            assert saved[0]["engine"] == fallback and saved[0]["opts"]["voice"] == voice
        else:
            assert saved == []
    finally:
        worker.running = False
        worker.q.put(None)


def test_cached_local_phrase_does_not_wait_for_online_engine(monkeypatch, tmp_path):
    """Offline, a repeated phrase sounds from the local cache without trying edge again."""
    calls, played = [], []
    done = threading.Event()

    def synth(text, selected, args, path):
        calls.append(selected)
        if selected == "edge":
            raise RuntimeError("network down")
        import wave
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(b"\0\0" * 2205)
        return path

    monkeypatch.setattr(multivoice.tts_engine, "synthesize", synth)
    def play(*args):
        played.append(args[0])
        done.set()
        return []

    monkeypatch.setattr(multivoice.tts_engine, "play_wav", play)
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda path: (0, []))

    statuses = []
    status = statuses.append

    cfg = {"offline_fallback_voice": "robot"}
    worker = multivoice.SpeechWorker(status, fallback_config=lambda: cfg)
    worker.cache = multivoice.audio_cache.AudioCache(str(tmp_path / "cache"))
    try:
        worker.enqueue({"text": "hola", "engine": "edge", "opts": {}, "queue": True})
        assert done.wait(3), statuses
        assert calls == ["edge", "robot"]
        done.clear()
        worker.enqueue({"text": "hola", "engine": "edge", "opts": {}, "queue": True})
        assert done.wait(3)
        # Second time: neither the online engine nor a new synthesis.
        assert calls == ["edge", "robot"]
        assert len(played) == 2
        assert worker.sin_red_reciente()
    finally:
        worker.running = False
        worker.q.put(None)


def test_after_restart_offline_cached_phrase_skips_online_engine(monkeypatch, tmp_path):
    """A new worker (app restarted offline) serves the cached local phrase at once."""
    calls, played = [], []
    done = threading.Event()

    def synth(text, selected, args, path):
        calls.append(selected)
        if selected == "edge":
            raise RuntimeError("network down")
        import wave
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(b"\0\0" * 2205)
        return path

    def play(*args):
        played.append(args[0])
        done.set()
        return []

    monkeypatch.setattr(multivoice.tts_engine, "synthesize", synth)
    monkeypatch.setattr(multivoice.tts_engine, "play_wav", play)
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda path: (0, []))
    monkeypatch.setattr(multivoice.SpeechWorker, "hay_red", staticmethod(lambda timeout=0.8: False))
    cfg = {"offline_fallback_voice": "robot"}
    cache_dir = str(tmp_path / "cache")
    for _vez in range(2):
        worker = multivoice.SpeechWorker(lambda m: None, fallback_config=lambda: cfg)
        worker.cache = multivoice.audio_cache.AudioCache(cache_dir)
        try:
            done.clear()
            worker.enqueue({"text": "hola", "engine": "edge", "opts": {}, "queue": True})
            assert done.wait(3)
        finally:
            worker.running = False
            worker.q.put(None)
    # First run: edge fails, robot generates. Second run: nothing is synthesized.
    assert calls == ["edge", "robot"]
    assert len(played) == 2
