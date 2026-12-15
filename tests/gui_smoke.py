"""Abre la ventana real un momento (necesita pantalla: Xvfb en Linux/CI)."""
import json
import os
import queue
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

IDIOMA = os.environ.get("MV_SMOKE_LANG")
# The Windows CI runner never hands the keyboard focus to a secondary window,
# and Tk sends generated keys to the focused one: keyboard checks inside those
# windows run on Linux (Xvfb); on Windows they check the bindings instead.
TECLADO_EN_VENTANAS = sys.platform != "win32" and not os.environ.get("MV_SMOKE_SIN_TECLADO")
if IDIOMA is not None:
    # If something blocks (a dialog waiting for a click), print where after a
    # few minutes and fail instead of hanging the CI for hours.
    import faulthandler
    faulthandler.dump_traceback_later(int(os.environ.get("MV_SMOKE_TIMEOUT", "300")), exit=True)
if IDIOMA is None:
    # Sin idioma indicado: repite el smoke completo en inglés y en español
    # (en procesos aparte, cada uno con su propio idioma y configuración).
    for codigo in ("en", "es"):
        p = subprocess.run([sys.executable, os.path.abspath(__file__)],
                           env=dict(os.environ, MV_SMOKE_LANG=codigo))
        if p.returncode != 0:
            sys.exit(p.returncode)
    sys.exit(0)

import customtkinter as ctk  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import multivoice as mv  # noqa: E402
import piper_local  # noqa: E402
import temas  # noqa: E402
from idioma import t  # noqa: E402

tmp = tempfile.mkdtemp(prefix="mv_gui_")
async def fake_edge_voices():
    return []

mv.tts_engine.edge_tts.list_voices = fake_edge_voices
mv.tts_engine.platform_utils.config_dir = lambda: tmp
mv.CONFIG_DIR = tmp
mv.CONFIG_PATH = os.path.join(tmp, "nested", "config.json")  # se debe crear
mv.DEFAULT_CONFIG["library_path"] = os.path.join(tmp, "lib")
release = {"version": "v999.0.0", "notes": "Simulated release notes",
           "url": mv.actualizaciones.RELEASE_PAGE + "download/v999.0.0/test.zip"}
checked = []


def fake_check_latest():
    checked.append(True)
    return release


mv.actualizaciones.check_latest = fake_check_latest
mv.virtualmic.list_real_microphones = lambda: []
mv.setup_virtual_mic = lambda: []          # no tocar el servidor de audio
mv.teardown_virtual_mic = lambda ids: None
piper_local.data_dir = lambda: Path(tmp) / "piper"
piper_voice = piper_local.data_dir() / "voices" / "es_ES-test-medium.onnx"
piper_voice.parent.mkdir(parents=True)
piper_voice.touch()
piper_voice.with_suffix(".onnx.json").write_text("{}")

# El tema guardado debe aplicarse al arrancar, no solo al cambiarlo.
# «hacker» es un nombre antiguo que pasa a Cyberpunk.
os.makedirs(os.path.dirname(mv.CONFIG_PATH), exist_ok=True)
with open(mv.CONFIG_PATH, "w", encoding="utf-8") as f:
    # «en» se prueba con la configuración por defecto (sin la clave "language")
    f.write('{"theme": "hacker", "language": "es"}' if IDIOMA == "es"
            else '{"theme": "hacker"}')

root = ctk.CTk()
# Arranque como en main(): ventana oculta y pantalla de carga con el avance.
root.withdraw()
carga = mv.PantallaCarga(root)
pasos = []


def _avance(texto, fraccion):
    pasos.append((texto, fraccion))
    carga.paso(texto, fraccion)


app = mv.TTSApp(root, progreso=_avance)
assert len(pasos) >= 5 and pasos[-1][1] == 1.0, pasos
assert [f for _, f in pasos] == sorted(f for _, f in pasos), "la barra retrocede"
assert carga.barra.get() == 1.0
mv.mostrar_sin_parpadeo(root, carga)   # the loader stays until the window is drawn
assert not carga.win.winfo_exists() and root.winfo_viewable()
assert float(root.attributes("-alpha")) == 1.0
update_title = t("A new version is available: {version}", version=release["version"])


def _avisos():
    return [frame for frame in root.pack_slaves()
            if any(isinstance(child, ctk.CTkLabel) and child.cget("text") == update_title
                   for child in frame.winfo_children())]


# La consulta va en un hilo: se espera a que aparezca el aviso (el CI de
# Windows es lento) en vez de un tiempo fijo.
_limite = time.monotonic() + 10
while time.monotonic() < _limite and not (checked and _avisos() and _avisos()[0].winfo_viewable()):
    root.update()
    time.sleep(0.05)
assert checked == [True]
banner, = _avisos()
assert banner.winfo_viewable()
notes, = [child for child in banner.winfo_children() if isinstance(child, ctk.CTkTextbox)]
assert notes.get("1.0", "end-1c") == release["notes"]
buttons, = [child for child in banner.winfo_children() if isinstance(child, ctk.CTkFrame)]
update_buttons = {child.cget("text"): child for child in buttons.winfo_children()}
opened = []
mv.webbrowser.open = opened.append
update_buttons[t("Download update")].invoke()
assert opened == [release["url"]]
update_buttons[t("Ignore this version")].invoke()
assert not banner.winfo_exists()
app._flush_config()
assert mv.load_config()["ignored_version"] == release["version"]
root_panels = root.pack_slaves()
app._start_update_check()
root.after(200, root.quit)
root.mainloop()
assert checked == [True, True] and root.pack_slaves() == root_panels

