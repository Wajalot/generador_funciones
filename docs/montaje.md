# Montaje del adaptador en la placa perforada

**Estado: en montaje desde el 18/12/2026; la ideaspark y las piezas de la zona 1 ya están soldadas.** Lo genera [`hardware/montaje/montaje.py`](../hardware/montaje/montaje.py),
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
| F2 | fusible rearmable MF-R010 | D'-47 B'-47 |  |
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
- Los hilos que van rectos por una fila o una columna y solo pasan por agujeros libres llevan la marca «vale una
  patilla sobrante»: se pueden hacer con un trozo de patilla cortada, sin aislar. Los demás, con cable aislado.
- **Hilo** es cable aislado por la cara de soldadura, de un agujero a otro (los que cruzan por debajo de la ideaspark
  están permitidos; por la zona de la antena, ninguno). Los hilos se sueldan a la isleta de la patilla, y ninguna
  patilla se mete en otro agujero.
- Las piezas van antes que las líneas porque un hilo soldado en el agujero de una patilla lo llena de estaño, y la
  patilla ya no entra.
- **Los tramos y las tandas siguen las zonas de la placa:** 1, chips e ideaspark; 2, salidas de 3,3 y 5 V; 3, entrada y 5 V del sensor; 4, colector abierto. Cada tramo une su zona con lo ya soldado:
  si un punto no pita, el fallo está en ese tramo.
- **Las medidas de los tramos, sin el USB**, con el polímetro. Con la ideaspark puesta, entre dos redes de
  alimentación la lectura sube poco a poco (se cargan sus condensadores): eso no es un corto. Un corto da casi 0 Ω y
  se queda ahí.

### 1. Las piezas

Dibujo: [todas las piezas](../hardware/montaje/piezas.png).

Ya soldadas (18/12/2026): la ideaspark, C1, C2, C3, R1, R2, U1, U2. Faltan, por zonas (agujeros y notas, en la tabla de arriba):

- **Zona 2, salidas de 3,3 y 5 V:** D1 (diodo 1N5819), D2 (diodo 1N5819), D3 (diodo 1N5819), D4 (diodo 1N5819), D5 (diodo 1N5819), D6 (diodo 1N5819), D7 (diodo 1N5819), D8 (diodo 1N5819), J2 (borna de 3 vías), J3 (borna de 3 vías), R3 (resistencia 330 Ω), R4 (resistencia 330 Ω), R5 (resistencia 330 Ω), R6 (resistencia 330 Ω).
- **Zona 3, entrada y 5 V del sensor:** C4 (cerámico 100 nF), D11 (diodo 1N4148), D12 (diodo 1N4148), F3 (fusible rearmable MF-R010), J5 (borna de 2 vías), J6 (borna de 2 vías), JP1 (2 pines + jumper), JP2 (2 pines + jumper), R11 (resistencia 10 kΩ), R12 (resistencia 10 kΩ), R13 (resistencia 330 Ω).
- **Zona 4, colector abierto:** D9 (TVS P6KE33A), D10 (TVS P6KE33A), F1 (fusible rearmable MF-R010), F2 (fusible rearmable MF-R010), J4 (borna de 3 vías), Q1 (IRL510), Q2 (IRL510), R7 (resistencia 330 Ω), R8 (resistencia 100 kΩ), R9 (resistencia 330 Ω), R10 (resistencia 100 kΩ).

Mejor de las más bajas a las más altas: resistencias y diodos; luego los cerámicos y los pines; y al final los IRL510, los fusibles y las bornas. Así la placa se apoya plana al darle la vuelta.

### 2. GND

Dibujos: [desde la cara de las piezas](../hardware/montaje/lineas_gnd.png) y [desde la de soldadura](../hardware/montaje/lineas_gnd_soldadura.png). El número de cada hilo es su tramo.

**Tramo 1 (chips e ideaspark)**

- puente E'-22 – F'-22
- hilo B'-23 – B'-25 (vale una patilla sobrante)
- hilo Z-21 – B'-20
- hilo Z-21 – B'-23
- hilo B'-17 – B'-20
- hilo E'-19 – E'-22
- hilo B'-20 – E'-19
- hilo V-17 – Z-21
- hilo P-13 – V-17
- hilo O-5 – P-13
- hilo C-5 – O-5 (vale una patilla sobrante)

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar C-5, P-13, V-17, Z-21, B'-17, B'-20, B'-23, B'-25, E'-19, E'-22, F'-22.

**Tramo 2 (salidas de 3,3 y 5 V)**

