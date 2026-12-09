import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError

import pytest

import perfiles
import traduccion


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        calls = 0
        fail = False

        def do_POST(self):
            type(self).calls += 1
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(429 if self.fail else 200)
            self.end_headers()
            self.wfile.write(json.dumps({"translatedText": data["q"].upper()}).encode())

        def log_message(self, *args):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{http.server_port}", Handler
    http.shutdown()
    http.server_close()
    thread.join()


def test_http_cache_etiquetas_y_diccionario(server):
    url, handler = server
    cfg = {"libretranslate_url": url, "libretranslate_key": "key",
           "pronunciacion": {"rules": [{"text": "Alice", "whole": True}]}}
    translator = traduccion.Traductor()
    text = "hello Alice [voice:Bob] good [pause:1] [sound:bell] [effect:echo]bye[/effect]"
    expected = "HELLO Alice [voice:Bob] GOOD [pause:1] [sound:bell] [effect:echo]BYE[/effect]"
    assert translator.traducir(text, "es", cfg) == expected
    calls = handler.calls
    assert translator.traducir(text, "es", cfg) == expected
    assert handler.calls == calls


def test_error_y_sin_red(server):
    url, handler = server
    handler.fail = True
    with pytest.raises(HTTPError):
        traduccion.Traductor().traducir("hello", "es", {"libretranslate_url": url})
    with pytest.raises(URLError):
        traduccion.Traductor().traducir("hello", "es", {"libretranslate_url": "http://127.0.0.1:1"})


def test_eleccion_voz_y_perfil():
    voices = [{"id": "en-US-A", "label": "A", "language": "en", "engine": "edge"},
              {"id": "en-GB-B", "label": "B", "language": "en", "engine": "edge"},
              {"id": "en_US-piper-medium", "label": "Piper", "language": "en", "engine": "piper"},
              {"id": "es", "label": "Google", "engine": "gtts"}]
    job = {"voice_language": "es", "engine": "gtts", "opts": {"lang": "es"}}
    assert traduccion.elegir_voz(job, "en", voices, ["en-GB-B"])["opts"]["voice"] == "en-GB-B"
    assert traduccion.elegir_voz(job, "en", voices, ["es"])["opts"]["voice"] == "en-US-A"
    selected = traduccion.elegir_voz(job, "en", voices, ["es", "en_US-piper-medium", "en-GB-B"])
    assert selected["engine"] == "piper"
    assert selected["opts"]["voice"] == "en_US-piper-medium"
    assert traduccion.elegir_voz(job, "en", voices, ["en-GB-B", "en_US-piper-medium"])["engine"] == "edge"
    assert traduccion.elegir_voz(job, "es", voices, []) is job
    assert perfiles.normalizar({}).get("translate_to", "") == ""
    assert perfiles.normalizar({"translate_to": "en"})["translate_to"] == "en"


@pytest.mark.parametrize("voice, options", [
    ({"id": "en-uk", "engine": "gtts"}, {"lang": "en-uk", "slow": False}),
    ({"id": "Microsoft Hazel", "engine": "windows", "locale": "en-GB"},
     {"voice": "Microsoft Hazel", "rate": 10, "pitch": 5, "volume": -5}),
    ({"id": "gmw/en", "engine": "robot", "language": "en"},
     {"voice": "gmw/en", "robot_speed": 146, "robot_pitch": 33, "robot_metal": 0.7, "volume": -5}),
])
def test_favorita_recibe_los_parametros_de_su_motor(voice, options):
    effects = [{"id": "echo", "intensidad": 70}]
    job = {"voice_language": "es", "engine": "edge",
           "opts": {"rate": 10, "pitch": 5, "volume": -5, "efectos": effects}}
    selected = traduccion.elegir_voz(job, "en", [dict(voice, label="Favorite")], [voice["id"]])
    assert selected["engine"] == voice["engine"]
    assert selected["opts"] == dict(options, efectos=effects)


@pytest.mark.parametrize("voice, language, domain", [
    ("en-uk", "en", "co.uk"), ("es-mx", "es", "com.mx"), ("es-es", "es", "es"),
])
def test_favoritas_google_regionales(monkeypatch, voice, language, domain):
    import tts_engine

    class GoogleDouble:
        def __init__(self, **kwargs):
            assert kwargs["lang"] == language
            assert kwargs["tld"] == domain

        def save(self, path):
            return path

    monkeypatch.setattr(tts_engine, "gTTS", GoogleDouble)
    monkeypatch.setattr(tts_engine, "_mp3_to_final", lambda generate, path: generate(path))
    assert tts_engine.gtts_synth("test", voice, False, "audio.wav") == "audio.wav"


