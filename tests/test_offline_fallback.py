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
