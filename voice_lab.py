"""Editor for ordered profile and live microphone effect chains."""
import copy
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

import efectos
import perfiles
import voz_vivo
from idioma import t

PRESETS = {
    'Robot': [('robot', 70)],
    'Horror narrator': [('demonio', 45), ('cueva', 35)],
    'Radio announcer': [('radio_vieja', 45), ('sala', 20)],
    'Demon': [('demonio', 75), ('eco', 30)],
    'Chipmunk': [('ardilla', 70)],
    'Ghost': [('fantasma', 65), ('catedral', 30)],
    'Telephone': [('telefono', 85)],
}


class VoiceLab:
    def __init__(self, app, live_button=None):
        self.app = app
        self.live = live_button is not None
        self.opener = live_button if self.live else app.voice_lab_button
        self.parent = live_button.winfo_toplevel() if self.live else app.root
        self.profile = app.cfg.get('active_profile', '')
        profile = perfiles.cargar(app.cfg, self.profile)
        if not profile and not self.live:
            messagebox.showinfo(t('Voice lab'), t('Select or create a profile first.'), parent=app.root)
            self.win = None
            return
        self.chain = copy.deepcopy(app.live_voice_effects() if self.live else profile.get('efectos', []))
        self.catalog = voz_vivo.disponibles() if self.live else efectos.catalogo()
        title = t('Voice lab') + ' · ' + (t('Live voice') if self.live else self.profile)
        self.win = ctk.CTkToplevel(self.parent)
        self.win.title(title)
        self.win.geometry('760x650')
        self.win.minsize(660, 460)
        self.win.transient(self.parent)
        self.win.protocol('WM_DELETE_WINDOW', self.close)
        self.win.bind('<Escape>', lambda event: self.close())
        app._reg(self.win, lambda w: w.configure(fg_color=app._col('--bg')))
        content = ctk.CTkScrollableFrame(self.win, fg_color='transparent')
        content.pack(fill='both', expand=True)
        inset = app._px('--sp-5', 18)
        gap = app._px('--sp-2', 6)
        self._label(content, title,
                    size=app._px('--fs-xl', 20), bold=True).pack(anchor='w', padx=inset, pady=(inset, gap))
        self._label(content, t('Effects are applied from top to bottom.'),
                    color='--text-2').pack(anchor='w', padx=inset)
        bar = ctk.CTkFrame(content, fg_color='transparent')
        bar.pack(fill='x', padx=inset, pady=gap)
        self.categories = list(dict.fromkeys(x['categoria'] for x in self.catalog))
        self._label(bar, t('Category')).grid(row=0, column=0, sticky='w')
        self.category = self._menu(bar, self.categories, self._category)
        self.category.grid(row=1, column=0, sticky='ew', padx=(0, gap))
        self._label(bar, t('Effect')).grid(row=0, column=1, sticky='w')
        self.effect = self._menu(bar, [''])
        self.effect.grid(row=1, column=1, sticky='ew', padx=(0, gap))
        bar.grid_columnconfigure(0, weight=1)
        bar.grid_columnconfigure(1, weight=1)
        self.add_button = self._button(bar, t('Add effect'), self.add_selected)
        self.add_button.grid(row=1, column=2, sticky='ew')
        self._category(self.categories[0])
        if self.live:
            for item in efectos.catalogo():
                reason = voz_vivo.NO_EN_DIRECTO.get(item['id'])
                if reason:
                    row = ctk.CTkFrame(content, fg_color='transparent')
                    row.pack(fill='x', padx=inset, pady=gap)
                    disabled = self._button(row, item['nombre'], None, width=100)
                    disabled.configure(state='disabled')
                    disabled.pack(side='left', padx=(0, gap))
                    self._label(row, t(reason), color='--text-2', anchor='w', justify='left',
                                wraplength=360).pack(side='left', fill='x', expand=True)
        presets = ctk.CTkFrame(content, fg_color='transparent')
        presets.pack(fill='x', padx=inset)
        self._label(presets, t('Presets')).pack(anchor='w')
        buttons = ctk.CTkFrame(presets, fg_color='transparent')
        buttons.pack(fill='x')
        for i, name in enumerate(PRESETS):
            self._button(buttons, t(name), lambda n=name: self.preset(n), width=100).grid(
                row=i // 3, column=i % 3, padx=3, pady=3, sticky='ew')
            buttons.grid_columnconfigure(i % 3, weight=1)
        self.rows = ctk.CTkScrollableFrame(content, height=180, label_text=t('Effect chain · Intensity'),
                                           label_font=app.font(bold=True))
        app._reg(self.rows, lambda w: w.configure(
            fg_color=app._col('--surface'), corner_radius=app._px('--radius-lg', 12),
            label_fg_color=app._col('--surface-2'), label_text_color=app._col('--text'),
            scrollbar_fg_color=app._col('--surface'),
            scrollbar_button_color=app._col('--border-strong'),
            scrollbar_button_hover_color=app._col('--accent')))
        self.rows.pack(fill='both', expand=True, padx=inset, pady=gap)
        self.status = self._label(content, '', color='--text-2')
        self.status.pack(anchor='w', padx=inset)
        actions = ctk.CTkFrame(content, fg_color='transparent')
        actions.pack(fill='x', padx=inset, pady=(0, inset))
        if self.live:
            self._button(actions, t('Apply live effects'), self.save_live, accent=True).pack(side='right')
        else:
            self._button(actions, t('▶ Test phrase'), lambda: self.preview(False)).pack(side='left', padx=(0, gap))
            self._button(actions, t('▶ Current text'), lambda: self.preview(True)).pack(side='left')
            self._button(actions, t('Save to profile'), self.save, accent=True).pack(side='right')
        self.render()
        self.win.grab_set()
        tk.Misc.focus_set(self.category)

    def close(self):
        self.win.destroy()
        if self.live:
            self.parent.grab_set()
        tk.Misc.focus_set(self.opener)

    def _label(self, parent, text, color='--text', size=None, bold=False, **kwargs):
        label = ctk.CTkLabel(parent, text=text, font=self.app.font(size, bold), **kwargs)
        return self.app._reg(label, lambda w: w.configure(text_color=self.app._col(color)))

    def _button(self, parent, text, command, accent=False, width=140):
        button = self.app._btn(parent, text, command, accent=accent,
                               height=max(32, self.app._px('--control-h', 36)))
        button.configure(width=width)
        return button

    def _menu(self, parent, values, command=None):
        menu = ctk.CTkOptionMenu(parent, values=values, command=command,
                                 height=max(32, self.app._px('--control-h', 36)),
                                 font=self.app.font(), dropdown_font=self.app.font())
        self.app._reg(menu, self.app._paint_menu)
        return menu

    def _category(self, category):
        names = [x['nombre'] for x in self.catalog if x['categoria'] == category]
        self.effect.configure(values=names)
        self.effect.set(names[0])

    def add_selected(self):
        item = next(x for x in self.catalog if x['categoria'] == self.category.get()
                    and x['nombre'] == self.effect.get())
        self.add(item['id'])

    def add(self, ident):
        self.chain.append({'id': ident, 'intensidad': 50})
        self.render()

    def preset(self, name):
        self.chain = [{'id': ident, 'intensidad': value} for ident, value in PRESETS[name]]
        self.render()

    def move(self, index, delta):
        target = index + delta
        if 0 <= target < len(self.chain):
            self.chain[index], self.chain[target] = self.chain[target], self.chain[index]
            self.render(target, t('Up') if delta < 0 else t('Down'))

    def remove(self, index):
        self.chain.pop(index)
        self.render(min(index, len(self.chain) - 1), t('Remove'))

    def intensity(self, index, value, label):
        self.chain[index]['intensidad'] = round(float(value))
        label.configure(text=f"{self.chain[index]['intensidad']}%")

    def render(self, focus_index=None, focus_action=None):
        for child in self.rows.winfo_children():
            child.destroy()
        if not self.chain:
            self._label(self.rows, t('No effects yet. Choose a category and add one.'),
                        color='--text-2').pack(pady=self.app._px('--sp-4', 16))
            if focus_index is not None:
                tk.Misc.focus_set(self.add_button)
        names = {x['id']: x['nombre'] for x in self.catalog}
        for i, effect in enumerate(self.chain):
            row = ctk.CTkFrame(self.rows)
            self.app._reg(row, lambda w: w.configure(fg_color=self.app._col('--surface-2'),
                                                     corner_radius=self.app._px('--radius', 8)))
            row.pack(fill='x', pady=3)
            self._label(row, f"{i + 1}. {names[effect['id']]}",
                        anchor='w').pack(fill='x', padx=8)
            value = self._label(row, f"{effect['intensidad']:g}%", width=44)
            slider = ctk.CTkSlider(row, from_=0, to=100, number_of_steps=100,
                                   command=lambda v, n=i, label=value: self.intensity(n, v, label))
            self.app._reg(slider, self.app._paint_slider)
            slider.set(effect['intensidad'])
            slider.pack(side='left', fill='x', expand=True, padx=6)
            value.pack(side='left')
            for text, callback in ((t('Up'), lambda n=i: self.move(n, -1)),
                                   (t('Down'), lambda n=i: self.move(n, 1)),
                                   (t('Remove'), lambda n=i: self.remove(n))):
                button = self._button(row, text, callback, width=60)
                button.pack(side='left', padx=2, pady=4)
                if i == focus_index and text == focus_action:
                    tk.Misc.focus_set(button)

    def preview(self, current):
        widget = self.app.get_current_text()
        text = widget.get('1.0', tk.END).strip() if current and widget else ''
        if current and not text:
            self.status.configure(text=t('⚠️ Type something before speaking'))
            return
        if not current:
            text = t('This is a test of my voice.')
        job = self.app.build_job(text)
        job['opts']['efectos'] = copy.deepcopy(self.chain)
        job['preview'] = True
        job['queue'] = self.app.queue_var.get()
        self.app.worker.enqueue(job)
        self.status.configure(text=t('▶ Preview queued'))

    def save(self):
        profile = perfiles.cargar(self.app.cfg, self.profile)
        if not profile or self.app.cfg.get('active_profile') != self.profile:
            messagebox.showinfo(t('Voice lab'), t('Select or create a profile first.'), parent=self.win)
            return
        profile['efectos'] = copy.deepcopy(self.chain)
        perfiles.guardar(self.app.cfg, self.profile, profile)
        self.app._save_soon()
        self.app.set_status(t('Voice effects saved.'))
        self.close()

    def save_live(self):
        self.app.live_effects = voz_vivo.cadena_compatible(self.chain)
        if self.app.live_voice_var.get():
            self.app.start_live_voice()
        self.close()
