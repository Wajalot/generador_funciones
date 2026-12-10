# Generador de pulsos de banco

*A bench pulse generator on an ESP32 board with a small screen: 0.1 Hz to 40 kHz, exact bursts of up to a million
pulses and a pulse counter/frequency meter. You drive it over USB or WiFi from an Android app or a Linux desktop app
(both called iBGenP) or with a plain text protocol, and update it over WiFi with automatic rollback. The docs are in
Spanish.*

Un generador de pulsos para el banco de electrónica, hecho con una placa ESP32 que lleva una pantalla de 1,14". Sirve
para probar circuitos por el método de estímulo-respuesta: se le da al circuito una señal conocida y se mira qué
responde. Por ejemplo, puede hacerse pasar por un caudalímetro (el YF-S201 da 7,5 pulsos por segundo por cada litro por
minuto) para comprobar un nodo de riego sin abrir el agua. También lee pulsos, así que mide la frecuencia de un sensor
de verdad.

<p align="center">
  <img src="docs/img/placa.jpg" alt="La placa en su adaptador de bornas, con la pantalla: 1,00000 kHz, ciclo de trabajo 50,00 %, entrada sin señal, total 0 pulsos y la IP" width="560">
  &nbsp;
  <img src="docs/img/app-rafaga.png" alt="La app iBGenP durante una ráfaga de un millón de pulsos a 40 kHz, con el contador midiendo 40 kHz en la entrada" width="230">
</p>

*A la izquierda, la placa parada (el bloque de arriba sale en rojo), con un cable de la salida a la entrada. A la
derecha, la app del móvil durante una ráfaga de un millón de pulsos a 40 kHz: va por el pulso 617.811, y el contador de
la entrada mide 40 kHz.*

## Qué hace

Todo lo de esta lista está medido en la placa con un analizador lógico (ver «Cómo se ha comprobado»).

- **Pulsos** por GPIO22: de 0,1 Hz a 40 kHz, con decimales, y un ciclo de trabajo de 0 a 100 %. Las respuestas dan el
  valor que sale de verdad, tras el redondeo del hardware. La frecuencia queda entre 40 y 50 partes por millón por
  debajo de lo que mide el analizador (es la diferencia entre los dos cristales); el ciclo de trabajo sale exacto.
- **Ráfagas** de N pulsos exactos (comprobadas de 1 a 1.000.000), con el primer y el último pulso enteros.
- **Contador y frecuencímetro** en GPIO35: total de pulsos, frecuencia y ciclo de trabajo (este último, hasta unos
  2 kHz).
- **Pantalla de estado:** lo que sale (sobre verde en marcha y rojo parado), lo que entra y la IP.
- **Dos formas de manejarlo, con el mismo protocolo de texto:** el USB (puerto serie a 115200 baudios) y la WiFi (TCP,
  puerto 5025). Si no encuentra la red guardada, la placa levanta la suya propia, con WPA2, para seguir usándola fuera
  de casa.
- **App Android, iBGenP:** control y estado en directo, ráfagas, perfiles guardados y una calculadora de caudalímetro
  (de L/min a Hz y de litros a pulsos).
- **App de escritorio para Linux, también iBGenP:** lo mismo que la del móvil, también por USB, y la actualización del
  firmware por WiFi con barra de progreso.
- **Actualizaciones por WiFi,** con clave y vuelta atrás automática: si la versión nueva no consigue red en dos minutos,
  la placa vuelve sola a la anterior.

Lo que **no** hace: señales analógicas (seno, triangular, rampas), barridos ni diagramas de Bode. Para eso, y para ver
las señales, el banco usa un ADALM2000 de Analog Devices. Este proyecto se queda en lo digital, donde un ESP32 es exacto.

## El hardware

- **Placa:** ideaspark ESP32 con pantalla TFT de 1,14" (135×240, ST7789) y USB-C por CH340. La de este banco lleva un
  ESP32-D0WD-V3 con 8 MB de flash. Se eligió el ESP32 clásico porque su LEDC llega a 20 bits y da frecuencias bajas
  exactas; el S3, con 14 bits y el reloj de cristal, no baja de unos 2,4 Hz.
- **Pines:** salida en **GPIO22**; entrada del contador en **GPIO35**, que es solo de entrada y no tiene pull-up
  interno; GPIO27 queda reservado para una segunda salida. Todo a **3,3 V**: los pines del ESP32 no aguantan 5 V.
- **Adaptador de bornas MRD068A** (opcional), para conectar cables sin soldar.
- La lista completa de pines, los que conviene evitar y por qué está en [`firmware/README.md`](firmware/README.md).

## Puesta en marcha

### Firmware (PlatformIO)

```bash
cd firmware
pio test -e native                                         # tests en el PC, sin placa
pio run -e ideaspark -t upload --upload-port /dev/ttyUSB0  # compilar y grabar por USB
```

Al abrir el puerto serie, hay que dejar **DTR y RTS en alto** (lo que hace pyserial por defecto). Si se bajan tras
abrir, el circuito de reinicio automático del CH340 reinicia la placa, o la deja en modo descarga.

### WiFi

