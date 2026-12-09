# Firmware — ESP32 clásico en la CYD (ESP32-2432S028)

Generador de pulsos por LEDC controlado por un protocolo de texto simple sobre USB serie. Diseñado para crecer (ráfagas, cuadratura, contador de pulsos, pantalla táctil) sin romper lo que ya funciona; ver `docs/` en la raíz del repo para el alcance completo del proyecto.

## Hardware

- **Placa:** ESP32-2432S028, la «Cheap Yellow Display» (CYD): ESP32-WROOM clásico, 4 MB de flash, sin PSRAM, pantalla táctil resistiva de 2,8" y 320×240 (aún sin usar), microSD, LED RGB y altavoz.
- **USB:** por CH340, aparece como `/dev/ttyUSB*`.
- **Salida de pulsos:** IO22, en el conector **CN1** (GND, IO22, IO27, 3V3; JST de 1,25 mm y 4 pines). Nivel de 3,3 V. **Los pines del ESP32 no toleran 5 V.**
- **Pines libres:**
  - IO27 (CN1), para la segunda salida: cuadratura o sincronismo;
  - IO35, solo entrada (conector P3: GND, IO35, IO22, IO21), para el contador y frecuencímetro. IO21 es la retroiluminación de la pantalla: no usar.
  - Si faltan, el zócalo microSD da 4 más (5, 18, 19, 23) con un adaptador TF→pines, renunciando a la tarjeta. Es justo un bus SPI.
- **Ocupados por la placa** (según la documentación de la comunidad de la CYD; sin comprobar uno a uno en esta unidad): pantalla (2, 12, 13, 14, 15, 21), táctil (25, 32, 33, 36, 39), SD (5, 18, 19, 23), LED RGB (4, 16, 17), LDR (34) y altavoz (26). Los dos pines de DAC (25 y 26) están cogidos, así que la CYD no saca señales analógicas: de eso se encarga el ADALM2000.
- La versión con dos USB (micro y C) puede llevar el controlador de pantalla ST7789 en vez del ILI9341. Está por confirmar cuando se use la pantalla.

## Compilar, testear y flashear

```bash
# Entorno PlatformIO (crear una vez):
python3 -m venv ~/.local/venvs/platformio
~/.local/venvs/platformio/bin/pip install platformio
ln -sf ~/.local/venvs/platformio/bin/pio ~/.local/bin/pio

# Tests en el host, sin placa (protocolo y cálculo de frecuencias):
pio test -e native

# Compilar y flashear:
pio run -e cyd
pio run -e cyd -t upload --upload-port /dev/ttyUSB0
```

## Frecuencia y duty: cómo se calculan

El LEDC del ESP32 genera `f = 80 MHz · 256 / (divisor · 2^bits)`, con un divisor de 8 bits fraccionarios y una resolución de duty de 1 a 20 bits. Para cada frecuencia, `lib/LedcPlanner` elige el divisor y los bits que mejor equilibran el error de frecuencia y la finura del duty. El driver los escribe con `ledc_timer_set()` de ESP-IDF.

No se usa la API `ledcSetup`/`ledcChangeFrequency` de Arduino porque solo admite frecuencias enteras (37,5 Hz salía a 37 Hz) y una resolución fija.

- **Rango:** de 0,1 Hz a 40 kHz; fuera de él se satura.
- **Precisión calculada** (no medida aún, la da el test `test_ledc_planner`): error ≤ 0,01 % hasta 1 kHz, con 11 bits de duty o más; ≤ 0,06 % hasta 40 kHz, con 9 bits o más. A eso hay que sumar la tolerancia del cristal, del orden de 10 a 20 ppm.
- **Las respuestas dan el valor real** que sale tras el redondeo, no el pedido.
- **Comportamiento en el tiempo:**
  - un cambio de duty se aplica al acabar el periodo en curso;
  - un cambio de frecuencia y `START` empiezan un periodo nuevo en el acto;
  - `STOP` pone la salida a nivel bajo inmediatamente, aunque esté a mitad de un periodo largo.

## Protocolo serie

Texto plano, un comando por línea (`\n`), a 115200 baudios. La referencia autoritativa es [`lib/SerialProtocol/SerialProtocol.h`](lib/SerialProtocol/SerialProtocol.h).

| Comando | Respuesta | Descripción |
|---|---|---|
| `PING` | `PONG` | Comprobación de vida |
| `FREQ <hz>` | `OK FREQ <hz real>` | Frecuencia (0,1–40000 Hz, admite decimales) |
| `DUTY <pct>` | `OK DUTY <pct real>` | Ciclo de trabajo (0–100 %) |
| `START` | `OK START` | Activa la salida |
| `STOP` | `OK STOP` | Desactiva la salida (nivel bajo) |
| `STATUS` | `STATUS FREQ=.. DUTY=.. RUNNING=.. BITS=..` | Estado real, con la resolución de duty en bits |
| (verbo desconocido) | `ERR UNKNOWN <verbo>` | |
| (args inválidos, `nan`, `inf`) | `ERR BADARGS <verbo>` | |

## Verificación con el analizador lógico

[`tools/verify_signal.py`](../tools/verify_signal.py) programa una batería de casos y mide cada uno con `sigrok-cli`. Cubre caudales del YF-S201 de 0,75 a 225 Hz, 1 kHz a varios duties y 10 a 40 kHz, además de los niveles con duty 0 y 100 % y tras `STOP`. Compara lo medido con lo pedido y con lo que dice el firmware.

```bash
sudo apt install sigrok-cli     # una vez
# Cableado: canal 1 del analizador (D0) -> IO22 (CN1), GND -> GND
~/.local/venvs/platformio/bin/python tools/verify_signal.py --port /dev/ttyUSB0
```

## Versión anterior: ESP32-S3

El firmware para el ESP32-S3 N16R8 (GPIO4) está en el commit `ab77cec`. Esa versión tenía dos fallos:

- **Frecuencia truncada a entero**, y `STATUS` decía el valor pedido, no el real.
- **Frecuencias bajas imposibles:** con 10 bits fijos, el LEDC del S3 no llega a las frecuencias bajas, y el firmware no se enteraba. Esto está deducido de los cálculos del reloj, no medido.

Trampas de esa placa: el segundo USB-C no tiene el TX conectado, hace falta `-DARDUINO_USB_CDC_ON_BOOT=1`, y para flashear `--no-stub` a 115200 con un buen cable de datos.
