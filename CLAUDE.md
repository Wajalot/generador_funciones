# Generador de funciones

Generador de pulsos de banco: ESP32 clásico en la CYD, ESP32-2432S028 (firmware PlatformIO) + GUI de escritorio Python/Qt (estilo KiBarra, github.com/Wajalot/lab_Kiprim). La parte analógica y el osciloscopio de banco los pone un ADALM2000 comprado. Sirve para probar circuitos propios (nodos de humedad, caudalímetros YF-S201/FS400A) y para experimentos de física y química. Método: estímulo-respuesta.

Estructura: `firmware/` (la CYD, ESP32 clásico), `gui/` (Python + Qt, por empezar), `tools/` (verificación con el analizador), `docs/` (especificación, lista de materiales, referencias).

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

- Se trabaja en el PC con Debian Trixie; nada de Raspberry Pi. El generador habla por USB y **puede hablar por MQTT**
  con el broker del laboratorio: Mosquitto 2.0.21 en el Proxmox, `10.30.0.31:1883`, sin credenciales al menos para
  leer (comprobado el 09/12/2026). Mismo esquema que KiBarra: `lab/<alias>/state/...` y `lab/<alias>/cmd/...` (la
  Kiprim publica en `lab/kiprim_dc605s/...`); los nombres de los topics no se traducen. MQTT es una vía más: sin
  broker, todo tiene que seguir funcionando por USB. Joseba quitó la restricción «nada de Proxmox» el 09/12/2026.
- **Placa: la CYD (ESP32-2432S028)**, elegida el 09/12/2026. Motivos:
  - es portátil, con pantalla táctil de 2,8" y microSD;
  - lleva ESP32 clásico, cuyo LEDC de 20 bits da frecuencias bajas exactas, incluso por debajo de 1 Hz (el S3, con 14 bits, no baja de unos 2,4 Hz con reloj de cristal);
  - el USB va por CH340, sin los problemas del USB nativo del S3.

  El firmware del S3 está en el commit `ab77cec`.
- **Alcance decidido por Joseba el 09/12/2026** (borrador con rangos, motivos y decisiones abiertas en `docs/especificacion.md`; materiales en `docs/lista_de_materiales.md`):
  - **se construye** la CYD como generador de pulsos portátil (pantalla táctil, ráfagas, cuadratura), un contador de pulsos en IO35, un adaptador de salida y entrada (niveles de 3,3 y 5 V, colector abierto hasta 24 V, entrada protegida) en una caja comprada, y la GUI del PC con perfiles;
  - **se compra** la parte analógica y el osciloscopio de banco: un **ADALM2000** (ver Instrumentos);
  - **se descartó** construir el instrumento completo: arquitectura de motor (ESP32 DevKit) y panel (CYD), AD9833, ±15 V, PCB y caja propia. El DevKit queda sin uso en este proyecto. El diseño anterior está en el commit `4713a06`.
- **Pines de la CYD:**
  - salida de pulsos en IO22 (conector CN1: GND, IO22, IO27, 3V3);
  - IO27, segunda salida (cuadratura o sincronismo);
  - IO35 solo entrada (conector P3: GND, IO35, IO22, IO21), para el contador;
  - IO21 es la retroiluminación, no usar;
  - más pines con el zócalo microSD (5, 18, 19, 23) y un adaptador TF→pines;
  - los dos DAC (25 y 26) están ocupados por el táctil y el altavoz: nada analógico en la CYD, para eso está el ADALM2000.

  Detalle en `firmware/README.md`.