# Main window live voice button: shows the state and starts/stops it
# without opening Settings first (real_mic_var does not exist yet).
real_mic_before = app.cfg.get("real_mic_source", "")
assert app.live_voice_button.cget("text") == t("🎙 Live voice")
app.toggle_live_voice()                      # no virtual mic here: only a warning
assert not app.live_voice_var.get() and app.live_voice_button.cget("text") == t("🎙 Live voice")
with patch.object(mv.voz_vivo, "aviso", lambda mic_ids: ""), \
        patch.object(mv.virtualmic, "list_real_microphones", lambda: ["mic"]), \
        patch.object(app.live_voice, "start", lambda *a, **k: None), \
        patch.object(app, "_poll_live_voice", lambda process: None):
    app.toggle_live_voice()
    assert app.live_voice_var.get()
    assert app.live_voice_button.cget("text") == t("🎙 Live voice: on")
    app.toggle_live_voice()
assert not app.live_voice_var.get() and app.live_voice_button.cget("text") == t("🎙 Live voice")
# Speak with the profile's voice: without a model it explains what is missing;
# with one, it starts recognition instead of the effects chain.
started = []
with patch.object(mv.voz_vivo, "aviso", lambda mic_ids: ""), \
        patch.object(mv.virtualmic, "list_real_microphones", lambda: ["mic"]), \
        patch.object(app, "live_mode", lambda: "dictado"), \
        patch.object(app.live_voice, "start", lambda *a, **k: started.append("effects")), \
        patch.object(app.dictation, "start", lambda *a, **k: started.append("dictation")), \
        patch.object(app, "_poll_live_voice", lambda process: None):
    with patch.object(mv.dictado, "model_path", lambda language, root=None: None):
        app.toggle_live_voice()
        assert not app.live_voice_var.get() and started == []
    with patch.object(mv.dictado, "disponible", lambda: True), \
            patch.object(mv.dictado, "model_path", lambda language, root=None: Path("model")), \
            patch.object(mv.dictado, "idioma_modelo", lambda language: "es"):
        app.toggle_live_voice()
        assert app.live_voice_var.get() and started == ["dictation"]
        app.toggle_live_voice()
assert not app.live_voice_var.get()
app.cfg["real_mic_source"] = real_mic_before

app.open_setup()
wizard = app.setup_wizard
assert wizard.steps.index == 0
wizard.next()
assert wizard.steps.index == 1
# The voice step opens the full picker (a dropdown of hundreds of voices
# picked a random one on mouse release) and shows the chosen voice.
wizard.pick_voice()
assert app.voice_selector.winfo_exists()
otra_voz = next(v for v in app.voices if v["label"] != app.voice_combo.get())
app.voice_combo.set(otra_voz["label"])
app._close_voice_selector()
root.update()
assert wizard.voice.cget("text") == otra_voz["label"]
queued_setup = []
original_setup_enqueue = app.worker.enqueue
app.worker.enqueue = queued_setup.append
wizard.preview()
assert queued_setup[-1]["preview"]
app.worker.enqueue = original_setup_enqueue
wizard.next()
assert wizard.steps.index == 2
import setup_wizard  # noqa: E402
setup_wizard.check_microphone = lambda: True
original_thread = setup_wizard.threading.Thread
class ImmediateThread:
    def __init__(self, target, daemon):
        self.target = target
    def start(self):
        self.target()
setup_wizard.threading.Thread = ImmediateThread
wizard.test_button.invoke()
root.update()
setup_wizard.threading.Thread = original_thread
assert wizard.result.cget("text") == t("Signal detected.")
wizard.next()
assert wizard.steps.index == 3 and "Discord" in wizard.guides
wizard.key.insert(0, "F9")
wizard.save_key()
assert app.cfg["profiles"][wizard.profile_menu.get()]["push_to_talk_key"] == "F9"
wizard.next()
assert app.cfg["setup_complete"]

pal = temas.paleta("cyberpunk")
assert app.theme == "cyberpunk", "el tema guardado no se leyó"
assert app.btn_speak.cget("fg_color") == pal["--accent"], "tema no aplicado al arrancar"
assert app.btn_speak.cget("text_color") == pal["--accent-text"]
assert app.btn_stop.cget("fg_color") == pal["--surface-2"], "tema no aplicado al arrancar"
assert app.status.cget("text_color") == pal["--text-2"], "estado sin colorear"
assert app.status.cget("text").strip(), "la barra de estado está vacía"
# Idioma: inglés por defecto y español con "language": "es"
assert app.cfg["language"] == IDIOMA, app.cfg["language"]
assert app.btn_speak.cget("text").endswith("Hablar" if IDIOMA == "es" else "Speak"), \
    app.btn_speak.cget("text")
assert app.btn_stop.cget("text").endswith("Detener" if IDIOMA == "es" else "Stop")
assert app.lbl_engine.cget("text") == ("Motor" if IDIOMA == "es" else "Engine")

app.open_avatar()
root.update()
app.avatar.tick(0.8)
assert app.avatar.win.winfo_exists()
app.avatar.close()

# Cada tema (y cada modo) se aplica sin error y cambia los colores
for tema, _nombre in temas.lista_temas():
    for modo in temas.modos(tema) or (None,):
        app.set_theme(tema, modo)
        root.update()
        p = temas.paleta(tema, modo)
        assert app.btn_speak.cget("fg_color") == app._col("--accent"), (tema, modo)
        assert app.cfg["theme"] == tema, (tema, modo)
        assert app.theme_menu.get() == app._theme_label(), (tema, modo)
        assert "--bg" in p
        root.focus_force()
        root.update()
        tk.Misc.focus_force(app.btn_speak)
        root.update()
        assert tk.Frame.cget(app.btn_speak, "highlightcolor") == app._col("--focus")
        assert tk.Frame.cget(app.btn_speak, "highlightthickness") == 2
app.set_theme("discord")
assert app.btn_speak.cget("fg_color") == temas.paleta("discord")["--accent"]

# El panel de voz solo muestra los controles del motor elegido
def visibles():
    rows = {k: r.winfo_manager() == "pack" for k, r in app.slider_rows.items()}
    rows["metal"] = app.robot_row.winfo_manager() == "pack"
    return rows


