"""Idiomas de la interfaz: texto fuente en inglés, catálogo español opcional.

`t("Speak")` devuelve el texto tal cual en inglés y su traducción en español
si el idioma es «es» y la entrada está en `_ES`. Si falta, se muestra el
inglés. Los placeholders `{nombre}` se rellenan con str.format.

El idioma se fija con `set_idioma` ANTES de construir cualquier widget; no
evalúes `t()` al importar un módulo.
"""
IDIOMAS = {"en": "English", "es": "Español"}
POR_DEFECTO = "en"

_idioma = POR_DEFECTO

# inglés → español
_ES = {
    "Translate to…": "Traducir a…",
    "Select a profile first": "Selecciona primero un perfil",
    "Target language code (empty to disable):": "Código del idioma de destino (vacío para desactivar):",
    "Translation failed; reading the original text": "Falló la traducción; se leerá el texto original",
    "Translation service": "Servicio de traducción",
    "Leave the URL empty to use Google Translate.": "Deja la URL vacía para usar el traductor de Google.",
    "LibreTranslate server URL": "URL del servidor LibreTranslate",
    "LibreTranslate API key": "Clave API de LibreTranslate",

    "Install paplay to send synthesized speech to the virtual microphone.":
        "Instala paplay para enviar la voz sintetizada al micrófono virtual.",
    "Live voice": "Voz en vivo",
    "Edit live effects": "Editar efectos en vivo",
    "Hear myself (effects mode)": "Escucharme (modo efectos)",
    ("Plays your changed voice on your speakers or headphones as well. Use headphones so the "
     "microphone does not pick it up. In «speak with the profile's voice» mode use «Hear myself» "
     "in the main window instead."):
        "Reproduce también tu voz cambiada en tus altavoces o auriculares. Usa auriculares para que el "
        "micrófono no la capte. En el modo «hablar con la voz del perfil» usa «Escucharme» de la "
        "ventana principal.",
    "Change my voice with effects": "Cambiar mi voz con efectos",
    "Speak with the profile's voice (speech to text)": "Hablar con la voz del perfil (voz a texto)",
    "Mode (saved in the active profile)": "Modo (se guarda en el perfil activo)",
    "Speech recognition is not installed (Python package «vosk»).":
        "El reconocimiento de voz no está instalado (paquete de Python «vosk»).",
    "There is no speech recognition model for this voice's language.":
        "No hay modelo de reconocimiento de voz para el idioma de esta voz.",
    "Speech recognition model installed ({language}).": "Modelo de reconocimiento de voz instalado ({language}).",
    "Speech recognition model needed ({language}, {size} MB).":
        "Falta el modelo de reconocimiento de voz ({language}, {size} MB).",
    "Downloading… {percent}%": "Descargando… {percent}%",
    "Download failed: {error}": "Falló la descarga: {error}",
    ("With speech to text, MultiVoice listens to each phrase you say and reads it with the "
     "profile's voice (1–2 seconds later). It works offline once the model is downloaded."):
        "Con voz a texto, MultiVoice escucha cada frase que dices y la lee con la voz del perfil "
        "(1–2 segundos después). Funciona sin internet una vez descargado el modelo.",
    "Download speech recognition model": "Descargar modelo de reconocimiento de voz",
    "Download the speech recognition model in Settings → Live voice.":
        "Descarga el modelo de reconocimiento de voz en Ajustes → Voz en vivo.",
    "Live voice on: what you say is read with the profile's voice":
        "Voz en vivo activa: lo que dices se lee con la voz del perfil",
    "🗣 «{text}»": "🗣 «{text}»",
    "Turn on live voice": "Activar la voz en vivo",
    "🎙 Live voice": "🎙 Voz en vivo",
    "🎙 Live voice: on": "🎙 Voz en vivo: activa",
    "Live voice off": "Voz en vivo desactivada",
    "Live voice on: speak into your microphone": "Voz en vivo activa: habla por tu micrófono",
    "Your microphone with effects, in real time": "Tu micrófono con efectos, en tiempo real",
    "Your real microphone goes through the effects and into MultiVoice's virtual microphone while you talk. In Discord or another app, choose the MultiVoice microphone. Without your own effects it uses the active profile's. You can also turn it on with the 🎙 button in the main window.": "Tu micrófono real pasa por los efectos y llega al micrófono virtual de MultiVoice mientras hablas. En Discord u otra app, elige el micrófono de MultiVoice. Si no eliges efectos propios, usa los del perfil activo. También puedes activarla con el botón 🎙 de la ventana principal.",  # noqa: E501
    "Apply live effects": "Aplicar efectos en vivo",
    "Changing speed changes the duration of the live audio stream.":
        "Cambiar la velocidad altera la duración del audio en directo.",
    (
        'Live voice is only available on Linux with PulseAudio or PipeWire.'
    ): (
        'Voz en vivo solo está disponible en Linux con PulseAudio o PipeWire.'
    ),
    (
        'Live voice requires PulseAudio or PipeWire, a virtual microphone and system'
        ' FFmpeg.'
    ): (
        'Voz en vivo necesita PulseAudio o PipeWire, un micrófono virtual y FFmpeg '
        'del sistema.'
    ),
    (
        'System FFmpeg must support PulseAudio input and output.'
    ): (
        'FFmpeg del sistema debe admitir entrada y salida PulseAudio.'
    ),
    (
        'Live voice requires a running PulseAudio or PipeWire server.'
    ): (
        'Voz en vivo necesita un servidor PulseAudio o PipeWire activo.'
    ),
    (
        'Could not start live voice. Check FFmpeg and the audio server.'
    ): (
        'No se pudo iniciar Voz en vivo. Comprueba FFmpeg y el servidor de audio.'
    ),
    (
        'Live voice stopped. Check FFmpeg and the audio server.'
    ): (
        'Voz en vivo se detuvo. Comprueba FFmpeg y el servidor de audio.'
    ),
    "Chat reader": "Lector de chat",
    "Enable chat reader": "Activar lector de chat",
    "Say author before message": "Decir el autor antes del mensaje",
    "Remove links": "Quitar enlaces",
    "Remove emojis": "Quitar emojis",
    "Maximum message length": "Longitud maxima del mensaje",
    "Maximum queued chat messages": "Maximo de mensajes de chat en cola",
    "Voice labels or IDs (comma separated; empty uses profile)":
        "Voces o IDs (separados por comas; vacio usa el perfil)",
    "Blocked words (comma separated)": "Palabras bloqueadas (separadas por comas)",
    "Ignored authors (comma separated)": "Autores ignorados (separados por comas)",
    "Save chat settings": "Guardar ajustes del chat",
    "Chat messages dropped: {count}": "Mensajes de chat descartados: {count}",
    "Available voices: {voices}": "Voces disponibles: {voices}",
    "Available voices: {voices}… and {count} more (see the voice picker)": "Voces disponibles: {voices}… y {count} más (míralas en el selector de voz)",  # noqa: E501
    "Enter a length from 1 to 2000 and a queue limit from 1 to 1000.":
        "Introduce una longitud de 1 a 2000 y un limite de cola de 1 a 1000.",
    "{author} says: {text}": "{author} dice: {text}",
    "Speak": "Hablar",
    "Stop": "Callar",
    "Quick phrases": "Frases rápidas",
    "Soundboard": "Sonidos",
    "Mobile control": "Control móvil",
    "Type your text": "Escribe tu texto",
    "Connection error": "Error de conexión",
    "Mobile": "Móvil",
    "Allow devices on your local network to control MultiVoice. Share the address only with people you trust.": "Permite controlar MultiVoice desde dispositivos de tu red local. Comparte la dirección solo con personas de confianza.",  # noqa: E501
    "Port": "Puerto",
    "Start mobile server": "Iniciar servidor móvil",
    "Stop mobile server": "Detener servidor móvil",
    "Regenerate access code": "Regenerar código de acceso",
    "Address: {address}\nAccess code: {code}": "Dirección: {address}\nCódigo de acceso: {code}",
    "Mobile server is off": "El servidor móvil está apagado",
    "Could not start the server. Check the port and try again.": "No se pudo iniciar el servidor. Comprueba el puerto e inténtalo de nuevo.",  # noqa: E501
    "Audio cache limit": "Límite de caché de audio",
    "Clear audio cache": "Vaciar caché",
    "Text size": "Tamaño del texto",
    "Favorite": "Favorita",
    "Listen": "Escuchar",
    "Text cleanup": "Limpieza de texto",
    "Replace links": "Sustituir enlaces",
    "Shorten repetitions": "Acortar repeticiones",
    "Remove chat formatting and mentions": "Quitar formato de chat y menciones",
    "Collapse whitespace": "Reducir espacios repetidos",
    "Remove emojis instead of reading their names": "Quitar emojis en vez de leer sus nombres",
    "Microphone unavailable": "Micrófono no disponible",
    "Include my real microphone": "Incluir mi micrófono real",
    "Microphone": "Micrófono",
    "Microphone volume": "Volumen del micrófono",
    "No microphones found": "No se encontraron micrófonos",
    "Could not include the real microphone. Check the device and audio server.": (
        "No se pudo incluir el micrófono real. Comprueba el dispositivo y el servidor de audio."),
    "Microphone mixing is unavailable on this system.": "La mezcla del micrófono no está disponible en este sistema.",
    ("In Windows Sound settings, open your microphone properties, select Listen, "
     "enable Listen to this device and choose CABLE Input. Adjust its level in "
     "Windows. Disable listening there to stop mixing."): (
        "En Sonido de Windows, abre las propiedades del micrófono, selecciona Escuchar, "
        "activa Escuchar este dispositivo y elige CABLE Input. Ajusta su nivel en Windows. "
        "Desactiva Escuchar para detener la mezcla."),
    "VB-CABLE listening is active": "La escucha hacia VB-CABLE está activa",
    "VB-CABLE listening is not active": "La escucha hacia VB-CABLE no está activa",
    "Could not detect VB-CABLE listening": "No se pudo detectar la escucha hacia VB-CABLE",
    "Refresh status": "Actualizar estado",


    "Push-to-talk key": "Tecla para pulsar y hablar",
    "Press a key…": "Pulsa una tecla…",
    "Push-to-talk margin": "Margen de pulsar y hablar",
    "Wayland does not allow simulated keys. Use voice detection in your calling app.":
        "Wayland no permite simular teclas. Usa detección de voz en tu aplicación de llamadas.",
    "Save the key you configured in the other app as a reminder.":
        "Guarda la tecla configurada en la otra aplicación como recordatorio.",
    'Browse Piper voices': 'Explorar voces de Piper',
    'Cancelling…': 'Cancelando…',
    'Could not load the online catalogue: {error}': 'No se pudo cargar el catálogo en línea: {error}',
    'Delete Piper voice': 'Borrar voz de Piper',
    'Delete {voice} from this device?': '¿Borrar {voice} de este dispositivo?',
    'Download and install Piper for offline speech?': '¿Descargar e instalar Piper para hablar sin conexión?',
    'Downloaded': 'Descargada',
    'Downloading Piper voice…': 'Descargando voz de Piper…',
    'Install Piper': 'Instalar Piper',
    'Installing Piper…': 'Instalando Piper…',
    'Invalid Piper voice ID.': 'Identificador de voz de Piper no válido.',
    'Loading Piper voice catalogue…': 'Cargando el catálogo de voces de Piper…',
    'Local voices (Piper)': 'Voces locales (Piper)',
    'Missing SHA-256 checksum.': 'Falta la suma de comprobación SHA-256.',
    'No Piper voices downloaded.': 'No hay voces de Piper descargadas.',
    'Piper download cancelled.': 'Descarga de Piper cancelada.',
    'Piper executable missing from the archive.': 'El archivo descargado no contiene el ejecutable de Piper.',
    'Piper is unavailable on this system.': 'Piper no está disponible en este sistema.',
    'Piper voice selected: {voice}': 'Voz de Piper seleccionada: {voice}',
    'Piper voices': 'Voces de Piper',
    'Search voices': 'Buscar voces',
    'Select voice': 'Elegir voz',
    'The SHA-256 checksum does not match.': 'La suma de comprobación SHA-256 no coincide.',
    'Voices': 'Voces',

    "Language": "Idioma",
    "Choose a voice": "Elegir una voz",
    "All engines": "Todos los motores",
    "All languages": "Todos los idiomas",
    "Search name, language or country": "Buscar nombre, idioma o país",
    "Offline": "Sin internet",
    "Requires download": "Requiere descarga",
    "Hello, this is a preview of my voice.": "Hola, esta es una muestra de mi voz.",
    "Up/Down: select · Space: preview · F: favorite · Enter: choose · Esc: cancel": (
        "Arriba/abajo: seleccionar · Espacio: escuchar · F: favorita · Enter: elegir · Esc: cancelar"),

    "Check for updates at startup": "Buscar actualizaciones al arrancar",
    "A new version is available: {version}": "Hay una nueva versión disponible: {version}",
    "No release notes provided.": "No hay notas de la versión.",
    "Download update": "Descargar actualización",
    "Ignore this version": "Ignorar esta versión",
    'Set up VB-CABLE': 'Configurar VB-CABLE',
    'VB-CABLE is a virtual audio cable: MultiVoice plays into CABLE Input and your calling app receives CABLE Output as a microphone.': 'VB-CABLE es un cable de audio virtual: MultiVoice reproduce en CABLE Input y tu aplicación de llamadas recibe CABLE Output como micrófono.',  # noqa: E501
    '1. Open the official VB-Audio download page and download VB-CABLE for Windows.': '1. Abre la página oficial de descargas de VB-Audio y descarga VB-CABLE para Windows.',  # noqa: E501
    '2. Extract the download, then run the installer as administrator.': '2. Descomprime la descarga y ejecuta el instalador como administrador.',  # noqa: E501
    '3. Restart Windows to finish installing the driver. Then open MultiVoice and select CABLE Output in your calling app.': '3. Reinicia Windows para terminar la instalación del controlador. Después abre MultiVoice y elige CABLE Output en tu aplicación de llamadas.',  # noqa: E501
    'Open official download page': 'Abrir página oficial de descarga',
    'Check again': 'Comprobar de nuevo',
    'VB-CABLE was not found. Complete the steps above, then check again.': 'No se encontró VB-CABLE. Completa los pasos anteriores y vuelve a comprobar.',  # noqa: E501

    'Run setup again': 'Repetir configuración',
    'Setup': 'Configuración inicial',
    'Skip setup': 'Saltar configuración',
    'Next': 'Siguiente',
    'Back': 'Atrás',
    'Finish': 'Finalizar',
    'Choose your language': 'Elige tu idioma',
    'The main window language changes when you restart MultiVoice.': 'El idioma de la ventana principal cambia al reiniciar MultiVoice.',  # noqa: E501
    'Choose a voice and listen to a preview.': 'Elige una voz y escucha una muestra.',
    'Listen to voice': 'Escuchar voz',
    'Test the virtual microphone': 'Comprobar el micrófono virtual',
    'Linux sends a test tone to the virtual microphone and measures its monitor. Windows checks for VB-CABLE.': 'En Linux se envía un tono al micrófono virtual y se mide su monitor. En Windows se comprueba VB-CABLE.',  # noqa: E501
    'Test microphone': 'Probar micrófono',
    'Testing…': 'Comprobando…',
    'Signal detected.': 'Se detectó señal.',
    'No signal detected. Check the virtual microphone and try again.': 'No se detectó señal. Comprueba el micrófono virtual y vuelve a intentarlo.',  # noqa: E501
    'Choose your calling app': 'Elige tu aplicación de llamadas',

    "⚠️ Profile not found: {name}": "⚠️ Perfil no encontrado: {name}",
    "⚠️ No profile for Ctrl+Shift+{n}": "⚠️ No hay perfil para Ctrl+Shift+{n}",
    "Speak quick phrase 1–9": "Decir frase rápida 1–9",
    "Select profile 1–9": "Elegir perfil 1–9",
    "For Stream Deck, system shortcuts or scripts, run these commands. "
    "Use the path to multivoice.exe on Windows. Quote text and profile names containing spaces.":
        "Para Stream Deck, atajos del sistema o scripts, ejecuta estos comandos. "
        "En Windows, usa la ruta a multivoice.exe. Pon entre comillas los textos y nombres "
        "de perfil con espacios.",
    "Say text directly, play a quick phrase (1–9), select a saved profile by name, "
    "or stop playback and clear the queue. MultiVoice opens if it is not running.":
        "Di un texto directamente, reproduce una frase rápida (1–9), elige un perfil guardado "
        "por nombre o detén la reproducción y vacía la cola. MultiVoice se abre si está cerrado.",

    "Avatar": "Avatar",
    "Avatar settings": "Ajustes del avatar",
    "Settings apply to the active profile": "Los ajustes se aplican al perfil activo",
    "Closed mouth image": "Imagen con boca cerrada",
    "Open mouth image": "Imagen con boca abierta",
    "Use example avatar": "Usar avatar de ejemplo",
    "Background color": "Color de fondo",
    "Transparent background (if supported)": "Fondo transparente (si se admite)",
    "Mouth threshold": "Umbral de la boca",
    "Smoothing": "Suavizado",
    "Could not open the image": "No se pudo abrir la imagen",
    "Transparent background is not supported; using a solid color":
        "El fondo transparente no está disponible; se usa un color sólido",

    "Interpret tags": "Interpretar etiquetas",
    "Unknown sound: {name}": "Sonido desconocido: {name}",
    "Unknown profile: {name}": "Perfil desconocido: {name}",
    "Tag warning: {tags}": "Aviso de etiquetas: {tags}",
    "Inline tags: [voice:Profile] changes voice; [pause:seconds] adds silence; [sound:name] inserts a soundboard sound; [effect:id]text[/effect] applies an effect. Spanish names voz, pausa, sonido and efecto also work. Effects cannot be nested.": "Etiquetas: [voz:Perfil] cambia la voz; [pausa:segundos] inserta silencio; [sonido:nombre] inserta un sonido; [efecto:id]texto[/efecto] aplica un efecto. También se aceptan voice, pause, sound y effect. Los efectos no se pueden anidar.",  # noqa: E501  # noqa: E501
    'Pitch and rhythm': 'Tono y ritmo',
    'Vibrato': 'Vibrato',
    'Tremolo': 'Temblor',
    'Robots': 'Robots',
    'Alien': 'Alien',
    '8-bit': '8 bits',
    'Distortion': 'Distorsión',
    'Military radio': 'Radio militar',
    'Demon': 'Demonio',
    'Chipmunk': 'Ardilla',
    'Giant': 'Gigante',
    'Ghost': 'Fantasma',
    'Whisper': 'Susurro',
    'Choir': 'Coro',
    'Characters': 'Personajes',
    'Echo': 'Eco',
    'Cave': 'Cueva',
    'Room': 'Sala',
    'Cathedral': 'Catedral',
    'Bathroom': 'Baño',
    'Underwater': 'Bajo el agua',
    'Outdoors': 'Exterior',
    'Places': 'Lugares',
    'Telephone': 'Teléfono',
    'Old radio': 'Radio vieja',
    'Megaphone': 'Megáfono',
    'Walkie-talkie': 'Walkie-talkie',
    'Stadium': 'Estadio',
    'Devices': 'Aparatos',
    'Voice lab': 'Laboratorio de voz',
    'Effects are applied from top to bottom.': 'Los efectos se aplican de arriba abajo.',
    'Add effect': 'Añadir efecto',
    'Effect': 'Efecto',
    'Effect chain · Intensity': 'Cadena de efectos · Intensidad',
    'Presets': 'Ajustes listos',
    'Horror narrator': 'Narrador de terror',
    'Radio announcer': 'Locutor de radio',
    '▶ Test phrase': '▶ Frase de prueba',
    '▶ Current text': '▶ Texto actual',
    '▶ Preview queued': '▶ Escucha previa en cola',
    'Save to profile': 'Guardar en el perfil',
    'No effects yet. Choose a category and add one.': 'Aún no hay efectos. Elige una categoría y añade uno.',
    'Up': 'Subir',
    'Down': 'Bajar',
    'Remove': 'Quitar',
    'This is a test of my voice.': 'Esta es una prueba de mi voz.',
    'Voice effects saved.': 'Efectos de voz guardados.',

    "Discord, Telegram, WhatsApp and any app that lets you pick a microphone": (
        "Discord, Telegram, WhatsApp y cualquier app que permita elegir micrófono"),
    'Use in other apps': 'Usar en otras apps',
    "Select 🎤 on Linux or CABLE Output on Windows as the microphone. MultiVoice must stay open. Calls on a mobile phone cannot use this computer's virtual microphone.": 'Selecciona 🎤 en Linux o CABLE Output en Windows como micrófono. MultiVoice debe permanecer abierto. Las llamadas desde un móvil no pueden usar el micrófono virtual de este ordenador.',  # noqa: E501  # noqa: E501
    'Settings → Voice & Video → Input Device. Push-to-talk is available under Input Mode.': 'Ajustes → Voz y vídeo → Dispositivo de entrada. Pulsar para hablar está disponible en Modo de entrada.',  # noqa: E501  # noqa: E501
    'Settings → Advanced → Calls → Input device (or call settings). Push-to-talk is available in voice chats; check their settings.': 'Ajustes → Avanzado → Llamadas → Dispositivo de entrada (o ajustes de llamada). Los chats de voz pueden ofrecer pulsar para hablar; revisa sus ajustes.',  # noqa: E501  # noqa: E501
    'In a call, open the microphone/device menu and choose the input. Push-to-talk is not available for calls.': 'Durante una llamada, abre el menú de micrófono o dispositivos y elige la entrada. Las llamadas no ofrecen pulsar para hablar.',  # noqa: E501  # noqa: E501
    "In the browser's site permissions choose the microphone and allow access. Calling availability depends on the browser and WhatsApp version; push-to-talk is not available for calls.": 'En los permisos del sitio del navegador elige el micrófono y permite el acceso. La disponibilidad de llamadas depende del navegador y la versión de WhatsApp; las llamadas no ofrecen pulsar para hablar.',  # noqa: E501  # noqa: E501
    'Settings → Audio → Microphone. Hold Space to temporarily unmute when muted; this is not a configurable push-to-talk mode.': 'Ajustes → Audio → Micrófono. Mantén Espacio para activar temporalmente el micrófono silenciado; no es un modo configurable de pulsar para hablar.',  # noqa: E501  # noqa: E501
    'More options → Settings → Audio → Microphone, and allow microphone access in the browser. Hold Space to temporarily unmute.': 'Más opciones → Ajustes → Audio → Micrófono; permite el acceso en el navegador. Mantén Espacio para activar temporalmente el micrófono.',  # noqa: E501  # noqa: E501
    'Settings → Devices → Audio settings → Microphone, or Device settings during a call. Ctrl+Space temporarily unmutes where supported.': 'Ajustes → Dispositivos → Ajustes de audio → Micrófono, o Ajustes de dispositivo durante una llamada. Ctrl+Espacio activa temporalmente el micrófono cuando está disponible.',  # noqa: E501  # noqa: E501
    'Settings → Audio → Mic/Auxiliary Audio, or add an Audio Input Capture source. Push-to-talk can be enabled in Settings → Audio and assigned in Hotkeys.': 'Ajustes → Audio → Micrófono/audio auxiliar, o añade una fuente de captura de entrada de audio. Activa pulsar para hablar en Ajustes → Audio y asigna la tecla en Atajos.',  # noqa: E501  # noqa: E501
    'Games with voice chat': 'Juegos con chat de voz',
    "Open the game's audio or voice chat settings and select the input device; if absent, set the system default microphone. Push-to-talk availability and key depend on the game.": 'Abre los ajustes de audio o chat de voz del juego y elige la entrada; si no aparece, configura el micrófono predeterminado del sistema. La disponibilidad y la tecla de pulsar para hablar dependen del juego.',  # noqa: E501  # noqa: E501
    'Push-to-talk key for the active profile': 'Tecla de pulsar para hablar del perfil activo',
    'Save the key you configured in the other app as a reminder. MultiVoice does not press it automatically; hold it yourself while audio plays.': 'Guarda como recordatorio la tecla configurada en la otra app. MultiVoice no la pulsa automáticamente; mantenla pulsada mientras suena el audio.',  # noqa: E501  # noqa: E501
    'Select or create a profile first.': 'Selecciona o crea primero un perfil.',

    "Normalize volume": "Igualar volumen",
    "Global shortcut to stop": "Atajo global para callar",
    "Assign multivoice --callar to a system shortcut to stop playback and clear the queue.": (
        "Asigna multivoice --callar a un atajo del sistema para detener la reproducción y vaciar la cola."),

    "Offline fallback voice": "Voz de respaldo sin conexión",
    "Offline: using a local voice": "Sin conexión: usando voz local",
    "Robot": "Robot",
    "Disabled": "Desactivado",
    "Choose a downloaded Piper model…": "Elegir un modelo Piper descargado…",
    "Piper models": "Modelos Piper",
    "The Piper model needs its .onnx.json file.": "El modelo Piper necesita su archivo .onnx.json.",
    "The downloaded Piper model or its .onnx.json file is missing.":
        "No se encuentra el modelo Piper descargado o su archivo .onnx.json.",
    "Piper executable not found. Install Piper and add it to PATH.":
        "No se encuentra el ejecutable de Piper. Instala Piper y añádelo a PATH.",
    "Piper synthesis failed": "Falló la síntesis con Piper",
    "Audio conversion failed": "Falló la conversión de audio",
    # Pestañas
    "📁 Library": "📁 Biblioteca",
    "⚡ Phrases": "⚡ Frases",
    "🎵 Soundboard": "🎵 Soundboard",
    "🗣 Pronunciation": "🗣 Pronunciación",
    # Ventana principal: carga
    "Starting…": "Iniciando…",
    "Reading your settings…": "Leyendo tu configuración…",
    "Loading voices…": "Cargando voces…",
    "Creating the virtual microphone…": "Creando el micrófono virtual…",
    "Preparing the window…": "Preparando la ventana…",
    "Loading quick phrases…": "Cargando frases rápidas…",
    "Loading the dictionary…": "Cargando el diccionario…",
    "Loading the soundboard…": "Cargando el soundboard…",
    "Loading the library…": "Cargando la biblioteca…",
    "Applying the theme…": "Aplicando el tema…",
    "Ready": "Listo",
    # Ventana principal: cabecera, motor y voz, ajuste de voz
    "⚙ Settings": "⚙ Ajustes",
    "Theme": "Tema",
    "Engine": "Motor",
    "Voice": "Voz",
    "👂 Test": "👂 Probar",
    "Speed": "Velocidad",
    "Pitch": "Tono",
    "Volume": "Volumen",
    "Metal": "Metal",
    "🤖 Robot sound: deep, robotic voice. Raise «Metal» for more distortion.":
        "🤖 Sonido robot: voz grave y robótica. Sube «Metal» para más distorsión.",
    "✨ Neural voices (need internet). Microsoft Edge: {count} voices.":
        "✨ Voces neuronales (necesitan internet). Microsoft Edge: {count} voces.",
    "🌐 Google TTS (needs internet). Several languages; no voice settings.":
        "🌐 Google TTS (necesita internet). Varios idiomas; sin ajustes de voz.",
    "✨ Voices available.": "✨ Voces disponibles.",
    # Ventana principal: pestañas, barra inferior y casillas
    "Voice {n}": "Voz {n}",
    "＋ New": "＋ Nueva",
    "✕ Close": "✕ Cerrar",
    "Auto-clear": "Borrar al hablar",
    "Queue audio": "Encolar",
    "Auto-save": "Autoguardado",
    "Hear myself": "Escucharme",
    "🔊 Speak": "🔊 Hablar",
    "⏹ Stop": "⏹ Detener",
    "💾 Save": "💾 Guardar",
    # Barra de estado
    "✅ Ready: pick an engine and a voice": "✅ Listo: elige motor y voz",
    "🔊 Speaking...": "🔊 Hablando...",
    "✅ Done": "✅ Listo",
    "⏹ Stopped": "⏹ Detenido",
    "⚠️ Error: {error}": "⚠️ Error: {error}",
    "🎤 Virtual cable: {name}": "🎤 Cable virtual: {name}",
    "No virtual cable: install VB-CABLE": "Sin cable virtual: instala VB-CABLE",
    "⚠️ Type something before speaking": "⚠️ Escribe algo antes de hablar",
    "⚠️ There is nothing to save": "⚠️ No hay nada que guardar",
    "✅ Saved: {name}": "✅ Guardado: {name}",
    "💾 Saving...": "💾 Guardando...",
    "⚠️ Maximum number of tabs reached": "⚠️ Máximo de pestañas alcanzado",
    # Panel de cola
    "Now playing": "Ahora suena",
    "Nothing is playing": "Nada suena ahora",
    "Level": "Nivel",
    "Queued": "En cola",
    "Queued ({n})": "En cola ({n})",
    "History": "Historial",
    "History ({n})": "Historial ({n})",
    "Clear": "Limpiar",
    "The queue is empty": "La cola está vacía",
    "You haven't said anything yet this session":
        "Aún no has dicho nada en esta sesión",
    "🗑 Removed from the queue": "🗑 Quitado de la cola",
    "🔁 Repeating: {text}": "🔁 Repitiendo: {text}",
    # Perfiles
    "Profile": "Perfil",
    "— No profile —": "— Sin perfil —",
    "New profile": "Nuevo perfil",
    "Profile name:": "Nombre del perfil:",
    "Rename profile": "Renombrar perfil",
    "Update profile": "Actualizar perfil",
    "Delete profile": "Borrar perfil",
    "Remove from queue": "Quitar de la cola",
    "Repeat": "Repetir",
    "New name:": "Nuevo nombre:",
    "The profile needs a name": "El perfil necesita un nombre",
    "A profile «{name}» already exists": "Ya existe un perfil «{name}»",
    "🎭 Profile «{name}» applied": "🎭 Perfil «{name}» aplicado",
    "Profile «{name}» deactivated: you chose another voice": "Perfil «{name}» desactivado: elegiste otra voz",
    "🎭 Profile «{name}» saved": "🎭 Perfil «{name}» guardado",
    "🎭 Profile «{name}» updated": "🎭 Perfil «{name}» actualizado",
    "🎭 Profile renamed to «{name}»": "🎭 Perfil renombrado a «{name}»",
    "🎭 Profile «{name}» deleted": "🎭 Perfil «{name}» borrado",
    # Ajustes, atajos y cuadro «Decir»
    'General':
        'General',
    'Audio':
        'Audio',
    'Robot sound':
        'Sonido robot',
    'Shortcuts':
        'Atajos',
    'Delete':
        'Borrar',
    'Cancel':
        'Cancelar',
    'MultiVoice Settings':
        'Ajustes de MultiVoice',
    'SETTINGS':
        'AJUSTES',
    'Close':
        'Cerrar',
    'Esc to close':
        'Esc para cerrar',
    'Voice engine':
        'Motor de voz',
    'Edge and Google need internet; the robot sound works offline.':
        'Edge y Google necesitan internet; el sonido robot funciona sin conexión.',
    'Maximum number of text tabs':
        'Máximo de pestañas de texto',
    'Tabs':
        'Pestañas',
    'Library folder':
        'Carpeta de la biblioteca',
    'The theme is chosen in the main window.':
        'El tema se elige en la ventana principal.',
    'After speaking':
        'Después de hablar',
    'Clear the text after speaking':
        'Borrar el texto al hablar',
    'Playback':
        'Reproducción',
    'Queue audio (do not interrupt)':
        'Encolar audios (no interrumpir)',
    'Library':
        'Biblioteca',
    'Save every spoken audio':
        'Guardar cada audio hablado',
    'Speed (wpm)':
        'Velocidad (ppm)',
    'espeak pitch':
        'Tono espeak',
    'Metal (distortion)':
        'Metal (distorsión)',
    'Volume (dB)':
        'Volumen (dB)',
    'Speak the current tab':
        'Hablar la pestaña actual',
    'Speak from the editor':
        'Hablar desde el editor',
    'New tab':
        'Nueva pestaña',
    'Close tab':
        'Cerrar pestaña',
    'Test the chosen voice':
        'Probar la voz elegida',
    'Global shortcut to speak':
        'Atajo global para hablar',
    'Opens an always-on-top box where you type and Enter says it. Format: ctrl+alt+h.':
        'Abre un cuadro siempre encima donde escribes y Enter lo dice. Formato: ctrl+alt+h.',
    'Invalid shortcut':
        'Atajo no válido',
    'Saved':
        'Guardado',
    'Could not register':
        'No se pudo registrar',
    'Save':
        'Guardar',
    ("On Linux (Wayland) apps cannot register global shortcuts. Assign the "
     "command «multivoice --decir» to a key in your system settings "
     "(Keyboard → Custom shortcuts) and it will open an always-on-top box "
     "where you type and Enter says it."):
        ("En Linux (Wayland) las apps no pueden registrar atajos globales. "
         "Asigna el comando «multivoice --decir» a una tecla en los ajustes "
         "de tu sistema (Teclado → Atajos personalizados) y abrirá un cuadro "
         "siempre encima donde escribes y Enter lo dice."),
    'Created in GNOME: {key}':
        'Creado en GNOME: {key}',
    'Could not create it: {error}':
        'No se pudo crear: {error}',
    'Create shortcut in GNOME':
        'Crear atajo en GNOME',
    'gsettings failed':
        'gsettings falló',
    'Invalid shortcut: use e.g. ctrl+alt+h':
        'Atajo no válido: usa p. ej. ctrl+alt+h',
    '⚠️ Could not register the global shortcut ({shortcut})':
        '⚠️ No se pudo registrar el atajo global ({shortcut})',
    'Say':
        'Decir',
    'Type and press Enter to say it…':
        'Escribe y pulsa Enter para decirlo…',
    # Ajustes → General → idioma
    "Language / Idioma": "Idioma / Language",
    "The language changes when you restart MultiVoice.":
        "El idioma cambia al reiniciar MultiVoice.",
    # Frases, Pronunciación, Soundboard y Biblioteca
    'The category needs a name':
        'La categoría necesita un nombre',
    'A category «{name}» already exists':
        'Ya existe la categoría «{name}»',
    'The phrase cannot be empty':
        'La frase no puede estar vacía',
    '＋ Phrase':
        '＋ Frase',
    '＋ Category':
        '＋ Categoría',
    'Ctrl+1…9 say the first nine':
        'Ctrl+1…9 dicen las nueve primeras',
    'No phrases. Create a category or press «＋ Phrase».':
        'No hay frases. Crea una categoría o pulsa «＋ Frase».',
    'Empty category':
        'Categoría vacía',
    '⚠️ No phrase for Ctrl+{n}':
        '⚠️ No hay frase para Ctrl+{n}',
    '⚡ Phrase deleted':
        '⚡ Frase borrada',
    'New category':
        'Nueva categoría',
    'Category name:':
        'Nombre de la categoría:',
    '⚡ Category «{name}» created':
        '⚡ Categoría «{name}» creada',
    'Rename category':
        'Renombrar categoría',
    '⚡ Category renamed to «{name}»':
        '⚡ Categoría renombrada a «{name}»',
    'Delete category':
        'Borrar categoría',
    'Delete «{name}» and its {n} phrases?':
        '¿Borrar «{name}» y sus {n} frases?',
    '⚡ Category «{name}» deleted':
        '⚡ Categoría «{name}» borrada',
    'Edit phrase':
        'Editar frase',
    'New phrase':
        'Nueva frase',
    'Phrase':
        'Frase',
    'Category':
        'Categoría',
    'Phrase voice':
        'Voz de la frase',
    '— Active profile —':
        '— Perfil activo —',
    '⚡ Phrase saved':
        '⚡ Frase guardada',
    'The text to replace cannot be empty':
        'El texto a reemplazar no puede estar vacío',
    'Use dictionary':
        'Usar diccionario',
    '＋ Rule':
        '＋ Regla',
    'No rules. Press «＋ Rule».':
        'Sin reglas. Pulsa «＋ Regla».',
    'Whole word':
        'Palabra completa',
    '🗣 Dictionary on':
        '🗣 Diccionario activado',
    '🗣 Dictionary off':
        '🗣 Diccionario desactivado',
    'Unsupported format (use mp3, wav or ogg)':
        'Formato no soportado (usa mp3, wav u ogg)',
    'ffmpeg could not convert the file':
        'ffmpeg no pudo convertir el archivo',
    'The sound needs a name':
        'El sonido necesita un nombre',
    'The sound file is missing':
        'Falta el archivo del sonido',
    '＋ Add sound':
        '＋ Añadir sonido',
    'No sounds. Press «＋ Add sound» (mp3, wav or ogg).':
        'Sin sonidos. Pulsa «＋ Añadir sonido» (mp3, wav u ogg).',
    'Add sounds':
        'Añadir sonidos',
    'All files':
        'Todos los archivos',
    '🎵 Sound added':
        '🎵 Sonido añadido',
    'Rename sound':
        'Renombrar sonido',
    '⚠ The file for that sound is missing':
        '⚠ Falta el archivo de ese sonido',
    '🔍 Search by text or voice…':
        '🔍 Buscar por texto o voz…',
    '🔄 Refresh':
        '🔄 Actualizar',
    '📂 Open folder':
        '📂 Abrir carpeta',
    '{n} audios for «{query}»':
        '{n} audios para «{query}»',
    '{n} audio':
        '{n} audio',
    '{n} audios':
        '{n} audios',
    'Nothing matches the search.':
        'Nada coincide con la búsqueda.',
    'No audios yet. Turn on «Auto-save» or press Save to fill the library.':
        'Aún no hay audios. Activa «Guardado automático» o pulsa Guardar para llenar la biblioteca.',
    'The library folder does not exist yet.':
        'La carpeta de la biblioteca todavía no existe.',
    'Showing the {n} most recent; use search to narrow down.':
        'Se muestran los {n} más recientes; usa la búsqueda para afinar.',
    'unknown voice':
        'voz desconocida',
    '🗑 Delete':
        '🗑 Borrar',
    '▶ Play':
        '▶ Reproducir',
    '▶ Playing {name}':
        '▶ Reproduciendo {name}',
    '⚠️ Could not play: {error}':
        '⚠️ No se pudo reproducir: {error}',
    'Delete this audio?':
        '¿Borrar este audio?',
    '«{name}» will be deleted from the library. This cannot be undone.':
        'Se borrará «{name}» de la biblioteca. No se puede deshacer.',
    '⚠️ Could not delete: {error}':
        '⚠️ No se pudo borrar: {error}',
    '🗑️ Deleted {name}':
        '🗑️ Borrado {name}',
    '⚠️ Could not open the folder: {error}':
        '⚠️ No se pudo abrir la carpeta: {error}',
    'Save audio':
        'Guardar audio',
    'MultiVoice: playback error ({error})':
        'MultiVoice: error de reproducción ({error})',
    '🧹 Automatic cleanup: {n} old file(s) removed':
        '🧹 Limpieza automática: {n} archivo(s) antiguos eliminados',
}


