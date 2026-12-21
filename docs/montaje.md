# Montaje del adaptador en la placa perforada

**Estado: descartada el 20/12/2026.** Llegó a tener todas las piezas soldadas y el GND tirado y comprobado
(18–19/12/2026), sin el +5V, el +3V3 ni las señales. El 21/12/2026 se le
sacaron la ideaspark, los diodos y los IRL510, para aprovecharlos. Lo siguiente
(Joseba, 20/12/2026): **una placa de circuito impreso encargada a JLCPCB**. Esta placa y los planes B y C quedan
como ensayo y de referencia.

El plano lo genera [`hardware/montaje/montaje.py`](../hardware/montaje/montaje.py),
que además comprueba que las uniones son exactamente las del esquema
([`docs/adaptador.md`](adaptador.md)) y que ninguna pieza pisa a otra. No lo edites a mano: cambia la colocación en el
script y vuelve a lanzarlo.

![Plano visto desde arriba, con las piezas](../hardware/montaje/montaje.png)

## La placa

- Perforada de **10 × 15 cm**, de puntos sueltos y paso de 2,54 mm: **37 columnas** (letras, de izquierda a derecha) y
  **55 filas** (números, que suben hacia arriba). Cada agujero se escribe «letra-número» (por ejemplo, **C-3**), para no confundirlo con una pieza como el C3.
- Las letras recorren la A–Z y **vuelven a empezar en la A**. Las de la segunda vuelta llevan aquí una tilde (**A'–K'**)
  para no confundirlas, pero en la placa no la llevan: son las 11 últimas columnas, las de la derecha.
- La primera letra de la izquierda es la A (comprobado en las fotos de la placa el 18/12/2026).
- El plano está visto **desde la cara de las piezas**, con el USB abajo. Los hilos van por la cara de soldadura: están
  dibujados igual, y [la vista desde atrás](../hardware/montaje/montaje_soldadura.png) los enseña como los verás al
  soldar (las letras van al revés).
- Los colores de las señales en los dibujos sirven solo para distinguir las redes, no son los del cable. En el plano
  entero va un color por grupo (GPIO22, GPIO27, salidas A, salidas B, entrada y 5 V del sensor); en cada tanda, uno
  por red, con la leyenda arriba en el mismo orden que el texto. Un círculo blanco es un cruce: dos hilos aislados, uno
  encima del otro. Una esquina sin círculo es el mismo hilo que dobla.

## La ideaspark

- Se monta con el **USB abajo** y en las columnas **D** y **O**, desde la fila 4 hasta la
  18 (15 pines por lado), donde quedó soldada el 18/12/2026.
  Orden de los pines, leído en las fotos de la cara de atrás el 12/12/2026 (es el de una DEVKIT V1):

| Fila | Columna D | Columna O |
|---|---|---|
| 4 | **VIN** | **3V3** |
| 5 | GND | **GND** |
| 6 | D13 | D15 |
| 7 | D12 | D2 |
| 8 | D14 | D4 |
| 9 | **D27** | RX2 |
| 10 | D26 | TX2 |
| 11 | D33 | D5 |
| 12 | D25 | D18 |
| 13 | D32 | D19 |
| 14 | **D35** | D21 |
| 15 | D34 | RX0 |
| 16 | VN | TX0 |
| 17 | VP | **D22** |
| 18 | EN | D23 |

  Se usan seis: VIN (D-4), 3V3 (O-4), GND (O-5), GPIO22
  (O-17), GPIO27 (D-9) y GPIO35 (D-14). Las otras
  quedan sin cable. (El orden de D25 y D33 no importa: no se usan.)
- **Medidas, de las fotos:** la placa sobresale unos 11 mm por el lado del USB y unos 12 mm por el de la antena, más
  allá de la última fila de pines. Con la primera fila en la 4, el USB queda a unos 4 mm del borde de la perforada.
- **La antena** está en el extremo de arriba. Se deja libre el recuadro rojo del plano (columnas A–Q, filas 19–25): ni
  piezas ni hilos.
