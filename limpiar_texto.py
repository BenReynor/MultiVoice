"""Prepare chat text for speech while preserving voice-lab tags."""
import base64
import functools
import gzip
import json
import re
import unicodedata

from emoji_datos import DATOS

DEFAULTS = {'clean_links': True, 'clean_repetitions': True,
            'clean_formatting': True, 'clean_spaces': True, 'remove_emoji': False}
TAG = re.compile(r'\[/?(?:voz|voice|pausa|pause|sonido|sound|efecto|effect)(?::[^\]\n]*)?\]', re.I)
URL = re.compile(r'(?i)\b(?:https?://|www\.)[^\s<>\[\]*_~|`]+')

# Unicode 17.0 Emoji property (UNICODE-LICENSE.txt).
# https://www.unicode.org/Public/17.0.0/ucd/emoji/emoji-data.txt
# ASCII digits, # and * only count as emojis in keycap sequences.
_EMOJI_BASE = (
    r'[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2194-\u2199\u21a9-\u21aa\u231a-\u231b\u2328\u23cf'
    r'\u23e9-\u23f3\u23f8-\u23fa\u24c2\u25aa-\u25ab\u25b6\u25c0\u25fb-\u25fe\u2600-\u2604\u260e'
    r'\u2611\u2614-\u2615\u2618\u261d\u2620\u2622-\u2623\u2626\u262a\u262e-\u262f\u2638-\u263a'
    r'\u2640\u2642\u2648-\u2653\u265f-\u2660\u2663\u2665-\u2666\u2668\u267b\u267e-\u267f'
    r'\u2692-\u2697\u2699\u269b-\u269c\u26a0-\u26a1\u26a7\u26aa-\u26ab\u26b0-\u26b1\u26bd-\u26be'
    r'\u26c4-\u26c5\u26c8\u26ce-\u26cf\u26d1\u26d3-\u26d4\u26e9-\u26ea\u26f0-\u26f5\u26f7-\u26fa'
    r'\u26fd\u2702\u2705\u2708-\u270d\u270f\u2712\u2714\u2716\u271d\u2721\u2728\u2733-\u2734'
    r'\u2744\u2747\u274c\u274e\u2753-\u2755\u2757\u2763-\u2764\u2795-\u2797\u27a1\u27b0\u27bf'
    r'\u2934-\u2935\u2b05-\u2b07\u2b1b-\u2b1c\u2b50\u2b55\u3030\u303d\u3297\u3299\U0001f004'
    r'\U0001f0cf\U0001f170-\U0001f171\U0001f17e-\U0001f17f\U0001f18e\U0001f191-\U0001f19a'
    r'\U0001f1e6-\U0001f1ff\U0001f201-\U0001f202\U0001f21a\U0001f22f\U0001f232-\U0001f23a'
    r'\U0001f250-\U0001f251\U0001f300-\U0001f321\U0001f324-\U0001f393\U0001f396-\U0001f397'
    r'\U0001f399-\U0001f39b\U0001f39e-\U0001f3f0\U0001f3f3-\U0001f3f5\U0001f3f7-\U0001f4fd'
    r'\U0001f4ff-\U0001f53d\U0001f549-\U0001f54e\U0001f550-\U0001f567\U0001f56f-\U0001f570'
    r'\U0001f573-\U0001f57a\U0001f587\U0001f58a-\U0001f58d\U0001f590\U0001f595-\U0001f596'
    r'\U0001f5a4-\U0001f5a5\U0001f5a8\U0001f5b1-\U0001f5b2\U0001f5bc\U0001f5c2-\U0001f5c4'
    r'\U0001f5d1-\U0001f5d3\U0001f5dc-\U0001f5de\U0001f5e1\U0001f5e3\U0001f5e8\U0001f5ef'
    r'\U0001f5f3\U0001f5fa-\U0001f64f\U0001f680-\U0001f6c5\U0001f6cb-\U0001f6d2'
    r'\U0001f6d5-\U0001f6d8\U0001f6dc-\U0001f6e5\U0001f6e9\U0001f6eb-\U0001f6ec\U0001f6f0'
    r'\U0001f6f3-\U0001f6fc\U0001f7e0-\U0001f7eb\U0001f7f0\U0001f90c-\U0001f93a'
    r'\U0001f93c-\U0001f945\U0001f947-\U0001f9ff\U0001fa70-\U0001fa7c\U0001fa80-\U0001fa8a'
    r'\U0001fa8e-\U0001fac6\U0001fac8\U0001facd-\U0001fadc\U0001fadf-\U0001faea'
    r'\U0001faef-\U0001faf8]'
)
_SKIN_TONE = r'[\U0001f3fb-\U0001f3ff]'
_EMOJI_PART = rf'{_EMOJI_BASE}(?!\ufe0e)\ufe0f?{_SKIN_TONE}?'
EMOJI = re.compile(
    r'[0-9#*]\ufe0f?\u20e3'
    r'|[\U0001f1e6-\U0001f1ff]{2}'
    r'|\U0001f3f4[\U000e0020-\U000e007e]+\U000e007f'
    rf'|{_EMOJI_PART}(?:\u200d{_EMOJI_PART})*'
)


