# Lista de materiales del generador — borrador

**Estado:** borrador del 09/12/2026, sacado de `docs/especificacion.md`. Hay que leerlo con tres avisos:
- **Las piezas son candidatas.** Se confirman al dibujar el esquema de cada módulo.
- **Los precios son orientativos**, de memoria y sin comprobar. Se comprueban en vivo, con IVA y envío, al comprar cada fase.
- **Se compra por fases**, cada una cuando toca. Nada de comprarlo todo de golpe.

## Lo que ya hay

- ESP32 DevKit (el motor) y la CYD (el panel).
- Analizador lógico de 24 MHz, fuente Kiprim programable (con KiBarra) y, en camino, el Hantek 6022BE y el OWON HDS242.
- KiCad 9 en el PC, para la PCB.

## 1. Verificar los pulsos de la CYD

No hay que comprar nada:
- instalar `sigrok-cli` (`sudo apt install sigrok-cli`);
- comprobar que hay un cable JST de 1,25 mm y 4 pines para el conector CN1.

## 2. Motor y panel

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| Cable motor–panel (GND, 5 V, TX, RX) | JST de 1,25 mm y 4 pines | 1 | 0–2 |
| Encoder con pulsador | EC11 | 1 (+1) | 1–3 |
| ON/OFF de CH1, CH2 y salidas lógicas | Pulsador de panel con LED | 3 | 3–6 |
| Expansor I2C (relés, niveles, LEDs) | MCP23017 (DIP-28) | 1 | 1–3 |
| **Subtotal** | | | **5–14** |

## 3. Salidas lógicas A, B y SYNC

Es lo que antes vas a usar: pulsos de caudalímetro con los niveles reales de cada placa.

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| Traductor de niveles para A y B, alimentado a la tensión elegida | 74LVC2T45 | 1 (+1) | 1–2 |
| Niveles de 1,8, 2,5 y 3,3 V | Regulador LDO ajustable con resistencias conmutadas por MOSFET | 1 | 1–3 |
| Nivel de 5 V | Del raíl de 5 V, por un MOSFET P | 1 | 0,5 |
| Colector abierto hasta 30 V y 100 mA | MOSFET N de 50–60 V (BSS138, o 2N7000 en TO-92) y TVS de 33 V | 2 | 1–2 |
| Buffer de SYNC | 74LVC1G125 | 1 | 0,5–1 |
| Protecciones | Resistencias en serie, fusibles rearmables de ~100 mA y diodos de enclavamiento | 3 salidas | 2–4 |
| Conectores | BNC hembra de panel para SYNC; bornas o BNC para A y B | 3 | 3–6 |
| Adaptadores SMD a DIP, para el prototipo | SOT-23-6, VSSOP-8 | varios | 2–3 |
| **Subtotal** | | | **11–22** |

## 4. Entradas CONTADOR y DISPARO

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| Comparador rápido con histéresis (hasta 10 MHz) | TLV3501 | 2 | 5–8 |
| Umbral ajustable de 0 a 5 V (y, más adelante, offset de CH1 y CH2) | DAC cuádruple de 12 bits MCP4728 | 1 | 2–3 |
| Entrada de 1 MΩ compensada y protegida hasta ±30 V | Divisor, condensadores de compensación, diodos de enclavamiento y TVS | 2 | 3–5 |
| Conectores | BNC hembra de panel | 2 | 2–4 |
| **Subtotal** | | | **12–20** |

## 5. Salidas analógicas CH1 y CH2