- **Soldada directamente, sin zócalo** (decisión de Joseba, 17/12/2026). Pinchada en la perforada sin soldar, cojea
  un poco: el conector JST de su cara de atrás es algo más alto que el plástico de los pines. Se suelda con un calce
  provisional bajo el plástico de los pines del extremo de la antena, que se quita al acabar; si se quiere, después se
  refuerza con silicona termofusible en el borde, lejos de los pines (el calor de soldar la ablanda y, si se cuela en
  un agujero, la soldadura sale mala) y nunca debajo de la antena. Queda fija: para cambiarla habría que desoldar sus
  30 pines. Se sigue actualizando por USB o por WiFi sin sacarla.

## Piezas y agujeros

Los agujeros van en el orden de las patillas (1, 2, 3...).

| Ref. | Pieza | Agujeros | Nota |
|---|---|---|---|
| C1 | cerámico 100 nF | E'-25 B'-25 |  |
| C2 | electrolítico 10 µF | F'-23 F'-22 | patilla larga (+) en F'-23 |
| C3 | cerámico 100 nF | Z-23 Z-21 |  |
| C4 | cerámico 100 nF | Q-28 Q-26 |  |
| D1 | diodo 1N5819 | S-3 W-3 | franja (cátodo) hacia S-3 |
| D2 | diodo 1N5819 | W-4 R-4 | franja (cátodo) hacia W-4 |
| D3 | diodo 1N5819 | S-6 W-6 | franja (cátodo) hacia S-6 |
| D4 | diodo 1N5819 | W-7 R-7 | franja (cátodo) hacia W-7 |
| D5 | diodo 1N5819 | S-9 W-9 | franja (cátodo) hacia S-9 |
| D6 | diodo 1N5819 | W-10 R-10 | franja (cátodo) hacia W-10 |
| D7 | diodo 1N5819 | S-12 W-12 | franja (cátodo) hacia S-12 |
| D8 | diodo 1N5819 | W-13 R-13 | franja (cátodo) hacia W-13 |
| D9 | TVS P6KE33A | B'-38 G'-38 | franja (cátodo) hacia B'-38 |
| D10 | TVS P6KE33A | B'-46 G'-46 | franja (cátodo) hacia B'-46 |
| D11 | diodo 1N4148 | S-33 S-29 | franja (cátodo) hacia S-33 |
| D12 | diodo 1N4148 | S-28 S-24 | franja (cátodo) hacia S-28 |
| F1 | fusible rearmable MF-R010 | D'-39 B'-39 |  |
| F2 | fusible rearmable MF-R010 | E'-47 B'-47 |  |
| F3 | fusible rearmable MF-R010 | G'-17 I'-17 |  |
| J2 | borna de 3 vías | K'-5 K'-7 K'-9 | patillas 1=A·3V3, 2=B·3V3, 3=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J3 | borna de 3 vías | K'-11 K'-13 K'-15 | patillas 1=A·5V, 2=B·5V, 3=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J4 | borna de 3 vías | K'-35 K'-37 K'-39 | patillas 1=A·OC, 2=B·OC, 3=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J5 | borna de 2 vías | K'-27 K'-29 | patillas 1=IN, 2=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J6 | borna de 2 vías | K'-17 K'-19 | patillas 1=5 V, 2=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| JP1 | 2 pines + jumper | X-30 X-31 | puesto en los dos pines, activo; quitado, colgado solo de X-31, con su otra mitad sobre X-32, que queda libre |
| JP2 | 2 pines + jumper | R-29 Q-29 | puesto en los dos pines, activo; quitado, colgado solo de Q-29, con su otra mitad sobre P-29, que queda libre |
| Q1 | IRL510 | A'-40 B'-40 C'-40 | patillas G, D, S de izquierda a derecha con las letras mirando hacia la fila 1; la aleta, hacia arriba |
| Q2 | IRL510 | A'-48 B'-48 C'-48 | patillas G, D, S de izquierda a derecha con las letras mirando hacia la fila 1; la aleta, hacia arriba |
| R1 | resistencia 100 kΩ | P-17 P-13 |  |
| R2 | resistencia 100 kΩ | C-9 C-5 |  |
| R3 | resistencia 330 Ω | X-4 B'-4 |  |
| R4 | resistencia 330 Ω | X-7 B'-7 |  |
| R5 | resistencia 330 Ω | X-10 B'-10 |  |
| R6 | resistencia 330 Ω | X-13 B'-13 |  |
| R7 | resistencia 330 Ω | V-40 Z-40 |  |
| R8 | resistencia 100 kΩ | Z-39 Z-35 |  |
| R9 | resistencia 330 Ω | V-48 Z-48 |  |
| R10 | resistencia 100 kΩ | Z-47 Z-43 |  |
| R11 | resistencia 10 kΩ | Y-31 C'-31 |  |
| R12 | resistencia 10 kΩ | X-29 T-29 |  |
| R13 | resistencia 330 Ω | V-15 R-15 |  |
| U1 | 74AHCT125 | patilla 1 en B'-23, hasta la 14 en E'-23 | muesca hacia arriba (fila alta); patilla 1 en B'-23 |
| U2 | 74HC14 | patilla 1 en V-23, hasta la 14 en Y-23 | muesca hacia arriba (fila alta); patilla 1 en V-23 |

