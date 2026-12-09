# CONTEXTO.md — MultiVoice

## Qué es

App de escritorio en Python para **convertir texto en voz y hablar por un
micrófono virtual** en Discord y otras apps. Se escribe en la ventana, se pulsa
Hablar y la gente escucha la voz elegida.

- Motores: Microsoft Edge (todas sus voces neuronales en todos los idiomas,
  con internet), Google TTS (gTTS, con internet), **Piper** (voces neuronales
  descargadas, sin internet), las **voces de Windows** (solo en Windows) y el
  **sonido robot** local (espeak-ng + ffmpeg). Sin internet se cae a una voz
  local. Encima de cualquier motor va la cadena de efectos del perfil
  (`efectos.py`, Voice lab) y el volumen igualado (loudnorm).
- Micrófono virtual: en Linux un sink/source de PipeWire creado con `pactl`
  (`virtualmic.py`); en Windows el cable VB-CABLE si está instalado
  (`tts_engine.find_virtual_output`), si no, los altavoces.
- Pestañas de texto, cola de reproducción, guardar MP3/WAV y una biblioteca de
  audios (`~/MultiVoice_Audio`, `library.py`).
- Sistemas: **Linux** (desarrollo y uso real) y **Windows** (experimental,
  sin probar en un PC real). macOS no se soporta.

## Estructura

| Archivo | Qué hace |
|---|---|
| `multivoice.py` | Interfaz (clase `TTSApp`), configuración (`config.json`), hilo de reproducción con cola |
| `tts_engine.py` | Síntesis (edge/gtts/piper/windows/robot), conversión con ffmpeg, reproducción y búsqueda del dispositivo virtual |
| `virtualmic.py` | Crear y quitar el micrófono virtual en Linux |
| `library.py` | Limpieza de la biblioteca (solo archivos `voz_*` de más de 30 días) |
| `platform_utils.py` | Rutas de configuración y biblioteca por sistema, fuentes, tecla modificadora |
| `version.py` | Versión única de la app (la usan la interfaz, el aviso de versión y PyInstaller) |
| `idioma.py` | Idiomas de la interfaz: texto fuente en inglés y catálogo español |
| `temas.py` | Temas: lee `assets/temas/<nombre>.css` (contrato ui-tokens) |
| `pantalla_carga.py` | Pantalla de carga mientras se construye la ventana principal |
| `ajustes.py` | Ventana de Ajustes y diálogos modales (mezcla para `TTSApp`) |
| `perfiles.py` | Perfiles de voz con nombre (motor, voz, velocidad, tono, volumen, efectos) |
| `selector_voz.py` | Selector de voces usable con teclado: idioma, buscador, escucha previa y favoritas |
| `piper_local.py` / `piper_ui.py` / `piper_checksums.py` | Voces Piper sin internet: catálogo, descargas verificadas (SHA-256) y cancelables, instalación desde Ajustes |
| `efectos.py` | Catálogo de 27 efectos encadenables (tono, robots, personajes, lugares, aparatos) y sus filtros de ffmpeg |
| `voice_lab.py` | Vista Voice lab: editar la cadena de efectos del perfil activo |
| `etiquetas.py` | Etiquetas dentro del texto (`[voz:…]`, `[pausa:…]`, `[sonido:…]`, `[efecto:…]…[/efecto]`) y montaje continuo del audio |
| `limpiar_texto.py` | Limpia el texto de chat antes de leerlo (enlaces, formato, emojis) sin tocar las etiquetas |
| `emoji_datos.py` | Nombres CLDR de los emojis para leerlos en voz alta |
| `pronunciacion.py` | Diccionario de pronunciación aplicado antes de sintetizar |
| `cola.py` / `panel_cola.py` / `medidor.py` | Cola, historial y progreso (sin interfaz), su panel lateral y el medidor de nivel |
| `frases.py` | Frases rápidas por categorías (Ctrl+1…9) |
| `soundboard.py` | Soundboard: audios propios por el micrófono virtual |
| `biblioteca.py` | Vista de la Biblioteca de audios |
| `packs.py` / `pack_ui.py` | Paquetes `.mvpack` para compartir perfiles, efectos, frases y sonidos (ZIP validado y acotado) |
| `avatar.py` | Ventana de avatar PNGTuber que abre la boca con el nivel del audio |
| `pulsar_hablar.py` | Pulsar para hablar automático (pynput, solo si se activa) |
| `voz_vivo.py` | Voz en vivo en Linux: aplica efectos al micrófono real y lo envía al micrófono virtual |
| `traduccion.py` | Traducción antes de hablar, conservación de etiquetas y elección de voz para el idioma de destino |
| `movil.py` | Servidor HTTP local y página de control desde el móvil con código de acceso |
| `chat.py` | Lector de chat: filtra mensajes, asigna voces a autores y gestiona su cola |
| `instancia.py` / `atajo.py` / `decir_rapido.py` | Instancia única, órdenes `--decir`, `--callar`, `--frase`, `--perfil` y la cajita «Decir» siempre encima |
| `setup_wizard.py` | Asistente de primer uso y prueba del micrófono virtual por señal |
| `vb_cable_guide.py` | Guía para instalar y detectar VB-CABLE en Windows |
| `actualizaciones.py` | Aviso de versión nueva consultando las releases de GitHub |
| `tests/` | `test_*.py` (pytest, uno por módulo), `smoke_test.py` (motor), `gui_smoke.py` (ventana real en Xvfb) |

