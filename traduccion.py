"""Translation services and target voice selection."""
import json
import re
import threading
from collections import OrderedDict
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import etiquetas
from tts_engine import ROBOT_VOICE

GOOGLE_URL = "https://translate.googleapis.com/translate_a/single"


class Traductor:
    def __init__(self, limit=128):
        self.cache = OrderedDict()
        self.limit = limit
        self.lock = threading.Lock()

    def _request(self, text, target, url, key):
        if url:
            endpoint = url.rstrip("/") + "/translate"
            data = json.dumps({"q": text, "source": "auto", "target": target,
                               "format": "text", "api_key": key}).encode("utf-8")
            request = Request(endpoint, data=data, headers={"Content-Type": "application/json"})
        else:
            params = urlencode({"client": "gtx", "sl": "auto", "tl": target,
                                "dt": "t", "q": text})
            request = Request(GOOGLE_URL + "?" + params, headers={"User-Agent": "MultiVoice/1.0"})
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read(1024 * 1024).decode("utf-8"))
        result = payload["translatedText"] if url else "".join(row[0] for row in payload[0] if row[0])
        if not isinstance(result, str) or not result.strip():
            raise ValueError("Empty translation")
        return result

    def traducir(self, text, target, cfg):
        url = str(cfg.get("libretranslate_url", "")).strip()
        key = str(cfg.get("libretranslate_key", ""))
        rules = cfg.get("pronunciacion", {}).get("rules", [])
        patterns = []
        for rule in rules:
            name = rule.get("text", "")
            if name:
                pattern = re.escape(name)
                patterns.append(r"(?<!\w)" + pattern + r"(?!\w)" if rule.get("whole", True) else pattern)
        # Use the same bracket parser as speech, retaining each original match.
        patterns.insert(0, etiquetas.PATRON.pattern)
        pattern = re.compile("|".join(patterns), re.I)
        parts = []
        pos = 0
        for match in pattern.finditer(text):
            parts.extend((text[pos:match.start()], match.group()))
            pos = match.end()
        parts.append(text[pos:])
        for i in range(0, len(parts), 2):
            part = parts[i]
            if not part.strip():
                continue
            match = re.match(r"(\s*)(.*?)(\s*)$", part, re.S)
            before, body, after = match.groups()
            cache_key = (body, target, url, key)
            with self.lock:
                result = self.cache.get(cache_key)
                if result is not None:
                    self.cache.move_to_end(cache_key)
            if result is None:
                result = self._request(body, target, url, key)
                with self.lock:
                    self.cache[cache_key] = result
                    self.cache.move_to_end(cache_key)
                    while len(self.cache) > self.limit:
                        self.cache.popitem(last=False)
            parts[i] = before + result + after
        return "".join(parts)


def _idioma_base(value):
    return value.replace("_", "-").split("-", 1)[0].lower()


def idioma_voz(voice):
    if voice.get("id") == ROBOT_VOICE:
        return "es"
    return _idioma_base(voice.get("language") or voice.get("locale") or voice.get("id", ""))


def elegir_voz(job, target, voices, favorites, cfg=None):
    """Keep the profile voice or try favorites in saved order before Edge."""
    lang = _idioma_base(target)
    if _idioma_base(job.get("voice_language", "")) == lang:
        return job
    favorites = favorites if isinstance(favorites, list) else []
    matches = {}
    first_edge = None
    for voice in voices:
        if voice.get("requires_download") or idioma_voz(voice) != lang:
            continue
        if first_edge is None and voice["engine"] == "edge":
            first_edge = voice
        if voice["id"] in favorites:
            matches.setdefault(voice["id"], voice)
            if voice["id"] == favorites[0]:
                break
    chosen = next((matches[voice_id] for voice_id in favorites if voice_id in matches), first_edge)
    if chosen is None:
        return job

    engine = chosen["engine"]
    old = job.get("opts", {})
    rate, pitch, volume = (old.get(name, 0) for name in ("rate", "pitch", "volume"))
    if engine == "gtts":
        opts = {"lang": chosen["id"], "slow": old.get("slow", False)}
    elif engine == "robot":
        cfg = cfg or {}
        opts = {"voice": chosen["id"],
                "robot_speed": old.get("robot_speed", cfg.get("robot_speed") or round(80 + (rate + 50) * 1.1)),
                "robot_pitch": old.get("robot_pitch", cfg.get("robot_pitch") or round(30 + pitch * 0.6)),
                "volume": cfg.get("robot_volume") or volume,
                "robot_metal": old.get("robot_metal", float(cfg.get("robot_metal", 70)) / 100)}
    else:
        opts = {"voice": chosen["id"], "rate": rate, "pitch": pitch, "volume": volume}
    opts["efectos"] = old.get("efectos", [])
    return dict(job, engine=engine, opts=opts, voice_label=chosen["label"], voice_language=lang)
