# Especificación del banco: la CYD como generador de pulsos, y un ADALM2000

**Estado:** reescrita el 09/12/2026 con el alcance que decidió Joseba ese día; pendiente de su revisión. Las cifras marcadas como *objetivo* son metas de diseño que hay que medir; no son promesas. El diseño anterior (instrumento completo propio, con etapa analógica) está en el commit `4713a06`.

## 1. Qué es y por qué cambió

El proyecto queda así:
- **Se construye** un generador de pulsos portátil en la CYD, con un adaptador de salida y entrada, un contador de pulsos y un programa de PC que maneja el banco.
- **Se compra** la parte analógica (seno, barridos, Bode) y el osciloscopio de banco: un **ADALM2000** de Analog Devices, USB y sin pantalla, que se maneja desde el PC.

**Por qué se compra y no se construye** (decisión de Joseba, 09/12/2026):
- Construirla pedía una etapa analógica (AD9833, ±15 V), una PCB y una caja, sin impresora 3D para el acabado. La lista de materiales salía en unos 135–290 €.
- El ADALM2000 trae en la misma caja un generador de 2 canales y un osciloscopio de 2 canales de 12 bits, y el estímulo-respuesta (Bode) ya hecho, con soporte oficial en Linux (Scopy y la librería libm2k).
- **No sale más barato:** cuesta unos 60 € más que comprar por separado un Hantek 6022BE y un OWON DGE2035, que era la otra opción. Lo que se ahorra es el diseño analógico, y se gana el acabado de un aparato comprado.

**Criterios:**
- **Seguro por defecto.** Al encender, la salida está parada (el firmware ya lo hace), y los perfiles llevan límites de tensión.
- **Medido, no supuesto.** Cada especificación tiene su forma de verificarla (sección 5).
- **El protocolo de texto no depende del transporte.** Lo manejan igual el PC, la pantalla táctil y, más adelante, MQTT.

## 2. Qué hace cada aparato

| Aparato | Hace | No hace |
|---|---|---|
| **CYD + adaptador** (se construye) | Pulsos de 0,1 Hz a 40 kHz con niveles de 3,3 y 5 V y colector abierto hasta 24 V; ráfagas; cuadratura; contador y frecuencímetro; portátil con una power bank | Nada analógico |
| **ADALM2000** (se compra) | Generador de 2 canales (±5 V); osciloscopio de 2 canales diferenciales (12 bits, ±25 V); analizador lógico de 16 canales; fuentes de ±5 V con 50 mA; Bode y espectro con Scopy. Todo desde el PC | Funcionar sin PC; BNC (cables sueltos; el adaptador oficial va aparte); más de ±5 V de salida; medir los 24 VAC de las electroválvulas |
| **Analizador lógico de 24 MHz** (ya hay) | Verificar los pulsos de la CYD (`tools/verify_signal.py`) y servir de segundo montaje | Más de 5 V |
| **OWON HDS242** (de mano; se compra cuando se instale el riego) | Medir fuera, con batería y sin tierra; los 24 VAC; osciloscopio sin PC | — |
| **Kiprim** (ya hay) | Alimentación programable para el circuito y para los pull-up del colector abierto | |
| **SZ02** (ya hay) | Multímetro: resistencia, continuidad y corriente | |

**Cifras del ADALM2000** (manual de referencia de ADI): osciloscopio de 12 bits a 100 MS/s con entradas de ±25 V (±50 V en diferencial); generador de 12 bits a 150 MS/s con ±5 V de amplitud y ±5 V de offset, y 400 V/µs de velocidad de subida; 16 entradas y salidas digitales de 3,3 V (entradas tolerantes a 5 V) a 100 MS/s y dos líneas de disparo; fuentes de 0,5 a 5 V y de −0,5 a −5 V, hasta 50 mA. **ADI no da** el ancho de banda analógico (RS lo anuncia de 25 MHz), ni la impedancia ni la corriente de salida del generador.

## 3. Usos que tiene que cubrir