app._on_engine_changed("edge")
app.voice_combo.set(app.voices[0]["label"])
app._on_voice_changed()
assert visibles() == {"rate": True, "pitch": True, "volume": True, "metal": False}
app.voice_combo.set(mv.ROBOT_VOICE)
app._on_voice_changed()
assert visibles() == {"rate": True, "pitch": True, "volume": True, "metal": True}
app._on_engine_changed("gtts")
app.voice_combo.set(app.voices[0]["label"])
app._on_voice_changed()
assert visibles() == {"rate": False, "pitch": False, "volume": False, "metal": False}
app._on_engine_changed("edge")

def check_tab_visibility(win, start, steps=100):
    """Tab through visible controls, checking their bounds after scrolling."""
    tk.Misc.focus_force(start)
    root.update()
    seen = []
    for _ in range(steps):
        widget = root.focus_get()
        assert widget is not None and widget.winfo_viewable()
        if widget in seen:
            assert widget == start, (start, widget, widget.tk_focusNext())
            break
        _info = (str(widget), str(widget.winfo_toplevel()), str(win), widget.winfo_rootx(),
                 widget.winfo_rooty(), win.winfo_rootx(), win.winfo_rooty(),
                 win.winfo_width(), win.winfo_height())
        assert widget.winfo_rootx() >= win.winfo_rootx(), _info
        assert widget.winfo_rooty() >= win.winfo_rooty(), _info
        assert widget.winfo_rootx() + widget.winfo_width() <= win.winfo_rootx() + win.winfo_width()
        assert widget.winfo_rooty() + widget.winfo_height() <= win.winfo_rooty() + win.winfo_height()
        seen.append(widget)
        widget.event_generate("<Tab>", when="tail")
        root.update()
    return seen


def check_menu_keyboard(menu):
    dropdown = menu._dropdown_menu
    if sys.platform == "win32":
        # On Windows a posted Tk menu runs a native modal loop until someone
        # picks or dismisses it, so it cannot be driven from this thread:
        # check that Enter/Space/arrows are bound instead of opening it.
        for key in ("<Key-Return>", "<Key-space>", "<Key-Up>", "<Key-Down>"):
            assert key in tk.Misc.bind(menu), (str(menu), key)
        return
    # Keyboard only: move the (idle) pointer away so a dropdown that opens
    # under it does not activate the entry it happens to be on.
    root.event_generate("<Motion>", warp=True, x=0, y=0)
    root.update()
    for key in ("<Return>", "<space>"):
        tk.Misc.focus_force(menu)
        root.update()
        menu.event_generate(key)
        root.update()
        assert dropdown.winfo_viewable() and dropdown.index("active") is not None
        dropdown.event_generate("<Down>")
        # A big window takes a moment to redraw: wait for the menu to react.
        _limite = time.monotonic() + 3
        while time.monotonic() < _limite and dropdown.index("active") != 1:
            root.update()
            time.sleep(0.02)
        assert dropdown.index("active") == 1, (str(menu), dropdown.index("active"), key)
        dropdown.event_generate("<Escape>")
        root.update()
        assert not dropdown.winfo_viewable()


app.tabview.set(next(iter(app.tab_texts)))
app.on_tab_changed()
app._apply_text_size(150)
root.update()
main_controls = check_tab_visibility(root, app.btn_settings)
expected = {app.engine_menu, app.voice_combo, app.btn_probe, app.profile_menu,
            *app.profile_buttons, app.voice_lab_button, app.avatar_button,
            app.get_current_text()._textbox, app.btn_add, app.btn_del,
            app.btn_speak, app.btn_stop, app.btn_save}
assert expected <= set(main_controls), expected - set(main_controls)
check_menu_keyboard(app.theme_menu)
check_menu_keyboard(app.engine_menu)
app._apply_text_size(100)
root.update()

# Exercise the entire picker with keyboard events; audio is captured, never played.
root.focus_force()
root.update()
root.event_generate("<Control-Shift-V>")
root.update()
selector = app.voice_selector
selector.focus_force()
app.selector_language_menu.focus_force()
root.update()
font_height = app.native_font.metrics("linespace")
menu_height = app.selector_language_menu.winfo_reqheight()
row_height = app.selector_list.bbox(0)[3]
app._apply_text_size(150)
root.update()
assert app.native_font.metrics("linespace") > font_height
assert app.selector_language_menu.winfo_reqheight() > menu_height
assert app.selector_list.bbox(0)[3] > row_height
check_tab_visibility(selector, app.selector_language_menu, 4)
assert app.selector_language.get() == IDIOMA
for menu in (app.selector_language_menu, app.selector_engine_menu):
    for key in ("<Return>", "<space>"):
        menu.focus_force()
        menu.event_generate(key)
        root.update()
        popdown = menu.tk.call("ttk::combobox::PopdownWindow", menu)
        assert menu.tk.call("winfo", "ismapped", popdown)
        rows = f"{popdown}.f.l"
        assert menu.tk.call(rows, "cget", "-font") == str(app.native_font)
        assert menu.tk.call(rows, "bbox", "@0,0")[3] > row_height
        menu.tk.call("event", "generate", rows, "<Escape>")
        root.update()
        assert selector.winfo_exists() and not menu.tk.call("winfo", "ismapped", popdown)
app._apply_text_size(100)
root.update()
app.selector_language_menu.focus_force()
root.update()
for _ in range(len(app.selector_language_menu["values"])):
    app.selector_language_menu.event_generate("<Up>")
    root.update()
assert app.selector_language.get() == t("All languages")
app.selector_language_menu.event_generate("<Tab>")
root.update()
assert root.focus_get() == app.selector_engine_menu
app.selector_engine_menu.event_generate("<Down>")
root.update()
assert app.selector_engine.get() == mv.ENGINES["edge"]
app.selector_engine_menu.event_generate("<Tab>")
root.update()
assert root.focus_get() == app.selector_entry._entry
app.selector_entry._entry.event_generate("<Shift-Tab>")
root.update()
assert root.focus_get() == app.selector_engine_menu
app.selector_engine_menu.event_generate("<Tab>")
root.update()
for key in "Jorge":
    app.selector_entry._entry.event_generate("<KeyPress>", keysym=key)
    app.selector_entry._entry.event_generate("<KeyRelease>", keysym=key)
