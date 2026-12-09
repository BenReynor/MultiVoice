"""Bounded, authenticated chat input and deterministic voice selection."""
import hashlib
import re
import threading
from collections import deque

import limpiar_texto


def voz_autor(author, voices):
    if not voices:
        return None
    digest = hashlib.sha256(author.casefold().encode('utf-8')).digest()
    return voices[int.from_bytes(digest, 'big') % len(voices)]


class LectorChat:
    def __init__(self, pending=lambda: 0):
        self.lock = threading.RLock()
        self.pending = pending
        self.items = deque()
        self.dropped = 0
        self.config = {}

    def configure(self, config):
        with self.lock:
            self.config = dict(config)
            if not self.config.get('enabled', False):
                self.items.clear()

    def recibir(self, author, text):
        with self.lock:
            cfg = self.config
            if not cfg.get('enabled', False):
                return 'disabled'
            author = author.strip()[:100]
            if not author or not text.strip():
                return 'invalid'
            if author.casefold() in {s.strip().casefold() for s in cfg.get('ignored', [])}:
                return 'filtered'
            if any(word.strip().casefold() in text.casefold() for word in cfg.get('blocked', []) if word.strip()):
                return 'filtered'
            text = text[:cfg.get('max_length', 500)]
            if cfg.get('remove_links', True):
                text = limpiar_texto.URL.sub(' ', text)
            text = limpiar_texto.limpiar(text, {'clean_links': False, 'remove_emoji': cfg.get('remove_emoji', True)})
            if not text:
                return 'filtered'
            if len(self.items) + self.pending() >= cfg.get('max_queue', 10):
                self.dropped += 1
                return 'full'
            # Chat is plain text; remote senders cannot inject voice-lab commands.
            text = re.sub(r'[\[\]]', '', text)
            author = re.sub(r'[\[\]]', '', author)
            self.items.append((author, text))
            return 'accepted'

    def drain(self, consume):
        with self.lock:
            while self.items:
                consume(*self.items.popleft())

    def clear(self):
        with self.lock:
            self.items.clear()