- hilo P-13 – R-13 (vale una patilla sobrante)
- hilo R-4 – R-7 (vale una patilla sobrante)
- hilo R-7 – R-10 (vale una patilla sobrante)
- hilo R-10 – R-13 (vale una patilla sobrante)
- hilo K'-9 – K'-15
- hilo E'-19 – K'-15

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar R-4, R-7, R-10, R-13, K'-9, K'-15.

**Tramo 3 (entrada y 5 V del sensor)**

- hilo Q-26 – S-24
- hilo K'-15 – K'-19
- hilo S-24 – V-17
- hilo F'-22 – K'-29

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar Q-26, S-24, K'-19, K'-29.

**Tramo 4 (colector abierto)**

- hilo G'-38 – K'-39
- hilo Z-43 – C'-40
- hilo C'-40 – G'-38
- hilo C'-48 – G'-46
- hilo Z-35 – C'-40
- hilo Z-43 – C'-48
- hilo G'-38 – K'-29

Al acabarlo, sin el USB: con una punta en O-5 (el GND de la ideaspark), tienen que pitar Z-35, Z-43, C'-40, C'-48, G'-38, G'-46, K'-39.

### 3. +5V

Dibujos: [desde la cara de las piezas](../hardware/montaje/lineas_5v.png) y [desde la de soldadura](../hardware/montaje/lineas_5v_soldadura.png). El número de cada hilo es su tramo.

**Tramo 1 (chips e ideaspark)**

- puente E'-23 – F'-23
- hilo E'-23 – E'-25 (vale una patilla sobrante)
- hilo D-4 – E'-23

Al acabarlo, sin el USB: con una punta en D-4 (el VIN de la ideaspark), tienen que pitar E'-23, E'-25, F'-23. Y entre D-4 y O-5 (GND), la lectura no se queda en 0.

**Tramo 2 (salidas de 3,3 y 5 V)**

- hilo S-9 – S-12 (vale una patilla sobrante)
- hilo D-4 – S-9

Al acabarlo, sin el USB: con una punta en D-4 (el VIN de la ideaspark), tienen que pitar S-9, S-12. Y entre D-4 y O-5 (GND), la lectura no se queda en 0.

**Tramo 3 (entrada y 5 V del sensor)**

- hilo F'-23 – G'-17

Al acabarlo, sin el USB: con una punta en D-4 (el VIN de la ideaspark), tienen que pitar G'-17. Y entre D-4 y O-5 (GND), la lectura no se queda en 0.

### 4. +3V3

Dibujos: [desde la cara de las piezas](../hardware/montaje/lineas_3v3.png) y [desde la de soldadura](../hardware/montaje/lineas_3v3_soldadura.png). El número de cada hilo es su tramo.

**Tramo 1 (chips e ideaspark)**

- puente Y-23 – Z-23
- hilo O-4 – Y-23

Al acabarlo, sin el USB: con una punta en O-4 (el 3V3 de la ideaspark), tienen que pitar Y-23, Z-23. Y entre O-4 y O-5 (GND), y entre O-4 y D-4 (+5V), la lectura no se queda en 0.

**Tramo 2 (salidas de 3,3 y 5 V)**

- hilo S-3 – S-6 (vale una patilla sobrante)
- hilo O-4 – S-3

Al acabarlo, sin el USB: con una punta en O-4 (el 3V3 de la ideaspark), tienen que pitar S-3, S-6. Y entre O-4 y O-5 (GND), y entre O-4 y D-4 (+5V), la lectura no se queda en 0.

**Tramo 3 (entrada y 5 V del sensor)**

- hilo Z-23 – C'-31
- hilo S-33 – C'-31

Al acabarlo, sin el USB: con una punta en O-4 (el 3V3 de la ideaspark), tienen que pitar S-33, C'-31. Y entre O-4 y O-5 (GND), y entre O-4 y D-4 (+5V), la lectura no se queda en 0.

### 5. Prueba de la alimentación

Con el USB conectado y el polímetro:

1. 5 V entre las patillas 14 y 7 de U1 (E'-23 y B'-17), y 3,3 V entre las de U2 (Y-23 y
   V-17). Si un chip recibiera la tensión del otro no se rompería, pero no se sigue hasta corregirlo.
2. 5 V entre las patillas 1 y 2 de J6 (K'-17 y K'-19), la borna que alimenta el sensor (pasa por F3).

### 6. Señales, tanda 1: chips e ideaspark

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_1.png) y [desde la de soldadura](../hardware/montaje/senales_1_soldadura.png).

**A (GPIO22)**

- puente O-17 – P-17
- hilo B'-19 – B'-22
- hilo V-23 – B'-22
- hilo P-17 – V-23

**B (GPIO27)**

- puente C-9 – D-9
- hilo E'-18 – E'-21
- hilo V-19 – E'-18
- hilo D-9 – V-19

**A·3V3, entre inversores**

