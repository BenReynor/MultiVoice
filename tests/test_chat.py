import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import chat
import movil
from test_movil import request


def test_voice_is_stable():
    assert chat.voz_autor('Alice', ['a', 'b']) == chat.voz_autor('alice', ['a', 'b'])
    assert chat.voz_autor('Alice', []) is None


def test_filters_and_queue():
    reader = chat.LectorChat()
    assert reader.recibir('a', 'hello') == 'disabled'
    reader.configure({'enabled': True, 'max_length': 100, 'max_queue': 1,
                      'blocked': ['bad'], 'ignored': ['BOT'],
                      'remove_links': True, 'remove_emoji': True})
    assert reader.recibir('bot', 'hello') == 'filtered'
    assert reader.recibir('a', 'BAD word') == 'filtered'
    assert reader.recibir('a', 'hello https://example.com 😀') == 'accepted'
    assert reader.recibir('b', 'hello') == 'full'
    assert reader.dropped == 1
    items = []
    reader.drain(lambda *args: items.append(args))
    assert items == [('a', 'hello')]
    reader.configure({'enabled': True, 'max_length': 3, 'max_queue': 1,
                      'remove_links': False, 'remove_emoji': False})
    assert reader.recibir('a', 'abcdef') == 'accepted'
    items.clear()
    reader.drain(lambda *args: items.append(args))
    assert items == [('a', 'abc')]
    reader.recibir('a', 'hey')
    reader.clear()
    assert not reader.items


def test_chat_api():
    reader = chat.LectorChat()
    server = movil.ServidorMovil(lambda a, v: None, host='127.0.0.1', puerto=0, chat=reader)
    try:
        data = {'author': 'Alice', 'text': 'hello'}
        assert request(server, '/api/chat', 'wrong', data)[0] == 403
        assert request(server, '/api/chat', server.codigo, data)[0] == 403
        reader.configure({'enabled': True})
        assert request(server, '/api/chat', server.codigo, data)[0] == 200
        assert request(server, '/api/chat', server.codigo, {'author': 1, 'text': 'hi'})[0] == 400
        assert request(server, '/api/chat', server.codigo, {'author': 'a'})[0] == 400
    finally:
        server.cerrar()


def test_options_and_pending_capacity():
    reader = chat.LectorChat(lambda: 1)
    reader.configure({'enabled': True, 'max_queue': 1})
    assert reader.recibir('a', 'hello') == 'full'
    reader.configure({'enabled': True, 'max_queue': 2, 'remove_links': False,
                      'remove_emoji': False})
    assert reader.recibir('a', 'https://example.com 😀') == 'accepted'
    values = []
    reader.drain(lambda *args: values.append(args))
    assert 'https://example.com' in values[0][1]
    assert 'grinning' in values[0][1]
