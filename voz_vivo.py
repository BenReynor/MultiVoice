"""Low-latency microphone processing through the virtual PulseAudio sink."""
import shutil
import subprocess
import sys

import efectos
import virtualmic
from idioma import t

# A speed change accumulates or exhausts buffered audio in a continuous stream.
NO_EN_DIRECTO = {
    'velocidad': 'Changing speed changes the duration of the live audio stream.',
}


def disponibles():
    return [item for item in efectos.catalogo() if item['id'] not in NO_EN_DIRECTO]


def cadena_compatible(chain):
    return [item for item in efectos.normalizar(chain) if item['id'] not in NO_EN_DIRECTO]


def aviso(mic_ids, platform=None):
    if not (platform or sys.platform).startswith('linux'):
        return t('Live voice is only available on Linux with PulseAudio or PipeWire.')
    if len(mic_ids) < 2 or not shutil.which('pactl') or not shutil.which('ffmpeg'):
        return t('Live voice requires PulseAudio or PipeWire, a virtual microphone and system FFmpeg.')
    try:
        result = subprocess.run(['ffmpeg', '-hide_banner', '-devices'], capture_output=True,
                                text=True, timeout=5)
        if result.returncode or not any(line.split()[:2] == ['DE', 'pulse']
                                        for line in result.stdout.splitlines()):
            return t('System FFmpeg must support PulseAudio input and output.')
        info = virtualmic._pactl('info')
        if info.returncode:
            return t('Live voice requires a running PulseAudio or PipeWire server.')
        if not shutil.which('paplay'):
            if 'pipewire' not in (info.stdout or '').lower() or not shutil.which('pw-play'):
                return t('Install paplay to send synthesized speech to the virtual microphone.')
    except (OSError, subprocess.TimeoutExpired):
        return t('Live voice requires a running PulseAudio or PipeWire server.')
    return ''


def comando(source, chain, volume=100, executable='ffmpeg', listen=False):
    """FFmpeg command for live voice; with `listen`, also to your speakers or headphones."""
    if not source or source == virtualmic.MIC_SOURCE or source.endswith('.monitor'):
        raise ValueError('Invalid microphone')
    filters = efectos.cadena(cadena_compatible(chain))
    filters = ','.join(filter(None, (filters, f'volume={max(0, min(100, int(volume)))/100:.2f}')))
    head = [executable, '-hide_banner', '-loglevel', 'error', '-nostdin',
            '-fflags', 'nobuffer', '-f', 'pulse', '-fragment_size', '960', '-i', source]
    to_virtual = ['-flush_packets', '1', '-f', 'pulse', '-device', virtualmic.MIC_SINK,
                  '-buffer_duration', '30', 'MultiVoice live voice']
    if not listen:
        return head + ['-af', filters] + to_virtual
    # One capture, two outputs: the virtual microphone and the default output device.
    return head + ['-filter_complex', f'[0:a]{filters},asplit=2[mic][ear]',
                   '-map', '[mic]'] + to_virtual + [
                   '-map', '[ear]', '-flush_packets', '1', '-f', 'pulse',
                   '-buffer_duration', '30', 'MultiVoice live voice (listening)']


class VozVivo:
    def __init__(self):
        self.process = None

    def start(self, source, chain, volume=100, listen=False):
        self.stop()
        self.process = subprocess.Popen(comando(source, chain, volume, listen=listen),
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)

    def stop(self):
        process, self.process = self.process, None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
