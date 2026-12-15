"""Speak with the profile's voice: recognition is tested without microphones or downloads."""
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import dictado  # noqa: E402
import perfiles  # noqa: E402
import tts_engine  # noqa: E402
import virtualmic  # noqa: E402
import voz_vivo  # noqa: E402


def test_command_captures_16k_mono_and_refuses_virtual_sources():
    cmd = dictado.comando('physical-mic')
    assert cmd[cmd.index('-i') + 1] == 'physical-mic'
    assert cmd[cmd.index('-ar') + 1] == '16000' and cmd[cmd.index('-ac') + 1] == '1'
    assert cmd[-3:] == ['-f', 's16le', '-']
    for bad in ('', virtualmic.MIC_SOURCE, 'x.monitor'):
        with pytest.raises(ValueError):
            dictado.comando(bad)


def test_model_language_from_voice_language():
    assert dictado.idioma_modelo('es-AR') == 'es'
    assert dictado.idioma_modelo('en_US') == 'en'
    assert dictado.idioma_modelo('zz') == ''


def _zip(name, extra=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as bundle:
        bundle.writestr(f'{name}/am/final.mdl', 'x')
        bundle.writestr(f'{name}/conf/model.conf', 'x')
        if extra:
            bundle.writestr(extra, 'x')
    return data.getvalue()


def _opener(payload):
    class Response(io.BytesIO):
        headers = {'Content-Length': str(len(payload))}
        def __enter__(self): return self
        def __exit__(self, *a): return False
    return lambda url, timeout=0: Response(payload)


def test_install_model_verifies_and_unpacks(tmp_path, monkeypatch):
    import hashlib
    name = dictado.MODELOS['es'][0]
    payload = _zip(name)
    monkeypatch.setitem(dictado.MODELOS, 'es', (name, len(payload), hashlib.sha256(payload).hexdigest()))
    assert dictado.model_path('es', tmp_path) is None
    dictado.install_model('es', root=tmp_path, opener=_opener(payload))
    assert dictado.model_path('es-ES', tmp_path) == tmp_path / name


def test_install_refuses_paths_outside_the_model(tmp_path, monkeypatch):
    import hashlib
    name = dictado.MODELOS['es'][0]
    payload = _zip(name, extra='../evil.txt')
    monkeypatch.setitem(dictado.MODELOS, 'es', (name, len(payload), hashlib.sha256(payload).hexdigest()))
    with pytest.raises(ValueError):
        dictado.install_model('es', root=tmp_path, opener=_opener(payload))
    assert not (tmp_path.parent / 'evil.txt').exists()
    assert dictado.model_path('es', tmp_path) is None


class FakeRecognizer:
    """Says a phrase is complete after every 3 chunks."""
    def __init__(self):
        self.count, self.resets = 0, 0
    def AcceptWaveform(self, data):
        self.count += 1
        return self.count % 3 == 0
    def Result(self):
        return json.dumps({'text': f'frase {self.count // 3}'})
    def FinalResult(self):
        return json.dumps({'text': ''})
    def Reset(self):
        self.resets += 1


def test_recognised_phrases_arrive_and_pause_drops_audio(monkeypatch):
    chunks = [b'\0' * dictado.CHUNK] * 9
    class Process:
        def __init__(self, args, **kwargs):
            self.args = args
            self.stdout = io.BytesIO(b''.join(chunks))
        def poll(self): return 0
    monkeypatch.setattr(dictado.subprocess, 'Popen', Process)
    recognizer = FakeRecognizer()
    paused = iter([False] * 3 + [True] * 3 + [False] * 3)
    run = dictado.Dictado()
    run.start('mic', None, paused=lambda: next(paused), recognizer=recognizer)
    run.thread.join(timeout=5)
    phrases = []
    while not run.frases.empty():
        phrases.append(run.frases.get())
    assert phrases == ['frase 1', 'frase 2'] and recognizer.resets == 1
    run.stop()


def test_profile_keeps_live_mode():
    assert perfiles.normalizar({'live_mode': 'dictado'})['live_mode'] == 'dictado'
    assert 'live_mode' not in perfiles.normalizar({'live_mode': 'other'})


def test_listen_adds_a_second_output_to_the_default_device():
    chain = [{'id': 'eco', 'intensidad': 40}]
    cmd = voz_vivo.comando('mic', chain, listen=True)
    assert '-af' not in cmd and cmd.count('-map') == 2
    assert cmd[cmd.index('-device') + 1] == virtualmic.MIC_SINK
    assert cmd.count('-device') == 1  # the second output goes to the default device
    graph = cmd[cmd.index('-filter_complex') + 1]
    subprocess.run([tts_engine.ffmpeg_bin(), '-v', 'error', '-f', 'lavfi', '-t', '0.15', '-i',
                    'anullsrc=r=48000:cl=stereo', '-filter_complex', graph,
                    '-map', '[mic]', '-f', 'null', '-', '-map', '[ear]', '-f', 'null', '-'],
                   check=True, timeout=20)


def test_dictation_pauses_only_when_speech_plays_on_speakers():
    import multivoice
    worker = SimpleNamespace(busy=True, procs=[])
    app = SimpleNamespace(worker=worker, cfg={'listen_self': False})
    assert not multivoice.TTSApp._dictation_paused(app)
    app.cfg['listen_self'] = True
    assert multivoice.TTSApp._dictation_paused(app)
    worker.busy = False
    assert not multivoice.TTSApp._dictation_paused(app)