## Montaje

Primero **todas las piezas**; después las líneas, **por redes y por tramos**: GND, luego +5V y luego +3V3, midiendo
cada tramo en cuanto está soldado; y al final **las señales, por tandas**, cada una con su prueba (decidido por Joseba
el 18/12/2026, en lugar de montar y probar por fases).

- **Puente** une dos agujeros vecinos. Lo mejor es doblar la patilla sobrante de una de las dos piezas sobre la
  isleta de al lado, plana contra el cobre, y soldarla (así los hace Joseba); vale también un trozo de patilla
  cortada, o una gota de estaño. Solo con las dos piezas ya puestas: una patilla doblada sobre un agujero vacío le
  tapa el sitio a la pieza que va ahí.
- **Hilo** es cable aislado por la cara de soldadura, de un agujero a otro (los que cruzan por debajo de la ideaspark
  están permitidos; por la zona de la antena, ninguno). Los hilos se sueldan a la isleta de la patilla, y ninguna
  patilla se mete en otro agujero.
- **Desde el +5V, cada hilo tiene su camino** (decidido por Joseba el 19/12/2026, para pintarlo antes de soldar): va de
  agujero en agujero, en fila, en columna o en diagonal, y solo por agujeros sin patilla. «Doblando en» da las
  esquinas, y el dibujo de cada paso, el camino entero. Lo busca el script, con los menos cruces posibles entre hilos
  de redes distintas; donde no hay más remedio, un hilo pasa, aislado, por encima de una isleta de otra red (el
  aviso del final lo dice). Un hilo puede acabar a mitad de otro de su red: ahí se sueldan los dos en esa isleta.
  Los hilos negros del GND no siguen un camino fijo: los nuevos los cruzan por encima donde haga falta.
- Los hilos que solo pasan por agujeros libres, sin cruzarse con otro y con una esquina como mucho, llevan la marca
  «vale una patilla sobrante»: se pueden hacer con un trozo de patilla cortada, sin aislar. Los demás, con cable
  aislado.
- Las piezas van antes que las líneas porque un hilo soldado en el agujero de una patilla lo llena de estaño, y la
  patilla ya no entra.
- **Los tramos y las tandas siguen las zonas de la placa:** 1, chips e ideaspark; 2, salidas de 3,3 y 5 V; 3, entrada y 5 V del sensor; 4, colector abierto. Cada tramo une su zona con lo ya soldado:
  si un punto no pita, el fallo está en ese tramo.
- **C'-46:** una gota de estaño suelta, que no toca nada (19/12/2026); ningún hilo pasa por ahí (en el dibujo, un aspa roja).
- **Las medidas de los tramos, sin el USB**, con el polímetro. Con la ideaspark puesta, entre dos redes de
  alimentación la lectura sube poco a poco (se cargan sus condensadores): eso no es un corto. Un corto da casi 0 Ω y
  se queda ahí.

### 1. Las piezas

Dibujo: [todas las piezas](../hardware/montaje/piezas.png).

Todas soldadas el 18/12/2026.

### 2. GND

**Hecho y comprobado el 19/12/2026.**

