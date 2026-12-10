"""Fixes for problems found using the app (2026-12-10)."""

from types import SimpleNamespace

import setup_wizard
import virtualmic


def test_la_prueba_del_microfono_graba_con_baja_latencia():
    llamadas = []

    class Grabador:
        def __init__(self, argv, stdout, stderr):
            llamadas.append(argv)
            self.stdout = stdout

        def terminate(self):
            pass

        def communicate(self, timeout=None):
            return b'', b''

    def runner(argv, **kw):
        return SimpleNamespace(returncode=0)

    setup_wizard.check_microphone('linux', runner=runner, popen=Grabador)
    assert '--latency-msec=20' in llamadas[0]


def test_microfono_por_defecto_es_el_del_sistema(monkeypatch):
    fuentes = ['alsa_input.interno.Mic2', 'alsa_input.usb-mic']
    monkeypatch.setattr(virtualmic, '_pactl', lambda *a: SimpleNamespace(
        returncode=0, stdout='alsa_input.usb-mic\n'))
    assert virtualmic.default_microphone(fuentes) == 'alsa_input.usb-mic'
    monkeypatch.setattr(virtualmic, '_pactl', lambda *a: SimpleNamespace(
        returncode=0, stdout='virtual-sink.monitor\n'))
    assert virtualmic.default_microphone(fuentes) == 'alsa_input.interno.Mic2'
    assert virtualmic.default_microphone([]) == ''

    def falla(*a):
        raise OSError

    monkeypatch.setattr(virtualmic, '_pactl', falla)
    assert virtualmic.default_microphone(fuentes) == 'alsa_input.interno.Mic2'




def test_ajustes_no_lista_miles_de_voces():
    import ajustes
    voces = [{'label': f'Voz {i}'} for i in range(14806)]
    texto = ajustes.voces_de_ejemplo(voces)
    assert len(texto) < 400 and '14794' in texto
    assert ajustes.voces_de_ejemplo(voces[:3]).endswith('Voz 0, Voz 1, Voz 2')


def test_piper_adapta_voces_de_piper_nuevo(tmp_path):
    import json

    import tts_engine
    config = tmp_path / 'voz.onnx.json'
    config.write_text(json.dumps({'phoneme_id_map': {'a': [1], 'ɪ': [2], 'aɪ': [3]}, 'x': 1}))
    ruta = tts_engine.piper_config_compatible(str(config), str(tmp_path))
    assert json.loads(open(ruta).read()) == {'phoneme_id_map': {'a': [1], 'ɪ': [2]}, 'x': 1}
    config.write_text(json.dumps({'phoneme_id_map': {'a': [1]}}))
    assert tts_engine.piper_config_compatible(str(config), str(tmp_path)) is None
    assert tts_engine.piper_config_compatible(str(tmp_path / 'no.json'), str(tmp_path)) is None


def test_piper_muestra_primero_las_voces_de_mi_idioma(monkeypatch):
    import piper_ui
    monkeypatch.setattr(piper_ui.piper, 'is_model', lambda path: 'it_IT' in str(path))
    voces = [{'id': i, 'label': i} for i in ('af_ZA-google-medium', 'es_MX-ald-medium',
                                              'es_ES-davefx-medium', 'it_IT-paola-medium')]
    orden = [v['id'] for v in sorted(voces, key=lambda v: piper_ui.primero_mi_idioma(v, 'es'))]
    assert orden == ['it_IT-paola-medium', 'es_ES-davefx-medium', 'es_MX-ald-medium',
                     'af_ZA-google-medium']
