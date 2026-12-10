# iBGenP (iBarra Generador de Pulsos)

App Android nativa (Kotlin + Jetpack Compose) para manejar el generador desde el móvil, por WiFi: habla con la placa por TCP, en el puerto 5025, con el mismo protocolo de texto que el USB (`firmware/README.md`). Como [KiBarra](https://github.com/Wajalot/lab_Kiprim), es para uso personal: no va a la Play Store y se instala con el APK de debug.

## Pantallas

- **Control:**
  - arriba, lo que sale por GPIO22, como en la pantalla de la placa: sobre verde si está en marcha (también durante una ráfaga) y sobre rojo si está parada. Enseña la frecuencia en grande y el ciclo de trabajo o, durante una ráfaga, su avance («Ráfaga 215 de 450»);
  - debajo, lo que mide el contador en GPIO35: frecuencia, ciclo de trabajo, total de pulsos y el botón para poner el total a cero;
  - los mandos: frecuencia, ciclo de trabajo, Marcha, Paro y una ráfaga de N pulsos, con lo que va a durar.
- **Perfiles:**
  - compartidos con el PC a través de la placa (como se cuenta en `gui/README.md`); copia en el móvil;
  - continuos o de ráfaga. «Arrancar» detiene la salida y la vuelve a poner en marcha con el perfil;
  - vienen de serie los del YF-S201: 1, 10 y 30 L/min, y 1 litro (450 pulsos a 10 L/min). También una prueba a 1 kHz;
  - al crear uno, una calculadora de caudalímetro pasa de L/min a Hz y de litros a pulsos con el factor K del sensor. K vale 7,5 Hz por L/min en el YF-S201, según su hoja de datos; se puede cambiar por el calibrado.
- **Conexión:** dónde buscar el generador. Puede ser la red del laboratorio (10.50.0.11, también desde fuera con la VPN), la red propia del generador (`generador-4238`, 192.168.4.1) u otra IP.

Los números salen como en la placa: coma decimal, punto de miles y seis cifras significativas. Al escribirlos, valen la coma y el punto.

## Compilar e instalar

Misma cadena que KiBarra, que ya compilaba en este PC: Gradle 8.14 (el wrapper), AGP 8.13.2, Kotlin 2.1.0 y Compose BOM 2024.12.01. Gradle usa el JDK 21 que fija `~/.gradle/gradle.properties` (el del sistema es el 25).

```bash
cd android
./gradlew testDebugUnitTest      # tests en el PC, sin móvil
./gradlew assembleDebug          # APK en app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

`local.properties` (con la ruta del SDK, `~/Android/Sdk`) no va a git: lo crea Android Studio, o a mano con `sdk.dir=/home/<usuario>/Android/Sdk`.

Desde que se instaló el `cmdline-tools` 24.0 (10/12/2026), Gradle avisa de «SDK XML versions up to 3 but an SDK XML file of version 4». Es solo un aviso, porque el AGP 8.13.2 es anterior a esas herramientas; no afecta al APK.

### Probarla sin el móvil

Hay un móvil virtual, `ibgenp` (Android 16, API 36, imagen AOSP x86_64), que llega a 10.50.0.11 a través del PC:

```bash
~/Android/Sdk/emulator/emulator -avd ibgenp &      # con ventana
adb -s emulator-5554 install -r app/build/outputs/apk/debug/app-debug.apk
```

Sin ventana: `-no-window -no-audio -gpu swiftshader_indirect`, y capturas con `adb exec-out screencap -p > captura.png`. Sin GPU, el emulador va justo: el volcado de accesibilidad (`uiautomator dump`) lo deja lento un rato, y en esos ratos hubo consultas que pasaron de los 2 s de espera.

## Diseño

El aspecto es el de iBDoe (`AK550-APP`, `Ui.java`), para que las apps de Joseba se parezcan:
- los colores del logo «iB» sobre fondo noche: cian `#00A9FF`, magenta `#FF04E1` y noche `#0B1220`;
- tarjetas con un borde fino y títulos de sección en mayúsculas;
- números grandes en letra condensada: Noto Sans Display Condensed Bold, metida en la app (`res/font`, licencia OFL 1.1 en `fonts/OFL.txt`), porque no todos los móviles traen una. El realme de Joseba no la trae, y los números salían anchos y partidos en dos líneas. Si aun así no caben, `FitText` (`Widgets.kt`) los encoge para que quepan en una línea. Lo calcula en píxeles: desde Android 14, con la letra del sistema grande, el tamaño no crece en proporción;
- botón principal cian;
- barra de abajo con iconos de línea;
- el rótulo de cada campo va encima, no dentro: dentro, junto al botón «Cambiar», «Ciclo de trabajo (%)» se partía en dos líneas en el móvil de Joseba. Así, además, la pista («de 0 a 100») se ve siempre, y si no cabe, encoge.

La excepción es el bloque de la salida, en el verde y el rojo de la pantalla de la placa, que diseñó Joseba.

El icono es de la familia del de iBDoe: el emblema redondo con aro cian, el logo «iB» y, debajo, una placa magenta con un pulso en blanco (en iBDoe, la placa dice «AK»). Lo dibuja `icono/make_icon.py` a partir de `icono/logo-ib.png`, copiado de AK550-APP. Con `text` en vez de `pulse`, la placa dice «GenP».

```bash
python3 icono/make_icon.py icono/logo-ib.png app/src/main/res pulse
```

## Cómo funciona por dentro

- `Protocol.kt`, `Format.kt`, `FlowMeter.kt`, `Profiles.kt` y `Texts.kt` son Kotlin puro, sin Android, con tests en el PC (`app/src/test`). Esos ficheros recogen:
  - el protocolo;
  - los formatos, que son los mismos casos de prueba que `firmware/lib/StatusView`;
  - la calculadora del caudalímetro;
  - los perfiles y su almacenamiento en JSON;
  - todos los textos y las explicaciones de los errores.
- `LineClient.kt`: la conexión TCP, una orden y una respuesta cada vez. Cualquier fallo, también una respuesta que tarda más de 2 s, cierra la conexión: si no, una respuesta tardía se tomaría por la de la orden siguiente. Se prueba contra un generador falso en el PC.
- `GeneratorViewModel.kt`:
  - conecta y comprueba con `PING` que contesta el generador. El quinto cliente recibe `ERR FULL` y la app lo explica;
  - pregunta `STATUS` y `COUNT` dos veces por segundo;
  - si una consulta falla, reconecta en el acto sin borrar la pantalla. Solo si falla otra vez enseña «Sin conexión» y reintenta cada 3 s.

  Las órdenes se mandan en orden y se paran en el primer `ERR`, que se explica en palabras llanas. **Solo se conecta mientras la app está en pantalla:** el generador admite 4 clientes y un móvil en el bolsillo no debe ocupar uno.
- `NetworkPicker.kt`: en la red propia del generador, que no tiene Internet, Android sigue mandando el tráfico por los datos móviles. Por eso, cuando el generador está en la subred de una WiFi a la que está conectado el móvil, el socket se ata a esa WiFi. Para la VPN y el resto de casos, decide Android.
- `STATUS` trae `MODE` y `REQUESTED` desde el firmware del 10/12/2026: así se sabe si una ráfaga sigue durante su último pulso (`BURST` ya vale 0), y cuántos pulsos se pidieron. Con un firmware anterior, la app lo deduce de `RUNNING` y `BURST`, y se equivoca solo durante ese último pulso.

## Probado y sin probar

- **Probado el 10/12/2026 en el emulador, contra la placa de verdad (10.50.0.11):**
  - la conexión y el estado en vivo;
  - cambiar la frecuencia;
  - Marcha, con el contador leyendo 7,50003 Hz por el cable de GPIO22 a GPIO35;
  - el perfil «1 litro». Salieron 450 pulsos exactos: `PULSES=450`, y el contador subió justo 450;
  - la calculadora;
  - guardar perfiles;
  - una medida de un minuto sin cortes.
- **Probado el 10/12/2026 en el móvil de Joseba** (realme GT 7 Pro, Android 17), en la WiFi del laboratorio: conectada, con una ráfaga de 1.000.000 de pulsos a 40 kHz contando en directo y el contador a la par; la pantalla de la placa y el móvil iban sincronizados. El firmware con `MODE` y `REQUESTED` está flasheado y comprobado el mismo día: en una ráfaga de 2 pulsos a 0,5 Hz, `BURST` vale 0 durante el último pulso y `MODE` sigue en `BURST`.
- **La letra condensada y `FitText`:** probados en el emulador con la letra del sistema al 130 % y al 200 %, y en el móvil de Joseba: todo cabe en su línea.
- **Los rótulos encima de los campos:** probados en el emulador al 130 % y al 200 % (Control, editor de perfiles, «Otra dirección»). Joseba los vio bien en su móvil el mismo día.
- **Probado el 10/12/2026 dentro de la red propia del generador** (`generador-4238`, 192.168.4.1), en el móvil de Joseba con los datos móviles encendidos: conectó y lanzó una ráfaga de 554.200 pulsos, contados enteros. Es el caso para el que está el atado a la WiFi de `NetworkPicker`: sin él, Android debería mandar la conexión por los datos móviles, aunque eso no se ha probado (la app no tiene forma de desactivar el atado). Para entrar en esa red, `tools/wifi_qr.py` saca un QR en el PC.
- **Sin probar:** con la VPN.
- **Fuera de esta versión:** configurar la WiFi del generador desde la app (los `WIFI`), OTA y MQTT.
