"""Sentence splitting and bounded producer/consumer audio preparation."""
import queue
import re
import threading

_ABBREVIATIONS = {
    # Spanish
    'sr', 'sra', 'sres', 'srta', 'dr', 'dra', 'drs', 'prof', 'profa', 'lic', 'ing', 'arq',
    'ud', 'uds', 'vd', 'vds', 'd', 'dña', 'sto', 'sta', 'etc', 'ej', 'p.ej', 'pág', 'págs',
    'pag', 'pags', 'núm', 'num', 'nro', 'n', 'nº', 'tel', 'telf', 'av', 'avda', 'c', 'apdo',
    'aprox', 'art', 'arts', 'cap', 'caps', 'vol', 'vols', 'fig', 'figs', 'ed', 'edit', 'cía',
    'admón', 'depto', 'dpto', 'izq', 'izda', 'dcha', 'dcho', 'máx', 'mín', 'ee', 'uu', 'cc',
    'a.m', 'p.m', 'a.c', 'd.c', 'aa', 'vv',
    # English
    'mr', 'mrs', 'ms', 'st', 'jr', 'vs', 'e.g', 'i.e', 'approx', 'dept',
    'inc', 'ltd', 'co', 'corp', 'u.s', 'u.k', 'p'}


def frases(texto):
    result = []
    start = 0
    # Closing quotes, brackets and Markdown marks (**bold**, _italic_,
    # `code`, ~~strike~~) may follow the punctuation.
    for match in re.finditer(r'[.!?]+[\"\'»”)\]*_`~]*(?=\s|$)', texto):
        end = match.end()
        # Look behind the punctuation, not just inside the matched punctuation.
        before = texto[start:match.end()].rstrip('"\'»”)]*_`~')
        word = re.search(r'([\w.]+)\.$', before)
        if match.group().startswith('.') and word:
            name = word.group(1).casefold()
            # Known abbreviations, single letters (initials) and dotted forms
            # such as «p.ej.» or «e.g.» do not end a sentence.
            if (name in _ABBREVIATIONS or (len(name) == 1 and name.isalpha())
                    or re.fullmatch(r'[^\W\d_]+(?:\.[^\W\d_]+)+', name)):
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