Es la parte grande. Se diseña con el osciloscopio delante y se compra después de dibujar el esquema.

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| DDS | Módulo AD9833, con oscilador de 25 MHz | 2 (+1) | 10–20 |
| Filtro de reconstrucción (paso bajo de 7.º orden, unos 5 MHz) | Bobinas y condensadores NP0 | 2 | 4–8 |
| Selector de fuente: DDS, pulso o arbitraria | Interruptor analógico 74HC4053 | 1 | 1 |
| Amplitud fina | DAC multiplicador doble de 12 bits AD5415, con su operacional | 1 | 10–15 |
| Offset y continua (las rampas que simulan sensores) | Dos canales del MCP4728 y un operacional de precisión | — | 1–3 |
| Atenuador de 0/−20/−40 dB y salida ON/OFF | Relés de láminas de 5 V, ULN2803 y resistencias del 0,1 % | 6 relés | 10–18 |
| Cadena de señal (ganancia, filtro activo) | Operacional rápido doble, por ejemplo AD8066 | 2 | 6–12 |
| Amplificador de salida: ±10 V en alta impedancia, 100 mA, al menos 100 V/µs | LM7171, o un operacional rápido con un BUF634A dentro del lazo | 2 | 12–25 |
| Salida | Resistencia de 50 Ω y 2–3 W, y diodos de enclavamiento rápidos | 2 | 2–4 |
| Conectores | BNC hembra de panel | 2 | 2–4 |
| **Subtotal** | | | **58–110** |

**Los dos canales tienen que compartir reloj.** Cada módulo AD9833 trae su oscilador. Para que CH1 y CH2 sean coherentes (desfase fijo, Lissajous), en el prototipo se quita el oscilador de un módulo y los dos se alimentan del mismo. En la PCB final, chips sueltos y un solo oscilador.

**La velocidad del amplificador sale de la cuenta.** Un seno de 20 Vpp a 1 MHz necesita 2π · 1 MHz · 10 V ≈ 63 V/µs. Con margen, al menos 100 V/µs.

## 6. Alimentación

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| Entrada | Conector USB-C hembra con resistencias CC de 5,1 kΩ | 1 | 1–3 |
| ±15 V para el analógico | Convertidor de 5 V a unos ±17 V (unos 6 W) y post-regulación lineal a ±15 V con LM317 y LM337 | 1 | 12–25 |
| 3,3 V limpio para los DAC y los comparadores | LDO de bajo ruido | 1 | 1–2 |
| **Subtotal** | | | **14–30** |

Con la ventana de ±5 V (decisión 1) bastan unos ±9 V y amplificadores más modestos. Se ahorran unos 10–20 € y bastante calor.

## 7. Construcción final

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| PCB | Diseño en KiCad, fabricación en JLCPCB o similar: 5 placas, 4 capas en lo analógico | 1 tanda | 20–40 |
| Caja | Impresa en 3D o metálica (decisión 5) | 1 | 5–30 |
| Varios | Botón del encoder, separadores, tornillería, coaxial fino (RG316) para los BNC | — | 5–10 |
| **Subtotal** | | | **30–80** |

## 8. Material de prototipo

Perforada, tiras de pines, cable, condensadores de desacoplo (100 nF, 10 µF) y resistencias: unos **5–15 €**, según lo que haya en el cajón.

## Opcionales, según las decisiones abiertas

| Qué | Pieza candidata | € orient. | Nota |
|---|---|---|---|
| Batería interna (decisión 2) | Dos 18650 y un módulo de carga y elevación (IP5306 o similar) | 10–20 | Con una power bank externa: 0 € |
| Aislamiento USB del PC (decisión 3) | Aislador ADuM3160 | 10–15 | Va a 12 Mbit/s: vale para el generador, no para el 6022BE. Se puede añadir después como accesorio |
| Arbitraria de audio (decisión 4) | DAC I2S PCM5102A en módulo | 4–8 | El selector de fuente ya le deja sitio |

## Total orientativo

| Fase | € orient. |
|---|---|
| 1. Verificar los pulsos | 0 |
| 2. Motor y panel | 5–14 |
| 3. Salidas lógicas | 11–22 |
| 4. Entradas | 12–20 |
| 5. Salidas analógicas | 58–110 |
| 6. Alimentación | 14–30 |
| 7. Construcción final | 30–80 |
| 8. Material de prototipo | 5–15 |
| **Total, sin opcionales** | **unos 135–290** |

El centro de la horquilla ronda los 200 €, por encima de los 100–200 € que estimaba la especificación. Casi todo se va en lo analógico y en la construcción final. Las fases 2 a 4, que son las siguientes, suman unos 30–55 €.