root.update()
assert len(app.selector_results) == 1
app.selector_entry._entry.event_generate("<Tab>")
root.update()
assert root.focus_get() == app.selector_list
voice = app.selector_results[0]
previous = app.current_voice()["id"]
preview_jobs = []
original_enqueue = app.worker.enqueue
app.worker.enqueue = preview_jobs.append
app.selector_list.event_generate("<space>")
root.update()
assert preview_jobs[-1]["opts"]["voice"] == voice["id"]
assert app.current_voice()["id"] == previous
app.selector_list.event_generate("<KeyPress-f>")
root.update()
app._flush_config()
assert voice["id"] in mv.load_config()["favorite_voices"]
app.selector_list.event_generate("<KeyPress-f>")
root.update()
assert voice["id"] not in app.cfg["favorite_voices"]
app.selector_list.event_generate("<KeyPress-f>")
root.update()
app.selector_search.set("")
root.update()
assert app.selector_results[0]["id"] == voice["id"]
app.selector_list.event_generate("<Down>")
root.update()
assert app.selector_list.curselection() == (1,)
app.selector_list.event_generate("<Up>")
root.update()
assert app.selector_list.curselection() == (0,)
app.selector_list.event_generate("<Return>")
root.update()
assert app.current_voice()["id"] == voice["id"]
assert not selector.winfo_exists()
app.worker.enqueue = original_enqueue
app.open_voice_selector()
# En Windows la ventana nueva tarda en mostrarse: Escape solo llega cuando ya
# se ve y tiene el foco.
_limite = time.monotonic() + 10
while time.monotonic() < _limite and not app.voice_selector.winfo_viewable():
    root.update()
    time.sleep(0.05)
app.voice_selector.focus_force()
root.update()
app.voice_selector.event_generate("<Escape>")
_limite = time.monotonic() + 5
while time.monotonic() < _limite and app.voice_selector.winfo_exists():
    root.update()
    time.sleep(0.05)
assert not app.voice_selector.winfo_exists() and app.current_voice()["id"] == voice["id"]

# Pestañas, atajos y ajustes
app.add_tab()
assert len(app.tab_texts) == 2
app.root.event_generate("<Control-w>")
# El desplegable de motor muestra el motor actual (también en Ajustes)
assert app.engine_menu.get() == mv.ENGINES["edge"], "motor vacío en la ventana"
tk.Misc.focus_force(app.btn_settings)
root.update()
app.btn_settings.event_generate("<space>")
root.update()
win = app.settings_win
assert win.winfo_exists() and isinstance(win, ctk.CTkToplevel), "Ajustes no es modal"
assert win.winfo_toplevel() is win and win is not root
assert list(app._sections) == ["General", "Audio", "Sonido robot", "Atajos", "Use in other apps", "Voices", "Mobile"]
assert app.mobile_server is None
app._show_section("Mobile")
assert app.mobile_info.cget("text") == t("Mobile server is off")
app._show_section("General")
assert app.settings_engine_menu.get() == mv.ENGINES["edge"], "motor vacío en Ajustes"
update_check, = [widget for widget in app._sections["General"].winfo_children()
                 if isinstance(widget, ctk.CTkCheckBox)
                 and widget.cget("text") == t("Check for updates at startup")]
assert update_check.get()
size_slider = next(w for row in app._sections["General"].winfo_children()
                   for w in row.winfo_children() if isinstance(w, ctk.CTkSlider)
                   and w._from_ == 90 and w._to == 150)
if not TECLADO_EN_VENTANAS:
    # The Windows CI never gives the new window the focus, so generated keys do
    # not arrive: check the key is bound and apply the value like it does.
    assert "<Key-End>" in tk.Misc.bind(size_slider)
    size_slider.set(150)
    size_slider._command(150)
else:
    tk.Misc.focus_force(size_slider)
    root.update()
    size_slider.event_generate("<End>")
root.update()
assert app.cfg["text_size"] == 150
app._flush_config()
assert mv.load_config()["text_size"] == 150
if not TECLADO_EN_VENTANAS:
    # The Windows CI keeps the keyboard focus on the main window, so the Tab
    # walk inside Settings only runs on Linux (Xvfb); here check the bindings.
    check_menu_keyboard(app.settings_language_menu)
    check_menu_keyboard(app.settings_engine_menu)
    assert "<Key-Home>" in tk.Misc.bind(size_slider)
    size_slider.set(90)
    size_slider._command(90)
else:
    general_controls = check_tab_visibility(win, app._nav_btns["General"])
    assert {size_slider, update_check, app.settings_language_menu,
            app.settings_engine_menu} <= set(general_controls)
    check_menu_keyboard(app.settings_language_menu)
    check_menu_keyboard(app.settings_engine_menu)
    tk.Misc.focus_force(size_slider)
    root.update()
    size_slider.event_generate("<Home>")
root.update()
assert app.cfg["text_size"] == 90, (root.focus_get(), size_slider.get())
app._apply_text_size(100)
root.update()
update_check.toggle()
app._flush_config()
assert not mv.load_config()["check_updates"]
fallback_label = f"Piper — {piper_voice.stem}"
fallback_menu, = [widget for widget in app.audio_settings.winfo_children()
                  if isinstance(widget, ctk.CTkOptionMenu)]