Dibujos: [desde la cara de las piezas](../hardware/montaje/lineas_gnd.png) y [desde la de soldadura](../hardware/montaje/lineas_gnd_soldadura.png). El número de cada hilo es su tramo.

**Tramo 1 (chips e ideaspark)**

- hilo R-4 – R-7 (vale una patilla sobrante; hecho el 18/12/2026)
- hilo R-7 – R-10 (vale una patilla sobrante; hecho el 18/12/2026)
- hilo R-10 – R-13 (vale una patilla sobrante; hecho el 18/12/2026)
- hilo P-13 – R-13 (vale una patilla sobrante; hecho el 18/12/2026)
- hilo O-5 – R-5 (vale una patilla sobrante; en R-5, soldado sobre la patilla de la columna R; ojo con S-5, al lado, por donde pasa la patilla desnuda del +3V3)
- puente E'-22 – F'-22
- hilo B'-23 – B'-25 (vale una patilla sobrante)
- hilo Z-21 – B'-20
- hilo Z-21 – B'-23
- hilo B'-17 – B'-20
- hilo E'-19 – E'-22
- hilo B'-20 – E'-19
- hilo V-17 – Z-21
- hilo P-13 – V-17
- hilo C-5 – O-5 (vale una patilla sobrante)

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar C-5, P-13, R-4, R-7, R-10, R-13, V-17, Z-21, B'-17, B'-20, B'-23, B'-25, E'-19, E'-22, F'-22.

**Tramo 2 (salidas de 3,3 y 5 V)**

- hilo K'-9 – K'-15
- hilo E'-19 – K'-15

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar K'-9, K'-15.

**Tramo 3 (entrada y 5 V del sensor)**

- hilo Q-26 – S-24
- hilo K'-15 – K'-19
- hilo S-24 – V-17
- hilo F'-22 – K'-29

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar Q-26, S-24, K'-19, K'-29.

**Tramo 4 (colector abierto)**

- hilo K'-29 – K'-39, doblando en L'-29, L'-39 (por fuera de las bornas, entre ellas y el borde de la placa)
- hilo G'-38 – K'-39
- hilo Z-43 – C'-40
- hilo C'-40 – G'-38
- hilo C'-48 – G'-46
- hilo Z-35 – C'-40
- hilo Z-43 – C'-48

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar Z-35, Z-43, C'-40, C'-48, G'-38, G'-46, K'-39.

### 3. +5V

Dibujos: [desde la cara de las piezas](../hardware/montaje/lineas_5v.png) y [desde la de soldadura](../hardware/montaje/lineas_5v_soldadura.png). El número de cada hilo es su tramo.

**Tramo 1 (chips e ideaspark)**

- puente E'-23 – F'-23
- hilo E'-23 – E'-25 (vale una patilla sobrante)
- hilo D-4 – V-9, doblando en F-2, S-2, V-5
- hilo V-9 – C'-17, doblando en V-10
- hilo C'-17 – E'-23, doblando en D'-18, D'-22

Al acabarlo, sin el USB: con una punta en D-4 (el VIN de la ideaspark), tienen que pitar E'-23, E'-25, F'-23. Y entre D-4 y O-5 (GND), la lectura no se queda en 0.

**Tramo 2 (salidas de 3,3 y 5 V)**

- hilo S-9 – S-12 (vale una patilla sobrante; hecho el 18/12/2026)
- hilo V-9 – S-9 (vale una patilla sobrante)

Al acabarlo, sin el USB: con una punta en D-4 (el VIN de la ideaspark), tienen que pitar S-9, S-12. Y entre D-4 y O-5 (GND), la lectura no se queda en 0.

**Tramo 3 (entrada y 5 V del sensor)**

- hilo C'-17 – G'-17, doblando en D'-16, F'-16

Al acabarlo, sin el USB: con una punta en D-4 (el VIN de la ideaspark), tienen que pitar G'-17. Y entre D-4 y O-5 (GND), la lectura no se queda en 0.

### 4. +3V3

Dibujos: [desde la cara de las piezas](../hardware/montaje/lineas_3v3.png) y [desde la de soldadura](../hardware/montaje/lineas_3v3_soldadura.png). El número de cada hilo es su tramo.

