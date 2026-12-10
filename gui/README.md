# iBGenP para el PC

La app de escritorio del generador (Python + Qt, con PySide6), para Linux. Hace lo mismo que la del móvil y, además,
habla por USB y actualiza el firmware por WiFi con una barra de progreso. Como [KiBarra](https://github.com/Wajalot/lab_Kiprim),
la ventana va sin marco del sistema, con su propia barra de título y el panel de perfiles plegable a la derecha; los
colores son los de iBGenP.

<p align="center">
  <img src="../docs/img/app-pc.png" alt="iBGenP en el PC durante una ráfaga a 4,5 kHz: la salida en verde, la entrada midiendo la misma frecuencia y los mandos" width="620">
</p>

## Qué tiene

- **Dónde está el generador:** la red del laboratorio (10.50.0.11, también con la VPN), la red propia del generador
  (`generador-4238`, 192.168.4.1), otra IP o el **USB** (elige el puerto; el de la ideaspark sale primero, como
  «CH340»). Sin red, todo funciona por USB.
- **Arriba, lo que sale por GPIO22,** como en la pantalla de la placa: verde en marcha (también durante una ráfaga),
  rojo parada, gris sin datos. A su lado, lo que mide el contador en GPIO35, con el botón para poner el total a cero.
- **Mandos:** frecuencia, ciclo de trabajo, Marcha, Paro y una ráfaga de N pulsos, con lo que va a durar. Valen la coma
  y el punto; Intro hace lo mismo que el botón.
- **Perfiles:** los de serie del YF-S201 y una prueba a 1 kHz, y los tuyos, en `~/.config/ibgenp/perfiles.json`, con el
  mismo formato que los del móvil. «Arrancar» detiene la salida y la vuelve a poner en marcha con el perfil. Al crear
  uno, una calculadora de caudalímetro pasa de L/min a Hz y de litros a pulsos (K = 7,5 Hz por L/min en el YF-S201,
  editable), y «Copiar lo que sale ahora» rellena la frecuencia y el ciclo con lo que da el generador.
- **Perfiles compartidos con el móvil:** a través de la placa, que los guarda. Se ponen al día al conectar (por WiFi o
  por USB) y cuando cambian; de cada perfil gana el cambio más reciente, y borrar uno lo borra en los dos. Sin conexión
  se pueden crear y borrar igual: se comparten al volver. Durante una ráfaga esperan a que acabe. Con la placa sin ese firmware, cada app tiene los suyos.
- **Actualizar el firmware por WiFi** (botón de abajo a la derecha): los mismos pasos que `tools/ota.py`, con su
  estado, una barra de progreso, los detalles de la compilación y un botón para cancelar. Ver más abajo.
- **Abajo:** por dónde va la conexión, el firmware que corre la placa y la señal de su WiFi. El nombre de la red no se
  enseña nunca.

Pregunta el estado dos veces por segundo. Si una pregunta falla (un corte de la WiFi), reconecta al momento y deja los
valores en pantalla; solo si vuelve a fallar dice «Sin conexión» y reintenta cada 3 s. Las órdenes van en orden y se
paran en el primer error, que se explica con palabras.

## Instalar

```bash
gui/empaqueta_deb.sh                              # crea gui/dist/ibgenp_<versión>_all.deb
sudo apt install ./gui/dist/ibgenp_0.1.0_all.deb  # e iBGenP sale en el menú
```

El paquete ocupa unos 400 KB: usa el PySide6 y el pyserial de Debian (`python3-pyside6.*` y `python3-serial`, que apt
instala si faltan) en vez de llevar dentro un entorno de Python, como KiBarra. Para el USB, el usuario tiene que estar
en el grupo `dialout`.

Desde el código, sin instalar:

```bash
python3 -m venv ~/.local/venvs/ibgenp
~/.local/venvs/ibgenp/bin/pip install PySide6 pyserial pytest
cd gui
~/.local/venvs/ibgenp/bin/python -m ibgenp        # la app
~/.local/venvs/ibgenp/bin/python -m pytest        # los tests, sin placa
```

Los tests pasan con el PySide6 de pip (6.12) y con el de Debian 13 (6.8).

## Actualizar el firmware por WiFi

1. **Compilar** (`pio run -e ideaspark` en la carpeta `firmware/`), o mandar lo último compilado.
2. **Mirar la placa:** que conteste, que conozca `VERSION`, que tenga clave de actualizaciones y que no haya una
   ráfaga en marcha (durante una, la placa no se actualiza).
3. **Mandar la imagen,** con el protocolo de ArduinoOTA: una invitación por UDP al puerto 3232 de la placa, el reto de
   la clave y la placa viene a por la imagen al PC, por TCP al puerto 3233. Si la subida se corta, se reintenta hasta
   tres veces.
4. **Esperar a que vuelva** con la imagen nueva (mismo `FW` y `BUILT` que lo compilado).
5. **Esperar a que la acepte** (`CHECK=OK`, unos 30 s con red). Si la nueva no consigue red en 2 minutos, la placa
   vuelve sola a la anterior, y la app lo dice.

Mientras tanto, la app suelta el generador (en el panel sale «En pausa») y lo vuelve a coger al acabar.

- **La clave** es `OTA_PASSWORD` de `~/.config/generador-funciones/wifi.env` (modo 600), la misma que usa
  `tools/ota.py`. No se enseña, no se apunta en los detalles y no viaja: solo va la respuesta MD5 al reto de la placa.
- **El protocolo está escrito aquí** (`ibgenp/ota.py`), sin usar `espota.py` de PlatformIO: así no hace falta tenerlo
  instalado para mandar una imagen, y espera 30 s por cada trozo en vez de 10, porque la WiFi hasta la placa pierde
  paquetes a rachas.
- **Compilar** necesita PlatformIO (`pio`) y la carpeta `firmware/` del repositorio; la app la encuentra sola si corre
  desde el repositorio, y si no, se elige una vez y se recuerda.

## Cómo está hecha

```
ibgenp/protocol.py        El protocolo de texto: órdenes y respuestas (STATUS, COUNT, VERSION, WIFI...)
ibgenp/formatting.py      Los números como en la placa: coma decimal, punto de miles, seis cifras
ibgenp/profiles.py        Perfiles, sus reglas, el JSON del móvil y la calculadora de caudalímetro
ibgenp/texts.py           Todo lo que dice la app, en castellano llano
ibgenp/link.py            La conexión: TCP (puerto 5025) y USB
ibgenp/controller.py      El hilo que pregunta el estado y manda las órdenes
ibgenp/ota.py             La actualización por WiFi
ibgenp/app.py, widgets.py, profiles_panel.py, ota_dialog.py, style.py    La ventana
tests/                    Los tests, con un generador falso (por TCP y por un puerto serie virtual) y una placa falsa para la OTA
empaqueta_deb.sh          El paquete .deb
```

Lo que no es la ventana es Python puro y se prueba sin Qt; las reglas y los casos de prueba son los de la app del
móvil, para que las dos digan lo mismo. La ventana también tiene tests: se dibuja fuera de la pantalla y se maneja
contra el generador falso.

- **El USB** se abre con DTR y RTS en alto, lo que hace pyserial por defecto, y no se tocan: bajarlos reinicia la placa
  por el circuito de reinicio del CH340 (`CLAUDE.md`). Se abre en exclusiva, para que otro programa no se quede con la
  mitad de las respuestas. Por el USB llegan también líneas que no son respuestas (el arranque de la placa, a otra
  velocidad, y los `ERR INIT ...`): cada respuesta se reconoce por cómo empieza.
- **La ventana sin marco** se mueve y se cambia de tamaño pidiéndoselo al compositor (`startSystemMove` y
  `startSystemResize`), que es lo que funciona en Wayland, y también en X11.
- **La letra de los números** es Noto Sans Display Condensed Bold, metida en la app como en la del móvil (licencia OFL
  1.1, `ibgenp/assets/OFL.txt`). El icono es el del móvil (`android/icono`).

## Estado

Probado contra la placa de verdad, por WiFi, el 10/12/2026, manejando la ventana como lo haría una persona: la
conexión, el estado, la versión y la señal de la WiFi; cambiar la frecuencia, Marcha y Paro; una ráfaga de 2.000
pulsos a 1 kHz, con su avance («Ráfaga 522 de 2.000») y la parada sola al acabar; una ráfaga al 100 % rechazada por la
placa y explicada; un perfil; y poner el total a cero. Con un cable de GPIO22 a GPIO35, el contador lee lo que sale:
1,00000 kHz con el 50,00 % y luego el 25,00 %, 7,50003 Hz, y una ráfaga de 450 pulsos a 75 Hz cuenta 450 exactos.

Joseba la probó el mismo día por USB y por WiFi, con la app del móvil abierta a la vez: el PC, la pantalla de la placa
y el móvil enseñan lo mismo. También actualizó el firmware desde la app instalada: compiló, mandó la imagen, y la placa
volvió con ella (`FW=4f395e5`, en la otra mitad de la flash) y la dio por buena (`CHECK=OK`).

Todo lo de esta app está probado ya en la placa.