assert fallback_label in fallback_menu.cget("values")
assert fallback_menu.get() == t("Robot")
fallback_menu._dropdown_callback(t("Disabled"))
assert app.cfg["offline_fallback_voice"] == "disabled"
fallback_menu._dropdown_callback(fallback_label)
app._flush_config()
assert mv.load_config()["offline_fallback_voice"] == f"piper:{piper_voice}"
# Los nombres de sección se muestran traducidos; las claves no cambian
for sec, ingles in (("General", "General"), ("Audio", "Audio"),
                    ("Sonido robot", "Robot sound"), ("Atajos", "Shortcuts"),
                    ("Use in other apps", "Use in other apps")):
    assert app._nav_btns[sec].cget("text") == t(ingles), sec
for sec in app._sections:
    app._show_section(sec)
    root.update()
    section = app._sections[sec]
    container = section._parent_frame if isinstance(section, ctk.CTkScrollableFrame) else section
    assert container.winfo_manager() == "pack", sec
app.apply_profile("Robot")
assert app.cfg["active_profile"] == "Robot"
# Choosing another voice by hand leaves the profile (its robot effect no longer applies).
app._on_engine_changed("edge")
app._on_voice_changed()
assert app.cfg["active_profile"] == ""
assert app.build_job("hola")["opts"]["efectos"] == []
app.apply_profile("Robot")
assert app.cfg["active_profile"] == "Robot"
app.apply_profile("Robot")
app._show_section("Use in other apps")
app.ptt_profile_entry.delete(0, "end")
app.ptt_profile_entry.insert(0, "F8")
app.ptt_profile_save.invoke()
assert app.cfg["profiles"]["Robot"]["push_to_talk_key"] == "F8"
app._show_section("General")
app._show_section("Use in other apps")
assert app.ptt_profile_entry.get() == "F8"
app._on_engine_changed("robot")
assert app.settings_engine_menu.get() == mv.ENGINES["robot"]
app._on_engine_changed("edge")
app.open_settings("Atajos")          # no abre una segunda ventana
assert app.settings_section == "Atajos"
if TECLADO_EN_VENTANAS:
    root.focus_get().event_generate("<Escape>")
else:
    assert "<Key-Escape>" in win.bind() or "<Escape>" in win.bind(), win.bind()
    win.destroy()
root.update()
assert not win.winfo_exists()
app.open_settings("Audio")
fallback_menu, = [widget for widget in app.audio_settings.winfo_children()
                  if isinstance(widget, ctk.CTkOptionMenu)]
assert fallback_menu.get() == fallback_label

# Voz en vivo: selecciona efectos del catálogo y aplícalos al proceso en marcha.
def descendants(parent):
    for widget in parent.winfo_children():
        yield widget
        yield from descendants(widget)


def find_control(parent, kind, text):
    return next((w for w in descendants(parent)
                 if isinstance(w, kind) and w.cget("text") == text), None)


live_check = find_control(app.settings_win, ctk.CTkCheckBox, t("Turn on live voice"))
assert not live_check.get() and live_check.cget("state") == "disabled"
if sys.platform.startswith("linux"):
    app.settings_win.destroy()
    starts = []

    def start_live(source, chain, volume, listen=False):
        starts.append((source, chain, volume))
        fake_live.process = SimpleNamespace(poll=lambda: None)

    fake_live = SimpleNamespace(process=None, start=start_live,
                                stop=lambda: setattr(fake_live, "process", None))
    programs = {"pactl", "ffmpeg", "paplay"}
    with (patch.object(app, "mic_ids", ["1", "2"]),
          patch.object(mv.voz_vivo, "shutil",
                       SimpleNamespace(which=lambda name: name if name in programs else None)),
          patch.object(mv.voz_vivo, "subprocess",
                       SimpleNamespace(run=lambda *a, **kw: SimpleNamespace(returncode=0, stdout=" DE pulse"))),
          patch.object(mv.virtualmic, "_pactl",
                       return_value=SimpleNamespace(returncode=0, stdout="Server Name: pulseaudio")),
          patch.object(mv.virtualmic, "list_real_microphones", return_value=["test-mic"]),
          patch.object(app, "live_voice", fake_live)):
        app.open_settings("Audio")
        live_check = find_control(app.settings_win, ctk.CTkCheckBox, t("Turn on live voice"))
        assert not live_check.get() and live_check.cget("state") == "normal"
        live_check.toggle()
        assert live_check.get() and starts[-1][0] == "test-mic"
        old_chain = starts[-1][1]
        profile_effects = app.cfg["profiles"]["Robot"]["efectos"].copy()
        edit = find_control(app.settings_win, ctk.CTkButton, t("Edit live effects"))
        edit.invoke()
        editor, = [w for w in app.settings_win.winfo_children() if isinstance(w, ctk.CTkToplevel)]
        speed = find_control(editor, ctk.CTkButton, t("Speed"))
        assert speed.cget("state") == "disabled"
        assert find_control(editor, ctk.CTkLabel,
                            t("Changing speed changes the duration of the live audio stream."))
        category, effect = [w for w in descendants(editor) if isinstance(w, ctk.CTkOptionMenu)]
        assert t("Speed") not in effect.cget("values")
        category._dropdown_callback(t("Devices"))
        effect._dropdown_callback(t("Telephone"))
        find_control(editor, ctk.CTkButton, t("Add effect")).invoke()
        find_control(editor, ctk.CTkButton, t("Apply live effects")).invoke()
        assert not editor.winfo_exists() and live_check.get()
        assert starts[-1][1] == old_chain + [{"id": "telefono", "intensidad": 50}]
        assert len(starts) == 2
        assert app.cfg["profiles"]["Robot"]["efectos"] == profile_effects
        live_check.toggle()
        assert not live_check.get() and fake_live.process is None
elif sys.platform.startswith("win"):
    assert find_control(app.settings_win, ctk.CTkLabel,
                        t("Live voice is only available on Linux with PulseAudio or PipeWire."))