def set_idioma(codigo):
    """Fija el idioma activo; un código desconocido vuelve al inglés."""
    global _idioma
    _idioma = codigo if codigo in IDIOMAS else POR_DEFECTO


def idioma():
    return _idioma


_ES.update({
    "Export pack": "Exportar paquete",
    "📦 Packs": "📦 Paquetes",
    "New text tab (Ctrl+T)": "Nueva pestaña de texto (Ctrl+T)",
    "Close this text tab (Ctrl+W)": "Cerrar esta pestaña de texto (Ctrl+W)",
    "Export or import a pack": "Exportar o importar un paquete",
    "Export pack…": "Exportar paquete…",
    "Import pack…": "Importar paquete…",
    "Speak the current tab (Ctrl+Enter)": "Hablar la pestaña actual (Ctrl+Enter)",
    "Import pack": "Importar paquete",
    "Choose profiles to include": "Elige los perfiles que incluir",
    "Include soundboard sounds": "Incluir sonidos de la mesa de sonido",
    "Pack error": "Error del paquete",
    "Pack exported": "Paquete exportado",
    "Pack imported": "Paquete importado",
    "Profiles": "Perfiles",
    "Phrase categories": "Categorías de frases",
    "Dictionary entries": "Entradas del diccionario",
    "Sounds": "Sonidos",
    "(name conflict)": "(nombre repetido)",
    "When names conflict:": "Si los nombres coinciden:",
    "Rename incoming": "Renombrar los nuevos",
    "Replace existing": "Reemplazar los existentes",
    "Skip incoming": "Omitir los nuevos",
})

def t(texto, **kwargs):
    """Traduce `texto` (inglés) al idioma activo y rellena los placeholders."""
    if _idioma == "es":
        texto = _ES.get(texto, texto)
    return texto.format(**kwargs) if kwargs else texto
