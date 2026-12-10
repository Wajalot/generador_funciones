# Generador de funciones

Generador de pulsos de banco (ESP32 clásico en una placa ideaspark con pantalla de 1,14", manejable por USB y por WiFi desde una app: GUI de escritorio y app del móvil) para probar circuitos mediante el método estímulo-respuesta: se inyecta una señal conocida a la entrada de un circuito y se compara con la salida. La parte analógica (seno, barridos, Bode) y el osciloscopio de banco los pone un ADALM2000 comprado, no construido.

## Objetivo

Herramienta propia para validar y depurar circuitos de otros proyectos personales:

- Nodos de humedad solares
- Caudalímetros de riego (YF-S201, FS400A)
- Experimentos de física y química

## Entorno

Desarrollo en Debian Trixie. El generador se maneja por USB y por WiFi en la red local (con su propia red de respaldo), desde una app, como [KiBarra](https://github.com/Wajalot/lab_Kiprim): la GUI Qt en el PC y una app en el móvil. MQTT con el broker del laboratorio queda aparcado para más adelante. Sin red, todo sigue funcionando por USB.

## Alcance

Decidido el 09/12/2026. Detalle y motivos en `docs/especificacion.md`; materiales en `docs/lista_de_materiales.md`. Para qué sirve y cómo se usa, con ejemplos, en lenguaje llano: `docs/guia_de_uso.md`.

**Hecho**
- Firmware del generador de pulsos para ESP32 clásico: frecuencia (0,1 Hz–40 kHz, con decimales) y ciclo de trabajo programables por puerto serie. Flasheado en la ideaspark y verificado con el analizador lógico el 09/12/2026: de 0,75 Hz a 40 kHz, con la frecuencia dentro de unas 50 partes por millón y el duty exacto.
- Ráfagas de N pulsos exactos (`BURST`), verificadas con el analizador el 09/12/2026: de 1 a 1.000.000 de pulsos y de 7,5 Hz a 40 kHz, ni uno de más ni de menos.
- Contador de pulsos y frecuencímetro en GPIO35 (`COUNT`), verificado en la placa el 10/12/2026 con un cable de GPIO22 a GPIO35: de 0,75 Hz a 40 kHz, a menos de 4 ppm del generador, y cuenta exactas las ráfagas de hasta un millón de pulsos.
- Pantalla de estado (10/12/2026): arriba, lo que sale, sobre verde si está en marcha y rojo si está parado; en medio, lo que lee el contador; abajo, la IP.
- WiFi en el generador (09–10/12/2026): el mismo protocolo que por USB, por TCP en el puerto 5025, en la red del laboratorio con IP fija (10.50.0.11), y su propia red de respaldo si no la encuentra. Verificado en la placa: las ráfagas siguen exactas con la radio encendida y con tráfico TCP.
- App del móvil **iBGenP** (iBarra Generador de Pulsos), en `android/` (10/12/2026): Kotlin + Jetpack Compose, con el aspecto de iBDoe. Hace control y estado en vivo, ráfagas, perfiles (los del YF-S201 de serie) y una calculadora de caudalímetro. Probada en el emulador contra la placa de verdad; falta probarla en el móvil. Detalle en `android/README.md`.

**Se construye**
- El generador en la placa ideaspark (ESP32 clásico, pantalla de 1,14", pines Dupont).
- Cuadratura (A/B), cuando un uso la pida.
- Adaptador de salida y entrada: niveles de 3,3 y 5 V, colector abierto hasta 24 V y entrada protegida.
- GUI en Python + Qt (estilo [KiBarra](https://github.com/Wajalot/lab_Kiprim)), con perfiles guardables (ej. "caudal 5 L/min", "fuga 2 L/min"), que maneje el generador, el ADALM2000 y la Kiprim.

**Se compra**
- Un ADALM2000 (Analog Devices): generador de 2 canales, osciloscopio de 2 canales de 12 bits, analizador lógico de 16 canales y Bode, desde el PC con Scopy y libm2k. Aún no comprado.

**Aparcado**
- MQTT con el broker del laboratorio (para la GUI, los scripts y el histórico en InfluxDB/Grafana): Joseba no lo ve claro todavía.

**Descartado**
- Construir el instrumento completo (arquitectura de motor y panel, AD9833, ±15 V, PCB y caja propia). El diseño está en el commit `4713a06`.
- La CYD (ESP32-2432S028) con interfaz táctil: conectores JST de 1,25 mm y pocos pines libres. Sus notas están en el commit `3670e1d`.

## Instrumentos de banco

- Analizador lógico USB, 24 MHz / 8 canales, usado con Sigrok/PulseView desde el PC: verifica los pulsos del generador.
- ADALM2000 para el banco, por comprar: USB, sin pantalla, con Scopy y libm2k.
- Osciloscopio de mano OWON HDS242 para fuera: batería, 2 canales, 40 MHz y multímetro. Se compra cuando se instale el riego.
- Fuente Kiprim programable, con [KiBarra](https://github.com/Wajalot/lab_Kiprim), y multímetro SZ02.

## Reglas de banco

- Masas del generador, circuito e instrumentos siempre unidas.
- Resistencia de 330 Ω a 1 kΩ en serie en sondas hacia cables largos.
- Nunca conectar el analizador lógico ni el ADALM2000 a los 24 VAC de las electroválvulas (el ADALM2000 llega a ±25 V). Para lo flotante, el HDS242 con batería.
- Con el ADALM2000 apagado, sus entradas digitales bajan las señales a unos 0,6 V: desconectarlo del circuito o dejarlo encendido.
- Las salidas del generador no deben superar 5 V; el colector abierto no saca tensión propia, la pone el circuito (hasta 24 V).

## Estructura del repo

```
firmware/   Código del generador (ESP32 clásico en la ideaspark, PlatformIO)
gui/        Aplicación de escritorio Python + Qt (por empezar)
tools/      Scripts de verificación con el analizador (sigrok)
docs/       Especificación, guía de uso, lista de materiales y referencias
```

## Fuera de alcance (por ahora)

Diseño de PCB de los nodos de humedad y filtrado de ruido del cargador solar.
