import os
import threading
import time

import pytest

import audio_cache
import flujo_audio
import multivoice


def test_frases_abreviaturas_signos_y_numeros():
    assert flujo_audio.frases('El Dr. Pérez pagó 3.14. ¿Bien? ¡Sí! Sigue.') == [
        'El Dr. Pérez pagó 3.14.', '¿Bien?', '¡Sí!', 'Sigue.']


def test_cache_acierto_fallo_y_limite(tmp_path):
    cache = audio_cache.AudioCache(str(tmp_path / 'cache'), 6)
    source = tmp_path / 'source'
    dest = tmp_path / 'dest'
    source.write_bytes(b'abc')
    cache.put('edge', {'voice': 'a', 'efectos': []}, 'hola', str(source))
    assert cache.get('edge', {'voice': 'a', 'efectos': []}, 'hola', str(dest))
    assert not cache.get('edge', {'voice': 'b', 'efectos': []}, 'hola', str(dest))
    time.sleep(.01)
    cache.put('edge', {'voice': 'b'}, 'hola', str(source))
    time.sleep(.01)
    cache.put('edge', {'voice': 'c'}, 'hola', str(source))
    assert not cache.get('edge', {'voice': 'a', 'efectos': []}, 'hola', str(dest))
    assert cache.get('edge', {'voice': 'c'}, 'hola', str(dest))
    cache.clear()
    assert not list((tmp_path / 'cache').glob('*.wav'))


@pytest.mark.parametrize("tagged", [False, True])
def test_reproduccion_anticipada_y_orden_con_etiquetas(monkeypatch, tmp_path, tagged):
    first_played, second_started, release_second, done = (threading.Event() for _ in range(4))
    played = []
    def synth(text, engine, args, path):
        if text == 'Dos.':
            second_started.set()
            assert release_second.wait(3)
        with open(path, 'w') as f:
            f.write(text)
        return path
    class Player:
        def __init__(self, *args):
            pass
        def write(self, path):
            with open(path) as f:
                played.append(f.read())
            first_played.set()
        def close(self):
            pass
        def terminate(self):
            pass
    monkeypatch.setattr(multivoice.tts_engine, 'synthesize', synth)
    monkeypatch.setattr(multivoice.tts_engine, 'ContinuousPlayer', Player)
    monkeypatch.setattr(multivoice.medidor, 'envolvente', lambda _: (0, []))
    worker = multivoice.SpeechWorker(lambda message: done.set() if message == '✅ Done' else None)
    worker.cache = audio_cache.AudioCache(str(tmp_path / str(tagged)))
    text = 'Uno. Dos. Tres.' if not tagged else 'Uno. [efecto:robot]Dos. Tres.[/efecto]'
    worker.enqueue({'text': text, 'engine': 'robot', 'opts': {}, 'queue': True})
    try:
        assert first_played.wait(3)
        assert second_started.wait(3)
        assert played == ['Uno.']
        release_second.set()
        assert done.wait(3)
        assert played == ['Uno.', 'Dos.', 'Tres.']
    finally:
        release_second.set()
        worker.stop()
        worker.running = False
        worker.q.put(None)
    assert os.path.isdir(tmp_path)


def test_repetir_frase_reutiliza_audio(monkeypatch, tmp_path):
    calls = []
    done = threading.Event()

    def synth(text, engine, args, path):
        calls.append(text)
        with open(path, 'wb') as f:
            f.write(b'audio')
        return path

    monkeypatch.setattr(multivoice.tts_engine, 'synthesize', synth)
    monkeypatch.setattr(multivoice.tts_engine, 'play_wav', lambda *args, **kwargs: [])
    monkeypatch.setattr(multivoice.medidor, 'envolvente', lambda _: (0, []))
    worker = multivoice.SpeechWorker(lambda msg: done.set() if msg == '✅ Done' else None)
    worker.cache = audio_cache.AudioCache(str(tmp_path))
    job = {'text': 'Hola.', 'engine': 'robot', 'opts': {'voice': 'a'}, 'queue': True}
    try:
        worker.enqueue(job)
        assert done.wait(3)
        done.clear()
        worker.enqueue(job)
        assert done.wait(3)
        assert calls == ['Hola.']
    finally:
        worker.stop()
        worker.running = False
        worker.q.put(None)


def test_pregeneracion_calienta_la_misma_cache(monkeypatch, tmp_path):
    calls = []

    def synth(text, engine, args, path):
        calls.append(text)
        with open(path, 'wb') as f:
            f.write(b'audio')
        return path

    monkeypatch.setattr(multivoice.tts_engine, 'synthesize', synth)
    worker = multivoice.SpeechWorker(lambda _: None)
    worker.cache = audio_cache.AudioCache(str(tmp_path))
    job = {'text': 'Hola.', 'engine': 'robot', 'opts': {'voice': 'a'}}
    try:
        worker.pregenerar([job], {})
        deadline = time.monotonic() + 3
        while not list(tmp_path.glob('*.wav')) and time.monotonic() < deadline:
            time.sleep(.01)
        assert worker.cache.get('robot', {'voice': 'a', 'normalize': True}, 'Hola.', str(tmp_path / 'out'))
        assert calls == ['Hola.']
    finally:
        worker.running = False
        worker.q.put(None)


def test_frases_respeta_abreviaturas_comunes():
    assert flujo_audio.frases("Vivo en EE. UU. desde 2020. Me gusta.") == [
        "Vivo en EE. UU. desde 2020.", "Me gusta."]
    assert flujo_audio.frases("Mira la pág. 12 y el núm. 3. Fin.") == [
        "Mira la pág. 12 y el núm. 3.", "Fin."]
    assert flujo_audio.frases("Llega a las 5 p. m. hoy. Vale.") == [
        "Llega a las 5 p. m. hoy.", "Vale."]
    assert flujo_audio.frases("Tel. 555 1234, aprox. a las 3. Gracias.") == [
        "Tel. 555 1234, aprox. a las 3.", "Gracias."]
    assert flujo_audio.frases("See e.g. this. I said no. Done.") == [
        "See e.g. this.", "I said no.", "Done."]


def test_frases_con_marcas_markdown():
    assert flujo_audio.frases("**Hola.** Adiós.") == ["**Hola.**", "Adiós."]
    assert flujo_audio.frases("Esto es _importante._ Sigue. ~~Viejo.~~ Nuevo!") == [
        "Esto es _importante._", "Sigue.", "~~Viejo.~~", "Nuevo!"]
    assert flujo_audio.frases("El **Dr.** García vino. Fin.") == ["El **Dr.** García vino.", "Fin."]
