# Lecciones aprendidas — memoria del proyecto

Cada lección evita repetir un error ya corregido (corrección única de errores).
El agente lee este archivo antes de cada tarea, así que escribe aquí TODO lo que
no quieras que vuelva a pasar. El dedalo añade una entrada automática cuando
una tarea queda bloqueada ([B]).

Formato recomendado:
- Síntoma: qué falló.
- Causa: por qué falló.
- Prevención: qué hacer para no repetirlo (o qué cambiar en plan.md).
- Prueba: cómo verificar que está resuelto (test/check).

Añade las tuyas con el botón "+ Nueva lección" de la pestaña Memoria, o a mano.

- Síntoma: el revisor rechazó la ventana nueva porque el ejecutable de PyInstaller no incluía los datos de customtkinter ni assets/temas.
  Causa: temas.py lee assets/temas/*.css en tiempo de ejecución y customtkinter trae archivos propios.
  Prevención: build.yml ya tiene `--collect-all customtkinter` y `--add-data assets/temas`; si añades otra dependencia con datos o una carpeta que se lea en ejecución, añádela también a ese paso de build.yml en la misma tarea.
  Prueba: buscar la dependencia/carpeta en el paso «Build executable» de .github/workflows/build.yml.

## 2026-12-03 11:16 — Tarea bloqueada: Selector de voces con idioma, buscador, escucha previa y favoritas
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 2: [GATE] ✗ juez: criterio NO cumplido (El atajo abre el selector, pero el teclado no permite usar los filtros, escuchar, marcar ni elegir voces.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.2 s [GATE] ⏱ 90_multivoice.py: 24.5 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 34.3 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 11:31 — Tarea bloqueada: Voces locales Piper descargables
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: protegidos_alterados en la iteración 3: .github/workflows/build.yml
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 11:41 — Corregida en reintento: Plan B sin conexión
- Síntoma: El gate falló antes de pasar: [GATE] ✗ juez: criterio NO cumplido (Ajustes solo ofrece Robot o Desactivado; no permite elegir una voz Piper descargada como respaldo.); [GATE] ✗ criterio: 98_criterio.py falló
- Causa: [GATE] ✗ juez: criterio NO cumplido (Ajustes solo ofrece Robot o Desactivado; no permite elegir una voz Piper descargada como respaldo.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.2 s [GATE] ⏱ 90_multivoice.py: 21.9 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 11.9 s
- Prevención: Evita exactamente ese fallo y compruébalo con `.dedalo/estado/gate --solo 98_criterio.py` antes de terminar (98_criterio.py).

## 2026-12-03 11:52 — Tarea bloqueada: Hablar mientras se genera y caché de audio
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 6: [GATE] ✗ juez: criterio NO cumplido (Si la siguiente frase tarda más en generarse de lo que dura la anterior, se agota el audio y hay un corte audible.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.3 s [GATE] ⏱ 90_multivoice.py: 22.4 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 20.4 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 12:01 — Tarea bloqueada: Pulsar para hablar automático
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 8: [GATE] ✗ juez: criterio NO cumplido (Si pynput falla al soltar, se pierde la tecla sin reintentar. La cola tampoco detecta códigos de error del reproductor.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.4 s [GATE] ⏱ 90_multivoice.py: 22.3 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 28.1 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 12:09 — Tarea bloqueada: Mezclar el micrófono real con la voz
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 9: [GATE] ✗ juez: criterio NO cumplido (En Windows, la detección puede indicar escucha activa aunque el micrófono o VB-CABLE estén deshabilitados.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.3 s [GATE] ⏱ 90_multivoice.py: 22.5 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 84.5 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 12:18 — Tarea bloqueada: Limpiar el texto antes de leerlo
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 10: [GATE] ✗ juez: criterio NO cumplido (Un enlace en negrita queda como «**enlace» y el diccionario puede modificar las etiquetas de la FASE 5.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.4 s [GATE] ⏱ 90_multivoice.py: 22.8 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 26.1 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 12:30 — Tarea bloqueada: Motor de efectos encadenables
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 12: [GATE] ✗ juez: criterio NO cumplido (Los perfiles guardados con motor Edge y voz Robot pierden el sonido metálico al migrar.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 5.1 s [GATE] ⏱ 90_multivoice.py: 22.9 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 23.0 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 14:26 — Corregida en reintento: Vista «Voice lab»
- Síntoma: El gate falló antes de pasar: [GATE] ✗ juez: criterio NO cumplido (Los selectores y deslizadores ignoran los tokens del tema; las frases con perfil propio omiten sus efectos.); [GATE] ✗ criterio: 98_criterio.py falló
- Causa: [GATE] ✗ juez: criterio NO cumplido (Los selectores y deslizadores ignoran los tokens del tema; las frases con perfil propio omiten sus efectos.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.3 s [GATE] ⏱ 90_multivoice.py: 24.5 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 24.7 s
- Prevención: Evita exactamente ese fallo y compruébalo con `.dedalo/estado/gate --solo 98_criterio.py` antes de terminar (98_criterio.py).

## 2026-12-03 15:13 — Tarea bloqueada: Accesibilidad
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 8: [GATE] ✗ juez: criterio NO cumplido (Al 150 %, Voice lab oculta botones de la cadena de efectos y quedan fuera del recorrido con Tab.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.6 s [GATE] ⏱ 90_multivoice.py: 53.5 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 45.4 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 15:27 — Tarea bloqueada: AppImage para Linux
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: protegidos_alterados en la iteración 10: .github/workflows/appimage.yml
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 15:41 — Tarea bloqueada: Documentación y capturas
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 11: [GATE] ✗ juez: criterio NO cumplido (CONTEXTO.md sigue sin documentar los módulos nuevos de efectos, etiquetas, paquetes, avatar, Piper y asistente.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 1.9 s [GATE] ⏱ 90_multivoice.py: 34.6 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 46.4 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 17:22 — Tarea bloqueada: Hablar mientras se genera y caché de audio
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 3: [GATE] ✗ juez: criterio NO cumplido (La reproducción espera al menos dos frases en textos largos, aunque la primera ya esté lista.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 2.2 s [GATE] ⏱ 90_multivoice.py: 62.5 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 14.3 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 21:02 — Corregida en reintento: Motor de efectos encadenables
- Síntoma: El gate falló antes de pasar: [GATE] ✗ juez: criterio NO cumplido (La migración aplica el efecto robot a perfiles antiguos de otros motores y cambia cómo suenan.); [GATE] ✗ criterio: 98_criterio.py falló
- Causa: [GATE] ✗ juez: criterio NO cumplido (La migración aplica el efecto robot a perfiles antiguos de otros motores y cambia cómo suenan.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 6.1 s [GATE] ⏱ 90_multivoice.py: 62.1 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 15.3 s
- Prevención: Evita exactamente ese fallo y compruébalo con `.dedalo/estado/gate --solo 98_criterio.py` antes de terminar (98_criterio.py).

## 2026-12-03 21:15 — Tarea bloqueada: Accesibilidad
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 4: [GATE] ✗ juez: criterio NO cumplido (Enter y Espacio no abren los filtros de idioma y motor del selector de voces.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 8.1 s [GATE] ⏱ 90_multivoice.py: 84.0 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 52.9 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 21:23 — Tarea bloqueada: AppImage para Linux
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: protegidos_alterados en la iteración 5: .github/workflows/build.yml
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-03 21:31 — Tarea bloqueada: Documentación y capturas
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 6: [GATE] ✗ juez: criterio NO cumplido (CONTEXTO.md sigue sin documentar los módulos nuevos, como voice_lab.py, etiquetas.py, packs.py, avatar.py y setup_wizard.py.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 8.3 s [GATE] ⏱ 90_multivoice.py: 68.3 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 21.2 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-04 00:10 — Tarea bloqueada: Hablar mientras se genera y caché de audio
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 1: [GATE] ✗ juez: criterio NO cumplido (Hay cortes si la frase siguiente tarda en generarse. Con etiquetas, se genera todo antes de reproducir.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 7.8 s [GATE] ⏱ 90_multivoice.py: 62.8 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 13.5 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-04 06:35 — Tarea bloqueada: Hablar mientras se genera y caché de audio
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 1: [GATE] ✗ juez: criterio NO cumplido (Al repetir una frase rápida con audio local en caché, se espera primero a que falle el motor en línea.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 7.9 s [GATE] ⏱ 90_multivoice.py: 63.8 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 31.1 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-04 06:58 — Tarea bloqueada: Accesibilidad
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 2: [GATE] ✗ juez: criterio NO cumplido (La importación de packs tiene opciones inaccesibles por teclado y la captura de teclas en Ajustes intercepta Esc.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 8.0 s [GATE] ⏱ 90_multivoice.py: 77.4 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 82.0 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-09 15:09 — Tarea bloqueada: Cambiar tu voz en vivo (Linux)
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 1: [GATE] ✗ juez: criterio NO cumplido (En PulseAudio sin PipeWire, Voz en vivo se habilita, pero la voz sintetizada depende de pw-play.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 9.2 s [GATE] ⏱ 90_multivoice.py: 82.7 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 31.7 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-09 15:21 — Tarea bloqueada: Traducir antes de hablar
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 2: [GATE] ✗ juez: criterio NO cumplido (La traducción altera etiquetas válidas con espacios, como [voice : Robot], y puede romper su referencia.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 9.6 s [GATE] ⏱ 90_multivoice.py: 81.5 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 33.2 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-09 15:41 — Tarea bloqueada: Documentación de la FASE 8
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 5: [GATE] ✗ juez: criterio NO cumplido (CONTEXTO.md no documenta los módulos nuevos movil.py y chat.py.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 9.7 s [GATE] ⏱ 90_multivoice.py: 82.0 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 13.7 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.

## 2026-12-09 16:21 — Corregida en reintento: Cambiar tu voz en vivo (Linux)
- Síntoma: El gate falló antes de pasar: [GATE] ✗ juez: criterio NO cumplido (El interruptor se desactiva con PulseAudio independiente, aunque el criterio admite PulseAudio o PipeWire.); [GATE] ✗ criterio: 98_criterio.py falló
- Causa: [GATE] ✗ juez: criterio NO cumplido (El interruptor se desactiva con PulseAudio independiente, aunque el criterio admite PulseAudio o PipeWire.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 10.9 s [GATE] ⏱ 90_multivoice.py: 83.8 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 13.2 s
- Prevención: Evita exactamente ese fallo y compruébalo con `.dedalo/estado/gate --solo 98_criterio.py` antes de terminar (98_criterio.py).

## 2026-12-09 16:34 — Tarea bloqueada: Documentación de la FASE 8
- Síntoma: El agente no cumplió el criterio tras 2 intentos.
- Causa: gate_fail en la iteración 3: [GATE] ✗ juez: criterio NO cumplido (CONTEXTO.md omite los módulos voz_vivo.py, traduccion.py, movil.py y chat.py.) [GATE] ⏱ 01_ruff_python.py: 0.0 s [GATE] ⏱ 02_pytest_python.py: 13.2 s [GATE] ⏱ 90_multivoice.py: 85.0 s [GATE] juez: agente=codex (MODELO_JUEZ no aplica a codex) [GATE] ⏱ 98_criterio.py: 12.2 s
- Prevención: Reformular la tarea en plan.md, dividirla en pasos más pequeños o revisar los criterios.