# Capturar la tecla de pulsar para hablar: Esc cancela (no se asigna ni cierra Ajustes).
ptt = app.ptt_key_button
if TECLADO_EN_VENTANAS and str(ptt.cget("state")) != "disabled":
    antes = app.cfg.get("ptt_key", "")
    ptt.invoke()
    root.update()
    ptt.event_generate("<KeyPress-Escape>")
    root.update()
    assert app.cfg.get("ptt_key", "") == antes and app.settings_win.winfo_exists()
app.settings_win.destroy()
root.update()

# Botones de opción (p. ej. al importar un paquete): Tab llega a ellos y Enter elige.
_win_radio = ctk.CTkToplevel(root)
_opcion = tk.StringVar(value="rename")
_radios = [ctk.CTkRadioButton(_win_radio, text=v, variable=_opcion, value=v)
           for v in ("rename", "replace", "skip")]
for _r in _radios:
    _r.pack()
_limite = time.monotonic() + 5
while time.monotonic() < _limite and not _radios[-1].winfo_viewable():
    root.update()
    time.sleep(0.05)
root.update()
assert all(getattr(r, "_keyboard_ready", False) for r in _radios)
if TECLADO_EN_VENTANAS:
    tk.Misc.focus_force(_radios[0])
    root.update()
    _radios[0].event_generate("<Tab>")
    root.update()
    assert root.focus_get() == _radios[1], root.focus_get()
    _radios[1].event_generate("<Return>")
else:
    _radios[1].invoke()
root.update()
assert _opcion.get() == "replace"
_win_radio.destroy()
root.update()

# Biblioteca: lista, búsqueda, reproducir, abrir carpeta y borrar con confirmación
lib = app._get_library_dir()
os.makedirs(lib, exist_ok=True)
for nombre, texto, voz in (("voz_1.mp3", "Hola mundo", "Jorge"),
                           ("voz_2.wav", "Adiós robot", "Sonido robot")):
    with open(os.path.join(lib, nombre), "wb") as f:
        f.write(b"x" * 2048)
    with open(os.path.join(lib, nombre + ".json"), "w", encoding="utf-8") as f:
        json.dump({"text": texto, "voice": voz, "engine": "edge"}, f)
app.tabview.set(mv.lib_tab())
app.on_tab_changed()
root.update()
assert len(app.lib_entries) == 2
app.lib_search_var.set("robot")
root.update()
assert [e["name"] for e in app.lib_entries] == ["voz_2.wav"]
app.lib_search_var.set("zzz")
assert app.lib_entries == [] and t("Nothing matches the search.") in str(
    [w.cget("text") for w in app.lib_list.winfo_children()])
assert app.lib_search.cget("placeholder_text") == t("🔍 Search by text or voice…")
assert app.lib_count.cget("text") == t("{n} audios for «{query}»", n=0, query="zzz")
app.lib_search_var.set("")
root.update()
assert app.lib_count.cget("text") == t("{n} audios", n=2)
abiertos = []
app._open_path = abiertos.append
app._play_library_path(os.path.join(lib, "voz_1.mp3"))
app._open_library_folder()
assert abiertos == [os.path.join(lib, "voz_1.mp3"), lib]
app.confirmar = lambda *a, **k: False
assert not app._delete_library_entry(os.path.join(lib, "voz_1.mp3"))
assert os.path.exists(os.path.join(lib, "voz_1.mp3")), "borró sin confirmar"
app.confirmar = lambda *a, **k: True
assert app._delete_library_entry(os.path.join(lib, "voz_1.mp3"))
assert not os.path.exists(os.path.join(lib, "voz_1.mp3"))
assert not os.path.exists(os.path.join(lib, "voz_1.mp3.json"))
assert len(app.lib_entries) == 1
# Panel lateral: cola, historial y medidor (sin sintetizar ni reproducir)
cola = app.worker.cola
app.worker.q = queue.Queue()         # el hilo sigue esperando en la cola vieja
app.worker.enqueue(dict(app.build_job("Primer texto muy largo " * 10), queue=True))
app.worker.enqueue(dict(app.build_job("Segundo texto"), queue=True))
e2 = cola.instantanea()[1][-1]
root.update()
assert t("Queued ({n})", n=2) in app.lbl_cola.cget("text")
assert len(app.cola_list.winfo_children()) == 2
app._quitar_de_cola(e2.id)
root.update()
assert t("Queued ({n})", n=1) in app.lbl_cola.cget("text")
cola.avanzar()
cola.iniciar_audio(1.0, [0.8] * 30)
app._refresh_cola()
app._tick_cola()
assert app.now_text.cget("text").endswith("…") and app.now_voice.cget("text")
assert app._nivel_visible > 0, "el medidor no se mueve mientras suena"
cola.terminar()
app._refresh_cola()
root.update()
assert t("History ({n})", n=1) in app.lbl_hist.cget("text")
app._repetir(cola.instantanea()[2][0].id)
root.update()
assert t("Queued ({n})", n=1) in app.lbl_cola.cget("text"), "repetir no encola"
app.set_theme("minimal")             # el panel se repinta sin errores
root.update()
# perfiles: desplegable con los de ejemplo, aplicar, guardar, renombrar, borrar
assert {"Robot", "Narrador"} <= set(app.profile_menu.cget("values"))
assert app.apply_profile("Robot")
assert app.current_engine == "robot" and app.metal_slider.get() == 85


def set_translation(value):
    initial = []

    def submit():
        dialog = next(w for w in root.winfo_children() if isinstance(w, mv.perfiles.simpledialog.Dialog))
        initial.append(dialog.entry.get())
        dialog.entry.delete(0, "end")
        dialog.entry.insert(0, value)
        dialog.ok()

    root.after(50, submit)
    app._profile_translation()
    return initial


