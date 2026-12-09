# ruff: noqa: E501
"""Small authenticated LAN remote; no filesystem is served."""
import hmac

import idioma
import json
import secrets
import socket
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

MAX_TEXT = 2000
MAX_BODY = 8192
RATE = 120


def direccion_local():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(('192.0.2.1', 80))
        return sock.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        sock.close()


class ServidorMovil:
    def __init__(self, callback, idioma='en', host='0.0.0.0', puerto=8765, rate=RATE, chat=None):
        self.callback = callback
        self.chat = chat
        self.idioma = idioma
        self.codigo = secrets.token_urlsafe(24)
        self.rate = rate
        self.visitas = defaultdict(deque)
        self.lock = threading.Lock()
        self.estado = {'phrases': [], 'profiles': [], 'sounds': [], 'active': ''}
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def responder(self, status, body=b'', tipo='application/json'):
                self.send_response(status)
                self.send_header('Content-Type', tipo + '; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(body)

            def autorizado(self):
                with owner.lock:
                    now = time.monotonic()
                    history = owner.visitas[self.client_address[0]]
                    while history and history[0] <= now - 60:
                        history.popleft()
                    if len(history) >= owner.rate:
                        self.responder(429)
                        return False
                    history.append(now)
                    code = self.headers.get('X-Access-Code', '')
                    if self.command == 'GET' and urlsplit(self.path).path == '/':
                        code = parse_qs(urlsplit(self.path).query).get('code', [''])[0]
                    if not hmac.compare_digest(code.encode('utf-8'), owner.codigo.encode('utf-8')):
                        self.responder(403)
                        return False
                return True

            def do_GET(self):
                if not self.autorizado():
                    return
                path = urlsplit(self.path).path
                if path == '/':
                    self.responder(200, pagina(owner.idioma).encode(), 'text/html')
                elif path == '/state':
                    with owner.lock:
                        body = json.dumps(owner.estado, ensure_ascii=False).encode()
                    self.responder(200, body)
                else:
                    self.responder(404)

            def do_POST(self):
                if not self.autorizado():
                    return
                if self.path not in ('/command', '/api/chat'):
                    self.responder(404)
                    return
                try:
                    length = int(self.headers.get('Content-Length', '0'))
                    if length <= 0 or length > MAX_BODY:
                        self.responder(413)
                        return
                    if self.headers.get_content_type() != 'application/json':
                        self.responder(415)
                        return
                    data = json.loads(self.rfile.read(length))
                    if self.path == '/api/chat':
                        author, text = data['author'], data['text']
                        if not isinstance(author, str) or not isinstance(text, str) or len(text) > MAX_TEXT:
                            self.responder(400)
                            return
                        result = owner.chat.recibir(author, text) if owner.chat else 'disabled'
                        status = {'accepted': 200, 'filtered': 200, 'disabled': 403, 'invalid': 400, 'full': 429}[result]
                        self.responder(status, json.dumps({'result': result}).encode())
                        return
                    action = data['action']
                    value = data.get('value', '')
                    if action == 'speak':
                        valid = isinstance(value, str) and 0 < len(value.strip()) <= MAX_TEXT
                    elif action in ('phrase', 'profile', 'sound'):
                        key = {'phrase': 'phrases', 'profile': 'profiles', 'sound': 'sounds'}[action]
                        with owner.lock:
                            valid = isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(owner.estado[key])
                    else:
                        valid = action == 'stop'
                    if not valid:
                        self.responder(400)
                        return
                    owner.callback(action, value)
                    self.responder(200, b'{}')
                except (ValueError, KeyError, TypeError, UnicodeDecodeError):
                    self.responder(400)

        self.http = ThreadingHTTPServer((host, puerto), Handler)
        self.http.daemon_threads = True
        self.puerto = self.http.server_address[1]
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()

    def actualizar(self, estado):
        with self.lock:
            self.estado = estado

    def regenerar(self):
        with self.lock:
            self.codigo = secrets.token_urlsafe(24)
        return self.codigo

    def cerrar(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()


def pagina(lang):
    english = {'title': 'Mobile control', 'speak': 'Speak', 'stop': 'Stop',
               'phrases': 'Quick phrases', 'profiles': 'Profile', 'sounds': 'Soundboard',
               'placeholder': 'Type your text', 'error': 'Connection error'}
    labels = {key: idioma._ES.get(value, value) if lang == 'es' else value
              for key, value in english.items()}
    labels_json = json.dumps(labels, ensure_ascii=True)
    return '''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>MultiVoice</title><style>body{font:16px system-ui;background:#20232a;color:#eee;margin:0}main{max-width:600px;margin:auto;padding:16px}textarea,select,button{font:inherit;box-sizing:border-box;border-radius:8px;padding:12px}textarea,select{width:100%;background:#30343d;color:white;border:1px solid #777}button{background:#5865f2;color:white;border:0;margin:4px;min-height:48px}#stop{background:#aa3444}h2{font-size:1.1em}</style></head><body><main><h1 id="title"></h1><textarea id="text" maxlength="2000" rows="4"></textarea><div><button id="speak"></button><button id="stop"></button></div><h2 id="profilesTitle"></h2><select id="profiles"></select><h2 id="phrasesTitle"></h2><div id="phrases"></div><h2 id="soundsTitle"></h2><div id="sounds"></div><p id="status" role="status"></p></main><script>
const L=LABELS, code=new URL(location.href).searchParams.get('code'); const $=id=>document.getElementById(id); $('title').textContent=L.title; $('text').placeholder=L.placeholder; $('speak').textContent=L.speak; $('stop').textContent=L.stop; $('profilesTitle').textContent=L.profiles; $('phrasesTitle').textContent=L.phrases; $('soundsTitle').textContent=L.sounds;
async function req(path,body){let r=await fetch(path,{method:body?'POST':'GET',headers:{'X-Access-Code':code,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});if(!r.ok)throw Error();return r.json()}
async function send(action,value){try{await req('/command',{action,value});$('status').textContent=''}catch(e){$('status').textContent=L.error}}
$('speak').onclick=()=>send('speak',$('text').value);$('stop').onclick=()=>send('stop');$('profiles').onchange=e=>send('profile',Number(e.target.value));
async function refresh(){try{let s=await req('/state');for(let key of ['phrases','sounds']){let el=$(key);el.replaceChildren();s[key].forEach((v,i)=>{let b=document.createElement('button');b.textContent=v;b.onclick=()=>send(key==='phrases'?'phrase':'sound',i);el.append(b)})}let p=$('profiles');p.replaceChildren();s.profiles.forEach((v,i)=>{let o=document.createElement('option');o.textContent=v;o.value=i;o.selected=v===s.active;p.append(o)})}catch(e){$('status').textContent=L.error}}refresh();setInterval(refresh,10000);
</script></body></html>'''.replace('LABELS', labels_json)