- puente V-21 – V-22

**B·3V3, entre inversores**

- hilo V-18 – Y-18 (vale una patilla sobrante)

**Entrada, entre inversores**

- hilo Y-19 – Y-22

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

- puente W-3 – W-4
- puente W-4 – X-4
- hilo V-20 – W-4

**A·3V3, borna**

- hilo B'-4 – K'-5

**B·3V3, nodo de los diodos**

- puente W-6 – W-7
- puente W-7 – X-7
- hilo X-7 – Y-17

**B·3V3, borna**

- hilo B'-7 – K'-7 (vale una patilla sobrante)

**A·5V, nodo de los diodos**

- puente W-9 – W-10
- puente W-10 – X-10
- hilo X-10 – B'-21

**A·5V, borna**

- hilo B'-10 – K'-11

**B·5V, nodo de los diodos**

- puente W-12 – W-13
- puente W-13 – X-13
- hilo X-13 – E'-17

**B·5V, borna**

- hilo B'-13 – K'-13 (vale una patilla sobrante)

**Prueba de la tanda 2**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí.
2. Con la salida a 1 kHz, con el ADALM2000 contra la patilla 3 de cada borna (GND): en la 1 de J2 (K'-5,
   A·3V3), una cuadrada de 0 a 3,3 V; en la 1 de J3 (K'-11, A·5V), de 0 a 5 V. Las patillas 2 (el canal B),
   quietas en 0 V.

### 8. Señales, tanda 3: entrada y 5 V del sensor

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_3.png) y [desde la de soldadura](../hardware/montaje/senales_3_soldadura.png).

**CNT (GPIO35)**

- hilo D-14 – R-15

**IN, borna**

- puente X-29 – X-30
- hilo X-29 – K'-27

**IN, nodo de los diodos**

- puente R-29 – S-29
- puente S-28 – S-29
- puente S-29 – T-29
- hilo S-28 – Y-20

**Entrada, hacia GPIO35**

- hilo V-15 – Y-21

**FILTRO**

- puente Q-28 – Q-29

**PULL-UP**

- puente X-31 – Y-31

**5 V para el sensor**

- hilo I'-17 – K'-17 (vale una patilla sobrante)

**Prueba de la tanda 3**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí. Sin jumpers en JP1 ni JP2.
2. Un cable de la patilla 1 de J2 (A·3V3) a la 1 de J5 (K'-27, IN). Con la salida a 1 kHz, la entrada de
   iBGenP mide 1000 Hz. Después, `tools/verify_counter.py` y `tools/verify_bursts.py --lazo` deben dar OK.

### 9. Señales, tanda 4: colector abierto

Dibujos: [desde la cara de las piezas](../hardware/montaje/senales_4.png) y [desde la de soldadura](../hardware/montaje/senales_4_soldadura.png).

**A·OC, salida de U1**

- hilo V-40 – B'-18

**A·OC, puerta de Q1**

- puente Z-39 – Z-40
- puente Z-40 – A'-40

**A·OC, drenador de Q1**

- puente B'-38 – B'-39
- puente B'-39 – B'-40

**A·OC, borna**

- hilo D'-39 – K'-35

**B·OC, salida de U1**

- hilo V-48 – E'-20

**B·OC, puerta de Q2**

- puente Z-47 – Z-48
- puente Z-48 – A'-48

**B·OC, drenador de Q2**

- puente B'-46 – B'-47
- puente B'-47 – B'-48

**B·OC, borna**

- hilo D'-47 – K'-37

**Prueba de la tanda 4**

1. Antes de enchufar, que GND, +5V y +3V3 siguen sin corto entre sí.
2. Una resistencia de 4,7 kΩ de la patilla 1 de J4 (K'-35, A·OC) a la 1 de J6 (5 V).
3. Con la salida a 1 kHz y el 30 %, con el ADALM2000 en la patilla 1 de J4: una cuadrada de 0 a 5 V con el ciclo
   invertido (un 70 %).
4. Lazo: sin la resistencia, un cable de la patilla 1 de J4 a la 1 de J5 y el jumper PULL-UP (JP1) puesto: la
   entrada mide 1000 Hz.

Con las cuatro tandas hechas, las pruebas de cortocircuito de «Cómo se probará» en [`adaptador.md`](adaptador.md).

En total: 28 puentes y 62 hilos.

## Lo que está por confirmar

- Con las piezas en la mano, que cada una entra en sus agujeros
  (sobre todo los 330 Ω y 100 kΩ, que se han puesto a 4 agujeros, y los diodos P6KE33A y los 1N5819 de 5).
- Lo que no está soldado se puede mover todavía: se cambia en el script, se vuelve a lanzar y se rehace todo.
