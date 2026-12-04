import json
import shutil
import subprocess
import wave
from types import SimpleNamespace

import pytest

import efectos
import frases
import idioma
import multivoice
import perfiles
import tts_engine


@pytest.fixture
def silencio(tmp_path):
    path = tmp_path / 'silence.wav'
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((1, 2, 44100, 4410, 'NONE', 'not compressed'))
        wav.writeframes(b'\0\0' * 4410)
    return str(path)


@pytest.mark.parametrize('ident', [item['id'] for item in efectos.catalogo()])
@pytest.mark.parametrize('intensidad', [0, 0.01, 50, 100])
def test_ffmpeg_acepta_cada_efecto(silencio, ident, intensidad):
    chain = efectos.cadena([{'id': ident, 'intensidad': intensidad}])
    result = subprocess.run([tts_engine.ffmpeg_bin(), '-v', 'error', '-i', silencio,
                             '-af', chain, '-f', 'null', '-'], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_orden_e_intensidad():
    items = [{'id': 'eco', 'intensidad': 25}, {'id': 'velocidad', 'intensidad': 75}]
    assert efectos.cadena(items) == efectos.filtro('eco', 25) + ',' + efectos.filtro('velocidad', 75)
    assert efectos.cadena(items) != efectos.cadena(items[::-1])
    assert efectos.normalizar([{'id': 'eco', 'intensidad': 110}])[0]['intensidad'] == 100


def test_migracion_y_persistencia(tmp_path, monkeypatch):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps({'profiles': {'old': {'engine': 'robot', 'metal': 70}}}))
    monkeypatch.setattr(multivoice, 'CONFIG_PATH', str(path))
    cfg = multivoice.load_config()
    p = perfiles.cargar(cfg, 'old')
    assert p['efectos'] == [{'id': 'robot', 'intensidad': 70}]
    p['efectos'].append({'id': 'eco', 'intensidad': 42})
    perfiles.guardar(cfg, 'old', p)
    multivoice.save_config(cfg)
    assert perfiles.cargar(multivoice.load_config(), 'old')['efectos'] == p['efectos']
    assert perfiles.normalizar({'engine': 'robot', 'metal': 70, 'efectos': []})['efectos'] == []


def test_metal_formula_original():
    for metal in (0, 0.7, 1):
        factor = 0.72 - 0.30 * metal
        expected = (f'asetrate=22050*{factor:.4f},aresample=44100,atempo={1/factor:.4f},'
                    f'acompressor=threshold=-25dB:ratio=8:attack=5:release=140,'
                    f'chorus={0.5*(0.2+0.8*metal):.3f}:{0.8+0.2*metal:.3f}:{40+140*metal:.1f}:'
                    f'{0.7*metal:.3f}:{0.4+0.5*metal:.3f}:{0.3+0.7*metal:.3f},'
                    f'acrusher=bits=10:mode=log:mix={max(0,0.45*metal-0.15):.3f}')
        assert efectos.metal(metal * 100) == expected


