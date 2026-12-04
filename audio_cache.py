"""Bounded, persistent cache for synthesized audio."""
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time


class AudioCache:
    def __init__(self, directory, max_bytes=200 * 1024 * 1024):
        self.directory = directory
        self.max_bytes = max(0, int(max_bytes))
        self.lock = threading.RLock()

    @staticmethod
    def key(engine, options, text):
        data = json.dumps([engine, options, text], sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(data.encode('utf-8')).hexdigest()

    def contiene(self, engine, options, text):
        return os.path.exists(os.path.join(self.directory, self.key(engine, options, text) + '.wav'))

    def get(self, engine, options, text, destination):
        with self.lock:
            path = os.path.join(self.directory, self.key(engine, options, text) + '.wav')
            try:
                shutil.copyfile(path, destination)
                return True
            except OSError:
                return False

    def put(self, engine, options, text, source):
        with self.lock:
            try:
                os.makedirs(self.directory, exist_ok=True)
                size = os.path.getsize(source)
                if size > self.max_bytes:
                    return
                fd, tmp = tempfile.mkstemp(dir=self.directory, suffix='.tmp')
                os.close(fd)
                try:
                    shutil.copyfile(source, tmp)
                    path = os.path.join(self.directory, self.key(engine, options, text) + '.wav')
                    os.replace(tmp, path)
                    os.utime(path, (time.time(), time.time()))
                    self.trim()
                finally:
                    if os.path.exists(tmp):
                        os.unlink(tmp)
            except OSError:
                pass

    def trim(self):
        with self.lock:
            try:
                entries = [(e.stat().st_mtime_ns, e.path, e.stat().st_size)
                           for e in os.scandir(self.directory) if e.name.endswith('.wav') and e.is_file()]
                total = sum(e[2] for e in entries)
                for _, path, size in sorted(entries):
                    if total <= self.max_bytes:
                        break
                    os.unlink(path)
                    total -= size
            except OSError:
                pass

    def clear(self):
        with self.lock:
            try:
                for entry in os.scandir(self.directory):
                    if entry.name.endswith('.wav') and entry.is_file():
                        os.unlink(entry.path)
            except FileNotFoundError:
                pass