assert set_translation("en") == [""]
assert app.build_job("Hola")["translate_to"] == "en"
assert set_translation("") == ["en"]
assert app.build_job("Hola")["translate_to"] == ""
app.profile_menu.set("Robot")
app._pedir_nombre = lambda *a, **k: "Prueba"
app.profile_save_new()
assert "Prueba" in app.profile_menu.cget("values")
app._pedir_nombre = lambda *a, **k: "Prueba2"
app.profile_rename()
assert "Prueba2" in app.cfg["profiles"] and "Prueba" not in app.cfg["profiles"]
app.profile_delete()
assert "Prueba2" not in app.cfg["profiles"]
root.update()
# Voice lab: edit, reorder and persist the active profile.
app.apply_profile("Robot")
app.voice_lab_button.invoke()
lab = app.voice_lab
root.update()
assert lab.win.winfo_exists()
check_menu_keyboard(lab.category)
check_menu_keyboard(lab.effect)
lab.preset("Horror narrator")
assert [e["id"] for e in lab.chain] == ["demonio", "cueva"]
# At maximum size every effect action must remain in the Tab order and viewport.
for _ in range(4):
    lab.add("eco")
app._apply_text_size(150)
root.update()
row_buttons = [w for row in lab.rows.winfo_children() for w in row.winfo_children()
               if isinstance(w, ctk.CTkButton)]
if TECLADO_EN_VENTANAS:
    tk.Misc.focus_force(lab.category)
    root.update()
    visited = set()
    for _ in range(100):
        current = root.focus_get()
        if current in row_buttons:
            visited.add(current)
            assert current.winfo_viewable()
            viewport = lab.rows._parent_canvas
            assert current.winfo_rooty() >= viewport.winfo_rooty()
            assert current.winfo_rooty() + current.winfo_height() <= viewport.winfo_rooty() + viewport.winfo_height()
            assert current.winfo_rootx() >= lab.win.winfo_rootx()
            assert current.winfo_rootx() + current.winfo_width() <= lab.win.winfo_rootx() + lab.win.winfo_width()
            assert current.winfo_rooty() >= lab.win.winfo_rooty()
            assert current.winfo_rooty() + current.winfo_height() <= lab.win.winfo_rooty() + lab.win.winfo_height()
        current.event_generate("<Tab>")
        root.update()
        if len(visited) == len(row_buttons):
            break
    assert visited == set(row_buttons)
lab.preset("Horror narrator")
app._apply_text_size(100)
root.update()
while lab.chain:
    row = lab.rows.winfo_children()[-1]
    next(w for w in row.winfo_children() if isinstance(w, ctk.CTkButton)
         and w.cget("text") == t("Remove")).invoke()
for category, effect in (("Places", "Echo"), ("Devices", "Telephone")):
    lab.category.set(t(category))
    lab.category.cget("command")(t(category))
    lab.effect.set(t(effect))
    lab.add_button.invoke()
last_row = lab.rows.winfo_children()[-1]
next(w for w in last_row.winfo_children() if isinstance(w, ctk.CTkButton)
     and w.cget("text") == t("Up")).invoke()
assert [e["id"] for e in lab.chain] == ["telefono", "eco"]
slider = next(w for w in lab.rows.winfo_children()[0].winfo_children()
              if isinstance(w, ctk.CTkSlider))
for theme, mode in (("discord", None), ("minimal", "claro"), ("cyberpunk", None)):
    app.set_theme(theme, mode)
    root.update()
    for selector in (lab.category, lab.effect):
        assert selector.cget("fg_color") == app._col("--surface-2")
        assert selector.cget("dropdown_fg_color") == app._col("--surface")
        assert selector.cget("dropdown_text_color") == app._col("--text")
    assert slider.cget("fg_color") == app._col("--border-strong")
    assert slider.cget("progress_color") == app._col("--accent")
    assert slider.cget("button_hover_color") == app._col("--accent-hover")
app.set_theme("discord")
slider.set(64)
if TECLADO_EN_VENTANAS:
    tk.Misc.focus_force(slider)
    root.update()
    slider.event_generate("<Right>")
else:
    slider.set(65)
    slider._command(65)
assert lab.chain[0]["intensidad"] == 65
queued = []
original_enqueue = app.worker.enqueue
app.worker.enqueue = queued.append
lab.preview(False)
app.tabview.set(next(iter(app.tab_texts)))
current_text = app.get_current_text()
current_text.delete("1.0", "end")
current_text.insert("1.0", "Texto para probar el efecto")
lab.preview(True)
app.worker.enqueue = original_enqueue
assert [job["text"] for job in queued] == [t("This is a test of my voice."), "Texto para probar el efecto"]
assert all(job["preview"] and job["opts"]["efectos"] == lab.chain for job in queued)
lab.save()
app._flush_config()
saved_chain = mv.load_config()["profiles"]["Robot"]["efectos"]
assert saved_chain == [{"id": "telefono", "intensidad": 65}, {"id": "eco", "intensidad": 50}]
assert app.build_job("hola")["opts"]["efectos"] == saved_chain
app.apply_profile("Narrador")