**Tramo 1 (chips e ideaspark)**

- puente Z-23 – Y-23
- hilo O-4 – P-3 (vale una patilla sobrante)
- hilo P-3 – Z-23, doblando en R-1, S-1, A'-9, A'-22

Al acabarlo, sin el USB: con una punta en O-4 (el 3V3 de la ideaspark), tienen que pitar Y-23, Z-23. Y entre O-4 y O-5 (GND), y entre O-4 y D-4 (+5V), la lectura no se queda en 0.

**Tramo 2 (salidas de 3,3 y 5 V)**

- hilo S-3 – S-6 (vale una patilla sobrante; hecho el 18/12/2026)
- hilo P-3 – S-3 (vale una patilla sobrante)

Al acabarlo, sin el USB: con una punta en O-4 (el 3V3 de la ideaspark), tienen que pitar S-3, S-6. Y entre O-4 y O-5 (GND), y entre O-4 y D-4 (+5V), la lectura no se queda en 0.

**Tramo 3 (entrada y 5 V del sensor)**

- hilo Z-23 – Z-28
- hilo Z-28 – C'-31 (vale una patilla sobrante)
- hilo Z-28 – S-33, doblando en X-28 (vale una patilla sobrante)

Al acabarlo, sin el USB: con una punta en O-4 (el 3V3 de la ideaspark), tienen que pitar S-33, C'-31. Y entre O-4 y O-5 (GND), y entre O-4 y D-4 (+5V), la lectura no se queda en 0.

### 5. Prueba de la alimentación

Con el USB conectado y el polímetro:

1. 5 V entre las patillas 14 y 7 de U1 (E'-23 y B'-17), y 3,3 V entre las de U2 (Y-23 y
   V-17). Si un chip recibiera la tensión del otro no se rompería, pero no se sigue hasta corregirlo.
2. 5 V entre las patillas 1 y 2 de J6 (K'-17 y K'-19), la borna que alimenta el sensor (pasa por F3).

### 6. Señales, tanda 1: chips e ideaspark

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_1.png) y [desde la de soldadura](../hardware/montaje/senales_1_soldadura.png).

**A (GPIO22)**

- hilo B'-22 – B'-19, doblando en C'-21, C'-20
- hilo B'-22 – V-23, doblando en Y-25, W-23
- hilo V-23 – P-17 (vale una patilla sobrante)
- puente P-17 – O-17

**B (GPIO27)**

- hilo E'-21 – F'-19, doblando en F'-20 (vale una patilla sobrante)
- hilo F'-19 – E'-18 (vale una patilla sobrante)
- hilo F'-19 – V-19, doblando en H'-17, E'-14, B'-14, Z-16, Y-16
- hilo V-19 – D-9, doblando en U-19, K-9
- puente D-9 – C-9

**A·3V3, entre inversores**

- puente V-22 – V-21

**B·3V3, entre inversores**

- hilo Y-18 – V-18

**Entrada, entre inversores**

- hilo Y-22 – Y-19, doblando en X-21, X-19

**Prueba de la tanda 1**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí.
2. Con la salida a 1 kHz y el 50 %, con el ADALM2000 (1+ en el punto, 1− y la masa a GND): en la patilla 4 de U2
   (V-20), una cuadrada de 0 a 3,3 V; en las patillas 3 y 6 de U1 (B'-21 y B'-18), de 0 a
   5 V. El canal B (GPIO27) todavía no lo usa el programa: sus salidas (patilla 8 de U2, 8 y 11 de U1) se quedan
   quietas.

Hasta la tanda 3, la patilla 11 de U2 (la entrada) queda al aire: en pruebas cortas no pasa nada.

### 7. Señales, tanda 2: salidas de 3,3 y 5 V

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_2.png) y [desde la de soldadura](../hardware/montaje/senales_2_soldadura.png).

**A·3V3, nodo de los diodos**

- puente X-4 – W-4
- puente W-4 – W-3
- hilo X-4 – V-20, doblando en Y-5, Y-8, W-8, U-10, U-20

**A·3V3, borna**

- hilo K'-5 – B'-4, doblando en J'-4 (vale una patilla sobrante)

