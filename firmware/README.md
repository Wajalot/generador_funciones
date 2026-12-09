# Firmware — ESP32 clásico en la placa ideaspark de 1,14"

Generador de pulsos por LEDC controlado por un protocolo de texto simple sobre USB serie. Diseñado para crecer sin romper lo que ya funciona: ráfagas, cuadratura, contador de pulsos, página web para el móvil por WiFi, MQTT y una pantalla de estado. El alcance completo está en `docs/`, en la raíz del repo.

## Hardware

- **Placa:** ideaspark ESP32 con pantalla TFT de 1,14" (135×240, ST7789). Elegida el 09/12/2026 en lugar de la CYD. Según ideaspark, sus pines tienen los mismos nombres y funciones que los del ESP32 DEVKIT V1.
- **Lo que dice el propio chip** (`esptool.py flash_id`, 09/12/2026): ESP32-D0WD-V3 (revisión 3.0) en un módulo ESP-WROOM-32, cristal de 40 MHz y 8 MB de flash (la ficha de ideaspark dice 4 MB; vale lo que dice el chip). La definición `esp32dev` usa 4 MB, y de momento sobra. Pantalla IPS con un LED blanco de retroiluminación; según la ficha, gasta unos 20 mA.
- **USB:** USB-C por CH340; aparece como `/dev/ttyUSB*`. Botones EN (reinicio) y BOOT (GPIO0).
- **Pines del generador:**
  - **GPIO22: salida A de pulsos**, a 3,3 V. **Los pines del ESP32 no toleran 5 V.**
  - **GPIO27:** segunda salida, para cuadratura o sincronismo.
  - **GPIO35:** entrada del contador y frecuencímetro. Es solo de entrada y no tiene resistencias internas de pull-up ni de pull-down.
- **Pines de la pantalla** (ficha de ideaspark; un proyecto público para la placa usa los mismos; aún sin probar en esta unidad): 23 (MOSI), 18 (SCLK), 15 (CS), 2 (DC), 4 (RST) y 32 (retroiluminación). Salen a las tiras de pines, pero **no se usan para otra cosa**. El GPIO2 también lleva el LED de la placa.
- **Libres para más adelante:** 13, 14, 16, 17, 19, 21, 25, 26 y 33. Los pines 34, 36 (VP) y 39 (VN) son solo de entrada. Los dos DAC (25 y 26) quedan libres, pero lo analógico sigue siendo cosa del ADALM2000.
- **Pines que conviene evitar:**
  - **12:** es de arranque. Si está alto al encender, el ESP32 pone la flash a 1,8 V y no arranca.
  - **0** (BOOT) y **5:** también son de arranque.
  - **1 y 3:** son el puerto serie del USB.
- **Conector blanco de 2 pines e interruptor**, en la cara de atrás: parecen de batería, pero la ficha de ideaspark no los menciona (ni en las características ni en el contenido del paquete). **Sin comprobar** si cargan una LiPo y con qué polaridad: no conectar nada ahí hasta medirlo.

## Compilar, testear y flashear

```bash
# Entorno PlatformIO (crear una vez):
python3 -m venv ~/.local/venvs/platformio
~/.local/venvs/platformio/bin/pip install platformio
ln -sf ~/.local/venvs/platformio/bin/pio ~/.local/bin/pio

# Tests en el host, sin placa (protocolo y cálculo de frecuencias):
pio test -e native

# Compilar y flashear:
pio run -e ideaspark
pio run -e ideaspark -t upload --upload-port /dev/ttyUSB0
```

## Frecuencia y duty: cómo se calculan

El LEDC del ESP32 genera `f = 80 MHz · 256 / (divisor · 2^bits)`, con un divisor de 8 bits fraccionarios y una resolución de duty de 1 a 20 bits. Para cada frecuencia, `lib/LedcPlanner` elige el divisor y los bits que mejor equilibran el error de frecuencia y la finura del duty. El driver los escribe con `ledc_timer_set()` de ESP-IDF.

No se usa la API `ledcSetup`/`ledcChangeFrequency` de Arduino porque solo admite frecuencias enteras (37,5 Hz salía a 37 Hz) y una resolución fija.

- **Rango:** de 0,1 Hz a 40 kHz; fuera de él se satura.
- **Precisión calculada** (la da el test `test_ledc_planner`): error ≤ 0,01 % hasta 1 kHz, con 11 bits de duty o más; ≤ 0,06 % hasta 40 kHz, con 9 bits o más. A eso hay que sumar la tolerancia del cristal, del orden de 10 a 20 ppm.
- **Precisión medida** (09/12/2026, en la ideaspark, con el analizador lógico): la frecuencia se desvía entre −40 y −50 ppm en todo el rango, de 0,75 Hz a 40 kHz, y el duty sale exacto. Como la desviación es la misma en todas las frecuencias, viene de los relojes y no del planificador. Es la diferencia entre el cristal del ESP32 y el del analizador, y sin una referencia mejor no se sabe cuál de los dos se aparta.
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
# Cableado (cables Dupont): canal 1 del analizador (D0) -> GPIO22, GND -> GND
~/.local/venvs/platformio/bin/python tools/verify_signal.py --port /dev/ttyUSB0
```

Si todo sale «sin flancos», el fallo es casi seguro el cableado: un canal sin cable, o con el cable suelto, lee en alto todo el rato. [`tools/diagnostico_canales.py`](../tools/diagnostico_canales.py) pone la salida a 1 kHz, captura los 8 canales y dice cuál ve la señal.

**Resultado del 09/12/2026** (ideaspark pinchada en una MRD068A, el adaptador de bornas): todos los casos OK. La frecuencia sale entre −40 y −50 ppm, el duty exacto, y los niveles con duty 0, duty 100 y `STOP`, correctos.

## Placa anterior: la CYD (ESP32-2432S028)

Se usó el 09/12/2026: se flasheó, y respondía a `PING` y `STATUS`. Se dejó ese mismo día, por varios motivos:
- sus pines libres salen por conectores JST de 1,25 mm, que no encajaban con los cables que había;
- le quedaban pocos pines libres;
- la interfaz pasó a ser el móvil.

Sus pines y notas están en el commit `3670e1d`.

## Versión anterior: ESP32-S3

El firmware para el ESP32-S3 N16R8 (GPIO4) está en el commit `ab77cec`. Esa versión tenía dos fallos:

- **Frecuencia truncada a entero**, y `STATUS` decía el valor pedido, no el real.
- **Frecuencias bajas imposibles:** con 10 bits fijos, el LEDC del S3 no llega a las frecuencias bajas, y el firmware no se enteraba. Esto está deducido de los cálculos del reloj, no medido.

Trampas de esa placa: el segundo USB-C no tiene el TX conectado, hace falta `-DARDUINO_USB_CDC_ON_BOOT=1`, y para flashear `--no-stub` a 115200 con un buen cable de datos.
