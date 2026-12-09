# Generador de funciones

Generador de señales de banco: ESP32 clásico en la CYD, ESP32-2432S028 (firmware PlatformIO) + GUI de escritorio Python/Qt (estilo KiBarra, github.com/Wajalot/lab_Kiprim). Sirve para probar circuitos propios (nodos de humedad, caudalímetros YF-S201/FS400A) y para experimentos de física y química. Método: estímulo-respuesta.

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
- **Placa: la CYD (ESP32-2432S028)**, elegida el 09/12/2026. Motivos:
  - es portátil, con pantalla táctil de 2,8" y microSD;
  - lleva ESP32 clásico, cuyo LEDC de 20 bits da frecuencias bajas exactas, incluso por debajo de 1 Hz (el S3, con 14 bits, no baja de unos 2,4 Hz con reloj de cristal);
  - el USB va por CH340, sin los problemas del USB nativo del S3.

  El firmware del S3 está en el commit `ab77cec`.
- **Arquitectura, pendiente de la especificación del instrumento** (fase en Flujo; borrador con rangos, motivos y decisiones abiertas en `docs/especificacion.md`, y lista de materiales por fases en `docs/lista_de_materiales.md`). La recomendación es separar:
  - un **motor**: un ESP32 clásico DevKit, que genera las señales y lleva la etapa de salida; tiene los DAC libres, el LEDC de 20 bits y el firmware actual corre en él tal cual;
  - un **panel**: la CYD, con pantalla, táctil y encoder;
  - unidos por un cable de 4 hilos (GND, 5 V, TX, RX) y el mismo protocolo de texto.

  Motivo: un instrumento completo pide del orden de 15 pines y la CYD da 7 limpios. La alternativa, una sola placa S3 con pantalla SPI suelta, se descartó (sin DAC, LEDC flojo en frecuencias bajas).
- **Pines de la CYD:**
  - salida de pulsos en IO22 (conector CN1: GND, IO22, IO27, 3V3);
  - IO27 libre;
  - IO35 solo entrada (conector P3);
  - IO21 es la retroiluminación, no usar;
  - más pines con el zócalo microSD (5, 18, 19, 23) y un adaptador TF→pines;
  - los dos DAC (25 y 26) están ocupados por el táctil y el altavoz, así que el analógico va con el AD9833.

  Detalle en `firmware/README.md`.
- **PlatformIO** en venv aislado (`~/.local/venvs/platformio`, symlink `pio` en `~/.local/bin`). Entorno `cyd` (board `esp32dev`), framework Arduino 2.0.17 (ESP-IDF 4.4), con `-std=gnu++17`.
- **LEDC:** el driver usa `ledc_timer_set()` de ESP-IDF con el divisor fraccionario que calcula `lib/LedcPlanner`, que es lógica pura y se testea en el PC. **No volver a `ledcSetup`/`ledcChangeFrequency`**: solo admiten frecuencias enteras y resolución fija. Rango de 0,1 Hz a 40 kHz; las respuestas dan el valor real tras el redondeo.
- **Protocolo serie** de texto propio (`PING`, `FREQ`, `DUTY`, `START`, `STOP`, `STATUS`; errores `ERR UNKNOWN`/`ERR BADARGS`). `firmware/lib/SerialProtocol` es agnóstico de hardware y de transporte (recibe un `std::string`): mantenerlo así para poder añadir MQTT, o la pantalla táctil como cliente, sin reescribir.
- **Tests:** `pio test -e native`, sin placa. **Verificación con hardware:** `tools/verify_signal.py`, que usa `sigrok-cli` con el analizador en D0 → IO22.
- **Caudalímetros:** YF-S201 ≈ 7,5 Hz por L/min; FS400A según su hoja de datos.
- Feelman/FeelElec (GPLv3, zip `feelman_qt6.zip` en `.gitignore`) es solo referencia de funciones y arquitectura; protocolo y código son propios. Copiar código literal obligaría a GPLv3. Ver `docs/referencias/feelman.md`.
- **Instrumentos** (los osciloscopios se decidieron el 09/12/2026, con presupuesto ajustado):
  - analizador lógico USB de 24 MHz y 8 canales (Sigrok/PulseView);
  - **Hantek 6022BE**, para el banco: USB, 2 canales, 20 MHz, 8 bits. Funciona con sigrok (su firmware viene en `sigrok-firmware-fx2lafw`, ya instalado) y con OpenHantek6022. Es la referencia para validar la etapa de salida analógica y el camino para automatizar el estímulo-respuesta;
  - **OWON HDS242**, de mano, para fuera: batería, 2 canales, 40 MHz, multímetro de 20.000 cuentas;
  - **fuente Kiprim** programable, con KiBarra.

  El generador **no** hace de osciloscopio; como mucho, entrada de frecuencímetro. Los osciloscopios con generador integrado se descartaron porque solapan con este proyecto. Límites aceptados: 2 canales por aparato, 8 bits (los armónicos a −40 dBc se miden justo) y flancos de pocos ns, que se acotan en vez de medirse.
- Fuera de alcance por ahora: PCB de los nodos de humedad y filtrado de ruido del cargador solar.
- La referencia de verdad del alcance es la decisión de Joseba; si una conversación compartida antigua la contradice, prevalece ella.

## Trampas del ESP32-S3 N16R8 (versión anterior; set AYWHP de Amazon; verificado, no supuesto)

Solo aplican si se vuelve a usar un S3:

- El segundo USB-C («descarga serie») **no tiene el TX conectado**: no sirve ni para flashear ni de consola. Usar siempre el USB nativo (`/dev/ttyACM0`, VID 303a:1001).
- Hace falta `-DARDUINO_USB_CDC_ON_BOOT=1` en `build_flags`; si no, `Serial` queda mudo sin dar error.
- El flasheo por USB nativo es poco fiable con el stub de esptool a 921600. Usar `--no-stub` y 115200, y sobre todo **un cable USB de datos bueno**: un cable malo causó casi todos los fallos, también la falta de salida serie.
- La placa del generador tiene soldado el puente USB-OTG.

## Reglas de banco

- Unir siempre las masas del generador, del circuito y de los instrumentos.
- 330 Ω a 1 kΩ en serie en sondas hacia cables largos.
- Nunca conectar el analizador lógico a los 24 VAC de las electroválvulas.
- La pinza de masa del 6022BE va a tierra a través del PC: nunca a un punto que no pueda ir a tierra. Para medir algo flotante (el jardín, las electroválvulas), el HDS242 con batería y desenchufado del cargador.
- Los pulsos del generador no deben superar 5 V.