| Uso | Con qué |
|---|---|
| Caudalímetros de riego (YF-S201, FS400A) | CYD: pulsos de 0,1 Hz a unos cientos de Hz, exactos; ráfagas de N pulsos («un litro exacto» son unos 450 pulsos en un YF-S201); perfiles en L/min |
| Nodos de humedad | ADALM2000: tensión continua programable y rampas lentas, para simular un sensor analógico que se seca. *Por comprobar con el aparato: rampas de minutos* |
| Electrónica general (filtros, amplificadores, Schmitt, lógica) | ADALM2000: seno, cuadrada y triángulo, barridos y Bode. La CYD, para la lógica |
| Estímulo-respuesta automático | ADALM2000, con Scopy a mano o con libm2k desde la GUI del PC |
| Sistemas de 12/24 V (coche, moto, automatización) | CYD con el adaptador: colector abierto hasta 24 V y entrada del contador protegida |
| Motores y encoders | CYD: dos señales en cuadratura (A/B a 90°) por IO22 e IO27 |
| Experimentos de física y química | ADALM2000: seno de audio, dos canales con desfase (Lissajous), barridos; la conductividad se mide con alterna de menos de 1 V |
| Medir fuera (jardín), de vez en cuando | ADALM2000 con la tablet o el móvil por OTG (Scopy tiene versión para Android; **sin probar**) para señales de baja tensión. Los 24 VAC, con el HDS242 |

## 4. Qué se construye

### 4.1 Pulsos (CYD, IO22 e IO27)

| Parámetro | Objetivo | Nota |
|---|---|---|
| Frecuencia | 0,1 Hz – 40 kHz (ya funciona) | LEDC con divisor fraccionario (`lib/LedcPlanner`); las respuestas dan el valor real tras el redondeo. Llegar a ~1 MHz es posible, con menos resolución de duty (unos 6 bits: 80 MHz / 1 MHz = 80 cuentas). Solo si un uso lo pide |
| Duty | 0–100 % | `STATUS` da el valor real tras la cuantización |
| Resolución temporal | 12,5 ns | Es el reloj de 80 MHz del ESP32 |
| Ráfagas | N pulsos exactos, con N hasta 10⁶ (*objetivo*) | Hay que demostrar que no sobra ni un pulso, sobre todo a 40 kHz. Cómo: contar con PCNT y parar el LEDC, o con RMT (decisión abierta) |
| Cuadratura | IO22 e IO27 con desfase ajustable (90° para encoders) | Dos canales del mismo temporizador con `hpoint`. *Por verificar* |
| Sincronismo | Pulso al inicio de cada ráfaga, por IO27 | Alternativa a la cuadratura: IO27 hace una cosa u otra. El ADALM2000 tiene dos líneas de disparo digital de 3,3 V |
| Niveles | 3,3 V directo; 5 V y colector abierto, por el adaptador | |

**Órdenes nuevas del protocolo** (`BURST`, desfase, medidas del contador, `*IDN?` para que el PC identifique la placa): se definen al implementarlas. `lib/SerialProtocol` sigue sin saber nada del hardware ni del transporte.

### 4.2 Contador (CYD, IO35)

IO35 es solo entrada y tiene el conector P3. Mide frecuencia, periodo, duty y totaliza (los litros de un caudalímetro real).
- **Objetivo:** de 0,1 Hz a 1 MHz, a medir con el ADALM2000 como referencia.
- **Cómo:** PCNT para contar, y captura de flancos para el periodo.
- **Protección:** va por el adaptador (4.3). El pin del ESP32 no tolera más de 3,3 V.

### 4.3 Adaptador de salida y entrada (hardware)

Una placa pequeña en una caja de plástico comprada, unida a la CYD con un cable de 1,25 mm y 4 pines.

| Parte | Objetivo | Cómo (orientativo) |
|---|---|---|
| Salidas lógicas | 3,3 o 5 V, a elegir con un puente | Traductor de niveles 74LVC2T45 alimentado a 5 V |
| Colector abierto | Hasta 24 V y 100 mA, sin sacar tensión propia: el pull-up lo pone el circuito o la Kiprim | MOSFET N de 50–60 V (BSS138 o 2N7000) y TVS de 33 V |
| Protección de salidas | Cortocircuito permanente y tensión externa de hasta ±12 V (*objetivo*) | Resistencia en serie, fusible rearmable y diodos de enclavamiento |
| Entrada del contador | Lógica de 3,3–5 V y señales de 12–24 V, protegida hasta ±30 V (*objetivo*) | Dos rangos con puente: directo con resistencia y diodos, y con divisor. Decisión abierta |
| Conectores | Bornas o pines para la protoboard | BNC no hace falta por ahora |

