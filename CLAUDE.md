# Generador de funciones

Generador de pulsos de banco: ESP32 clásico en una placa ideaspark con pantalla de 1,14" (firmware PlatformIO), manejable por USB y por WiFi desde una app: GUI de escritorio Python/Qt y app del móvil, como KiBarra (github.com/Wajalot/lab_Kiprim). La parte analógica y el osciloscopio de banco los pone un ADALM2000 comprado. Sirve para probar circuitos propios (nodos de humedad, caudalímetros YF-S201/FS400A) y para experimentos de física y química. Método: estímulo-respuesta.

Estructura: `firmware/` (la ideaspark, ESP32 clásico), `android/` (la app del móvil, iBGenP), `gui/` (iBGenP para el PC: Python + PySide6, con su .deb), `tools/` (verificación con el analizador), `hardware/` (el esquema y la PCB del adaptador en KiCad, generados y comprobados por scripts; la PCB, con `hardware/adaptador/fabrica.py`, y no se edita a mano: ver `docs/pcb.md`), `docs/` (especificación, guía de uso en lenguaje llano, lista de materiales, referencias).

## Lo que no va a git

El repositorio es público. Lo del laboratorio de Joseba está en `CLAUDE.local.md`, fuera de git, que Claude Code
carga solo: el estado en Flujo Proyectos y cómo se trabaja con él, la red (IP internas, VLAN y cortafuegos), las
sesiones de Claude, su móvil y el inventario de instrumentos. **Nada de eso va a un fichero de git ni a un mensaje de
commit:** ni IP internas (salvo la del generador, 10.50.0.11, que sale en la foto del README), ni reglas del
cortafuegos, ni nombres de sesiones. Tampoco, como siempre, claves ni el nombre de la red.

## Entorno y decisiones

- Se trabaja en el PC con Debian Trixie; nada de Raspberry Pi. El generador habla por USB y por WiFi.
- **Interfaz: app, no página web** (Joseba, 09/12/2026: no le gusta la idea de la web; prefiere app, como KiBarra,
  que es Qt en el PC y app en el móvil). **MQTT, aparcado** («sigo sin verlo claro; lo dejamos para más adelante»).
  Si se retoma (el broker, en `CLAUDE.local.md`), con el esquema de KiBarra: `lab/<alias>/state/...` y
  `lab/<alias>/cmd/...` (la Kiprim publica en `lab/kiprim_dc605s/...`); los nombres de los topics no se traducen.
  Ojo: la app Android de KiBarra habla MQTT; la nuestra, mientras MQTT esté aparcado, irá directa por WiFi. Sin red,
  todo tiene que seguir funcionando por USB.
- **Red WiFi del laboratorio:** la lleva una sesión de Claude aparte; cómo dar con ella, la VLAN, las IP y el
  cortafuegos, en `CLAUDE.local.md`. La placa tiene IP fija, la **10.50.0.11**: usar la IP, no mDNS. Para la OTA, la
  placa abre una conexión TCP al PC (puerto 3233), que el cortafuegos deja pasar desde el 10/12/2026. Red propia de
  respaldo: `generador-4238`, WPA2, 192.168.4.1.
- **Placa: ideaspark ESP32 con pantalla TFT de 1,14"** (135×240, ST7789; USB-C por CH340), elegida por Joseba el
  09/12/2026 en lugar de la CYD. El chip, leído con esptool, es un ESP32-D0WD-V3 con 8 MB de flash (la ficha dice 4).
  Motivos:
  - lleva ESP32 clásico, cuyo LEDC de 20 bits da frecuencias bajas exactas, incluso por debajo de 1 Hz (el S3, con 14 bits, no baja de unos 2,4 Hz con reloj de cristal);
  - tiene pines Dupont y bastantes libres; la CYD los tenía en conectores JST de 1,25 mm, y muy pocos;
  - la interfaz es una app (en el móvil y en el PC), y la pantalla solo enseña el estado;
  - el USB va por CH340, sin los problemas del USB nativo del S3.

  Placas anteriores, en git: el S3 en el commit `ab77cec` y la CYD en el `3670e1d`. La CYD queda sin uso en este proyecto.