@functools.lru_cache(maxsize=16)
def _names(language):
    language = (language or 'en').replace('_', '-').lower()
    key = next((k for k in DATOS if k.lower() == language), None)
    parent = language.rpartition('-')[0]
    if not key:
        return _names(parent or 'en')
    names = json.loads(gzip.decompress(base64.b85decode(DATOS[key])).decode())
    if parent:
        return _names(parent) | names
    return names


def _emoji(match, language, remove):
    if remove:
        return ' '
    value = match.group().replace('\ufe0f', '')
    names = _names(language)
    name = names.get(value) or names.get(re.sub(_SKIN_TONE, '', value))
    if not name:
        name = names.get(value[0])
    if not name:
        name = unicodedata.name(value[0], 'emoji').lower().replace('_', ' ')
    return ' ' + name + ' '


def quitar_enlaces_markdown(text, cfg):
    if not cfg.get('clean_formatting', True):
        return text
    return re.sub(r'\[([^\]\n]+)\]\(((?:https?://|www\.)[^\s)]+)\)',
                  lambda m: m.group(2) if cfg.get('clean_links', True)
                  else m.group(1) + ' ' + m.group(2), text, flags=re.I)


def _clean_part(text, cfg, language):
    text = quitar_enlaces_markdown(text, cfg)
    if cfg.get('clean_links', True):
        def link(match):
            value = match.group()
            tail = ''
            while value and value[-1] in '.,!?;:':
                tail = value[-1] + tail
                value = value[:-1]
            return ('enlace' if language.startswith('es') else 'link') + tail
        text = URL.sub(link, text)
    text = EMOJI.sub(lambda m: _emoji(m, language, cfg.get('remove_emoji', False)), text)
    if cfg.get('clean_formatting', True):
        text = re.sub(r'<@!?\d+>', ' ', text)
        for marker in ('**', '__', '~~', '||', '`', '*', '_'):
            pattern = re.escape(marker) + r'(.+?)' + re.escape(marker)
            text = re.sub(pattern, r'\1', text, flags=re.DOTALL)
    if cfg.get('clean_repetitions', True):
        text = re.sub(r'(?i)\b((?:ja|je|ji|jo|ju)){3,}\b', lambda m: m.group()[:4], text)
        text = re.sub(r'([^\w\s])\1{2,}', r'\1', text)
        text = re.sub(r'([^\W\d_])\1{2,}', r'\1\1', text, flags=re.I)
    return text


def limpiar(text, cfg=None, language='en'):
    """Clean text according to settings; tags are returned byte-for-byte."""
    cfg = cfg or {}
    language = (language or 'en').lower()
    parts = re.split('(' + TAG.pattern + ')', text, flags=re.I)
    for index, part in enumerate(parts):
        if not TAG.fullmatch(part):
            part = _clean_part(part, cfg, language)
            if cfg.get('clean_spaces', True):
                part = re.sub(r'\s+', ' ', part)
            parts[index] = part
    result = ''.join(parts)
    return result.strip() if cfg.get('clean_spaces', True) else result
