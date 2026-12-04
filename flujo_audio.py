"""Sentence splitting and bounded producer/consumer audio preparation."""
import queue
import re
import threading

_ABBREVIATIONS = {'sr', 'sra', 'srta', 'dr', 'dra', 'prof', 'profa', 'etc', 'p.ej', 'ej',
                  'mr', 'mrs', 'ms', 'drs', 'ud', 'uds', 'vs', 'art'}


def frases(texto):
    result = []
    start = 0
    for match in re.finditer(r'[.!?]+[\"\'»”)]*(?=\s|$)', texto):
        end = match.end()
        # Look behind the punctuation, not just inside the matched punctuation.
        before = texto[start:match.end()].rstrip('"\'»”)')
        word = re.search(r'([\w.]+)\.$', before)
        if match.group().startswith('.') and word:
            name = word.group(1).casefold()
            if name in _ABBREVIATIONS or (len(name) == 1 and name.isalpha()):
                continue
        part = texto[start:end].strip()
        if part:
            result.append(part)
        start = end
    tail = texto[start:].strip()
    if tail:
        result.append(tail)
    return result


def producir(items, render, cancelled):
    """Yield results in order, starting immediately, with at most two queued."""
    pending = queue.Queue(maxsize=1)
    done = object()
    stopped = threading.Event()

    def is_cancelled():
        return stopped.is_set() or cancelled()

    def put(value):
        while not is_cancelled():
            try:
                pending.put(value, timeout=.05)
                return True
            except queue.Full:
                pass
        return False

    def worker():
        try:
            for item in items:
                if is_cancelled():
                    break
                value = render(item)
                if value is not None and not put((value, None)):
                    break
        except Exception as exc:
            put((None, exc))
        finally:
            put((done, None))

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    try:
        while not is_cancelled():
            try:
                value, error = pending.get(timeout=.05)
            except queue.Empty:
                continue
            if error:
                raise error
            if value is done:
                break
            yield value
    finally:
        # Rendering uses the caller's temporary directory; finish before removal.
        stopped.set()
        thread.join()