- **Alcance decidido por Joseba el 09/12/2026** (borrador con rangos, motivos y decisiones abiertas en `docs/especificacion.md`; materiales en `docs/lista_de_materiales.md`):
  - **se construye**:
    - el generador de pulsos en la ideaspark, con ráfagas y cuadratura;
    - un contador de pulsos en GPIO35;
    - dos formas de manejarlo: por WiFi desde la app (GUI Qt en el PC y app del móvil; en la red local, con red propia de respaldo) y por USB; MQTT, aparcado (ver arriba);
    - la pantalla para el estado;
    - un adaptador de salida y entrada (niveles de 3,3 y 5 V, colector abierto hasta 24 V, entrada protegida), en
      **PCB encargada a JLCPCB** (Joseba, 20/12/2026: «quiero algo serio», que acompañe al analizador y al ADALM2000).
      La placa perforada (plan A, descartado y desoldándose) y los planes B y C de `docs/montaje.md` quedan de ensayo;
    - la GUI del PC con perfiles;
  - **se compra** la parte analógica y el osciloscopio de banco: un **ADALM2000** (ver Instrumentos);
  - **se descartó**:
    - construir el instrumento completo: arquitectura de motor y panel, AD9833, ±15 V, PCB y caja propia; el diseño está en el commit `4713a06`;
    - la CYD con interfaz táctil.
- **Pines de la ideaspark:**
  - **GPIO22**, salida A de pulsos;
  - **GPIO27**, segunda salida (cuadratura o sincronismo);
  - **GPIO35**, entrada del contador: solo entrada y sin pull-up interno;
  - la pantalla usa 23 (MOSI), 18 (SCLK), 15 (CS), 2 (DC, compartido con el LED de la placa), 4 (RST) y 32 (retroiluminación): no usarlos aunque salgan a las tiras;
  - libres para más adelante: 13, 14, 16, 17, 19, 21, 25, 26 y 33; solo de entrada, 34, 36 y 39;
  - evitar el 12 (si está alto al arrancar, el ESP32 pone la flash a 1,8 V y no arranca), el 0 y el 5 (también de arranque), y el 1 y el 3 (puerto serie);
  - los DAC (25 y 26) quedan libres, pero lo analógico sigue siendo cosa del ADALM2000;
  - el conector blanco de 2 pines y el interruptor de atrás parecen de batería, pero la ficha no los menciona: sin comprobar.

  Detalle en `firmware/README.md`.