**B·3V3, nodo de los diodos**

- hilo Y-17 – X-7, doblando en Y-10, X-9
- puente X-7 – W-7
- puente W-7 – W-6

**B·3V3, borna**

- hilo K'-7 – B'-7 (vale una patilla sobrante)

**A·5V, nodo de los diodos**

- hilo B'-21 – W-10, doblando en Z-19, Z-17, V-13, V-11
- puente W-10 – W-9
- puente W-10 – X-10

**A·5V, borna**

- hilo K'-11 – B'-10, doblando en J'-10 (vale una patilla sobrante)

**B·5V, nodo de los diodos**

- hilo E'-17 – X-13, doblando en C'-15, Z-15
- puente X-13 – W-13
- puente W-13 – W-12

**B·5V, borna**

- hilo K'-13 – B'-13 (vale una patilla sobrante)

**Prueba de la tanda 2**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí.
2. Con la salida a 1 kHz, con el ADALM2000 contra la patilla 3 de cada borna (GND): en la 1 de J2 (K'-5,
   A·3V3), una cuadrada de 0 a 3,3 V; en la 1 de J3 (K'-11, A·5V), de 0 a 5 V. Las patillas 2 (el canal B),
   quietas en 0 V.

### 8. Señales, tanda 3: entrada y 5 V del sensor

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_3.png) y [desde la de soldadura](../hardware/montaje/senales_3_soldadura.png).

**CNT (GPIO35)**

- hilo R-15 – D-14, doblando en Q-14

**IN, borna**

- hilo K'-27 – X-30, doblando en F'-32, A'-32, Y-30
- puente X-30 – X-29

**IN, nodo de los diodos**

- hilo Y-20 – S-28, doblando en W-20, W-24
- puente S-28 – S-29
- puente S-29 – R-29
- puente S-29 – T-29

**Entrada, hacia GPIO35**

- hilo Y-21 – V-15, doblando en W-19, W-16

**FILTRO**

- puente Q-29 – Q-28

**PULL-UP**

- puente Y-31 – X-31

**5 V para el sensor**

- hilo K'-17 – I'-17 (vale una patilla sobrante)

**Prueba de la tanda 3**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí. Sin jumpers en JP1 ni JP2.
2. Un cable de la patilla 1 de J2 (A·3V3) a la 1 de J5 (K'-27, IN). Con la salida a 1 kHz, la entrada de
   iBGenP mide 1000 Hz. Después, `tools/verify_counter.py` y `tools/verify_bursts.py --lazo` deben dar OK.

### 9. Señales, tanda 4: colector abierto

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_4.png) y [desde la de soldadura](../hardware/montaje/senales_4_soldadura.png).

**A·OC, salida de U1**

- hilo B'-18 – V-40, doblando en C'-18, D'-17, D'-15, F'-17, F'-18, G'-19, G'-29

**A·OC, puerta de Q1**

- puente A'-40 – Z-40
- puente Z-40 – Z-39

**A·OC, drenador de Q1**

- puente B'-40 – B'-39
- puente B'-39 – B'-38

**A·OC, borna**

- hilo K'-35 – D'-39, doblando en G'-39 (vale una patilla sobrante)

**B·OC, salida de U1**

- hilo E'-20 – V-48, doblando en C'-22, D'-23, D'-34, V-42

**B·OC, puerta de Q2**

- puente A'-48 – Z-48
- puente Z-48 – Z-47

**B·OC, drenador de Q2**

- puente B'-48 – B'-47
- puente B'-47 – B'-46

**B·OC, borna**

- hilo K'-37 – E'-47, doblando en E'-43 (vale una patilla sobrante)