## Decisiones (2026-10-29)

- **Interfaz con CustomTkinter** (sigue siendo Python/Tk, empaquetado con
  PyInstaller en un solo archivo para Linux y Windows). Los motores TTS, la cola
  y el micrófono virtual **no se reescriben**: solo la capa visual y lo nuevo.
- **Estilos con las skills de diseño** (`ui-tokens` + `estilo-*`, en
  `~/.claude/skills`): el tema por defecto es **estilo-discord**; los 10 estilos
  de las skills se ofrecen como temas elegibles.
- **Interfaz en inglés por defecto con español opcional** (idioma.py: texto
  fuente en inglés dentro de `t()`, catálogo español; FASE 3 de plan.md).
- Funciones nuevas pedidas por el dueño: cola e historial visibles, perfiles de
  voz, frases rápidas, diccionario de pronunciación, escucharse a uno mismo,
  soundboard de archivos y un atajo global para hablar desde cualquier app.

## Reglas para el agente

- El agente no puede leer archivos fuera del repositorio (las skills viven en
  `~/.claude/skills`): lo que haga falta de ellas ya está copiado en el repo
  (`assets/temas/*.css`). Las reglas de cada skill se leen cargando la skill.

- Entorno: `.venv` creado con **uv** (ya está en el PATH del loop). El agente
  no puede instalar paquetes: las dependencias ya están instaladas
  (customtkinter, edge-tts, gTTS, imageio-ffmpeg, pytest, ruff). `pynput` está en
  requirements.txt para Windows y Linux (atajo global en Windows, pulsar para
  hablar): impórtalo de forma perezosa (`pulsar_hablar.py`) y que los tests no
  lo necesiten.
- **Nunca** llamar de verdad a `setup_virtual_mic`/`pactl` ni reproducir audio en
  los tests: usar los dobles que ya usa `tests/gui_smoke.py`.
- **Nunca** escribir en la configuración ni en la biblioteca reales del usuario
  en los tests: rutas temporales como en `gui_smoke.py`.
- Los tests de la interfaz se ejecutan sin pantalla con `xvfb-run -a`.
- Toda función nueva debe funcionar en Linux y Windows o degradar con un aviso
  claro (p. ej. el atajo global en Wayland).
- Empaquetado: si una dependencia trae archivos de datos (customtkinter los
  trae), el paso de PyInstaller de `.github/workflows/build.yml` debe incluirlos.