- **PlatformIO** en venv aislado (`~/.local/venvs/platformio`, symlink `pio` en `~/.local/bin`). Entorno `cyd` (board `esp32dev`), framework Arduino 2.0.17 (ESP-IDF 4.4), con `-std=gnu++17`.
- **LEDC:** el driver usa `ledc_timer_set()` de ESP-IDF con el divisor fraccionario que calcula `lib/LedcPlanner`, que es lógica pura y se testea en el PC. **No volver a `ledcSetup`/`ledcChangeFrequency`**: solo admiten frecuencias enteras y resolución fija. Rango de 0,1 Hz a 40 kHz; las respuestas dan el valor real tras el redondeo.
- **Protocolo serie** de texto propio (`PING`, `FREQ`, `DUTY`, `START`, `STOP`, `STATUS`; errores `ERR UNKNOWN`/`ERR BADARGS`). `firmware/lib/SerialProtocol` es agnóstico de hardware y de transporte (recibe un `std::string`): mantenerlo así para poder añadir MQTT, o la pantalla táctil como cliente, sin reescribir.
- **Tests:** `pio test -e native`, sin placa. **Verificación con hardware:** `tools/verify_signal.py`, que usa `sigrok-cli` (0.7.2, instalado el 09/12/2026) con el analizador en D0 → IO22. Hace falta un cable JST de 1,25 mm y 4 pines para el CN1 (compra pendiente). Un analizador sin cablear lee todo en alto: el script lo da como «sin flancos» y falla todo, y eso es cableado, no firmware. El 09/12/2026 la CYD se flasheó con el firmware actual (`pio run -e cyd -t upload --upload-port /dev/ttyUSB0`) y responde a `PING` y `STATUS`; los pulsos reales siguen sin verificar.
- **Caudalímetros:** YF-S201 ≈ 7,5 Hz por L/min; FS400A según su hoja de datos.
- Feelman/FeelElec (GPLv3, zip `feelman_qt6.zip` en `.gitignore`) es solo referencia de funciones y arquitectura; protocolo y código son propios. Copiar código literal obligaría a GPLv3. Ver `docs/referencias/feelman.md`.
- **Instrumentos** (decididos el 09/12/2026, con presupuesto ajustado):
  - analizador lógico USB de 24 MHz y 8 canales (Sigrok/PulseView): verifica los pulsos de la CYD;
  - **ADALM2000** (Analog Devices), para el banco: USB, sin pantalla, se maneja desde el PC con Scopy (Linux: AppImage y Flatpak) y se automatiza con libm2k (Python). Según el manual de ADI: osciloscopio de 2 canales diferenciales de 12 bits a 100 MS/s con ±25 V; generador de 2 canales de 12 bits a 150 MS/s con ±5 V; 16 E/S digitales a 100 MS/s; fuentes de ±5 V con 50 mA; analizador de redes (Bode) y de espectro. ADI no da el ancho de banda (RS lo anuncia de 25 MHz). Precio: 298 € con IVA y envío gratis en Farnell España (visto por Joseba, sin comprobar por mí) o 305,69 € en DigiKey España. **Aún no comprado.** Sin comprobar: libm2k en Debian 13, el uso con tablet o móvil por OTG (Scopy tiene versión para Android) y las rampas lentas del generador;
  - **OWON HDS242**, de mano, para fuera: batería, 2 canales, 40 MHz, multímetro de 20.000 cuentas. Se compra cuando se instale el riego; hasta entonces todo se hace en el despacho-lab;
  - **fuente Kiprim** programable, con KiBarra, y un multímetro **SZ02**.

  El ADALM2000 sustituye al Hantek 6022BE y al generador analógico que se iba a construir: cuesta unos 60 € más que 6022BE + OWON DGE2035, pero trae el Bode hecho y soporte oficial en Linux. Límites aceptados: sin mandos ni pantalla (hace falta el PC), ±5 V de salida, cables sueltos sin BNC (el adaptador oficial, unos 65–75 €, solo cuando haga falta), entradas de ±25 V (los 24 VAC de las electroválvulas no caben) y flancos de pocos ns, que se acotan en vez de medirse. La CYD **no** hace de osciloscopio; como mucho, contador y frecuencímetro en IO35.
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
- Nunca conectar el analizador lógico a los 24 VAC de las electroválvulas. Tampoco el ADALM2000: sus entradas llegan a ±25 V y los 24 VAC son unos 34 V de pico, o más. Para medir algo flotante (el jardín, las electroválvulas), el HDS242 con batería y desenchufado del cargador.
- Tratar el GND del ADALM2000 como unido a la tierra del PC por el USB (sin comprobar): nunca a un punto que no pueda ir a tierra.
- Con el ADALM2000 apagado, sus entradas digitales bajan las señales a unos 0,6 V (manual de ADI): desconectarlo del circuito o dejarlo encendido.
- Las salidas del generador no deben superar 5 V; el colector abierto no saca tensión propia, la pone el circuito (hasta 24 V).
