import struct
from types import SimpleNamespace

import setup_wizard as wizard


def test_steps_are_bounded():
    steps = wizard.Steps()
    assert steps.back() == 0
    assert [steps.next() for _ in range(5)] == [1, 2, 3, 3, 3]
    assert steps.back() == 2


def test_linux_monitor_signal_and_silence(monkeypatch):
    monkeypatch.setattr(wizard.time, 'sleep', lambda _: None)
    signal = [b'']
    class Recorder:
        def __init__(self, args, stdout, **kwargs):
            assert '--device=virtual-sink.monitor' in args
            self.out = stdout
        def terminate(self):
            self.out.write(signal[0])
        def communicate(self, timeout=None):
            return None, None
    def play(args, **kwargs):
        assert '--device=virtual-sink' in args
        return SimpleNamespace(returncode=0)
    assert not wizard.check_microphone('linux', play, Recorder)
    signal[0] = struct.pack('<hhh', 0, 5000, -5000)
    assert wizard.check_microphone('linux', play, Recorder)


def test_windows_checks_cable(monkeypatch):
    monkeypatch.setattr(wizard.tts_engine, 'find_virtual_output', lambda: (1, 'CABLE Input'))
    assert wizard.check_microphone('win32')
    monkeypatch.setattr(wizard.tts_engine, 'find_virtual_output', lambda: None)
    assert not wizard.check_microphone('win32')