@pytest.mark.parametrize('normalize', [False, True])
def test_migrar_metal_conserva_audio(tmp_path, monkeypatch, normalize):
    path = tmp_path / 'speech.wav'
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((1, 2, 22050, 0, 'NONE', 'not compressed'))
        wav.writeframes((b'\x00\x10' * 50 + b'\x00\xf0' * 50) * 220)

    run = tts_engine._run

    def sintetizar(cmd, **kwargs):
        if cmd[0] == 'test-espeak':
            shutil.copyfile(path, cmd[cmd.index('-w') + 1])
            return SimpleNamespace(returncode=0)
        return run(cmd, **kwargs)

    monkeypatch.setattr(tts_engine, 'espeak_bin', lambda: 'test-espeak')
    monkeypatch.setattr(tts_engine, '_run', sintetizar)
    monkeypatch.setattr(tts_engine, 'list_voices', lambda engine: [])
    antiguo = {'engine': 'edge', 'voice': tts_engine.ROBOT_VOICE, 'metal': 37, 'volume': 8}
    perfil = perfiles.normalizar(antiguo)
    job = frases.job_desde_perfil('hello', perfil)
    assert job['engine'] == 'robot'

    def procesar(nombre, **cambios):
        args = SimpleNamespace(**{**job['opts'], 'normalize': normalize, **cambios})
        salida = tts_engine.synthesize(job['text'], job['engine'], args, str(tmp_path / nombre))
        with wave.open(salida, 'rb') as wav:
            assert wav.getframerate() == 48000 and wav.getnchannels() == 2
            return wav.readframes(wav.getnframes())

    original = procesar('original.wav', efectos=[])
    assert any(original)
    assert procesar('migrado.wav') == original
    editados = [{'id': 'robot', 'intensidad': 83}]
    editado = procesar('editado.wav', efectos=editados)
    assert editado != original
    assert editado == procesar('referencia.wav', efectos=[], robot_metal=0.83)


def test_nombres_traducidos():
    idioma.set_idioma('es')
    try:
        assert next(e for e in efectos.catalogo() if e['id'] == 'cueva')['nombre'] == 'Cueva'
    finally:
        idioma.set_idioma('en')


@pytest.mark.parametrize(('engine', 'voice', 'usa_robot'), [
    ('robot', 'roa/es+croak', True),
    ('edge', tts_engine.ROBOT_VOICE, True),
    ('gtts', tts_engine.ROBOT_VOICE, True),
    ('edge', 'es-MX-JorgeNeural', False),
    ('gtts', 'es', False),
    ('piper', 'es_ES-voice-medium', False),
    ('windows', 'Microsoft Sabina Desktop', False),
])
def test_migracion_conserva_parametros_y_cadena_al_guardar(engine, voice, usa_robot, tmp_path, monkeypatch):
    original = {'engine': engine, 'voice': voice, 'rate': 12,
                'pitch': -13, 'volume': 8, 'metal': 37}
    path = tmp_path / 'config.json'
    path.write_text(json.dumps({'profiles': {'old': original}}))
    monkeypatch.setattr(multivoice, 'CONFIG_PATH', str(path))
    cfg = multivoice.load_config()
    profile = perfiles.cargar(cfg, 'old')
    assert {key: profile[key] for key in original} == original
    assert profile['efectos'] == ([{'id': 'robot', 'intensidad': 37}] if usa_robot else [])
    profile['efectos'] = [{'id': 'robot', 'intensidad': 83}]
    perfiles.guardar(cfg, 'old', profile)
    multivoice.save_config(cfg)
    assert perfiles.cargar(multivoice.load_config(), 'old')['efectos'][0]['intensidad'] == 83


def test_reproducir_y_snapshot_no_sobrescriben_intensidad():
    profile = {'engine': 'edge', 'voice': '🤖 Robot Sound', 'metal': 37,
               'efectos': [{'id': 'robot', 'intensidad': 83}]}
    slider = lambda value: SimpleNamespace(get=lambda: value)  # noqa: E731
    app = SimpleNamespace(cfg={'profiles': {'old': profile}, 'active_profile': 'old'},
                          current_voice=lambda: {'label': '🤖 Robot Sound'},
                          current_engine='edge', sliders={k: slider(0) for k in ('rate', 'pitch', 'volume')},
                          metal_slider=slider(37),
                          _build_job=lambda *args: {'opts': {}})
    job = multivoice.TTSApp.build_job(app, 'hello')
    snapshot = perfiles.PerfilesMixin._profile_snapshot(app)
    assert job['opts']['efectos'] == snapshot['efectos'] == [{'id': 'robot', 'intensidad': 83}]
    perfiles.guardar(app.cfg, 'old', snapshot)
    assert perfiles.cargar(app.cfg, 'old')['efectos'][0]['intensidad'] == 83
