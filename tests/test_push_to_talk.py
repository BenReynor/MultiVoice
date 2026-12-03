import threading
import time

import multivoice
import pulsar_hablar


def test_wayland_disabled(monkeypatch):
    monkeypatch.setattr(pulsar_hablar.sys, "platform", "linux")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    assert not pulsar_hablar.disponible()


def test_worker_push_to_talk_queue_error_and_stop(monkeypatch):
    monkeypatch.setattr(pulsar_hablar, "disponible", lambda: True)
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda _: (0, []))
    events = []
    started = threading.Event()
    proceed = threading.Event()

    class Keyboard:
        def press(self, key):
            events.append(("press", key))

        def release(self, key):
            events.append(("release", key))

    class Process:
        def poll(self):
            return 0 if proceed.is_set() else None

        def terminate(self):
            proceed.set()

    def play(*args):
        events.append(("play", None))
        started.set()
        return [Process()]

    monkeypatch.setattr(multivoice.tts_engine, "play_wav", play)
    cfg = {"ptt_key": "v", "ptt_margin_ms": 0}
    worker = multivoice.SpeechWorker(lambda _: None, fallback_config=lambda: cfg)
    worker.ptt = pulsar_hablar.PulsarHablar(lambda key: (Keyboard(), key))
    job = {"engine": multivoice.soundboard.MOTOR, "opts": {"file": "fake"}, "queue": True}

    def wait_until(predicate):
        deadline = time.monotonic() + 3
        while not predicate() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert predicate()

    try:
        worker.enqueue(job)
        assert started.wait(3)
        worker.enqueue(job)
        proceed.set()
        wait_until(lambda: len([e for e in events if e[0] == "play"]) == 2
                   and events[-1][0] == "release")
        assert events == [("press", "v"), ("play", None), ("play", None), ("release", "v")]

        events.clear()
        monkeypatch.setattr(multivoice.tts_engine, "play_wav",
                            lambda *args: (_ for _ in ()).throw(RuntimeError("failure")))
        worker.enqueue(job)
        wait_until(lambda: events == [("press", "v"), ("release", "v")])

        events.clear()
        started.clear()
        proceed.clear()
        monkeypatch.setattr(multivoice.tts_engine, "play_wav", play)
        worker.enqueue(job)
        assert started.wait(3)
        worker.stop()
        wait_until(lambda: events[-1] == ("release", "v"))

        events.clear()
        started.clear()
        proceed.clear()
        worker.enqueue(job)
        assert started.wait(3)

        def fail_preparation(*args, **kwargs):
            raise OSError("temporary audio directory unavailable")

        with monkeypatch.context() as preparation:
            preparation.setattr(multivoice.tempfile, "mkdtemp", fail_preparation)
            worker.enqueue({"engine": "robot", "opts": {}, "queue": True})
            proceed.set()
            wait_until(lambda: not worker.busy and events[-1][0] == "release")
        assert events == [("press", "v"), ("play", None), ("release", "v")]

        worker.enqueue(job)
        wait_until(lambda: events[-3:] == [("press", "v"), ("play", None), ("release", "v")])
    finally:
        worker.stop()
        worker.running = False
        worker.q.put(None)


def test_release_retries_and_logs_failure(monkeypatch, caplog):
    monkeypatch.setattr(pulsar_hablar, "disponible", lambda: True)
    calls = []

    class Keyboard:
        def press(self, key):
            calls.append(("press", key))

        def release(self, key):
            calls.append(("release", key))
            if len(calls) == 2:
                raise OSError("temporary failure")

    ptt = pulsar_hablar.PulsarHablar(lambda key: (Keyboard(), key))
    ptt.press("v")
    assert ptt.release()
    assert calls == [("press", "v"), ("release", "v"), ("release", "v")]
    assert "temporary failure" in caplog.text
    assert ptt.key is None


def test_failed_player_releases_and_queue_continues(monkeypatch):
    monkeypatch.setattr(pulsar_hablar, "disponible", lambda: True)
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda _: (0, []))
    events, statuses = [], []
    done = threading.Event()

    class Keyboard:
        def press(self, key):
            events.append("press")

        def release(self, key):
            events.append("release")

    class Process:
        def __init__(self, code):
            self.code = code

        def poll(self):
            return self.code

    def play(*args):
        events.append("play")
        return [Process(1 if events.count("play") == 1 else 0)]

    def status(message):
        statuses.append(message)
        if message == "✅ Done":
            done.set()

    monkeypatch.setattr(multivoice.tts_engine, "play_wav", play)
    worker = multivoice.SpeechWorker(status, fallback_config=lambda: {"ptt_key": "v", "ptt_margin_ms": 0})
    worker.ptt = pulsar_hablar.PulsarHablar(lambda key: (Keyboard(), key))
    job = {"engine": multivoice.soundboard.MOTOR, "opts": {"file": "fake"}, "queue": True}
    try:
        worker.enqueue(job)
        worker.enqueue(job)
        assert done.wait(3)
        deadline = time.monotonic() + 3
        while worker.busy and time.monotonic() < deadline:
            time.sleep(0.01)
        assert events == ["press", "play", "release", "press", "play", "release"]
        assert any("code 1" in message for message in statuses)
        assert len(worker.cola.instantanea()[2]) == 1
    finally:
        worker.stop()
        worker.running = False
        worker.q.put(None)
