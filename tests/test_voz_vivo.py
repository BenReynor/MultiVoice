"""Live routing is tested without opening audio devices."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import efectos  # noqa: E402
import multivoice  # noqa: E402
import tts_engine  # noqa: E402
import virtualmic  # noqa: E402
import voz_vivo  # noqa: E402


@pytest.mark.parametrize('effect', voz_vivo.disponibles(), ids=lambda item: item['id'])
def test_each_live_effect_command(effect):
    chain = [{'id': effect['id'], 'intensidad': 50}]
    cmd = voz_vivo.comando('physical-mic', chain)
    assert cmd[cmd.index('-i') - 1] == '960'
    assert cmd[cmd.index('-i') + 1] == 'physical-mic'
    assert cmd[cmd.index('-device') + 1] == virtualmic.MIC_SINK
    assert cmd[cmd.index('-buffer_duration') + 1] == '30'
    assert [cmd[i + 1] for i, flag in enumerate(cmd) if flag == '-f'] == ['pulse', 'pulse']
    assert cmd[cmd.index('-af') + 1] == efectos.cadena(chain) + ',volume=1.00'
    # Validate the same filter chain on finite generated audio, without PulseAudio.
    subprocess.run([tts_engine.ffmpeg_bin(), '-v', 'error', '-f', 'lavfi', '-i',
                    'anullsrc=r=48000:cl=stereo', '-t', '0.15', '-af',
                    cmd[cmd.index('-af') + 1], '-f', 'null', '-'], check=True)


def test_speed_is_omitted():
    chain = [{'id': 'eco', 'intensidad': 36}, {'id': 'velocidad', 'intensidad': 50},
             {'id': 'robot', 'intensidad': 70}]
    cmd = voz_vivo.comando('mic', chain, volume=62)
    assert cmd[cmd.index('-af') + 1] == efectos.cadena(chain[::2]) + ',volume=0.62'


def test_process_start_stop_and_callar(monkeypatch):
    processes = []
    class Process:
        def __init__(self, args, **kwargs):
            self.args, self.stopped = args, False
            processes.append(self)
        def poll(self): return 0 if self.stopped else None
        def terminate(self): self.stopped = True
        def wait(self, timeout=None): return 0
    monkeypatch.setattr(voz_vivo.subprocess, 'Popen', Process)
    monkeypatch.setattr(tts_engine.sys, 'platform', 'linux')
    monkeypatch.setattr(tts_engine.shutil, 'which', lambda name: 'paplay' if name == 'paplay' else None)
    live = voz_vivo.VozVivo()
    live.start('mic', [])
    live.start('mic', [])
    assert processes[0].stopped and not processes[1].stopped
    playback, = tts_engine.play_wav('speech.wav', escuchar=False, hay_virtual=True)
    assert playback.args == ['paplay', '--device=' + virtualmic.MIC_SINK, 'speech.wav']
    stream = tts_engine.ContinuousPlayer(escuchar=False, hay_virtual=True)
    output, = stream.outputs
    assert output.args == ['paplay', '--device=' + virtualmic.MIC_SINK,
                           '--raw', '--format=s16le', '--rate=48000', '--channels=2']
    assert not processes[1].stopped
    state = []
    app = SimpleNamespace(worker=SimpleNamespace(stop=lambda: state.append('stop')),
                          live_voice=live, live_voice_var=SimpleNamespace(set=state.append))
    app.stop_live_voice = lambda: multivoice.TTSApp.stop_live_voice(app)
    multivoice.TTSApp.callar(app)
    assert processes[1].stopped and state == ['stop', False]


def test_windows_warning():
    assert 'Linux' in voz_vivo.aviso([], platform='win32')


def test_pulse_server_unavailable(monkeypatch):
    monkeypatch.setattr(voz_vivo.shutil, 'which', lambda program: program)
    monkeypatch.setattr(voz_vivo.subprocess, 'run',
                        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=' DE pulse'))
    monkeypatch.setattr(virtualmic, '_pactl', lambda *a: SimpleNamespace(returncode=1))
    assert 'running PulseAudio or PipeWire server' in voz_vivo.aviso(['1', '2'], platform='linux')


@pytest.mark.parametrize('server, player', [
    ('Server Name: pulseaudio', 'paplay'),
    ('Server Name: PulseAudio (on PipeWire 1.0)', 'paplay'),
    ('Server Name: PulseAudio (on PipeWire 1.0)', 'pw-play'),
])
def test_live_voice_available_with_playback_and_pulse(monkeypatch, server, player):
    programs = {'pactl', 'ffmpeg', player}
    monkeypatch.setattr(tts_engine.sys, 'platform', 'linux')
    monkeypatch.setattr(voz_vivo.shutil, 'which', lambda name: name if name in programs else None)
    monkeypatch.setattr(voz_vivo.subprocess, 'run',
                        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=' DE pulse'))
    monkeypatch.setattr(virtualmic, '_pactl', lambda *a: SimpleNamespace(returncode=0, stdout=server))
    assert voz_vivo.aviso(['sink', 'source'], platform='linux') == ''
    sink_flag = '--device=' if player == 'paplay' else '--target='
    monkeypatch.setattr(tts_engine, 'get_default_sink', lambda: 'speakers')
    monkeypatch.setattr(tts_engine.subprocess, 'Popen', lambda command, **kwargs: command)
    virtual, speakers = tts_engine.play_wav('speech.wav', escuchar=True)
    assert virtual == [player, sink_flag + virtualmic.MIC_SINK, 'speech.wav']
    assert speakers == [player, sink_flag + 'speakers', 'speech.wav']


def test_standalone_pulseaudio_without_playback_warns_to_install_paplay(monkeypatch):
    monkeypatch.setattr(voz_vivo.shutil, 'which', lambda name: None if name == 'paplay' else name)
    monkeypatch.setattr(voz_vivo.subprocess, 'run',
                        lambda *a, **kw: SimpleNamespace(returncode=0, stdout=' DE pulse'))
    monkeypatch.setattr(virtualmic, '_pactl',
                        lambda *a: SimpleNamespace(returncode=0, stdout='Server Name: pulseaudio'))
    assert 'Install paplay' in voz_vivo.aviso(['sink', 'source'], platform='linux')
