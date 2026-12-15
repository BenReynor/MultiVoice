<div align="center">

**English** · [Español](README.es.md)

<img src="assets/icon.png" width="96" alt="MultiVoice icon">

# MultiVoice

**Turn text into speech and speak through a virtual microphone in Discord, Telegram, WhatsApp and any app that lets you pick a microphone**

Type in the window, press **Speak** and your audience hears you with the voice you chose.

**[⬇ Download the latest version](https://github.com/BenReynor/MultiVoice/releases/latest)** · Linux and Windows · no installation needed

</div>

> [!WARNING]
> **Windows is experimental and untested on a real PC.** MultiVoice is developed
> and used on Linux. On Windows the app builds and its window opens in automated
> tests, but the main feature, speaking into calling apps through the **VB-CABLE**
> virtual cable, has never been tried on real hardware. On Windows you must
> install VB-CABLE yourself (see [Virtual microphone on Windows](#virtual-microphone-on-windows)).
> If it fails, please [open an issue](https://github.com/BenReynor/MultiVoice/issues).

## Screenshots

| Main window (Discord theme) | Quick phrases |
|---|---|
| ![Main window](docs/capturas/en/principal.png) | ![Quick phrases](docs/capturas/en/frases.png) |
| **Audio library** | **Retro theme** (one of 10) |
| ![Library](docs/capturas/en/biblioteca.png) | ![Retro theme](docs/capturas/en/tema_retro.png) |

<p align="center"><img src="docs/capturas/en/voice_lab.png" width="520" alt="Voice lab"><br><em>Voice lab: the profile's effect chain</em></p>

<p align="center"><img src="docs/capturas/en/ajustes.png" width="520" alt="Settings → Shortcuts"><br><em>Settings → Shortcuts, with the global “speak” shortcut</em></p>

The interface is in **English by default**. To switch to Spanish, go to **Settings → General → Language / Idioma**, choose *Español* and restart the app. 🇪🇸 [Este README en español](README.es.md).

## What you can do

- **Three TTS engines:** Microsoft Edge neural voices (14 Spanish voices, online), Google TTS (gTTS, online) and the local **robot sound** (espeak-ng, offline) for a metallic robot voice, with metal (distortion), speed, pitch and volume controls.
- **Voice profiles:** save engine, voice, speed, pitch, volume and metal under a name (e.g. “Robot”, “Narrator”) and switch between them from the voice bar. Two sample profiles are included.
- **Quick phrases:** buttons grouped in categories that speak a phrase with one click, with the active profile or their own. The first nine are on **Ctrl+1 … Ctrl+9**.
- **Queue and history:** a side panel shows what is playing (with a progress bar and level meter), what is waiting in the queue (each item can be removed) and what you said this session (repeat with one click).
- **Pronunciation dictionary:** replacements applied before speaking with any engine (e.g. `xd` → “equis de”), whole word or not, case-insensitive; can be turned off.
- **Soundboard:** add your own audio files (mp3/wav/ogg), name them and play them through the virtual microphone, respecting the queue.
- **Hear yourself:** the **Hear myself** switch also plays through your speakers what goes out through the virtual mic.
- **Global shortcut to speak from any app:** `multivoice --decir` opens a small always-on-top box in the running app; type and press Enter. See [Global shortcut](#global-shortcut).
- **Several text tabs**, optional auto-clear after speaking, and **save audio** to MP3 or WAV.
- **Audio library:** with *Auto-save* on, every spoken text is saved with its text and voice; search, play, open the folder or delete. Files created by the app (`voz_*`) older than 30 days are deleted automatically; any other file in the folder is never touched.
- **10 themes** (Discord by default, minimal, cyberpunk, warm, data, anime, manga, glass, retro, brutalist), with light/dark variants where available.
- **Single instance:** opening it again brings the open window to the front instead of starting a second copy.

### New: voices, Voice lab and more

- **Hundreds of voices:** every Microsoft Edge voice in every language, in a **voice picker** with language, search, preview and favourites (keyboard-only friendly). On Windows, the **system voices** too.
- **Offline voices (Piper):** pick a Piper voice in Settings; it downloads verified (SHA-256) and then speaks with no connection. Without internet MultiVoice falls back to a local voice instead of going silent.
- **Voice lab:** chain effects on your voice and save them in the profile. 27 effects in five groups: pitch and rhythm (pitch, speed, vibrato, tremolo), robots (robot, alien, 8-bit, distortion, military radio), characters (demon, chipmunk, giant, ghost, whisper, choir), places (echo, cave, room, cathedral, bathroom, underwater, outdoors) and devices (telephone, old radio, megaphone, walkie-talkie, stadium).
- **Tags inside the text:** switch voice (from the tag on), pause, insert sounds or apply an effect to a part, all in one message:
  `Hello [pause:1] [voice:Robot]now I am a robot [sound:applause] [effect:eco]can you hear me?[/effect]` (effects use their id, e.g. `eco`, `robot`, `telefono`)
- **`.mvpack` packs:** export and import profiles, effects, phrases and sounds to share them.
- **PNGtuber avatar:** a window with your picture that opens its mouth when you speak, for OBS or streams.
- **Orders for Stream Deck and shortcuts:** `multivoice --decir "text"`, `--callar`, `--frase N` and `--perfil "Name"`; Ctrl+Shift+1…9 switch profile.
- **Automatic push-to-talk,** **mixing your real microphone** with the voice, **text cleanup** before reading (links, formatting, emojis), **levelled volume** across engines and a global **Stop** button.
- **First-run wizard** with a microphone test, **VB-CABLE guide** on Windows and **new-version notice**.

## Installation

### Platform status

| System | Status |
|--------|--------|
| **Linux** | ✅ Developed and tested here, including real audio through the virtual microphone. |
| **Windows** | 🧪 **Experimental, untested on a real PC.** It builds and the window opens in automated tests, but playback through VB-CABLE has not been tested on real hardware. `install.sh` and `start.sh` are Linux-only: on Windows use `multivoice.exe` or `python multivoice.py`. |

Windows builds are provided on a best-effort basis. If something fails there, please [open an issue](https://github.com/BenReynor/MultiVoice/issues) with your system version and what you saw.

### Option 1: pre-built binary (Linux and Windows)

Download the file for your system from [Releases](https://github.com/BenReynor/MultiVoice/releases), unzip it and open it. There is one `.zip` per system:

- `multivoice-linux-x86_64.zip` → Linux on Intel/AMD processors (most common)
- `multivoice-linux-arm64.zip` → Linux on ARM (Raspberry Pi, many ARM boards)
- `multivoice-windows-x64.zip` → Windows
- `MultiVoice-x86_64.AppImage` → Linux Intel/AMD in a single file, no unzipping (see below)

Nothing is installed and no shortcuts are created: the executable runs from wherever you unzip it.

- **Linux:** make it executable and run it. It only needs `pactl`/`pw-play` (PipeWire) to create the virtual microphone; `ffmpeg` and `espeak-ng` are already bundled.
  ```bash
  chmod +x multivoice && ./multivoice
  ```
- **Linux with the AppImage:** the same, without unzipping. It creates the 🎤 like the binary and takes the same orders (`--decir`, `--callar`…):
  ```bash
  chmod +x MultiVoice-x86_64.AppImage && ./MultiVoice-x86_64.AppImage
  ```
  If it says FUSE is missing, install `libfuse2` (or run it with `--appimage-extract-and-run`).
- **Windows:** run it; if SmartScreen shows “Windows protected your PC”, choose *More info → Run anyway* (the executable is not signed).

The binary includes Python, the speech libraries, `ffmpeg` and `espeak-ng`. It does not include the virtual audio cable for Windows, which must be installed separately (see below).

Every push to `main` also builds fresh binaries in GitHub Actions (workflow **Build**, artifacts per system), if you want the latest version before a release.

### Option 2: from source (Linux)

Requires Python 3.8+ with Tk and the system packages `ffmpeg` and `espeak-ng`. On Debian/Ubuntu:

```bash
sudo apt install ffmpeg espeak-ng python3-tk
git clone https://github.com/BenReynor/MultiVoice.git
cd MultiVoice
./install.sh     # launcher in the applications menu and on the desktop
./start.sh       # or open it from the launcher
```

`start.sh` creates the project's own `.venv` the first time (with [uv](https://docs.astral.sh/uv/) if installed, otherwise `venv` + `pip`) and installs `requirements.txt`; it re-syncs it whenever `requirements.txt` changes, showing a progress window meanwhile. The launcher created by `install.sh` finds the folder even if you move it within your home, and its icon updates together with the app.

On Windows from source: `python -m pip install -r requirements.txt` and `python multivoice.py`.

## Quick start

On Linux the app creates the `🎤` virtual microphone when it opens and removes it when it closes. In the app where you want to speak, select it as the input device:

- Discord: Settings → Voice & Video → Input device → `🎤`
- Any other app that lets you choose a microphone works the same way.

Open **Settings → Use in other apps** for individual instructions, including push-to-talk availability. You can save a push-to-talk key as a reminder per voice profile; MultiVoice does not press it automatically. Calls made on a mobile phone cannot use the computer’s virtual microphone.

Type some text, press **🔊 Speak** (or Enter) and the voice goes out through the virtual mic.

## Live voice and translation

On Linux, **Settings → Audio → Live voice** sends your real microphone through
live Voice lab effects to the virtual microphone, alongside synthesized speech.
Select a microphone and use **Edit live effects** to configure compatible
effects. It requires PulseAudio or PipeWire, a virtual microphone, system
FFmpeg with PulseAudio input and output support, and `paplay` (or `pw-play`
with PipeWire). Live voice is off by default and is not yet available on
Windows. **Stop** also turns off Live voice.

Each profile's **Mode** chooses what Live voice does: *Change my voice with
effects* (above) or *Speak with the profile's voice (speech to text)*: MultiVoice
recognises each phrase you say with Vosk, offline, and reads it with the
profile's voice 1–2 seconds later. The recognition model (about 40 MB; Spanish,
English, Portuguese or French) is downloaded from the same section.
**Hear myself (effects mode)** also plays your changed voice on your headphones.

Select a voice profile and use **Translate to…** to enter a target language code,
such as `es` for Spanish. Leave it empty to disable translation. If the profile's
voice speaks a different language, MultiVoice tries a favorite voice in the
target language first, then an Edge voice. MultiVoice uses Google Translate by
default. To use LibreTranslate, enter its server URL and API key if required in
**Settings → Audio**. If translation fails, MultiVoice reads the original text
and shows a warning once.

## Mobile control and chat reader

In **Settings → Mobile**, choose a port (default 8765) and select **Start
mobile server**. The server is off by default. Open the displayed address on a
device on the same network. The address contains the access code. The page lets
you speak text, select a profile, play quick phrases and sounds, and stop
playback. Regenerate the code in Settings to invalidate the previous one.

**Use this only on trusted networks.** The server uses unencrypted HTTP, so
others on the network can observe the address, access code and messages. Share
the address only with people you trust and stop the server when finished.

The **Chat reader**, also in Settings → Mobile, is off by default. Select
**Enable chat reader**, then **Save chat settings**. With the mobile server
running, scripts and bots can submit messages to `POST /api/chat` with the same
access code. Configure voice labels or IDs for a stable voice per author (leave
empty to use the active profile), author announcements, message length, link
and emoji removal, blocked words, ignored authors and queue limits. Excess
messages are counted as dropped; Stop clears the chat queue too.

For example, run this on the computer running MultiVoice, replacing `ACCESS_CODE`
with the current code and `8765` with the configured port:

```bash
curl -X POST http://127.0.0.1:8765/api/chat \
  -H 'X-Access-Code: ACCESS_CODE' -H 'Content-Type: application/json' \
  -d '{"author":"Alice","text":"Hello"}'
```

## Global shortcut

`multivoice --decir` asks the open MultiVoice to show a small always-on-top box: type, press Enter and it is spoken. To use it from any app, bind it to a key:

- **Linux:** Wayland does not let apps register global shortcuts, so the system does it. *Settings → Shortcuts* shows the exact command and, on GNOME, a button that creates the shortcut for you (default `Ctrl+Alt+H`). On other desktops, add a custom shortcut that runs that command.
- **Windows:** the app registers the shortcut itself (configurable in *Settings → Shortcuts*, default `Ctrl+Alt+H`).

## Keyboard shortcuts

| Shortcut | Action |
|----------|--------|
| Enter / Ctrl+Enter | Speak the current tab |
| Ctrl+T | New tab |
| Ctrl+W | Close tab |
| Ctrl+1 … Ctrl+9 | Say quick phrase 1–9 |
| F5 | Test the selected voice |
| Esc | Close Settings and dialogs |

## Virtual microphone on Windows

There the app cannot create the microphone on its own: it needs a virtual audio cable from the system. The app detects it and plays through it automatically; select the input in your calling app.

1. **Install the cable (once):** [VB-CABLE](https://vb-audio.com/Cable/) (installer, requires administrator permissions).
2. **Choose the input in your calling app:** select `CABLE Output` as its microphone.

To hear yourself, turn on **Hear myself** in the app (it also plays through your normal output).

### If something doesn't sound right

- Leave the app open; it only plays while running.
- If Discord sounds too low, try *Discord → Settings → Voice & Video → Disable audio processing* and adjust the input volume.
- If it doesn't detect the cable, the app plays through the speakers and warns you when it opens.

## Notes

- The `🎤` virtual mic only exists on Linux and while the app is open.
- Edge TTS and Google TTS need internet. The robot works offline and uses `espeak-ng`; it is bundled in the binaries (from source you need it installed).
- **Privacy:** with Edge TTS and Google TTS the text you type is sent to Microsoft and Google respectively. The robot sound is fully local. With Auto-save, the text is also stored in plain text next to each audio file.
- **Where things are saved:** the audio library goes to `~/MultiVoice_Audio` (Linux) or `Documents/MultiVoice_Audio` (Windows). Settings, profiles, quick phrases, the dictionary and the soundboard list are stored in `config.json`: in your user config folder for the packaged app (`~/.config/MultiVoice` or `%APPDATA%\MultiVoice`), next to `multivoice.py` when running from source.

## Development

```bash
.venv/bin/ruff check .
.venv/bin/python -m pytest -q
.venv/bin/python tests/smoke_test.py            # TTS engines (no network)
xvfb-run -a .venv/bin/python tests/gui_smoke.py # opens the real window headless
```

CI runs the same checks on Linux and Windows and builds the binaries (`.github/workflows/build.yml`). Packaged builds bundle CustomTkinter's data files (`--collect-all customtkinter`), the themes (`--add-data assets/temas`) and the icon; if you add a dependency with data files or a folder read at run time, add it to the “Build executable” step too. `CONTEXTO.md` explains the structure and the design decisions.

## Contributing

Contributions are welcome: open an [issue](https://github.com/BenReynor/MultiVoice/issues)
to report a bug or suggest an idea, or send a pull request. Run the checks in
[Development](#development) first (CI runs them on Linux and Windows). Testing on
a real Windows PC with VB-CABLE is especially helpful. The interface is in English (with optional Spanish).

## License

[MIT](LICENSE): you may use, copy, modify and distribute MultiVoice freely, including
in your own projects, as long as you keep the copyright notice.
