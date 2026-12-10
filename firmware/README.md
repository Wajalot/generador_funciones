# Firmware — ESP32 clásico en la placa ideaspark de 1,14"

Generador de pulsos por LEDC, con ráfagas exactas y un contador de pulsos, controlado por un protocolo de texto simple, el mismo por USB serie y por WiFi (TCP, puerto 5025). Diseñado para crecer sin romper lo que ya funciona: la app (GUI Qt en el PC y app del móvil), pantalla de estado, cuadratura y, más adelante, MQTT. El alcance completo está en `docs/`, en la raíz del repo.

## Hardware

- **Placa:** ideaspark ESP32 con pantalla TFT de 1,14" (135×240, ST7789). Elegida el 09/12/2026 en lugar de la CYD. Según ideaspark, sus pines tienen los mismos nombres y funciones que los del ESP32 DEVKIT V1.
- **Lo que dice el propio chip** (`esptool.py flash_id`, 09/12/2026): ESP32-D0WD-V3 (revisión 3.0) en un módulo ESP-WROOM-32, cristal de 40 MHz y 8 MB de flash (la ficha de ideaspark dice 4 MB; vale lo que dice el chip). La definición `esp32dev` usa 4 MB, y de momento sobra. Pantalla IPS con un LED blanco de retroiluminación; según la ficha, gasta unos 20 mA.
- **USB:** USB-C por CH340; aparece como `/dev/ttyUSB*`. Botones EN (reinicio) y BOOT (GPIO0).
- **Pines del generador:**
  - **GPIO22: salida A de pulsos**, a 3,3 V. **Los pines del ESP32 no toleran 5 V.**
  - **GPIO27:** segunda salida, para cuadratura o sincronismo.
  - **GPIO35:** entrada del contador y frecuencímetro. Es solo de entrada y no tiene resistencias internas de pull-up ni de pull-down.
- **Pines de la pantalla** (ficha de ideaspark; comprobados en esta unidad el 10/12/2026): 23 (MOSI), 18 (SCLK), 15 (CS), 2 (DC), 4 (RST) y 32 (retroiluminación). Salen a las tiras de pines, pero **no se usan para otra cosa**. El GPIO2 también lleva el LED de la placa.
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

# Tests en el host, sin placa (protocolo, líneas, frecuencias, ráfagas, contador, WiFi, OTA y pantalla):
pio test -e native

# Compilar y flashear por USB:
pio run -e ideaspark
pio run -e ideaspark -t upload --upload-port /dev/ttyUSB0

