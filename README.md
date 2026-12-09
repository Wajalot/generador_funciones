# Generador de funciones

Generador de pulsos de banco (ESP32 clásico en una placa con pantalla táctil, la CYD, + GUI de escritorio) para probar circuitos mediante el método estímulo-respuesta: se inyecta una señal conocida a la entrada de un circuito y se compara con la salida. La parte analógica (seno, barridos, Bode) y el osciloscopio de banco los pone un ADALM2000 comprado, no construido.

## Objetivo

Herramienta propia para validar y depurar circuitos de otros proyectos personales:

- Nodos de humedad solares
- Caudalímetros de riego (YF-S201, FS400A)
- Experimentos de física y química

## Entorno

Desarrollo y uso en Debian Trixie, conexión por USB. Sin Proxmox ni Raspberry Pi.

## Alcance

Decidido el 09/12/2026. Detalle y motivos en `docs/especificacion.md`; materiales en `docs/lista_de_materiales.md`.

**Hecho**
- Generador de pulsos en la CYD (ESP32-2432S028: ESP32 clásico con pantalla táctil de 2,8"): frecuencia (0,1 Hz–40 kHz, con decimales) y ciclo de trabajo programables por puerto serie. Portátil con una power bank. Flasheado y respondiendo a `PING` y `STATUS`; los pulsos reales aún no están verificados con el analizador.

**Se construye**
- Interfaz táctil en la propia CYD, con perfiles de caudalímetro (YF-S201 ≈ 7,5 Hz por L/min; FS400A según hoja de datos).
- Ráfagas de N pulsos, cuadratura (A/B) y contador de pulsos y frecuencímetro en IO35.
- Adaptador de salida y entrada, en una caja comprada: niveles de 3,3 y 5 V, colector abierto hasta 24 V y entrada protegida.
- GUI en Python + Qt (estilo [KiBarra](https://github.com/Wajalot/lab_Kiprim)), con perfiles guardables (ej. "caudal 5 L/min", "fuga 2 L/min"), que maneje la CYD, el ADALM2000 y la Kiprim.

**Se compra**
- Un ADALM2000 (Analog Devices): generador de 2 canales, osciloscopio de 2 canales de 12 bits, analizador lógico de 16 canales y Bode, desde el PC con Scopy y libm2k. Aún no comprado.

**Descartado**
- Construir el instrumento completo (arquitectura de motor y panel, AD9833, ±15 V, PCB y caja propia). El diseño está en el commit `4713a06`.

## Instrumentos de banco

- Analizador lógico USB, 24 MHz / 8 canales, usado con Sigrok/PulseView: verifica los pulsos de la CYD.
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
firmware/   Código de la CYD (ESP32 clásico, PlatformIO)
gui/        Aplicación de escritorio Python + Qt (por empezar)
tools/      Scripts de verificación con el analizador (sigrok)
docs/       Especificación, lista de materiales y referencias
```

## Fuera de alcance (por ahora)

Diseño de PCB de los nodos de humedad y filtrado de ruido del cargador solar.