- **PlatformIO** en venv aislado (`~/.local/venvs/platformio`, symlink `pio` en `~/.local/bin`). Entorno `ideaspark` (board `esp32dev`), framework Arduino 2.0.17 (ESP-IDF 4.4), con `-std=gnu++17`.
- **WiFi:** ni las claves ni el nombre de la red van a git. Viven en `~/.config/generador-funciones/wifi.env` (modo
  600: `WIFI_SSID`, `WIFI_PASSWORD`, `AP_PASSWORD` y `OTA_PASSWORD`) y en la NVS de la placa, que sobrevive a los reflasheos.
  `tools/wifi_alta.py` las carga por USB sin escribir ninguna clave; no usar `Board.cmd` de `verify_signal.py` con
  claves, porque si la placa responde con error imprime la línea enviada. La lógica de cuándo levantar la red de
  respaldo está en `lib/WifiPolicy` (pura, con tests); el detalle, en `firmware/README.md`.
  **Cortes de la WiFi (#246, abierto):** la placa se desconecta cada 6–30 min, también de noche sin nadie tocándola,
  y tarda 30–40 s en volver: `WifiPolicy` reintenta al momento y, si ese intento falla, espera 30 s. Desde `b7d8af0`,
  `WIFI STATUS` da el punto de acceso (`BSSID`, `CH`), las desconexiones con el motivo del driver (`DROPS`,
  `DROPREASON`, `DROPAGO`, `DOWNTIME`) y los intentos fallidos (`FAILS`, `FAILREASON`), que lleva `lib/WifiDiag`.
  `tools/wifi_vigia.py` los vigila por USB (que no depende de la WiFi) y hace ping a la vez.
- **Actualizar por WiFi (OTA), desde el 10/12/2026:** `tools/ota.py` compila, manda la imagen con espota (el
  protocolo de ArduinoOTA) y comprueba con `VERSION` que corre la nueva y que la placa la acepta (`CHECK=OK`).
  - **Clave:** `OTA_PASSWORD` en `wifi.env`, cargada con `tools/wifi_alta.py --solo-ota`. Sin clave, no hay servicio.
  - **Vuelta atrás:** una imagen nueva que no lleva 30 s con red a los 120 s del arranque, o que se cuelga antes,
    vuelve sola a la anterior (`lib/OtaPolicy`). No quitar `verifyRollbackLater()` de `lib/OtaService`: sin ella,
    el framework acepta cualquier imagen nada más arrancar.
  - **Flash:** tabla de 8 MB (`default_8MB.csv`, dos huecos de 3,2 MB). Una tabla nueva solo entra por USB.
  - **Durante una ráfaga, la OTA no se atiende;** al empezar una, la salida se para.

  - **Probada en la placa el 10/12/2026:** una actualización entera y la vuelta atrás (dos veces).

  Detalle en `firmware/README.md`.
- **App del móvil: iBGenP** (iBarra Generador de Pulsos; nombre de Joseba, 10/12/2026), en `android/`. Se decidió así:
  - nativa como KiBarra: Kotlin + Jetpack Compose, APK de debug instalado a mano;
  - habla TCP directo con el generador;
  - **aspecto de iBDoe** (Joseba, 10/12/2026: «Mira iBDoe en cuanto al diseño, de colores y demás»): la paleta de `AK550-APP/.../Ui.java`, con el icono de la misma familia (emblema «iB» con una placa magenta; la de iBDoe dice «AK», la nuestra lleva un pulso). Lo dibuja `android/icono/make_icon.py`;
  - el bloque de la salida va en el verde y el rojo de la pantalla de la placa.

  Para compilar, la misma cadena que KiBarra (Gradle 8.14, AGP 8.13.2, Kotlin 2.1.0), con el JDK 21 de `~/.gradle/gradle.properties`. Hay un emulador, `ibgenp` (API 36), que llega a la placa a través del PC. Ojo con el móvil de Joseba (ver `CLAUDE.local.md`): **no instalar nada en él sin preguntar.** Detalle, y lo probado y sin probar, en `android/README.md`.
- **App del PC: iBGenP** (empezada el 10/12/2026), en `gui/`: la misma app que la del móvil, más el USB y la
  actualización por WiFi con barra de progreso. Aspecto de KiBarra (sin marco, barra de título propia, panel de
  perfiles plegable) con los colores de iBGenP. Lo que no es ventana es Python puro, con los casos de prueba de la app
  del móvil; los perfiles, en el mismo JSON. **El protocolo de ArduinoOTA está escrito en `gui/ibgenp/ota.py`** (no
  usa `espota.py`). El .deb (`gui/empaqueta_deb.sh`) usa el PySide6 y el pyserial de Debian (`python3-pyside6.*`,
  `python3-serial`, instalados el 10/12/2026); para desarrollar, el venv `~/.local/venvs/ibgenp`. Los tests de la
  ventana corren fuera de pantalla (`QT_QPA_PLATFORM=offscreen`): no abrir ventanas en el escritorio de Joseba sin
  avisar. **Probada en la placa el 10/12/2026:** órdenes, ráfagas, contador con señal, USB y WiFi a la vez que el móvil (todo sincronizado), y una actualización por WiFi lanzada por Joseba desde la app instalada (CHECK=OK). Detalle en `gui/README.md`.
- **Perfiles compartidos** (10/12/2026): los guarda la placa (`PROFILE INFO/GET/PUT`; `PREV` en `STATUS` sube con cada
  cambio) y las dos apps se mezclan con ella: de cada nombre gana el cambio más reciente, y los borrados quedan como
  marca. La regla está en tres sitios, que tienen que ir a la par: `firmware/lib/ProfileList`, `gui/ibgenp/profiles.py`
  y `android/.../Profiles.kt`. Durante una ráfaga las apps no escriben (flash). Probado en la placa: alta del PC al
  móvil, borrado del móvil a la placa y al PC, y persistencia tras reiniciar.
- **LEDC:** el driver usa `ledc_timer_set()` de ESP-IDF con el divisor fraccionario que calcula `lib/LedcPlanner`, que es lógica pura y se testea en el PC. **No volver a `ledcSetup`/`ledcChangeFrequency`**: solo admiten frecuencias enteras y resolución fija. Rango de 0,1 Hz a 40 kHz; las respuestas dan el valor real tras el redondeo.
- **Protocolo** de texto propio, el mismo por USB y por TCP en el puerto 5025 (`PING`, `VERSION`, `FREQ`, `DUTY`, `START`, `STOP`, `BURST`, `STATUS`, `COUNT`, `COUNT CLEAR`, los `WIFI` y los `PROFILE`; errores `ERR UNKNOWN`, `ERR BADARGS`, `ERR BUSY`, `ERR HW`, `ERR TOOLONG`, `ERR NOCONFIG` y `ERR FULL`; tabla en `firmware/README.md`). Todas las respuestas acaban en `\n`. **Los campos `CLAVE=valor` de `STATUS`, `COUNT` y `WIFI` se leen por su nombre:** los nuevos van al final (`STATUS` ganó `MODE` y `REQUESTED` el 10/12/2026, porque `BURST` ya vale 0 durante el último pulso de una ráfaga). `firmware/lib/SerialProtocol` es agnóstico de hardware y de transporte (recibe un `std::string`): mantenerlo así. El USB y el TCP ya pasan por el mismo `handleLine(línea, Print&)` de `src/main.cpp`; si llega MQTT, tiene que ser otro cliente del mismo motor, sin reescribirlo.
- **Puerto serie: abrirlo con DTR y RTS en alto** (lo que hace pyserial por defecto). Bajarlos tras abrir reinicia la placa en cada apertura por el circuito de autorreinicio del CH340, y una vez la dejó en modo descarga, muda (09/12/2026). Con los dos en alto, abrir y cerrar el puerto no toca el generador. La GUI tiene que hacerlo igual. **Puertos USB del banco** (10/12/2026): la placa no se reconoce en el puerto `1-1.4.4`, el cuarto del hub Realtek por el que va también el analizador. Ahí el PC no consigue hablar con ella (errores -32 y -71) aunque le da corriente. En el `1-1.2`, el del hub VIA, va bien. Joseba tiene al menos un cable USB-C **solo de carga**: con él, la placa se enciende y el PC no ve nada. Si no aparece `/dev/ttyUSB0`, mirar `sudo dmesg` antes de culpar al firmware.
- **LEDC, cosas comprobadas en la placa que no vienen en la documentación** (09/12/2026; detalle en `firmware/README.md`): un duty nuevo solo se carga en un desbordamiento del temporizador, no con un reset; el final del pulso se calcula al cargarlo, con la resolución de ese momento; un cambio de resolución espera al desbordamiento y uno de divisor va en el acto; y con `duty_num`/`duty_cycle` a 1 el hardware ignora el siguiente `duty_start`. Los registros que escribe el firmware son los mismos que el driver (sacados de su desensamblado).
- **Tests:** `pio test -e native`, sin placa. **Verificación con hardware:** `tools/verify_signal.py`, que usa `sigrok-cli` (0.7.2, instalado el 09/12/2026) con el analizador en D0 → GPIO22, con cables Dupont. Un analizador sin cablear, o con el cable suelto, lee todo en alto: el script lo da como «sin flancos» y falla todo, y eso es cableado, no firmware. `tools/diagnostico_canales.py` dice qué canal ve la señal (el 09/12/2026, así se vio que el Dupont de la borna D22 estaba suelto). El 09/12/2026 la CYD se flasheó con el firmware actual y respondía a `PING` y `STATUS`. La ideaspark se flasheó el 09/12/2026, con permiso de Joseba (`pio run -e ideaspark -t upload --upload-port /dev/ttyUSB0`), y responde a `PING`, `FREQ`, `DUTY`, `STOP` y `STATUS`. **Pantalla hecha el 10/12/2026** (diseño de Joseba: arriba lo que sale, en verde o rojo; en medio lo que lee el contador; abajo la IP; girada 180° para su banco), con Adafruit ST7789 y fuentes de U8g2; detalle en `firmware/README.md`. **Regla:** el paso que suelta la salida (`releaseOutput`) y el corte de las ráfagas van en IRAM; desde la flash, un fallo de caché alargó 4 µs el primer pulso a 40 kHz cuando la pantalla engordó el código. **Pulsos verificados el 09/12/2026** con `tools/verify_signal.py`, con la placa pinchada en una MRD068A (adaptador de bornas para ESP32): todos los casos dan OK, de 0,75 Hz a 40 kHz. El duty sale exacto. La frecuencia se desvía siempre entre −40 y −50 ppm: es la diferencia entre el cristal del ESP32 y el del analizador, y con este banco no se sabe cuál de los dos se aparta. **Ráfagas verificadas el 09/12/2026** con `tools/verify_bursts.py`: de 1 a 1.000.000 de pulsos y de 7,5 Hz a 40 kHz, exactas en dos pasadas, con el primer y el último pulso enteros. **Contador verificado el 10/12/2026** con un cable de GPIO22 a GPIO35 (`tools/verify_counter.py` y `verify_bursts.py --lazo`, todo OK). **El prescaler de captura del MCPWM no hace lo que dice el manual**: con v en `cap_prescale` captura cada 2·v flancos, no cada v + 1 como suponen el manual y `mcpwm_ll_capture_set_prescale()`; el firmware escribe N/2 (`capturePrescaleField`). No volver a la función de ESP-IDF. **WiFi verificada el 09–10/12/2026**: con la radio encendida, `verify_signal.py` y `verify_bursts.py` siguen todo OK, también con un cliente TCP pidiendo `STATUS` cada 20 ms durante las ráfagas; entra sola tras un reinicio; el respaldo se levanta a los ~20 s sin red. Un móvil dentro de `generador-4238`, probado el 10/12/2026 con iBGenP y los datos móviles encendidos. Se entra escaneando el QR de `tools/wifi_qr.py`, que no escribe la clave. Los scripts de `tools/` se lanzan con `~/.local/venvs/platformio/bin/python`: el Python del sistema no tiene pyserial. **El analizador tiene dos manías** (09/12/2026), ya resueltas en los scripts: cada captura empieza con unas 2000 muestras sobrantes de la anterior (se descartan las 8192 primeras), y tras algunas capturas a otra velocidad la siguiente entera sale a la velocidad anterior (se calienta a la velocidad nueva y se repite el caso si la frecuencia se desvía más de un 5 %). Ninguna de las dos da un OK falso.
- **Caudalímetros:** YF-S201 ≈ 7,5 Hz por L/min; FS400A según su hoja de datos.
- Feelman/FeelElec (GPLv3, zip `feelman_qt6.zip` en `.gitignore`) es solo referencia de funciones y arquitectura; protocolo y código son propios. Copiar código literal obligaría a GPLv3. Ver `docs/referencias/feelman.md`.
- **Instrumentos** (decididos el 09/12/2026, con presupuesto ajustado; el inventario de todo el material de Joseba, en
  `CLAUDE.local.md`):
  - analizador lógico USB de 24 MHz y 8 canales (Sigrok/PulseView): verifica los pulsos del generador. Necesita el PC: su USB es el canal de datos, y ningún ESP32 puede leerlo;
  - **ADALM2000** (Analog Devices), para el banco: USB, sin pantalla, se maneja desde el PC con Scopy (Linux: AppImage y Flatpak) y se automatiza con libm2k (Python). Según el manual de ADI: osciloscopio de 2 canales diferenciales de 12 bits a 100 MS/s con ±25 V; generador de 2 canales de 12 bits a 150 MS/s con ±5 V; 16 E/S digitales a 100 MS/s; fuentes de ±5 V con 50 mA; analizador de redes (Bode) y de espectro. ADI no da el ancho de banda (RS lo anuncia de 25 MHz). Precio: 298,80 € con IVA (246,94 € + IVA) y envío gratis en Farnell España, en el mismo pedido que las piezas del adaptador (10/12/2026; 321,52 € en total). **Llegó el 17/12/2026; sin probar aún.** **Scopy 2.2.1 instalado el 11/12/2026** (AppImage oficial en `~/Apps/Scopy/`, en el menú; los permisos del USB los dan las reglas de `libiio0`, de Debian). Arranca en Debian 13; con el aparato, sin probar. Sin comprobar: libm2k en Debian 13, el uso con tablet o móvil por OTG (Scopy tiene versión para Android) y las rampas lentas del generador;
  - **OWON HDS242**, de mano, para fuera: batería, 2 canales, 40 MHz, multímetro de 20.000 cuentas. Se compra cuando se instale el riego; hasta entonces todo se hace en el despacho-lab;
  - dos **fuentes Kiprim** programables (**DC310S** y **DC605S**), con KiBarra; un multímetro **SZ02**, y un comprobador de
    componentes **LCR-MF9** («cutre, pero cojonudo»: capacidad y ESR, resistencias, diodos y transistores).

  El ADALM2000 sustituye al Hantek 6022BE y al generador analógico que se iba a construir: cuesta unos 60 € más que 6022BE + OWON DGE2035, pero trae el Bode hecho y soporte oficial en Linux. Límites aceptados: sin mandos ni pantalla (hace falta el PC), ±5 V de salida, cables sueltos sin BNC (el adaptador oficial, unos 65–75 €, solo cuando haga falta), entradas de ±25 V (los 24 VAC de las electroválvulas no caben) y flancos de pocos ns, que se acotan en vez de medirse. El generador **no** hace de osciloscopio ni de analizador lógico; como mucho, contador y frecuencímetro en GPIO35.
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