### 4.4 Interfaz táctil (CYD)

- **Pantallas:** principal (frecuencia, duty y parada/arranque con números grandes), perfiles, ráfagas y contador.
- **Perfiles de caudalímetro:** eliges el sensor y los L/min, y el aparato calcula los Hz (YF-S201 ≈ 7,5 Hz por L/min; FS400A según su hoja de datos).
- **Perfiles guardados** en la flash o en la microSD.
- **La pantalla es un cliente más del mismo motor:** si se cuelga, la salida no se entera, y el puerto serie sigue funcionando.
- **Biblioteca gráfica:** por decidir.

### 4.5 GUI y scripts en el PC (Python + Qt, estilo KiBarra)

- **CYD** por el puerto serie.
- **ADALM2000** por libm2k: generador, osciloscopio y Bode. *Por comprobar:* cómo se instala en Debian 13.
- **Kiprim:** lo que ya hay en KiBarra. Se mira cuando toque, sin tocar el otro repo.
- **Perfiles guardables** («caudal 5 L/min», «fuga 2 L/min») y scripts de estímulo-respuesta: aplicar un perfil y capturar la respuesta.
- **Control remoto por WiFi y MQTT**, más adelante, con el mismo protocolo.

## 5. Cómo se verifica

| Qué | Con qué | Cómo |
|---|---|---|
| Frecuencia y duty de los pulsos | Analizador lógico de 24 MHz | `tools/verify_signal.py` (hace falta el cable de 1,25 mm) |
| Exactitud de la frecuencia | Analizador lógico | La da el cristal del ESP32, no el planificador: medir cuántas partes por millón se desvía |
| Niveles del adaptador (3,3 V, 5 V, colector abierto) | ADALM2000 y el SZ02 en continua | Medir cada nivel. Con 24 V el ADALM2000 se queda sin margen (±25 V): ahí, el HDS242 o un divisor |
| Flancos | ADALM2000 | Se acotan, no se miden: un flanco de pocos ns no cabe en el ancho de banda de un aparato de 25 MHz |
| Ráfagas exactas | Analizador lógico, o las entradas digitales del ADALM2000 | Miles de ráfagas de N pulsos y contar: ni uno de más |
| Cuadratura | Analizador lógico | Medir el desfase entre IO22 e IO27 |
| Contador | Lazo cerrado: IO22 a IO35 con un puente en el P3, y el ADALM2000 de referencia | Comparar |
| Protecciones | Cortocircuito y tensión externa provocados | Con la Kiprim limitada en corriente; la salida debe seguir funcionando después |

**Por confirmar con el aparato, cuando llegue:**
- el ancho de banda real y el rango del analizador de redes: ADI da dos cifras, 10 y 30 MHz;
- las rampas lentas de minutos en el generador;
- libm2k en Debian 13;
- el uso con la tablet o el móvil por OTG.

## 6. Fuera de alcance

- **La etapa analógica propia**, la fuente de ±15 V, la PCB y la caja del generador: se compra el ADALM2000.
- **Funciones de osciloscopio en la CYD:** el contador de pulsos sí, el osciloscopio no.
- **RF**, **potencia** (para altavoces, un amplificador externo), **alta tensión** (más de 30 V) y **aislamiento de red**.
- **PCB de los nodos de humedad** y **filtrado de ruido del cargador solar.**

## 7. Decisiones abiertas

1. **De dónde sale el 5 V del adaptador.** Del pin VIN del conector P1 de la CYD (*por comprobar*) o de una fuente aparte.
2. **Entrada del contador:** dos rangos con puente, o un comparador con umbral fijo.
3. **Biblioteca gráfica de la CYD:** LVGL, TFT_eSPI o LovyanGFX.
4. **Ráfagas:** PCNT con parada del LEDC, o RMT.
5. **Tope de frecuencia:** subir de 40 kHz solo si un uso lo pide.
6. **Caja del adaptador:** el modelo, cuando se dibuje el esquema.
7. **Adaptador BNC del ADALM2000** (el oficial, unos 65–75 €): cuando haga falta. Se nota en señales de varios MHz, en puntos delicados y al usar sondas.

**Coste orientativo:** unos 311–332 € ahora (ADALM2000, cable y adaptador), y 136 € más por el HDS242 cuando se instale el riego. El detalle está en `docs/lista_de_materiales.md`.
