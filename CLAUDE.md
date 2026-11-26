# Generador de funciones

Generador de señales de banco: ESP32-S3 (firmware PlatformIO) + GUI de escritorio Python/Qt (estilo KiBarra, github.com/Wajalot/lab_Kiprim). Sirve para probar circuitos propios (nodos de humedad, caudalímetros YF-S201/FS400A) y para experimentos de física y química. Método: estímulo-respuesta.

Estructura: `firmware/` (ESP32-S3), `gui/` (Python + Qt), `docs/` (notas, referencias).

## Estado del proyecto: en Flujo Proyectos

El estado de este proyecto vive en **Flujo Proyectos** (`http://10.30.0.24:8005`), no en este fichero ni en la
memoria: las fases, lo hecho, lo pendiente y las ideas. Aquí se queda el cómo: el contexto técnico y las reglas que
cambian cómo se trabaja.

- **Su saludo** («Arrancamos», «Seguimos», «Aupa ahí» o parecido) abre la sesión de trabajo:
  `flujo sesion empieza`, y después `flujo estado`. También `flujo estado` siempre que pregunte dónde estamos.
- **Su despedida** («Cortamos» o parecido) la cierra: `flujo sesion acaba`. Lo demás de las horas lo hace solo un
  hook.
- **Las ideas y las decisiones que Joseba comenta sobre la marcha**: `flujo nota "..."`, para que no se pierdan.
- **Al cerrar cada bloque de trabajo, cuando hagas commit**:
  - `flujo registro "lo hecho, en una o dos frases" --siguiente "el siguiente paso"`;
  - pon al día las fases y las tareas que hayan cambiado (`flujo ayuda`).
- **Solo Joseba decide las prioridades y cierra el proyecto.** No lo intentes ni lo propongas por tu cuenta: la API
  lo rechaza.
- Si `flujo` falla (sin red, sin VPN o sin token), dilo en una línea y sigue con el trabajo. No es bloqueante.

## Entorno y decisiones

- Todo en el PC con Debian Trixie, por USB. Nada de Proxmox ni Raspberry Pi.
- PlatformIO en venv aislado (`~/.local/venvs/platformio`, symlink `pio` en `~/.local/bin`). Entorno `esp32-s3-n16r8`, framework Arduino (arduino-esp32 2.x: API LEDC por canal `ledcSetup`/`ledcAttachPin`/`ledcWrite(channel,...)`; necesita `-std=gnu++17`).
- Protocolo serie de texto propio (`PING`, `FREQ`, `DUTY`, `START`, `STOP`, `STATUS`; errores `ERR UNKNOWN`/`ERR BADARGS`). `firmware/lib/SerialProtocol` es agnóstico de hardware y de transporte (recibe un `std::string`): mantenerlo así para poder añadir MQTT sin reescribir. Tests: `pio test -e native` (sin placa).
- Pulsos por GPIO4, 1-40 kHz, duty 0-100 %. YF-S201 ≈ 7,5 Hz por L/min; FS400A según hoja de datos.
- Feelman/FeelElec (GPLv3, zip `feelman_qt6.zip` en `.gitignore`) es solo referencia de funciones y arquitectura; protocolo y código son propios. Copiar código literal obligaría a GPLv3. Ver `docs/referencias/feelman.md`.
- Instrumentos: analizador lógico USB 24 MHz/8 canales (Sigrok/PulseView). Hantek 6022BE solo si hace falta algo analógico (OpenHantek6022, con regla udev; si se usó antes con otro software, reenchufar para recargar firmware).
- Fuera de alcance por ahora: PCB de los nodos de humedad y filtrado de ruido del cargador solar.
- La referencia de verdad del alcance es la decisión de Joseba; si una conversación compartida antigua la contradice, prevalece ella.

## Trampas de la placa (ESP32-S3 N16R8, set AYWHP de Amazon; verificado, no supuesto)

- El segundo USB-C («descarga serie») **no tiene el TX conectado**: no sirve ni para flashear ni de consola. Usar siempre el USB nativo (`/dev/ttyACM0`, VID 303a:1001).
- Hace falta `-DARDUINO_USB_CDC_ON_BOOT=1` en `build_flags`; si no, `Serial` queda mudo sin error.
- Flasheo por USB nativo poco fiable con el stub de esptool a 921600: usar `--no-stub` y 115200, y sobre todo **un cable USB de datos bueno** (un cable malo causó casi todos los fallos, también la falta de salida serie). Detalle en `firmware/README.md`.
- Esta placa tiene soldado el puente USB-OTG (permite que un host externo hable con ella como device); no hace falta con el PC como host.

## Reglas de banco

- Unir siempre las masas del generador, del circuito y de los instrumentos.
- 330 Ω a 1 kΩ en serie en sondas hacia cables largos.
- Nunca conectar el analizador lógico a los 24 VAC de las electroválvulas.
- Los pulsos del generador no deben superar 5 V.
