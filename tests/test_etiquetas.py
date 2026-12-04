import os
import wave

import etiquetas


def test_texto_normal_y_alias():
    assert etiquetas.analizar('Hola') == ([('text', 'Hola', None, None)], [])
    tramos, errores = etiquetas.analizar('[VOZ:Ana]Hola[PAUSE:0.1][SOUND:Timbre][EFFECT:eco]fin[/EFECTO]')
    assert [t[0] for t in tramos] == ['text', 'pause', 'sound', 'text']
    assert tramos[-1][2:] == ('Ana', 'eco')
    assert not errores


def test_invalidas_y_anidamiento():
    tramos, errores = etiquetas.analizar('a[pausa:-1]b[efecto:eco]c[effect:robot]d[/effect]e[desconocida:x]f')
    assert len(errores) == 3
    assert ''.join(t[1] for t in tramos if t[0] == 'text') == 'abcdef'
    assert etiquetas.analizar('[pause:nan][pause:inf][voice:]')[1]


def test_combinar_en_orden(tmp_path):
    def synth(text, engine, args, path):
        with wave.open(path, 'wb') as w:
            w.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
            w.writeframes((b'\xe8\x03' if text == 'a' else b'\xd0\x07') * 4800)
        return path
    segments, _ = etiquetas.analizar('a[pause:0.1]b')
    path, warnings = etiquetas.combinar(
        segments, {'engine': 'edge', 'opts': {}}, {}, str(tmp_path), lambda x: x, synth, str(tmp_path))
    assert not warnings and os.path.isfile(path)
    with wave.open(path, 'rb') as w:
        data = w.readframes(w.getnframes())
        assert 14000 <= w.getnframes() <= 14800
        assert int.from_bytes(data[-2:], 'little') > int.from_bytes(data[:2], 'little') > 0


def test_perfil_y_sonido_inexistentes_no_impiden_resto(tmp_path):
    called = []

    def synth(text, engine, args, path):
        called.append((text, engine))
        with wave.open(path, 'wb') as w:
            w.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
            w.writeframes(b'\0' * 1920)
        return path

    segments, _ = etiquetas.analizar('[voz:ausente]hola[sonido:ausente] mundo')
    path, warnings = etiquetas.combinar(segments, {'engine': 'edge', 'opts': {}}, {},
                                        str(tmp_path), lambda x: x, synth, str(tmp_path))
    assert os.path.isfile(path)
    assert ''.join(text for text, _ in called) == 'hola mundo'
    assert any('profile' in warning.lower() for warning in warnings)
    assert any('sound' in warning.lower() for warning in warnings)


def test_preparar_sonido_convierte_al_formato_continuo(tmp_path):
    source = tmp_path / 'timbre.wav'
    destino = tmp_path / 'part1.wav'
    with wave.open(str(source), 'wb') as wav:
        wav.setparams((1, 3, 22050, 0, 'NONE', 'not compressed'))
        wav.writeframes((100000).to_bytes(3, 'little', signed=True) * 2205)
    original = source.read_bytes()
    cfg = {'soundboard': [{'name': 'Timbre', 'file': source.name}]}

    path, warnings = etiquetas.preparar_tramo(
        ('sound', 'timbre', None, None), {}, cfg, str(destino), None, str(tmp_path))

    assert path == str(destino)
    assert not warnings
    with wave.open(path, 'rb') as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (48000, 2, 2)
        assert wav.getnframes() == 4800
        assert any(wav.readframes(4800))
    assert source.read_bytes() == original