def test_worker_lee_traduccion_con_favorita_piper(monkeypatch, tmp_path, server):
    import multivoice

    url, _ = server
    piper = {"engine": "piper", "language": "en", "id": "en_US-test-medium", "label": "Piper"}
    spoken = []
    finished = threading.Event()

    def synth(text, engine, options, path):
        spoken.append((text, engine, options.voice))
        return path

    monkeypatch.setattr(multivoice, "CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(multivoice.tts_engine, "list_voices", lambda engine: [piper] if engine == "piper" else [])
    monkeypatch.setattr(multivoice.tts_engine, "synthesize", synth)
    monkeypatch.setattr(multivoice.tts_engine, "play_wav", lambda *args: [])
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda path: (0, []))
    cfg = {"libretranslate_url": url, "favorite_voices": [piper["id"]]}
    worker = multivoice.SpeechWorker(
        lambda status: finished.set() if status == "✅ Done" else None, fallback_config=lambda: cfg)
    try:
        worker.enqueue({"text": "hola", "engine": "edge", "voice_language": "es", "opts": {},
                        "translate_to": "en", "queue": True})
        assert finished.wait(3)
        assert spoken == [("HOLA", "piper", piper["id"])]
    finally:
        worker.running = False
        worker.q.put(None)


def test_worker_falla_lee_original_y_avisa_una_vez(monkeypatch, tmp_path):
    import multivoice

    spoken, statuses = [], []
    finished = threading.Event()

    def synth(text, engine, options, path):
        spoken.append(text)
        if len(spoken) == 2:
            finished.set()
        return path

    monkeypatch.setattr(multivoice.tts_engine, "synthesize", synth)
    monkeypatch.setattr(multivoice.tts_engine, "play_wav", lambda *args: [])
    monkeypatch.setattr(multivoice.medidor, "envolvente", lambda path: (0, []))
    monkeypatch.setattr(multivoice, "CONFIG_DIR", str(tmp_path))
    cfg = {"libretranslate_url": "http://127.0.0.1:1"}
    worker = multivoice.SpeechWorker(statuses.append, fallback_config=lambda: cfg)
    worker.cache = multivoice.audio_cache.AudioCache(str(tmp_path / "cache"))
    try:
        for text in ("hello", "goodbye"):
            worker.enqueue({"text": text, "engine": "robot", "opts": {},
                            "translate_to": "es", "queue": True})
        assert finished.wait(3)
        assert spoken == ["hello", "goodbye"]
        assert statuses.count("Translation failed; reading the original text") == 1
    finally:
        worker.running = False
        worker.q.put(None)


def test_etiquetas_del_analizador_se_preservan_literalmente(server):
    url, _ = server
    text = 'hola [voice : Robot] mundo [ PAUSE:1 ] [ SONIDO : Timbre ] [ EFECTO : echo ]fin[ /EFECTO ]'
    expected = 'HOLA [voice : Robot] MUNDO [ PAUSE:1 ] [ SONIDO : Timbre ] [ EFECTO : echo ]FIN[ /EFECTO ]'
    assert traduccion.Traductor().traducir(text, 'en', {'libretranslate_url': url}) == expected


@pytest.mark.parametrize('engine,voice', [
    ('piper', {'id': 'en_US-amy', 'language': 'en'}),
    ('windows', {'id': 'Hazel', 'locale': 'en-GB'}),
    ('robot', {'id': 'gmw/en', 'language': 'en'}),
])
def test_favoritas_de_cualquier_motor_preceden_a_edge(engine, voice):
    voice = dict(voice, engine=engine, label='Favorite')
    edge = {'id': 'en-US-A', 'language': 'en', 'engine': 'edge', 'label': 'Edge'}
    job = {'engine': 'edge', 'voice_language': 'es', 'opts': {}}
    selected = traduccion.elegir_voz(job, 'en', [edge, voice], [voice['id']])
    assert selected['engine'] == engine
    assert traduccion.elegir_voz(job, 'en', [edge, voice], [])['opts']['voice'] == edge['id']
