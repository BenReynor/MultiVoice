import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import limpiar_texto as lt  # noqa: E402
import multivoice  # noqa: E402


def test_links_and_options():
    assert lt.limpiar('Mira https://example.com/a, www.example.org!', language='es') == 'Mira enlace, enlace!'
    assert lt.limpiar('https://example.org', {'clean_links': False}) == 'https://example.org'


def test_emoji_languages_and_remove():
    assert lt.limpiar('😀', language='es') == 'cara sonriendo'
    assert lt.limpiar('😀', language='en') == 'grinning face'
    assert lt.limpiar('😀', language='fr') != lt.limpiar('😀', language='en')
    assert lt.limpiar('hola 😀 mundo', {'remove_emoji': True}) == 'hola mundo'


@pytest.mark.parametrize('selector', ['', '\ufe0f'])
@pytest.mark.parametrize(('emoji', 'english', 'spanish'), [
    ('©', 'copyright', 'símbolo de derechos de autor'),
    ('®', 'registered', 'símbolo de marca registrada'),
    ('™', 'trade mark', 'marca registrada'),
    ('↔', 'left-right arrow', 'flecha izquierda y derecha'),
    ('‼', 'double exclamation mark', 'exclamación doble'),
    ('ℹ', 'information', 'información'),
    ('〰', 'wavy dash', 'guion ondulado'),
])
def test_emoji_symbols(emoji, english, spanish, selector):
    symbol = emoji + selector
    assert lt.limpiar(symbol, language='en') == english
    assert lt.limpiar(symbol, language='es-MX') == spanish
    assert lt.limpiar(f'a{symbol}b', {'remove_emoji': True}) == 'a b'


def test_emoji_sequences_and_ordinary_symbols():
    england = '🏴\U000e0067\U000e0062\U000e0065\U000e006e\U000e0067\U000e007f'
    assert lt.limpiar('1️⃣ 🏳️‍🌈 👩🏽‍💻', language='es') == (
        'tecla: 1 bandera del arcoíris profesional de la tecnología mujer'
    )
    assert lt.limpiar(f'🇵🇪 {england} 1️⃣ 🏳️‍🌈 👩🏽‍💻', {'remove_emoji': True}) == ''
    text = '12 # * ∑ → ©\ufe0e'
    assert lt.limpiar(text, {'remove_emoji': True}) == text


def test_repetitions():
    assert lt.limpiar('jajajajaja !!!!! holaaaa') == 'jaja ! holaa'
    assert lt.limpiar('jajajajaja !!!!!', {'clean_repetitions': False}) == 'jajajajaja !!!!!'


def test_formatting_mentions_and_spaces():
    s = '**negrita** *cursiva* __subrayado__ ~~tachado~~ ||spoiler|| `codigo` <@123> <@!456>'
    assert lt.limpiar(s) == 'negrita cursiva subrayado tachado spoiler codigo'
    assert lt.limpiar('a   **b**', {'clean_formatting': False, 'clean_spaces': False}) == 'a   **b**'


def test_tags_are_untouched():
    s = '[voz:Mi  **perfil**] [pausa:1] [sound:boom!!!] [effect:x]hola[/effect]'
    assert lt.limpiar(s) == s


def test_mixed_and_before_dictionary():
    cfg = {'pronunciacion': {'enabled': True, 'rules': [{'text': 'enlace', 'say': 'link especial', 'whole': True}]}}
    job = {'text': 'Hey <@123> **XD** jajajajaja!!!!! https://ejemplo.com 😀 ™️',
           'opts': {'voice': 'es-MX-JorgeNeural'}}
    assert multivoice.preparar_texto(job, cfg) == 'Hey XD jaja! link especial cara sonriendo marca registrada'
    cfg['remove_emoji'] = True
    assert multivoice.preparar_texto(job, cfg) == 'Hey XD jaja! link especial'


def test_markdown_link_inside_bold():
    assert lt.limpiar('**[texto](https://example.com)**', language='es') == 'enlace'
    assert lt.limpiar('_cursiva_') == 'cursiva'


def test_dictionary_cannot_modify_tags():
    cfg = {'pronunciacion': {'enabled': True, 'rules': [
        {'text': 'voz', 'say': 'alterada', 'whole': False},
        {'text': 'perfil', 'say': 'otro', 'whole': False},
        {'text': 'pausa', 'say': 'cambio', 'whole': False},
        {'text': 'sonido', 'say': 'cambio', 'whole': False},
        {'text': 'efecto', 'say': 'cambio', 'whole': False},
    ]}}
    text = 'voz [voz:perfil] [pausa:1] [sonido:perfil] [efecto:perfil]perfil[/efecto]'
    assert multivoice.preparar_texto({'text': text}, cfg) == (
        'alterada [voz:perfil] [pausa:1] [sonido:perfil] [efecto:perfil]otro[/efecto]'
    )