# Frases rápidas: vista, decir con el perfil activo y con uno propio, Ctrl+1
import frases  # noqa: E402
dichas = []
app.worker.enqueue = dichas.append
app.tabview.set(frases.tab_frases())
app.on_tab_changed()
root.update()
assert frases.categorias(app.cfg) == ["Saludos", "Reacciones"]
# los datos de ejemplo no se traducen al cambiar de idioma
assert frases.frases(app.cfg, "Saludos")[0]["text"] == "Hola a todos"
assert app.tabview.get() == t("⚡ Phrases") == frases.tab_frases()
assert app.frases_hint.cget("text") == t("Ctrl+1…9 say the first nine")
assert app.decir_frase("Saludos", 0)
assert dichas[-1]["text"] == "Hola a todos"
frases.editar(app.cfg, "Saludos", 1, perfil="Robot")
assert app.decir_frase("Saludos", 1)
assert dichas[-1]["engine"] == "robot", dichas[-1]
assert dichas[-1]["opts"]["efectos"] == saved_chain
assert app.root.bind("<Control-Key-9>"), "Ctrl+9 sin atajo"
app.decir_numero(1)
assert dichas[-1]["text"] == "Hola a todos" and len(dichas) == 3
app.frase_dialogo()
texto, cat, perf, sin = app._frase_dialogo_campos
texto.insert(0, "Frase nueva")
cat.set("Chistes")
app._frase_dialogo_aceptar()
assert frases.frases(app.cfg, "Chistes")[0]["text"] == "Frase nueva"
app.frase_dialogo("Chistes", 0)
texto, cat, perf, sin = app._frase_dialogo_campos
cat.set("Saludos")
app._frase_dialogo_aceptar()
assert frases.frases(app.cfg, "Chistes") == []
pedidas = []
app.confirmar = lambda *a, **k: pedidas.append(a) or True
frases.agregar(app.cfg, "Chistes", "uno")
app.categoria_borrar("Chistes")
assert pedidas[0][0] == t("Delete category"), pedidas
assert "Chistes" not in app.cfg["phrases"]
root.update()
# Pronunciación: pestaña, interruptor y reglas de ejemplo intactas
import pronunciacion  # noqa: E402
app.tabview.set(pronunciacion.tab_pronunciacion())
app.on_tab_changed()
root.update()
assert app.pron_switch.cget("text") == t("Use dictionary")
assert pronunciacion.reglas(app.cfg)[0]["say"] == "equis de"
app._pron_alternar()
assert app.status.cget("text").strip() in (t("🗣 Dictionary on"),
                                           t("🗣 Dictionary off"))
app._pron_agregar()
assert pronunciacion.reglas(app.cfg)[-1]["say"] == "cómo se dice"
app._pron_borrar(len(pronunciacion.reglas(app.cfg)) - 1)
# Soundboard: añadir (con ffmpeg falso), listar y encolar sin reproducir
import types  # noqa: E402
import soundboard  # noqa: E402
orig_run = soundboard.tts_engine._run


def _ffmpeg_falso(cmd, **kw):
    open(cmd[-1], "wb").close()
    return types.SimpleNamespace(returncode=0)


soundboard.tts_engine._run = _ffmpeg_falso
origen = os.path.join(tmp, "risa.mp3")
open(origen, "wb").close()
assert app.sb_anadir_archivo(origen)
soundboard.tts_engine._run = orig_run
assert [s["name"] for s in soundboard.sonidos(app.cfg)] == ["risa"]
app.tabview.set(soundboard.tab_soundboard())
app.on_tab_changed()
root.update()
assert not app.sb_anadir_archivo(os.path.join(tmp, "nota.txt"))
assert t("Unsupported format (use mp3, wav or ogg)") in app.status.cget("text")
visto = []
app.worker.enqueue = visto.append
assert app.sb_reproducir(0)
assert visto[0]["engine"] == "sound" and os.path.isfile(visto[0]["opts"]["file"])
assert app.listen_var.get() is False
app.listen_var.set(True)
app._persist_flags()
assert app.cfg["listen_self"] is True and app.worker.salidas()[0] is True
app.sb_borrar(0)
assert soundboard.sonidos(app.cfg) == []
# Cuadro «Decir»: siempre encima, Enter lo dice; la orden de otra ejecución lo abre
import instancia  # noqa: E402
visto.clear()
app.atender_orden(instancia.CMD_DECIR)
root.update()
assert app.decir_win.winfo_exists() and app.decir_win.attributes("-topmost")
app.decir_entry.insert(0, "hola desde el atajo")
assert app.decir_enviar() == "hola desde el atajo"
assert visto[0]["text"] == "hola desde el atajo"
root.update()
assert not app.decir_win.winfo_exists()
app.open_settings("Atajos")
root.update()
app.settings_win.destroy()
root.focus_force()
root.update()

# Ctrl+Shift sigue el orden de los perfiles aunque Shift cambie el símbolo.
visto.clear()
for n in range(3, 10):
    mv.perfiles.guardar(app.cfg, f"Profile {n}", app._profile_snapshot())
keycode = 49 if sys.platform.startswith("win") else 10
for n, nombre in enumerate(mv.perfiles.nombres(app.cfg)):
    root.event_generate("<KeyPress>", keycode=keycode + n, state=0x5)
    assert app.cfg["active_profile"] == nombre
    assert app.profile_menu.get() == nombre
assert not visto

# Entrega por el socket antes del mainloop y en turnos posteriores de Tk.
pendientes = queue.Queue()
servidor, _ = instancia.arrancar([], pendientes.put, puerto=0)
assert servidor is not None
assert instancia.enviar({"cmd": "perfil", "valor": "Robot"}, servidor.puerto)
app.registrar_atajo_global = lambda: False
app.iniciar_instancia(servidor, pendientes)
paradas = []
stop = app.worker.stop


def registrar_callar():
    paradas.append(True)
    root.quit()


def lanzar_ordenes():
    for argv in (["--decir", "Texto vía Stream Deck"], ["--frase", "1"],
                 ["--perfil", "Profile 9"], ["--callar"]):
        segundo, enviado = instancia.arrancar(argv, lambda cmd: None, puerto=servidor.puerto)
        assert segundo is None and enviado


app.worker.stop = registrar_callar
root.after(150, lanzar_ordenes)
limite = root.after(3000, root.quit)
root.mainloop()
root.after_cancel(limite)
app.worker.stop = stop
assert [job["text"] for job in visto] == ["Texto vía Stream Deck", "Hola a todos"]
assert visto[0]["engine"] == "robot", visto[0]
assert app.cfg["active_profile"] == app.profile_menu.get() == "Profile 9"
assert paradas == [True]
assert not app.decir_win.winfo_exists()
app._save_soon()
root.focus_force()
root.update()
root.event_generate("<Escape>")
assert os.path.isfile(mv.CONFIG_PATH), "config.json no se escribió"
print(f"GUI SMOKE OK ({sys.platform}, idioma={IDIOMA}, tema={app.theme})")