Ni las claves ni el nombre de la red están en el código ni en el repositorio: se guardan en la memoria de la placa, que
sobrevive a los reflasheos. [`tools/wifi_alta.py`](tools/wifi_alta.py) las carga por USB desde un fichero local
(`~/.config/generador-funciones/wifi.env`, con `WIFI_SSID`, `WIFI_PASSWORD`, `AP_PASSWORD` y, si se quieren
actualizaciones por WiFi, `OTA_PASSWORD`), sin escribirlas nunca en pantalla. Para meter un móvil en la red propia de
la placa sin teclear la clave, [`tools/wifi_qr.py`](tools/wifi_qr.py) saca un código QR en la pantalla del PC.

### Actualizar por WiFi

```bash
python tools/ota.py            # compila, manda la imagen y comprueba que la placa la acepta
```

Usa el protocolo de ArduinoOTA. Ojo con los cortafuegos: es la placa la que abre la conexión de vuelta al PC (TCP
3233). Detalle en [`firmware/README.md`](firmware/README.md#actualizar-por-wifi-ota).

### App del móvil

```bash
cd android
./gradlew assembleDebug        # el APK queda en app/build/outputs/apk/debug/
```

La IP del generador se elige en la pestaña «Conexión». Más en [`android/README.md`](android/README.md).

### App del PC

```bash
gui/empaqueta_deb.sh && sudo apt install ./gui/dist/ibgenp_0.1.0_all.deb
```

Usa el PySide6 de Debian. Cómo usarla desde el código y cómo está hecha, en [`gui/README.md`](gui/README.md).

### Sin app: el protocolo

Una orden por línea y una respuesta por orden. Vale cualquier terminal serie, o `nc <ip> 5025` por WiFi:

```text
PING          ->  PONG
FREQ 7.5      ->  OK FREQ 7.5000
DUTY 50       ->  OK DUTY 50.000
BURST 450     ->  OK BURST 450          (450 pulsos: 1 litro a 10 L/min en un YF-S201)
STATUS        ->  STATUS FREQ=7.5000 DUTY=50.000 RUNNING=1 ... MODE=BURST REQUESTED=450
COUNT         ->  COUNT TOTAL=... FREQ=... DUTY=... LEVEL=...
```

La tabla completa de órdenes y errores está en [`firmware/README.md`](firmware/README.md#protocolo-usb-y-wifi).

## Cómo se ha comprobado

- **La lógica, en el PC:** el protocolo, el cálculo de frecuencias, las ráfagas, el contador, la WiFi, la actualización
  y los textos de la pantalla son código sin hardware, con tests (`pio test -e native`). Las apps tienen los suyos
  (`./gradlew testDebugUnitTest` la del móvil y `python -m pytest` en `gui/` la del PC).
- **En la placa, con un analizador lógico** de 24 MHz y `sigrok-cli`:
  - [`tools/verify_signal.py`](tools/verify_signal.py): frecuencia y ciclo de trabajo, de 0,75 Hz a 40 kHz;
  - [`tools/verify_bursts.py`](tools/verify_bursts.py): ráfagas de 1 a 1.000.000 de pulsos, contados uno a uno;
  - [`tools/verify_counter.py`](tools/verify_counter.py): el contador, con un cable de GPIO22 a GPIO35.

  Todos dan OK también con la WiFi encendida y con tráfico TCP.

Así salieron algunas cosas del LEDC y del MCPWM del ESP32 que la documentación no cuenta, o que la contradicen. Están
apuntadas en [`firmware/README.md`](firmware/README.md).

## Estado

- **Hecho:** pulsos, ráfagas, contador, pantalla, WiFi con red de respaldo, app Android, app del PC y actualizaciones
  por WiFi.
- **Por hacer:**
  - un adaptador de salida y entrada (5 V, colector abierto hasta 24 V y entrada protegida);
  - probar en la placa lo que falta de la app del PC: las órdenes, el USB y una actualización por WiFi;
  - la segunda salida, en cuadratura;
  - las pruebas con los circuitos de verdad.
- **Problema conocido:** a ratos, la placa pasa de 30 a 40 s sin red, con buena señal. Se está buscando la causa; la
  actualización por WiFi ya lo aguanta con reintentos.

## Estructura

```
firmware/   El generador: ESP32 clásico, PlatformIO, framework Arduino; la lógica pura en lib/, con tests
android/    La app del móvil, iBGenP (Kotlin + Jetpack Compose)
tools/      Scripts del PC: verificación con el analizador, alta de la WiFi, QR y actualización por WiFi
hardware/   El adaptador de salida y entrada: esquema en KiCad, con el script que lo genera y el que lo comprueba
docs/       Especificación, guía de uso en lenguaje llano, lista de materiales y referencias
gui/        La app del PC, iBGenP (Python + Qt, con PySide6), y su paquete .deb
```

Para qué sirve y cómo se usa, con ejemplos de riego, física y química y sin tecnicismos:
[`docs/guia_de_uso.md`](docs/guia_de_uso.md).

## Licencia

[MIT](LICENSE). La letra Noto Sans Display Condensed que lleva la app va con su propia licencia, la SIL Open Font
License 1.1 ([`android/fonts/OFL.txt`](android/fonts/OFL.txt)). Las bibliotecas del firmware (Adafruit GFX, Adafruit
ST7735 and ST7789 Library y U8g2 for Adafruit GFX) no están en este repositorio: PlatformIO las descarga al compilar,
cada una con su licencia.