**Prueba de la tanda 4**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí.
2. Una resistencia de 4,7 kΩ de la patilla 1 de J4 (K'-35, A·OC) a la 1 de J6 (5 V).
3. Con la salida a 1 kHz y el 30 %, con el ADALM2000 en la patilla 1 de J4: una cuadrada de 0 a 5 V con el ciclo
   invertido (un 70 %).
4. Lazo: sin la resistencia, un cable de la patilla 1 de J4 a la 1 de J5 y el jumper PULL-UP (JP1) puesto: la
   entrada mide 1000 Hz.

Con las cuatro tandas hechas, las pruebas de cortocircuito de «Cómo se probará» en [`adaptador.md`](adaptador.md).

En total: 28 puentes y 67 hilos.

## Lo que está por confirmar

- Con las piezas en la mano, que cada una entra en sus agujeros
  (sobre todo los 330 Ω y 100 kΩ, que se han puesto a 4 agujeros, y los diodos P6KE33A y los 1N5819 de 5).
- Lo que no está soldado se puede mover todavía: se cambia en el script, se vuelve a lanzar y se rehace todo.

## Plan B: una placa nueva de 10 × 15 cm

Otra placa perforada de las mismas medidas, hecha desde cero y pensada desde el principio para los hilos
(boceto del 20/12/2026, sin pasar por KiCad). Lo genera
[`hardware/placa_nueva/placa_nueva.py`](../hardware/placa_nueva/placa_nueva.py), con las funciones de `montaje.py`:

- la ideaspark tumbada abajo a la izquierda, con el USB en el borde;
- la alimentación de las salidas por dos columnas a la derecha (la E', con el 3V3 abajo y el 5V arriba, y la F', con
  el GND), y cada bloque de salida igual: los diodos del nodo a su columna y la resistencia por encima, hasta la borna;
- las bornas en fila en el borde derecho;
- solo hilos rectos (en fila o en columna): 15 cruces, 7 de ellos con el GND, ninguno por encima de una isleta, y
  674 agujeros de hilo (esta placa: 22 cruces sin contar el GND, 2 por encima de isletas y 577 agujeros).

Dibujos, con cada grupo de señales de su color y los cruces en un círculo blanco:
[cara de las piezas](../hardware/placa_nueva/placa_nueva.png),
[cara de soldadura](../hardware/placa_nueva/placa_nueva_soldadura.png) y
[solo las piezas](../hardware/placa_nueva/placa_nueva_piezas.png).

Está hecha para la ideaspark: con otra placa (una DevKit V1 y un LCD de 20×4, por ejemplo) habría que rehacerla.
Cambia el orden de las bornas y la pantalla queda girada 90° (una línea del firmware).

## Plan C: tres placas pequeñas apiladas

Idea de Joseba (20/12/2026): repartir el adaptador en placas de prototipos pequeñas, apiladas y unidas por tiras de
pines, dentro de una caja impresa de unos 6 × 8 cm. Lo dibuja
[`hardware/placas_5x7/placas_5x7.py`](../hardware/placas_5x7/placas_5x7.py), que, como `montaje.py`, comprueba que
las uniones son las del esquema. La colocación la buscó
[`hardware/placas_5x7/busca.py`](../hardware/placas_5x7/busca.py): unas tres horas en 23 procesos, probando dos y
tres placas, cada pieza en cualquier placa y placas de otros tamaños. Es la mejor que encontró, pero no está
demostrado que no haya otra mejor.

### Las placas

- De **5 × 7 cm**, de doble cara y con los agujeros metalizados: **24 columnas** (letras **A–X**, a lo largo de los
  7 cm) y **18 filas** (números **1–18**, a lo largo de los 5 cm).
- **Tres, apiladas, las tres con las piezas hacia arriba.** Arriba va lo que se toca:
  - **arriba:**
    - la ideaspark, atravesada sobre tira hembra en las columnas A y L, filas 1–15, con el USB al ras del borde de
      la fila 18 y la antena saliendo unos 8,6 mm por el de la fila 1;
    - las bornas de 3 (J3, J4 y J2) en la columna X, y las de 2 (J6 y J5) en el borde del USB;
    - dos interruptores deslizantes, SW1 y SW2, en lugar de los jumpers JP1 y JP2, en el borde de la antena
      (columnas O–T), lejos de ella;
    - F3, R11 y C4 en la franja libre, y R1, R2 y R13 tumbadas debajo de la ideaspark;
  - **en medio:** U1, U2, C1–C3, D1–D8 y R3–R6 (R6, D5 y D6, de pie);
  - **abajo:** Q1 y Q2 tumbados, F1, F2, D9–D12, R7–R10 y R12.
- Con dos placas también cabe, pero quedan 23 cruces y la de abajo se lleva 29 piezas y 88 hilos: demasiado apretada
  para soldarla y repararla.

| Placa | Redes | Hilos | Agujeros de hilo | Cruces |
|---|---|---|---|---|
| Arriba | 18 | 40 | 216 | 3 (S-17, W-9 y W-11; los dos últimos, bajo la borna J4) |
| En medio | 20 | 64 | 336 | 16 |
| Abajo | 12 | 30 | 168 | 0 |

Ningún hilo pasa por encima de una isleta de otra red.

### La unión entre placas

Dos tiras de pines bajan por las tres placas, en forma de L. Son a la vez la unión eléctrica y la sujeción:

- **CN-L**, de 7 pines, en la fila 6 (columnas B–H), debajo de la ideaspark: A (GPIO22), +3V3, +5V, GND, la entrada
  hacia GPIO35, B (GPIO27) y la salida A·OC de U1;
- **CN-R**, de 10 pines, en la columna U (filas 4–13): el nodo de los diodos de la entrada, las bornas A·5V, B·5V,
  IN, A·OC, B·OC, A·3V3 y B·3V3, GND y la salida B·OC de U1.

La de arriba lleva tira hembra por debajo, y la de abajo, por encima. La del medio lleva **pines largos soldados**
que la atraviesan y entran en las dos hembras.

### Condicionantes

1. **Separación entre placas: unos 14 mm.** Lo piden las piezas más altas: los fusibles F1 y F2 (abajo), de hasta
   12,7 mm, y C2 (en medio), de 11 mm.
2. **Largo de los pines del medio: entre 23 y 27 mm** en total, sin comprobar. Con la hembra de 7,2 mm quedan a la
   vista 6,8 mm por encima y otros tantos por debajo; a eso se suman los 1,6 mm de la placa y lo que entre en cada
   hembra (de 4 a 6 mm). Si los pines se quedan cortos, se baja la separación de abajo doblando F1 y F2.
3. **Los IRL510 van tumbados con el plástico hacia la placa**, o con cinta Kapton debajo: la aleta metálica es el
   drenador, y apoyada tocaría las isletas que tiene debajo.
4. **Los hilos que pasan bajo un cuerpo** (la borna J4, los IRL510, los chips) **van por la cara de soldadura** y
   aislados. Un cruce son dos hilos aislados, uno encima del otro.
5. **Debajo de la ideaspark**, antes de soldar R1, R2 y R13: ver dónde quedan el conector blanco y el interruptor de
   la parte de atrás, por si chocan.
6. **Los interruptores quedan a unos 6 mm de la antena.** Con los cortes de la WiFi todavía sin resolver, si
   empeoran, se mueven.
7. **Caja:** unos 6 × 8 cm de planta y, a ojo, 5–6 cm de alto. Sin medir.
8. **Falta comprar:** los dos interruptores deslizantes (de 3 patillas a 2,54 mm). Para los hilos: el GND, el +5V y
   el +3V3, en rígido de cable UTP (comprobar que es cobre y no CCA); las señales, en wire-wrap de 30 AWG.

### Los dibujos

Cada red, de su color; los cruces, en un círculo blanco con borde negro.

| Placa | Piezas | Plano entero | Cara de soldadura |
|---|---|---|---|
| Arriba | [piezas](../hardware/placas_5x7/placa_arriba_piezas.png) | [plano](../hardware/placas_5x7/placa_arriba.png) | [soldadura](../hardware/placas_5x7/placa_arriba_soldadura.png) |
| En medio | [piezas](../hardware/placas_5x7/placa_medio_piezas.png) | [plano](../hardware/placas_5x7/placa_medio.png) | [soldadura](../hardware/placas_5x7/placa_medio_soldadura.png) |
| Abajo | [piezas](../hardware/placas_5x7/placa_abajo_piezas.png) | [plano](../hardware/placas_5x7/placa_abajo.png) | [soldadura](../hardware/placas_5x7/placa_abajo_soldadura.png) |

Falta la guía de montaje por tandas, como la de esta placa. Se escribe si se elige este plan.