# O por WiFi, sin cable (desde la raíz del repo; ver «Actualizar por WiFi»):
~/.local/venvs/platformio/bin/python tools/ota.py
```

## Frecuencia y duty: cómo se calculan

El LEDC del ESP32 genera `f = 80 MHz · 256 / (divisor · 2^bits)`, con un divisor de 8 bits fraccionarios y una resolución de duty de 1 a 20 bits. Para cada frecuencia, `lib/LedcPlanner` elige el divisor y los bits que mejor equilibran el error de frecuencia y la finura del duty. El driver los escribe con `ledc_timer_set()` de ESP-IDF.

No se usa la API `ledcSetup`/`ledcChangeFrequency` de Arduino porque solo admite frecuencias enteras (37,5 Hz salía a 37 Hz) y una resolución fija.

- **Rango:** de 0,1 Hz a 40 kHz; fuera de él se satura.
- **Precisión calculada** (la da el test `test_ledc_planner`): error ≤ 0,01 % hasta 1 kHz, con 11 bits de duty o más; ≤ 0,06 % hasta 40 kHz, con 9 bits o más. A eso hay que sumar la tolerancia del cristal, del orden de 10 a 20 ppm.
- **Precisión medida** (09/12/2026, en la ideaspark, con el analizador lógico): la frecuencia se desvía entre −40 y −50 ppm en todo el rango, de 0,75 Hz a 40 kHz, y el duty sale exacto. Como la desviación es la misma en todas las frecuencias, viene de los relojes y no del planificador. Es la diferencia entre el cristal del ESP32 y el del analizador, y sin una referencia mejor no se sabe cuál de los dos se aparta.
- **Las respuestas dan el valor real** que sale tras el redondeo, no el pedido.
- **Comportamiento en el tiempo:**
  - `START` con la salida parada empieza un periodo nuevo y el primer pulso sale entero, en el acto (la preparación tarda hasta 13 ms a 0,1 Hz; ver más abajo). Con la salida en marcha, `START` no la reinicia: sigue con la misma fase;
  - un cambio de duty se aplica al acabar el periodo en curso;
  - un cambio de frecuencia con la salida en marcha empieza un periodo nuevo en el acto. Si cambia también la resolución, ese primer periodo puede salir de transición, con la duración o el duty a medio cambiar (uno solo);
  - `STOP` pone la salida a nivel bajo inmediatamente, aunque esté a mitad de un periodo largo.
- **Tres cosas del LEDC que no están en la documentación**, comprobadas en la placa el 09/12/2026 y en las que se apoya el arranque:
  - un duty nuevo solo se carga en un desbordamiento del temporizador; un reset del temporizador no lo carga;
  - el final del pulso se calcula al cargar el duty, con la resolución que tenga el temporizador en ese momento;
  - un cambio de resolución espera al siguiente desbordamiento; un cambio de divisor se aplica en el acto.

  Por eso el arranque se hace en dos pasos: con el pin desenganchado del LEDC (a nivel bajo, como GPIO normal), el temporizador cuenta a 80 MHz con su propia resolución hasta que un desbordamiento carga el duty; luego recupera su divisor, se queda parado en 0 y, con las interrupciones cortadas, el pin vuelve al LEDC y el temporizador arranca.

## Protocolo (USB y WiFi)

Texto plano, un comando por línea (`\n`; un `\r` delante se ignora) y una respuesta por comando, que acaba en `\n`. Es el mismo por el USB (115200 baudios) y por TCP en el puerto 5025: los dos transportes pasan por el mismo código (`handleLine` en `src/main.cpp`), que trocea las líneas con `lib/LineAssembler`. Una línea de más de 200 caracteres se descarta entera. La referencia autoritativa es [`lib/SerialProtocol/SerialProtocol.h`](lib/SerialProtocol/SerialProtocol.h).

| Comando | Respuesta | Descripción |
|---|---|---|
| `PING` | `PONG` | Comprobación de vida |
| `VERSION` | `VERSION FW=.. BUILT=.. SLOT=.. CHECK=..` | Qué firmware corre: `git describe` del repo al compilar (con `-dirty` si había cambios sin commit), la hora de compilación, el hueco de la flash (`app0` o `app1`) y si una imagen llegada por WiFi está ya aceptada (`OK`), aún a prueba (`PENDING`) o si se grabó por USB (`-`). Ver «Actualizar por WiFi» |
| `FREQ <hz>` | `OK FREQ <hz real>` | Frecuencia (0,1–40000 Hz, admite decimales) |
| `DUTY <pct>` | `OK DUTY <pct real>` | Ciclo de trabajo (0–100 %) |
| `START` | `OK START` | Activa la salida (si ya estaba en marcha, sigue sin reiniciarla; si había una ráfaga, pasa a continua) |
| `STOP` | `OK STOP` | Desactiva la salida (nivel bajo); cancela una ráfaga |
| `BURST <n>` | `OK BURST <n>` | Exactamente n pulsos (1 a 4294967295) con la frecuencia y el duty actuales; luego, nivel bajo |
| `STATUS` | `STATUS FREQ=.. DUTY=.. RUNNING=.. BITS=.. BURST=.. PULSES=.. MODE=.. REQUESTED=.. PREV=..` | Estado real: resolución de duty en bits, pulsos que le faltan a la ráfaga, pulsos que lleva (o que sacó la última), leídos del propio pin, modo de la salida (`STOPPED`, `CONTINUOUS` o `BURST`) y pulsos pedidos en la ráfaga actual o en la última. `BURST` ya vale 0 durante el último pulso, que a baja frecuencia dura mucho: si la ráfaga sigue, lo dice `MODE`. Los campos se leen por su nombre: los nuevos se añaden al final. `PREV` es la revisión de los perfiles guardados |
| `COUNT` | `COUNT TOTAL=.. FREQ=.. DUTY=.. LEVEL=..` | Contador de GPIO35: flancos de subida desde el último borrado, frecuencia medida (0 sin señal), duty (`-` si no se mide) y nivel de la entrada |
| `COUNT CLEAR` | `OK COUNT CLEAR` | Pone el total a 0 |
| `PROFILE INFO` | `PROFILE INFO COUNT=.. REV=.. MAX=..` | Cuántos perfiles guarda la placa (contando las marcas de borrado), su revisión y los huecos que hay |
| `PROFILE GET <i>` | `PROFILE ITEM <i> <campos>` | El perfil `i`, de 0 a `COUNT`−1 |
| `PROFILE PUT <campos>` | `OK PROFILE STORED` o `OK PROFILE KEPT` | Guarda un perfil si su cambio es más reciente que el que haya con ese nombre; si no, se queda el de la placa. `ERR FULL PROFILE` sin sitio, `ERR BUSY PROFILE` durante una ráfaga (escribe en la flash) |
| `WIFI` o `WIFI STATUS` | `WIFI STA=.. IP=.. RSSI=.. AP=.. APIP=.. APSTATIONS=.. PORT=.. CLIENTS=.. MAC=.. APSSID=.. OTA=.. BSSID=.. CH=.. DROPS=.. DROPREASON=.. DROPAGO=.. DOWNTIME=.. FAILS=.. FAILREASON=.. SSID=..` | Estado de la WiFi (ver la sección WiFi). `OTA`: el servicio de actualizaciones (`ON`, `NOKEY` sin clave, `BUSY` durante una ráfaga, `OFF` sin radio). `BSSID` y `CH`: el punto de acceso y el canal de la red del laboratorio. Desde el arranque: `DROPS`, las veces que se perdió una conexión que funcionaba, con el motivo de la última según el driver (`DROPREASON`, el código 802.11 de `wifi_err_reason_t`), hace cuántos segundos (`DROPAGO`) y cuántos milisegundos tardó en volver a tener IP (`DOWNTIME`); `FAILS`, los intentos de entrar que fallaron, con el motivo del último (`FAILREASON`). `-` si no hay dato. `SSID` va al final porque puede llevar espacios; `OTA` y los campos de después llegaron más tarde y van justo antes |
| `WIFI SSID <nombre>` | `OK WIFI SSID` | Guarda la red del laboratorio: todo lo que va tras el espacio, espacios incluidos (1–32 bytes) |
| `WIFI PASS [<clave>]` | `OK WIFI PASS` | Guarda su clave: de 8 a 63 caracteres, 64 hexadecimales, o nada para una red abierta |
| `WIFI APPASS <clave>` | `OK WIFI APPASS` | Clave de la red propia de respaldo (8–63; sin ella, la red de respaldo no se levanta). Se aplica en el acto |
| `WIFI CONNECT` | `OK WIFI CONNECT` | Entra ahora en la red guardada (la red y la clave nuevas solo se usan desde aquí o desde el siguiente arranque) |
| `WIFI FORGET` | `OK WIFI FORGET` | Borra la red del laboratorio; la de respaldo sigue |
| `WIFI OTAPASS [<clave>]` | `OK WIFI OTAPASS` | Clave de las actualizaciones por WiFi (8–63); sin texto, las apaga. Se aplica en el acto |
| (verbo desconocido) | `ERR UNKNOWN <verbo>` | |
| (args inválidos, `nan`, `inf`; `BURST` con duty 0 o 100 %) | `ERR BADARGS <verbo>` | En los `WIFI`, con el subcomando: `ERR BADARGS WIFI PASS`. Ninguna respuesta repite el texto recibido, que puede ser una clave |
| (línea de más de 200 caracteres) | `ERR TOOLONG` | Se descarta entera, hasta su `\n` |
| (`FREQ` o `DUTY` durante una ráfaga; los `WIFI` que escriben en la flash) | `ERR BUSY <verbo>` | Hay que pararla antes (`STOP`) |
| (`START` o `BURST`: el LEDC no cargó el duty a tiempo) | `ERR HW <verbo>` | No se ha visto nunca. La salida arranca igual, como mucho un periodo tarde; la ráfaga sigue siendo exacta. En los `WIFI`: falló la escritura en la flash |
| (`WIFI CONNECT` sin red guardada) | `ERR NOCONFIG WIFI CONNECT` | |
| (quinto cliente TCP a la vez) | `ERR FULL` | Y se cierra la conexión |

**Al abrir el puerto, DTR y RTS en alto** (es lo que hace pyserial por defecto). El CH340 maneja con ellas el circuito de autorreinicio (EN y GPIO0): con las dos en alto no pasa nada, pero bajarlas una a una tras abrir, como hacían antes los scripts, reiniciaba la placa en cada apertura y una vez la dejó en modo descarga, muda. Con ellas en alto, abrir y cerrar el puerto no toca el generador: lo tendrá que respetar también la GUI.

**Perfiles compartidos.** La placa no los ejecuta: los guarda para que el PC y el móvil tengan los mismos
(`lib/ProfileList`, la lógica; `lib/ProfileService`, la NVS). Los `<campos>` son `<modificado> <hz> <duty> <pulsos>
<borrado> <nombre>`: la hora del cambio en ms desde 1970, según el aparato que lo hizo; 0 pulsos es continua;
`borrado` a 1 es la marca de un perfil borrado, que evita que otro aparato lo resucite; el nombre es todo lo que
sigue, de 1 a 64 bytes en UTF-8. Hay 48 huecos; si se llenan, una marca de borrado, la más antigua, deja el suyo.

## Ráfagas: cómo salen exactas

Una segunda unidad PCNT cuenta los flancos de subida de la propia salida, leída del pin por la matriz GPIO. Cuando empieza el pulso N, se escribe duty 0, que el LEDC aplica desde el periodo siguiente: el pulso N sale entero y el N+1 no llega a salir.

- La interrupción del PCNT corre desde IRAM y escribe los registros del LEDC directamente. Las llamadas al driver tardaban de 12 a 20 µs desde la flash, y a 30–40 kHz el corte llegaba tarde: salía un pulso de más (medido el 09/12/2026).
- Por encima de 10 kHz, la interrupción se arma unos pulsos antes de N (al menos 50 µs antes) y vigila el contador hasta que empieza el pulso N. Así su latencia, de 2 a 8 µs medidos, no entra en la cuenta. La lógica (cuándo armar, cuándo cortar, las vueltas del contador de 16 bits) está en `lib/BurstLogic` y tiene tests en el host.
- Si el corte llegara tarde de todos modos, `PULSES` lo diría: es la cuenta leída del pin, no la pedida.
- El primer pulso sale entero y en el acto, como con `START`.

## Contador (GPIO35)

- **Total:** PCNT, unidad 0, flancos de subida, con un filtro de 125 ns y una interrupción en cada vuelta de 30000 que lo extiende a 64 bits.
- **Frecuencia y duty:** el MCPWM marca la hora de cada flanco a 80 MHz (12,5 ns). La frecuencia es recíproca, sobre ventanas de 1 s: periodos completos entre la hora del primer flanco y la del último. El duty solo se mide con los dos flancos, hasta 2000 capturas por segundo (unos 1–2 kHz); por encima, el contador divide los flancos por una potencia de 2 (hasta 256) y da la frecuencia sin duty. El umbral está en 2000 Hz según la estimación del propio contador, que baila un ±0,5 %: justo a 2 kHz, puede salir con duty o sin él. **Señales más lentas que la ventana** (por debajo de 1 Hz): una ventana se cierra en cuanto trae un periodo completo. A veces el flanco de bajada de ese pulso ya entró en la ventana anterior, y entonces la ventana trae la frecuencia pero no el tiempo en alto. A 0,75 Hz pasa en una de cada cuatro. Hasta el 10/12/2026, el duty desaparecía durante esa ventana (`DUTY=-` un segundo de cada cuatro): `verify_counter.py` lo pilló por suerte en una pasada. Ahora se conserva el de la ventana anterior (`keepDuty` en `lib/CounterLogic`, con un test que reproduce las ventanas de la placa).
- **El prescaler de captura del MCPWM no hace lo que dice el manual** (medido el 10/12/2026 a ocho frecuencias, de 3 a 40 kHz): con v en el campo `cap_prescale`, el ESP32 captura cada 2·v flancos de subida, no cada v + 1, que es lo que dicen el manual de referencia y `mcpwm_ll_capture_set_prescale()` de ESP-IDF. Parece que la señal dividida cambia cada v flancos y la captura toma sus subidas. Los dos solo coinciden con 2, así que a 3 kHz salía bien y a 40 kHz el contador daba 0,516 veces la frecuencia. El firmware escribe N/2 para dividir por N (`capturePrescaleField` en `lib/CounterLogic`, con test).
- **Sin señal:** la frecuencia vuelve a 0 tras 1,5 s, o tras tres intervalos de captura si la señal es más lenta (como mucho, 30 s).
- **Protección:** si llega ruido de más de 4000 capturas en 100 ms, la interrupción de captura se apaga sola y el lazo principal la vuelve a encender.
- **GPIO35 no tiene pull-up ni pull-down:** sin nada conectado, flota y puede contar ruido.

## WiFi

- **Red del laboratorio:** la que se guarde con `WIFI SSID` y `WIFI PASS` (2,4 GHz, WPA2). En este banco, el router le reserva una IP fija (la **10.50.0.11**) por la MAC de la placa, que `WIFI STATUS` da en `MAC=`. Las apps se conectan a la IP, no por mDNS. La placa va en una red aparte, y un cortafuegos decide qué equipos llegan a su puerto 5025 y a qué puede conectarse ella. Los detalles de la red de este banco no están en el repositorio.
- **Red propia de respaldo:** `generador-4238` (los dos últimos bytes de la MAC), WPA2, canal 1, con la placa en 192.168.4.1 y el mismo puerto 5025. Nunca es abierta: sin `WIFI APPASS`, no se levanta. Para meter en ella un móvil o la tablet sin teclear ni enseñar la clave, [`tools/wifi_qr.py`](../tools/wifi_qr.py) saca en la pantalla del PC un QR que se escanea con la cámara. Para probarla con la placa en el banco: `WIFI FORGET` por USB y, al acabar, `tools/wifi_alta.py`.
- **Cuándo se usa cada una** (`lib/WifiPolicy`, con tests en el host): al arrancar y tras cada caída, la placa entra en la red guardada. Si en 20 s no ha entrado, levanta la de respaldo y sigue probando cada 30 s, o cada 5 min mientras haya alguien conectado a la de respaldo, porque cada intento saca la radio de su canal y lo desconecta unos segundos. Cuando entra, la de respaldo se apaga en cuanto no queda nadie en ella: así, quien la usó para configurarla puede leer el resultado. Sin red guardada, solo queda la de respaldo.
- **Ajustes:** van en la NVS de la placa (espacio `wifi`), no en git ni en el firmware, y sobreviven a los reflasheos. Se cargan por USB con [`tools/wifi_alta.py`](../tools/wifi_alta.py), que los lee de `~/.config/generador-funciones/wifi.env` (modo 600: `WIFI_SSID`, `WIFI_PASSWORD` y `AP_PASSWORD`) y no escribe ninguna clave ni en pantalla ni en los errores. También se pueden mandar por TCP desde la app (decisión 9 de la especificación).
- **Servidor TCP** (`lib/CommandServer`): sockets de lwIP, hasta 4 clientes a la vez. Si un cliente cuelga, su hueco queda libre en el acto; si desaparece sin colgar (un móvil que sale de cobertura), tarda unos 45 s, lo que tarda el keepalive. Si un cliente deja de leer sus respuestas, se le echa, para no bloquear el lazo.
- **Puerto USB limpio:** los registros de ESP-IDF y del framework van apagados (`esp_log_level_set` y `CORE_DEBUG_LEVEL=0`), porque el USB lleva el protocolo. Al reiniciarse, sigue saliendo el mensaje de arranque de la ROM del chip.
- **Sin autenticación en el puerto 5025:** lo protegen el cortafuegos de la red del laboratorio y el WPA2 de la red de respaldo. Las claves que se manden por TCP viajan en claro dentro de esas redes.
- **Detalle del framework:** la primera vez que se levanta la red de respaldo, el driver arranca unos milisegundos con su configuración por defecto (abierta) antes de recibir la buena. Es el camino normal de `softAP()` en Arduino; no se ha intentado evitar.
- **La radio y el generador:** la WiFi y lwIP corren en el núcleo 0, y el lazo y la interrupción de las ráfagas en el 1. La interrupción y todo lo que llama están en IRAM, así que también aguantan una escritura en la flash; aun así, los `WIFI` que escriben en la flash responden `ERR BUSY` durante una ráfaga.
- **Flash:** desde el 10/12/2026, la tabla de 8 MB (`default_8MB.csv`), con dos huecos de 3,2 MB para las actualizaciones por WiFi. Con la pantalla y la OTA, el programa ocupa 1,04 MB, el 33 % de un hueco. La NVS sigue en 0x9000, así que las claves de la WiFi sobrevivieron al cambio de tabla (comprobado).

## Actualizar por WiFi (OTA)

- **Cómo:** `~/.local/venvs/platformio/bin/python tools/ota.py`, desde la raíz del repo. Compila el firmware y mira la placa (`VERSION`, `STATUS` y `WIFI STATUS`). Después manda la imagen, espera a que la placa vuelva y comprueba que corre la imagen nueva: `FW` y `BUILT` de `VERSION` tienen que coincidir con lo compilado (`firmware_version.txt`, que escribe `scripts/version.py`). Por último espera a que la placa la dé por buena (`CHECK=OK`). Con `--sin-compilar`, manda lo último compilado; con `--ip`, va a otra dirección.
- **Protocolo:** el de ArduinoOTA (espota), en `lib/OtaService`.
  1. El PC manda una invitación por UDP al puerto 3232 de la placa.
  2. La placa contesta con un reto: el PC responde con un MD5 de la clave, que no viaja.
  3. La placa abre una conexión TCP al PC, puerto 3233, y recoge la imagen.
  4. La imagen va al otro hueco (`app0` o `app1`) y la placa se reinicia en él.
- **Clave:** `OTA_PASSWORD` en `~/.config/generador-funciones/wifi.env`; se carga en la NVS por USB con `tools/wifi_alta.py --solo-ota` (es `WIFI OTAPASS`). Sin clave no hay servicio (`OTA=NOKEY`): nadie puede mandar firmware. Ningún script la escribe.
- **Red:** el PC tiene que poder mandar UDP al puerto 3232 de la placa, y, en el paso 3, la placa tiene que poder abrir una conexión TCP al puerto 3233 del PC. Si un cortafuegos separa la red de la placa de la del PC, hace falta una regla para eso; en este banco se puso el 10/12/2026. Desde otro sitio (la VPN, la red propia de la placa), la placa tendría que poder conectarse a ese ordenador: sin probar.
- **`espota` abre el puerto 3233 sin `SO_REUSEADDR`:** justo después de otra actualización, el puerto sigue un minuto en `TIME_WAIT` y la siguiente fallaba con «Listen Failed». `tools/ota.py` le pasa un `socket` que lo pide.
- **Subidas cortadas por la WiFi:** `espota` manda la imagen en trozos de 1 KB y espera la respuesta a cada uno. Desde las 10:00 del 10/12/2026, más o menos la mitad de las subidas se cortaban, entre el 0 y el 97 %. Antes de esa hora, ninguna. Con `tcpdump` se vio que, a ratos, la placa se queda 30–40 s sin red en los dos sentidos (de 10:29:32 a 10:30:10 en una de ellas), con la señal fuerte (de −41 a −54 dBm). Si la WiFi se cae durante una actualización, nadie la reconecta hasta que la actualización se rinde: el lazo está bloqueado y `WifiPolicy` no corre. Lo que se hizo:
  - la placa espera hasta 10 s por cada trozo (ArduinoOTA trae 1 s) y abandona tras cuatro esperas;
  - `tools/ota.py` espera 30 s cada respuesta (`espota` trae 10 s) y apunta el motivo exacto de un corte, que `espota` se traga;
  - si la subida se corta, `tools/ota.py` espera a que la placa conteste y lo reintenta, hasta tres veces.

  De 12 actualizaciones con los reintentos, 11 acabaron bien y una agotó los tres intentos. La última, a las 10:35, dejó la placa con `41d877a` sin cortes. Un corte nunca deja la placa a medias: la imagen nueva solo arranca si llegó entera y con su MD5 bien. **Lo que falta es la causa de esos ratos sin red:** en 3 minutos vigilando por USB y con ping, no pasó.
- **Durante una ráfaga, no:** el servicio se cierra, la invitación se queda sin respuesta y `WIFI STATUS` dice `OTA=BUSY`. `tools/ota.py` lo mira antes y lo explica. Al empezar una actualización, la salida se para.
- **Mientras llega la imagen, el lazo está parado** (ArduinoOTA trabaja así): ni el USB ni el TCP contestan. La pantalla enseña el avance sobre ámbar («Actualizando 45 %»). Si falla, dice «Actualización fallida» unos segundos y la placa sigue con el firmware de antes.
- **Vuelta atrás:** el cargador de arranque del framework la trae activada (`CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`).
  - La imagen nueva arranca a prueba (`CHECK=PENDING`).
  - La placa la acepta (`CHECK=OK`) cuando lleva 30 s seguidos con red, la del laboratorio o la propia, y con clave de OTA: es decir, cuando otra actualización podría llegarle.
  - Si a los 120 s del arranque no lo ha conseguido, vuelve sola a la imagen anterior. También vuelve si se reinicia antes de aceptarla, por un cuelgue por ejemplo.

  Así, una actualización que deje la placa sin red no obliga a ir con el cable. La regla está en `lib/OtaPolicy`, con tests. El framework la aceptaría nada más arrancar; `verifyRollbackLater()`, en `lib/OtaService`, le dice que espere.
- **Por USB, como siempre:** `-t upload` también escribe `boot_app0.bin` (los datos de OTA), así que la placa arranca lo grabado por USB aunque haya una imagen por WiFi en el otro hueco (`CHECK=-`). Una tabla de particiones nueva solo puede entrar por USB.

## Pantalla de estado

- **Qué enseña** (diseño de Joseba, 10/12/2026), en horizontal y girada para que el cable USB quede como lo tiene en el banco:
  - **arriba, lo que sale por GPIO22**, sobre verde si está en marcha (también en una ráfaga) y sobre rojo si está parado: la frecuencia en grande y el ciclo de trabajo; durante una ráfaga, en lugar del ciclo, su avance («Ráfaga 1.234 de 5.000»). Son los valores que da el hardware tras el redondeo: calculados, no medidos;
  - **en medio, lo que lee el contador en GPIO35**, medido: la frecuencia, el ciclo de trabajo (solo hasta unos 2 kHz) y el total de pulsos;
  - **abajo, la red**: «IP 10.50.0.11», los clientes TCP conectados o la red de respaldo.
- **Durante una actualización por WiFi**, el bloque de arriba se pone ámbar con el avance (ver «Actualizar por WiFi»).
- **Textos y formatos** en `lib/StatusView`, lógica pura con tests: coma decimal, punto de miles y seis cifras significativas (`1,00000 kHz`, `37,5004 Hz`).
- **Dibujo** en `lib/StatusDisplay`: Adafruit ST7789 (la del ejemplo de ideaspark) y las fuentes de U8g2 por encima, que tienen tildes y eñes. La imagen se monta en memoria (65 KB de RAM) y se manda de una vez: no parpadea. Solo se repinta si cambia algo, como mucho 5 veces por segundo. Cada repintado ocupa el lazo unos milisegundos: por TCP, la respuesta media pasó de unos 10 a unos 14 ms.
- **GPIO19 queda libre:** el SPI se arranca sin línea de datos de entrada, que la pantalla no tiene.
- **El LED de la placa parpadea** al repintar, porque comparte el GPIO2 con la línea DC de la pantalla.
- **Un fallo que destapó la pantalla:** con su código, el primer pulso de las ráfagas a 33–40 kHz salía unos 4 µs más largo. Los dos pasos que sueltan la salida (devolver el pin al LEDC y arrancar el temporizador) se ejecutaban desde la flash, y un fallo de caché entre los dos paraba la CPU con el pin ya en alto. Ahora están en IRAM (`releaseOutput`); con eso, todo OK otra vez. Regla: **lo que pase entre esos dos pasos, o dentro de un corte, tiene que estar en IRAM.**

## Verificación en la placa

Tres scripts, en `tools/`:

- [`verify_signal.py`](../tools/verify_signal.py), con el analizador lógico: programa una batería de casos y mide cada uno con `sigrok-cli`. Cubre caudales del YF-S201 de 0,75 a 225 Hz, 1 kHz a varios duties y 10 a 40 kHz, además de los niveles con duty 0 y 100 % y tras `STOP`. Compara lo medido con lo pedido y con lo que dice el firmware.
- [`verify_bursts.py`](../tools/verify_bursts.py), con el analizador: ráfagas de 1 a 1.000.000 de pulsos, de 7,5 Hz a 40 kHz, con vueltas del contador de 16 bits. Cuenta los flancos, comprueba que el primer y el último pulso tienen el ancho que toca y compara con `PULSES`. Con `--lazo`, también con el contador de la placa.
- [`verify_counter.py`](../tools/verify_counter.py), sin analizador: con un cable de GPIO22 a GPIO35, compara lo que mide el contador con lo que dice el generador (mismo cristal: 100 ppm de tolerancia), cuenta ráfagas exactas y prueba `LEVEL` y `COUNT CLEAR`.

```bash
sudo apt install sigrok-cli     # una vez
# Cableado (cables Dupont): canal 1 del analizador (D0) -> GPIO22, GND -> GND
~/.local/venvs/platformio/bin/python tools/verify_signal.py --port /dev/ttyUSB0
~/.local/venvs/platformio/bin/python tools/verify_bursts.py
# Con el cable de GPIO22 a GPIO35:
~/.local/venvs/platformio/bin/python tools/verify_counter.py
```

Si todo sale «sin flancos», el fallo es casi seguro el cableado: un canal sin cable, o con el cable suelto, lee en alto todo el rato. [`tools/diagnostico_canales.py`](../tools/diagnostico_canales.py) pone la salida a 1 kHz, captura los 8 canales y dice cuál ve la señal.

**Dos manías del analizador** (el clon fx2lafw con `sigrok-cli` 0.7.2; medidas el 09/12/2026 con una señal fija de 1 kHz), ya resueltas en los scripts:

- cada captura empieza con unas 2000 muestras sobrantes de la anterior (el FX2 tiene 4 búferes de 512 bytes), con un salto en el tiempo detrás: se descartan las 8192 primeras;
- tras algunas capturas a otra velocidad de muestreo, la siguiente entera sale a la velocidad anterior: antes de cada captura se hace una corta, que se tira, a la velocidad nueva, y si la frecuencia sale desviada más de un 5 % se repite el caso.

Ninguna de las dos puede dar un OK falso: una velocidad equivocada desvía la frecuencia 1,3 veces o más, y las muestras sobrantes caen en el margen anterior a la ráfaga.

**Resultados del 09/12/2026** (ideaspark pinchada en una MRD068A, el adaptador de bornas):

- **Señal continua:** todos los casos OK. La frecuencia sale entre −40 y −50 ppm, el duty exacto, y los niveles con duty 0, duty 100 y `STOP`, correctos.
- **Ráfagas:** todos los casos OK, dos pasadas seguidas: 1, 2, 10, 450, 1000, 30000, 30001, 100000 y 1.000.000 de pulsos, de 7,5 Hz a 40 kHz y con duty del 10 al 90 %. El analizador y `PULSES` dan exactamente N, y el primer y el último pulso salen enteros.
- **`MODE` y `REQUESTED` de `STATUS`** (10/12/2026): en una ráfaga de 2 pulsos a 0,5 Hz, leyendo `STATUS` cada 250 ms, el primer pulso da `BURST=1 PULSES=1 MODE=BURST`. Desde los 2,1 s, durante el último, da `BURST=0 PULSES=2 MODE=BURST`. A los 4,2 s pasa a `RUNNING=0 MODE=STOPPED`, con `REQUESTED=2` todo el rato.
- **Contador** (10/12/2026, con un cable de GPIO22 a GPIO35): `verify_counter.py` todo OK. Frecuencia de 0,75 Hz a 40 kHz a menos de 4 ppm de lo que dice el generador (mismo cristal), con todos los prescalers (2, 4, 8, 16 y 32); duty a 0,02 puntos hasta 1,8 kHz; ráfagas de 450, 30000 y 100000 pulsos contadas exactas; `LEVEL` y `COUNT CLEAR`, bien. `verify_bursts.py --lazo`: las diez ráfagas, de 1 a 1.000.000 de pulsos, dan la misma cuenta en el analizador, en `PULSES` y en el contador. La primera pasada falló por encima de 3 kHz por el prescaler del MCPWM (ver la sección del contador).

**Con la WiFi** (09–10/12/2026, mismo banco):

- **Generador con la radio encendida:** `verify_signal.py` todo OK con la red de respaldo levantada (de −42 a −54 ppm, como sin radio). `verify_bursts.py` todo OK dos veces: con la red de respaldo, y dentro de la red del laboratorio con un cliente TCP pidiendo `STATUS` cada 20 ms durante toda la prueba (2284 respuestas, ninguna mala; la típica en unos 10 ms y la peor en 232 ms).
- **Red del laboratorio:** entra con la 10.50.0.11 (confirmado también en el DHCP del router), unos −44 dBm. Desde el PC, `PING`, `STATUS` y `WIFI STATUS` por TCP responden en 7–17 ms. Tras un reinicio, vuelve a entrar sola, con lo guardado en la NVS, en 2–3,5 s.
- **Servidor TCP:** cuatro clientes a la vez; el quinto recibe `ERR FULL`; al colgar uno, su hueco se libera; una línea de 300 caracteres da `ERR TOOLONG` y el comando siguiente funciona.
- **Respaldo:** con una red inexistente guardada, `generador-4238` se levanta a los 21,6 s y el PC la ve (WPA2, canal 1); al volver a la red buena, se apaga sola. **Con un móvil, probado el 10/12/2026:** se forzó con `WIFI FORGET` por USB, y el móvil de Joseba, con los datos móviles encendidos, entró con el QR de `tools/wifi_qr.py`. iBGenP conectó con 192.168.4.1 y lanzó una ráfaga de 554.200 pulsos, que el contador contó enteros por el cable de vuelta. Después, `tools/wifi_alta.py` devolvió la placa a la 10.50.0.11. La red propia siguió levantada mientras el móvil estaba dentro y se apagó sola unos minutos después de que el móvil se pasara a la del laboratorio. Seguramente la placa esperaba a dar por ido al móvil: el ESP32 tarda hasta 5 min si una estación se va sin avisar. Sin comprobar.
- **Un fallo que encontró la prueba en la placa:** `WIFI CONNECT` estando ya en una red no hacía nada, porque la lógica lo daba por hecho al ver la conexión vieja. Corregido en `lib/WifiPolicy`, con un test que lo reproduce.

**Con la OTA** (10/12/2026, mismo banco):

- **El firmware con la OTA y la tabla de 8 MB, grabado por USB:** `verify_signal.py`, `verify_bursts.py --lazo` y `verify_counter.py`, todo OK. Las claves de la WiFi siguieron en la NVS tras el cambio de tabla, y `VERSION` da `SLOT=app0 CHECK=-`.
- **Primer intento por WiFi:** la placa contestó a la invitación (UDP 3232) y aceptó la clave, pero no pudo abrir la conexión al PC (TCP 3233), porque el cortafuegos no dejaba a la red de la placa conectarse hacia la del PC. La placa siguió con su firmware, `OTA=ON`.
- **Actualización entera, con la regla puesta:** `tools/ota.py` compiló, mandó 1,1 MB y la placa volvió con la imagen nueva en `app1` (`FW` y `BUILT` iguales a lo compilado). La aceptó (`CHECK=OK`) a los ~30 s. Todo en 70 s, compilación incluida.
- **Vuelta atrás, dos veces:** otra actualización, y nada más arrancar la imagen nueva (`app0`, `CHECK=PENDING`) se le quitó la clave por USB (`WIFI OTAPASS` vacío). Así no cumplía la condición. A los 120 s justos del arranque, la placa volvió sola a la imagen anterior (`app1`, `CHECK=OK`). Después se le devolvió la clave.
- **Dos fallos de `tools/ota.py` que salieron en estas pruebas, corregidos:**
  - en la primera vuelta atrás dijo «Actualizada y confirmada», porque la imagen anterior también da `CHECK=OK`; ahora compara `FW` y `BUILT`, y en la segunda dijo que la placa había vuelto a la anterior;
  - una actualización lanzada justo después de otra fallaba con «Listen Failed» (el `SO_REUSEADDR`, más arriba).
- **Sin probar:** la vuelta atrás por un cuelgue (la placa se reinicia antes de aceptar la imagen); la da el cargador de arranque, no el código del proyecto.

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
