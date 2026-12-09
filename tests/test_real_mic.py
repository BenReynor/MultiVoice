"""Real microphone routing uses mocked audio and Windows endpoints."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import multivoice  # noqa: E402
import virtualmic  # noqa: E402


def test_virtual_mic_uses_pulseaudio_module_arguments(monkeypatch):
    loaded = []

    def pactl(action, *args):
        if action == "list":
            return SimpleNamespace(returncode=0, stdout="")
        module, *options = args
        loaded.append((module, options))
        return SimpleNamespace(returncode=0, stdout=f"{len(loaded)}\n")

    monkeypatch.setattr(virtualmic.sys, "platform", "linux")
    monkeypatch.setattr(virtualmic, "_pactl", pactl)
    assert virtualmic.setup_virtual_mic() == ["1", "2"]
    sink, source = loaded
    assert sink[0] == "module-null-sink"
    assert {arg.split("=")[0] for arg in sink[1]} == {"sink_name", "rate", "channels", "sink_properties"}
    assert {"sink_name=virtual-sink", "rate=48000", "channels=2"}.issubset(sink[1])
    assert source[0] == "module-remap-source"
    assert {"source_name=virtual-mic", "master=virtual-sink.monitor"}.issubset(source[1])


def test_loopback_command_and_volume(monkeypatch):
    calls = []

    def pactl(*args):
        calls.append(args)
        if args[:2] == ("load-module", "module-loopback"):
            return SimpleNamespace(returncode=0, stdout="42\n")
        if args == ("list", "sink-inputs"):
            return SimpleNamespace(returncode=0, stdout="Sink Input #7\n Owner Module: 42\n")
        return SimpleNamespace(returncode=0, stdout="")

    monkeypatch.setattr(virtualmic, "_pactl", pactl)
    assert virtualmic.setup_real_mic("alsa_input.usb", 63) == "42"
    assert calls[0] == ("load-module", "module-loopback", "source=alsa_input.usb",
                        "sink=virtual-sink", "latency_msec=30",
                        "sink_input_properties=media.name=MultiVoice-real-mic")
    assert calls[-1] == ("set-sink-input-volume", "7", "63%")


def test_failure_removes_only_loopback_and_preserves_virtual_mic(monkeypatch):
    calls = []
    def pactl(*args):
        calls.append(args)
        if args[0] == "load-module":
            return SimpleNamespace(returncode=0, stdout="42")
        return SimpleNamespace(returncode=1, stdout="")
    monkeypatch.setattr(virtualmic, "_pactl", pactl)
    app = SimpleNamespace(real_mic_id=None, real_mic_error=False, mic_ids=["1", "2"],
                          cfg={"include_real_mic": True, "real_mic_source": "input"})
    multivoice.TTSApp._apply_real_mic(app)
    assert app.real_mic_error and app.mic_ids == ["1", "2"]
    assert calls[-1] == ("unload-module", "42")


def test_close_stops_live_voice_and_unloads_loopback_before_virtual_mic(monkeypatch):
    calls = []
    monkeypatch.setattr(multivoice, "teardown_virtual_mic", lambda ids: calls.append(ids))
    app = SimpleNamespace(_stop_cola_timer=lambda: None, _update_poll_job=None,
                          _flush_config=lambda: None,
                          live_voice=SimpleNamespace(stop=lambda: calls.append("live voice stopped")),
                          worker=SimpleNamespace(stop=lambda: None, running=True,
                                                 q=SimpleNamespace(put=lambda _: None)),
                          real_mic_id="42", mic_ids=["1", "2"], servidor=None,
                          _ordenes_timer=None, atajo_win=None, atajo_callar_win=None,
                          root=SimpleNamespace(destroy=lambda: None))
    multivoice.TTSApp.on_close(app)
    assert calls == ["live voice stopped", ["42"], ["1", "2"]]


def test_windows_detection_requires_active_capture_and_render(monkeypatch):
    listen = "{24dbb0fc-9311-4b3d-9cf0-18ff155639d4}"
    friendly = "{a45c254e-df1c-4efd-8020-67d146a850e0},14"
    states = {"Render": 1, "Capture": 1}
    class Key:
        def __init__(self, path): self.path = path
        def __enter__(self): return self
        def __exit__(self, *args): pass
    def open_key(root, path):
        return Key((root.path + "\\" if isinstance(root, Key) else "") + path)
    def flow(key): return "Render" if "Render" in key.path else "Capture"
    def values(key):
        return ({friendly: "CABLE Input (VB-Audio)"} if flow(key) == "Render" else
                {listen + ",0": "{cable-guid}", listen + ",1": 1})
    registry = SimpleNamespace(HKEY_LOCAL_MACHINE=0, OpenKey=open_key,
        QueryInfoKey=lambda key: (1, len(values(key)), 0),
        EnumKey=lambda key, i: "{cable-guid}" if flow(key) == "Render" else "{mic-guid}",
        QueryValueEx=lambda key, name: (states[flow(key)], 0),
        EnumValue=lambda key, i: (*list(values(key).items())[i], 0))
    monkeypatch.setitem(sys.modules, "winreg", registry)
    monkeypatch.setattr(virtualmic.sys, "platform", "win32")
    assert virtualmic.windows_listen_status() is True
    states["Capture"] = 2
    assert virtualmic.windows_listen_status() is not True
    states["Capture"] = 1
    states["Render"] = 2
    assert virtualmic.windows_listen_status() is not True


def test_disabling_removes_loopback_without_removing_virtual_mic(monkeypatch):
    calls = []
    monkeypatch.setattr(multivoice, "teardown_virtual_mic", lambda ids: calls.append(ids))
    app = SimpleNamespace(real_mic_id="42", real_mic_error=False, mic_ids=["1", "2"],
                          cfg={"include_real_mic": False})
    multivoice.TTSApp._apply_real_mic(app)
    assert calls == [["42"]]
    assert app.real_mic_id is None and app.mic_ids == ["1", "2"]
