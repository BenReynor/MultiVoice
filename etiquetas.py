"""Inline speech commands and continuous audio assembly."""
import math
import os
import re
import wave
from types import SimpleNamespace

import efectos
import soundboard
import tts_engine
from idioma import t

PATRON = re.compile(r'\[([^\[\]]+)\]')
_ALIAS = {'voz': 'voice', 'voice': 'voice', 'pausa': 'pause', 'pause': 'pause',
          'sonido': 'sound', 'sound': 'sound', 'efecto': 'effect', 'effect': 'effect'}


def analizar(texto):
    """Return ordered segments and diagnostics; effect blocks cannot nest."""
    tramos, avisos = [], []
    voz = efecto = None
    pos = 0
    for match in PATRON.finditer(texto):
        if match.start() > pos:
            tramos.append(('text', texto[pos:match.start()], voz, efecto))
        raw = match.group(1).strip()
        closing = raw.startswith('/')
        key, sep, value = raw.lstrip('/').partition(':')
        kind = _ALIAS.get(key.strip().casefold())
        value = value.strip()
        if closing and kind == 'effect' and not sep and efecto:
            efecto = None
        elif not closing and sep and value and kind == 'voice':
            voz = value
        elif not closing and sep and value and kind == 'sound':
            tramos.append(('sound', value, voz, efecto))
        elif not closing and sep and value and kind == 'pause':
            try:
                seconds = float(value)
                if not math.isfinite(seconds) or not 0 <= seconds <= 3600:
                    raise ValueError
                tramos.append(('pause', seconds, voz, efecto))
            except ValueError:
                avisos.append(match.group())
        elif not closing and sep and value and kind == 'effect' and efecto is None:
            ident = value.casefold()
            if ident in {item[0] for item in efectos._DATOS}:
                efecto = ident
            else:
                avisos.append(match.group())
        else:
            avisos.append(match.group())
        pos = match.end()
    if pos < len(texto):
        tramos.append(('text', texto[pos:], voz, efecto))
    if efecto:
        avisos.append('[effect:' + efecto + ']')
    return tramos, avisos


def _perfil(p):
    engine = p.get('engine', 'edge')
    voice = p.get('voice', '')
    if voice == tts_engine.ROBOT_VOICE:
        engine = 'robot'
    rate, pitch, volume = (p.get(k, 0) for k in ('rate', 'pitch', 'volume'))
    if engine == 'robot':
        opts = {'voice': voice, 'robot_speed': max(40, min(450, round(80 + (rate + 50) * 1.1))),
                'robot_pitch': max(1, min(99, round(30 + pitch * .6))),
                'robot_metal': p.get('metal', 0) / 100, 'volume': volume}
    elif engine == 'gtts':
        opts = {'lang': voice, 'slow': False}
    else:
        opts = {'voice': voice, 'rate': rate, 'pitch': pitch, 'volume': volume}
    opts['efectos'] = list(p.get('efectos', []))
    return engine, opts


def combinar(tramos, job, cfg, directorio, pronunciar, sintetizar, sound_dir):
    """Render all segments, then concatenate them in a single decoded stream."""
    paths, avisos = [], []
    profiles = cfg.get('profiles', {})
    sounds = cfg.get('soundboard', [])
    for kind, value, voice, effect in tramos:
        path = os.path.join(directorio, f'part{len(paths)}.wav')
        if kind == 'pause':
            if not value:
                continue
            with wave.open(path, 'wb') as wav:
                wav.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
                chunk = b'\0' * (48000 * 4)
                frames = int(value * 48000)
                while frames:
                    n = min(frames, 48000)
                    wav.writeframesraw(chunk[:n * 4])
                    frames -= n
        elif kind == 'sound':
            entry = next ( (s for s in sounds if s.get('name', '').casefold() == value.casefold()), None)
            source = soundboard.ruta_sonido(sound_dir, entry) if entry else None
            if not source or not os.path.isfile(source):
                avisos.append(t('Unknown sound: {name}', name=value))
                continue
            path = source
        else:
            if not value.strip():
                continue
            engine, opts = job['engine'], dict(job['opts'])
            if voice:
                profile = next((p for n, p in profiles.items() if n.casefold() == voice.casefold()), None)
                if profile is None:
                    avisos.append(t('Unknown profile: {name}', name=voice))
                else:
                    engine, opts = _perfil(profile)
            opts['normalize'] = cfg.get('normalize_audio', True)
            if effect:
                opts['efectos'] = list(opts.get('efectos', [])) + [{'id': effect, 'intensidad': 70}]
            path = sintetizar(pronunciar(value), engine, SimpleNamespace(**opts), path)
        paths.append(path)
    if not paths:
        return None, avisos
    output = os.path.join(directorio, 'combined.wav')
    cmd = [tts_engine.ffmpeg_bin(), '-y']
    for path in paths:
        cmd += ['-i', path]
    filters = ';'.join(f'[{i}:a]aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo[a{i}]'
                       for i in range(len(paths)))
    filters += ';' + ''.join(f'[a{i}]' for i in range(len(paths))) + f'concat=n={len(paths)}:v=0:a=1[out]'
    result = tts_engine._run(cmd + ['-filter_complex', filters, '-map', '[out]', output], timeout=300)
    if result.returncode:
        raise RuntimeError(result.stderr or 'Audio concatenation failed')
    return output, avisos


def preparar_tramo(tramo, job, cfg, destino, sintetizar, sound_dir):
    """Render one segment, preserving profile and effect state."""
    kind, value, voice, effect = tramo
    if kind == 'pause':
        if not value:
            return None, []
        with wave.open(destino, 'wb') as wav:
            wav.setparams((2, 2, 48000, 0, 'NONE', 'not compressed'))
            frames = int(value * 48000)
            while frames:
                count = min(frames, 48000)
                wav.writeframesraw(b'\0' * (count * 4))
                frames -= count
        return destino, []
    if kind == 'sound':
        entry = next((s for s in cfg.get('soundboard', []) if s.get('name', '').casefold() == value.casefold()), None)
        path = soundboard.ruta_sonido(sound_dir, entry) if entry else None
        if not path or not os.path.isfile(path):
            return None, [t('Unknown sound: {name}', name=value)]
        # Saved sounds, including those from packs, may use a different format.
        return tts_engine._final_audio(path, destino), []
    if not value.strip():
        return None, []
    engine, opts = job['engine'], dict(job['opts'])
    warnings = []
    if voice:
        profile = next((p for n, p in cfg.get('profiles', {}).items() if n.casefold() == voice.casefold()), None)
        if profile is None:
            warnings.append(t('Unknown profile: {name}', name=voice))
        else:
            engine, opts = _perfil(profile)
    opts['normalize'] = cfg.get('normalize_audio', True)
    if effect:
        opts['efectos'] = list(opts.get('efectos', [])) + [{'id': effect, 'intensidad': 70}]
    return sintetizar(value, engine, SimpleNamespace(**opts), destino), warnings
