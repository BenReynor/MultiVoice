"""First-run setup and a signal-based virtual microphone check."""
import math
import struct
import subprocess
import sys
import threading
import time
import wave
import tempfile
from pathlib import Path

import tkinter as tk

import customtkinter as ctk

import idioma
import perfiles
import tts_engine
from ajustes import app_guides
from idioma import t


class Steps:
    def __init__(self):
        self.index = 0

    def next(self):
        self.index = min(3, self.index + 1)
        return self.index

    def back(self):
        self.index = max(0, self.index - 1)
        return self.index


def has_signal(data):
    samples = struct.iter_unpack('<h', data[:len(data) // 2 * 2])
    values = [sample[0] for sample in samples]
    return bool(values) and max(map(abs, values)) > 500


def check_microphone(platform=None, runner=subprocess.run, popen=subprocess.Popen):
    platform = platform or sys.platform
    if platform.startswith('win'):
        return bool(tts_engine.find_vb_cable())
    if not platform.startswith('linux'):
        return False
    try:
        with tempfile.TemporaryDirectory(prefix='mv-test-') as tmp:
            tone = str(Path(tmp) / 'tone.wav')
            with wave.open(tone, 'wb') as wav:
                wav.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
                wav.writeframes(b''.join(struct.pack('<h', int(10000 * math.sin(2 * math.pi * 440 * i / 48000)))
                                        for i in range(48000)))
            capture = open(Path(tmp) / 'capture.raw', 'w+b')
            # Low latency: with parec's default buffer nothing reached the file
            # before it was stopped, so a working microphone tested as silent.
            recorder = popen(['parec', '--device=virtual-sink.monitor', '--format=s16le',
                              '--rate=48000', '--channels=1', '--latency-msec=20'], stdout=capture,
                             stderr=subprocess.DEVNULL)
            try:
                time.sleep(0.3)
                result = runner(['paplay', '--device=virtual-sink', tone],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
                time.sleep(0.3)
            finally:
                recorder.terminate()
                try:
                    recorder.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    recorder.kill()
                    recorder.communicate()
            capture.seek(0)
            data = capture.read()
            capture.close()
            return result.returncode == 0 and has_signal(data)
    except (OSError, subprocess.SubprocessError):
        return False


class SetupWizard:
    def __init__(self, app):
        self.app = app
        self.steps = Steps()
        self.win = app._modal(t('Setup'), 620, 530)
        self.win.protocol('WM_DELETE_WINDOW', self.finish)
        self.win.bind('<Escape>', lambda event: self.finish())
        self.body = ctk.CTkFrame(self.win, fg_color='transparent')
        self.body.pack(fill='both', expand=True, padx=24, pady=20)
        nav = ctk.CTkFrame(self.win, fg_color='transparent')
        nav.pack(fill='x', padx=24, pady=16)
        self.skip = ctk.CTkButton(nav, text=t('Skip setup'), command=self.finish)
        self.skip.pack(side='left')
        self.next_button = ctk.CTkButton(nav, text=t('Next'), command=self.next)
        self.next_button.pack(side='right')
        self.back_button = ctk.CTkButton(nav, text=t('Back'), command=self.back)
        self.back_button.pack(side='right', padx=8)
        for button in (self.skip, self.next_button, self.back_button):
            app._paint_button(button, button is self.next_button)
        self.render()

    def label(self, text):
        ctk.CTkLabel(self.body, text=text, text_color=self.app._col('--text'),
                     wraplength=550, justify='left', anchor='w').pack(fill='x', pady=8)

    def button(self, text, command):
        button = ctk.CTkButton(self.body, text=text, command=command)
        self.app._paint_button(button, True)
        button.pack(anchor='w', pady=8)
        return button

    def render(self):
        for widget in self.body.winfo_children():
            widget.destroy()
        index = self.steps.index
        self.win.title(t('Setup') + f'  {index + 1}/4')
        self.next_button.configure(text=t('Finish') if index == 3 else t('Next'))
        self.back_button.configure(state='disabled' if index == 0 else 'normal')
        if index == 0:
            self.label(t('Choose your language'))
            self.language = ctk.CTkOptionMenu(self.body, values=list(idioma.IDIOMAS.values()), command=self.change_language)  # noqa: E501
            self.app._paint_menu(self.language)
            self.language.set(idioma.IDIOMAS[self.app.cfg.get('language', 'en')])
            self.language.pack(anchor='w')
            self.label(t('The main window language changes when you restart MultiVoice.'))
        elif index == 1:
            self.label(t('Choose a voice and listen to a preview.'))
            # The full voice picker (search, language filter): a dropdown with
            # hundreds of voices covered the screen and the mouse release
            # picked a random one and closed it.
            self.voice = self.button(self.app.voice_combo.get() or t('Choose a voice'), self.pick_voice)
            self.button(t('Listen to voice'), self.preview)
        elif index == 2:
            self.label(t('Test the virtual microphone'))
            self.label(t('Linux sends a test tone to the virtual microphone and measures its monitor. Windows checks for VB-CABLE.'))  # noqa: E501
            self.test_button = self.button(t('Test microphone'), self.test_mic)
            self.result = ctk.CTkLabel(self.body, text='', text_color=self.app._col('--text'), wraplength=540)
            self.result.pack(anchor='w')
        else:
            self.label(t('Choose your calling app'))
            self.guides = dict(app_guides())
            self.guide_menu = ctk.CTkOptionMenu(self.body, values=list(self.guides), command=self.show_guide)
            self.app._paint_menu(self.guide_menu)
            self.guide_menu.pack(anchor='w')
            self.guide_text = ctk.CTkLabel(self.body, text='', text_color=self.app._col('--text'), wraplength=540, justify='left', anchor='w')  # noqa: E501
            self.guide_text.pack(fill='x', pady=8)
            self.show_guide(next(iter(self.guides)))
            self.label(t('Push-to-talk key for the active profile'))
            self.label(t('Save the key you configured in the other app as a reminder. MultiVoice does not press it automatically; hold it yourself while audio plays.'))  # noqa: E501
            names = perfiles.nombres(self.app.cfg)
            if names:
                self.profile_menu = ctk.CTkOptionMenu(self.body, values=names, command=self.change_profile)
                self.app._paint_menu(self.profile_menu)
                self.profile_menu.set(self.app.cfg.get('active_profile') or names[0])
                self.profile_menu.pack(anchor='w')
            else:
                self.profile_menu = None
            self.key = ctk.CTkEntry(self.body, width=200)
            self.key.pack(anchor='w')
            profile = perfiles.cargar(self.app.cfg, self.profile_menu.get() if self.profile_menu else '') or {}
            self.key.insert(0, profile.get('push_to_talk_key', ''))
            self.key_status = ctk.CTkLabel(self.body, text='', text_color=self.app._col('--text'))
            self.key_status.pack(anchor='w')
            self.button(t('Save'), self.save_key)

    def change_language(self, name):
        self.app.cfg['language'] = next(k for k, v in idioma.IDIOMAS.items() if v == name)
        idioma.set_idioma(self.app.cfg['language'])
        self.app._save_soon()
        self.render()

    def pick_voice(self):
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        self.app.open_voice_selector()
        selector = getattr(self.app, 'voice_selector', None)
        if selector is None or not selector.winfo_exists():
            return
        selector.transient(self.win)
        selector.lift()
        selector.focus_force()

        def closed(event):
            if event.widget is not selector:
                return
            if self.win.winfo_exists():
                if self.steps.index == 1 and self.voice.winfo_exists():
                    self.voice.configure(text=self.app.voice_combo.get() or t('Choose a voice'))
                self.win.lift()
                self.app._grab(self.win)
        selector.bind('<Destroy>', closed, add='+')

    def preview(self):
        job = self.app.build_job(t('This is a test of my voice.'))
        job['preview'] = True
        self.app.worker.enqueue(job)

    def test_mic(self):
        self.test_button.configure(state='disabled')
        self.result.configure(text=t('Testing…'))
        def run():
            ok = check_microphone()
            def update():
                if self.win.winfo_exists() and self.steps.index == 2:
                    self.result.configure(text=t('Signal detected.') if ok else t('No signal detected. Check the virtual microphone and try again.'))  # noqa: E501
                    self.test_button.configure(state='normal')
                    if not ok and sys.platform.startswith('win'):
                        self.app.open_vb_cable_guide()
            try:
                self.app.root.after(0, update)
            except RuntimeError:
                pass
        threading.Thread(target=run, daemon=True).start()

    def show_guide(self, name):
        self.guide_text.configure(text=t('Select 🎤 on Linux or CABLE Output on Windows as the microphone. MultiVoice must stay open. Calls on a mobile phone cannot use this computer\'s virtual microphone.') + '\n\n' + self.guides[name])  # noqa: E501

    def change_profile(self, name):
        profile = perfiles.cargar(self.app.cfg, name) or {}
        self.key.delete(0, 'end')
        self.key.insert(0, profile.get('push_to_talk_key', ''))

    def save_key(self):
        name = self.profile_menu.get() if self.profile_menu else ''
        profile = perfiles.cargar(self.app.cfg, name)
        if profile is None:
            self.key_status.configure(text=t('Select or create a profile first.'))
            return
        profile['push_to_talk_key'] = self.key.get().strip()
        perfiles.guardar(self.app.cfg, name, profile)
        self.app._save_soon()
        self.key_status.configure(text=t('Saved'))

    def next(self):
        if self.steps.index == 3:
            self.finish()
        else:
            self.steps.next()
            self.render()

    def back(self):
        self.steps.back()
        self.render()

    def finish(self):
        self.app.cfg['setup_complete'] = True
        self.app._flush_config()
        self.win.destroy()
