"""Ordered, serializable audio effects and their FFmpeg filter chains."""
import math

from idioma import t

# Translation happens on access, after the application selects its language.
_DATOS = [
    ('tono', 'Pitch', 'Pitch and rhythm'), ('velocidad', 'Speed', 'Pitch and rhythm'),
    ('vibrato', 'Vibrato', 'Pitch and rhythm'), ('temblor', 'Tremolo', 'Pitch and rhythm'),
    ('robot', 'Robot', 'Robots'), ('alien', 'Alien', 'Robots'),
    ('8bits', '8-bit', 'Robots'), ('distorsion', 'Distortion', 'Robots'),
    ('radio_militar', 'Military radio', 'Robots'),
    ('demonio', 'Demon', 'Characters'), ('ardilla', 'Chipmunk', 'Characters'),
    ('gigante', 'Giant', 'Characters'), ('fantasma', 'Ghost', 'Characters'),
    ('susurro', 'Whisper', 'Characters'), ('coro', 'Choir', 'Characters'),
    ('eco', 'Echo', 'Places'), ('cueva', 'Cave', 'Places'),
    ('sala', 'Room', 'Places'), ('catedral', 'Cathedral', 'Places'),
    ('bano', 'Bathroom', 'Places'), ('bajo_agua', 'Underwater', 'Places'),
    ('exterior', 'Outdoors', 'Places'), ('telefono', 'Telephone', 'Devices'),
    ('radio_vieja', 'Old radio', 'Devices'), ('megafono', 'Megaphone', 'Devices'),
    ('walkie_talkie', 'Walkie-talkie', 'Devices'), ('estadio', 'Stadium', 'Devices'),
]


def catalogo():
    return [{'id': ident, 'nombre': t(nombre), 'categoria': t(categoria),
             'intensidad': {'min': 0, 'max': 100}} for ident, nombre, categoria in _DATOS]


def normalizar(lista):
    if not isinstance(lista, list):
        return []
    validos = tuple(item[0] for item in _DATOS)
    salida = []
    for efecto in lista:
        if not isinstance(efecto, dict) or efecto.get('id') not in validos:
            continue
        try:
            intensidad = float(efecto.get('intensidad', 0))
            if not math.isfinite(intensidad):
                intensidad = 0
        except (ValueError, TypeError):
            intensidad = 0
        salida.append({'id': efecto['id'], 'intensidad': max(0, min(100, intensidad))})
    return salida


def metal(intensidad):
    """Original robot filter, including its characteristic sound at zero metal."""
    m = max(0.0, min(100.0, float(intensidad))) / 100
    factor = 0.72 - 0.30 * m
    return (f'asetrate=22050*{factor:.4f},aresample=44100,atempo={1/factor:.4f},'
            f'acompressor=threshold=-25dB:ratio=8:attack=5:release=140,'
            f'chorus={0.5*(0.2+0.8*m):.3f}:{0.8+0.2*m:.3f}:{40+140*m:.1f}:'
            f'{0.7*m:.3f}:{0.4+0.5*m:.3f}:{0.3+0.7*m:.3f},'
            f'acrusher=bits=10:mode=log:mix={max(0, 0.45*m-0.15):.3f}')


def _echo_decay(value):
    # FFmpeg rejects zero decay, including values rounded to zero.
    return f'{max(0.001, value):.3f}'


def filtro(ident, intensidad):
    x = max(0, min(100, float(intensidad))) / 100
    if ident == 'robot':
        return 'aresample=22050,' + metal(intensidad)
    if not x:
        return 'anull'
    # The dry signal remains present for time-based effects.
    filtros = {
        'tono': f'asetrate=44100*{1+x:.4f},aresample=44100,atempo={1/(1+x):.4f}',
        'velocidad': f'atempo={1+x:.4f}',
        'vibrato': f'vibrato=f=5:d={x:.3f}',
        'temblor': f'tremolo=f=5:d={max(0.001,x):.3f}',
        'alien': f'vibrato=f=8:d={x:.3f},aphaser=type=t:decay={0.99*x:.3f}',
        '8bits': f'acrusher=bits=8:mode=lin:mix={x:.3f}',
        'distorsion': f'asoftclip=type=tanh:threshold={1-0.9*x:.3f}',
        'radio_militar': f'highpass=f={300*x+20:.0f},lowpass=f={20000-17000*x:.0f},acrusher=bits=8:mix={x:.3f}',
        'demonio': (f'asetrate=44100*{1-0.4*x:.4f},aresample=44100,'
                    f'atempo={1/(1-0.4*x):.4f},acrusher=bits=8:mix={x/2:.3f}'),
        'ardilla': f'asetrate=44100*{1+x:.4f},aresample=44100,atempo={1/(1+x):.4f}',
        'gigante': f'asetrate=44100*{1-0.45*x:.4f},aresample=44100,atempo={1/(1-0.45*x):.4f}',
        'fantasma': f'vibrato=f=4:d={x/2:.3f},aecho=0.8:0.8:90:{_echo_decay(0.5*x)}',
        'susurro': f'lowpass=f={20000-16000*x:.0f},volume={1-0.5*x:.3f}',
        'coro': f'chorus=0.5:0.9:50:{0.5*x:.3f}:0.4:0.5',
        'eco': f'aecho=0.8:0.8:200:{_echo_decay(0.6*x)}',
        'cueva': f'aecho=0.8:0.7:300|600:{_echo_decay(0.5*x)}|{_echo_decay(0.3*x)}',
        'sala': f'aecho=0.8:0.8:45:{_echo_decay(0.35*x)}',
        'catedral': f'aecho=0.8:0.7:150|350|700:{_echo_decay(0.5*x)}|{_echo_decay(0.4*x)}|{_echo_decay(0.3*x)}',
        'bano': f'aecho=0.8:0.8:35|70:{_echo_decay(0.4*x)}|{_echo_decay(0.2*x)}',
        'bajo_agua': f'lowpass=f={20000-19000*x:.0f},vibrato=f=3:d={x/4:.3f}',
        'exterior': f'highpass=f={20+180*x:.0f}',
        'telefono': f'highpass=f={20+280*x:.0f},lowpass=f={20000-16600*x:.0f}',
        'radio_vieja': f'highpass=f={20+380*x:.0f},lowpass=f={20000-17000*x:.0f},acrusher=bits=8:mix={x/2:.3f}',
        'megafono': f'highpass=f={20+480*x:.0f},asoftclip=type=tanh:threshold={1-0.8*x:.3f}',
        'walkie_talkie': (f'highpass=f={20+380*x:.0f},lowpass=f={20000-17500*x:.0f},'
                          f'acompressor=threshold=-20dB:ratio={1+7*x:.3f}'),
        'estadio': f'aecho=0.8:0.7:120|250|500:{_echo_decay(0.4*x)}|{_echo_decay(0.3*x)}|{_echo_decay(0.2*x)}',
    }
    if ident not in filtros:
        raise ValueError(f'Unknown effect: {ident}')
    # Fixed-rate pitch filters must receive audio at the rate they assume.
    return ('aresample=44100,' if ident in ('tono', 'demonio', 'ardilla', 'gigante') else '') + filtros[ident]


def cadena(lista):
    return ','.join(filtro(e['id'], e['intensidad']) for e in normalizar(lista))
