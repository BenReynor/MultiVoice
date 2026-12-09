import json
import sys
from pathlib import Path
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import movil  # noqa: E402


def request(server, path, code=None, data=None):
    headers = {} if code is None else {'X-Access-Code': code}
    if data is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(data).encode()
    req = urllib.request.Request(f'http://127.0.0.1:{server.puerto}{path}', data, headers)
    try:
        with urllib.request.urlopen(req, timeout=2) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_server_commands_and_authentication():
    commands = []
    server = movil.ServidorMovil(lambda a, v: commands.append((a, v)), 'es', '127.0.0.1', 0)
    try:
        server.actualizar({'phrases': ['Hola'], 'profiles': ['Robot'], 'sounds': ['Aplauso'], 'active': 'Robot'})
        code = server.codigo
        assert request(server, '/')[0] == 403
        assert request(server, '/state', 'wrong')[0] == 403
        status, body = request(server, '/?code=' + code)
        assert status == 200 and b'Control m' in body
        assert request(server, '/state', code)[0] == 200
        assert request(server, '/config.json', code)[0] == 404
        for action, value in [('speak', 'hola'), ('phrase', 0), ('profile', 0), ('sound', 0), ('stop', '')]:
            assert request(server, '/command', code, {'action': action, 'value': value})[0] == 200
        assert len(commands) == 5
        assert request(server, '/command', code, {'action': 'speak', 'value': 'x' * (movil.MAX_TEXT + 1)})[0] == 400
        assert request(server, '/command', code, {'action': 'sound', 'value': 7})[0] == 400
        server.regenerar()
        assert request(server, '/state', code)[0] == 403
        assert request(server, '/state', server.codigo)[0] == 200
    finally:
        server.cerrar()


def test_rate_limit():
    server = movil.ServidorMovil(lambda a, v: None, host='127.0.0.1', puerto=0, rate=2)
    try:
        assert request(server, '/state', 'bad')[0] == 403
        assert request(server, '/state', server.codigo)[0] == 200
        assert request(server, '/state', server.codigo)[0] == 429
    finally:
        server.cerrar()
