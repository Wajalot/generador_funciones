# Generador de funciones

Generador de señales de banco (ESP32 en una placa con pantalla táctil + GUI de escritorio) para probar circuitos mediante el método estímulo-respuesta: se inyecta una señal conocida a la entrada de un circuito y se compara con la salida.

## Objetivo

Herramienta propia para validar y depurar circuitos de otros proyectos personales:

- Nodos de humedad solares
- Caudalímetros de riego (YF-S201, FS400A)
- Experimentos de física y química

## Entorno

Desarrollo y uso en Debian Trixie, conexión por USB al ESP32. Sin Proxmox ni Raspberry Pi.

## Alcance

**Fase 1 (actual)**
- Generador de pulsos en la CYD (ESP32-2432S028: ESP32 clásico con pantalla táctil de 2,8"): frecuencia (0,1 Hz–40 kHz, con decimales) y ciclo de trabajo programables por puerto serie. Portátil con una power bank; la interfaz en pantalla, más adelante.
- GUI en Python + Qt (estilo [KiBarra](https://github.com/Wajalot/lab_Kiprim)), con perfiles guardables (ej. "caudal 5 L/min", "fuga 2 L/min").
- Constantes de sensores: YF-S201 ≈ 7,5 Hz por L/min; FS400A según hoja de datos.

**Después**
- El instrumento completo: salidas analógicas CH1 y CH2 con AD9833, salidas lógicas, entradas y panel. Borrador en `docs/especificacion.md`, y lista de materiales por fases en `docs/lista_de_materiales.md`.

## Instrumentos de banco

- Analizador lógico USB, 24 MHz / 8 canales, usado con Sigrok/PulseView.
- Osciloscopio Hantek 6022BE para el banco: USB, 2 canales, 20 MHz; con sigrok y OpenHantek6022.
- Osciloscopio de mano OWON HDS242 para fuera: batería, 2 canales, 40 MHz y multímetro.
- Fuente Kiprim programable, con [KiBarra](https://github.com/Wajalot/lab_Kiprim).

## Reglas de banco

- Masas del generador, circuito e instrumentos siempre unidas.
- Resistencia de 330 Ω a 1 kΩ en serie en sondas hacia cables largos.
- Nunca conectar el analizador lógico a los 24 VAC de las electroválvulas.
- La pinza de masa del 6022BE va a tierra a través del PC: nunca a un punto que no pueda ir a tierra. Para lo flotante, el HDS242 con batería.
- Los pulsos del generador no deben superar 5 V.

## Estructura del repo

```
firmware/   Código del ESP32-S3
gui/        Aplicación de escritorio Python + Qt
docs/       Notas de banco, cableado, hojas de datos relevantes
```

## Fuera de alcance (por ahora)

Diseño de PCB de los nodos de humedad y filtrado de ruido del cargador solar.
