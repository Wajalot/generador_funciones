# Montaje del adaptador en la placa perforada

**Estado: en montaje desde el 18/12/2026; la ideaspark ya está soldada.** Lo genera [`hardware/montaje/montaje.py`](../hardware/montaje/montaje.py),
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
| C1 | cerámico 100 nF | E'-24 B'-24 |  |
| C2 | electrolítico 10 µF | F'-23 F'-22 | patilla larga (+) en F'-23 |
| C3 | cerámico 100 nF | Z-23 Z-18 |  |
| C4 | cerámico 100 nF | Q-28 Q-26 |  |
| D1 | diodo 1N5819 | S-4 W-4 | franja (cátodo) hacia S-4 |
| D2 | diodo 1N5819 | W-5 R-5 | franja (cátodo) hacia W-5 |
| D3 | diodo 1N5819 | S-6 W-6 | franja (cátodo) hacia S-6 |
| D4 | diodo 1N5819 | W-7 R-7 | franja (cátodo) hacia W-7 |
| D5 | diodo 1N5819 | S-10 W-10 | franja (cátodo) hacia S-10 |
| D6 | diodo 1N5819 | W-11 R-11 | franja (cátodo) hacia W-11 |
| D7 | diodo 1N5819 | S-12 W-12 | franja (cátodo) hacia S-12 |
| D8 | diodo 1N5819 | W-13 R-13 | franja (cátodo) hacia W-13 |
| D9 | TVS P6KE33A | B'-38 G'-38 | franja (cátodo) hacia B'-38 |
| D10 | TVS P6KE33A | B'-46 G'-46 | franja (cátodo) hacia B'-46 |
| D11 | diodo 1N4148 | S-33 S-29 | franja (cátodo) hacia S-33 |
| D12 | diodo 1N4148 | S-28 S-24 | franja (cátodo) hacia S-28 |
| F1 | fusible rearmable MF-R010 | D'-39 B'-39 |  |
| F2 | fusible rearmable MF-R010 | D'-47 B'-47 |  |
| F3 | fusible rearmable MF-R010 | G'-17 I'-17 |  |
| J2 | borna de 3 vías | J'-5 J'-7 J'-9 | patillas 1=A·3V3, 2=B·3V3, 3=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J3 | borna de 3 vías | J'-11 J'-13 J'-15 | patillas 1=A·5V, 2=B·5V, 3=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J4 | borna de 3 vías | J'-35 J'-37 J'-39 | patillas 1=A·OC, 2=B·OC, 3=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J5 | borna de 2 vías | J'-27 J'-29 | patillas 1=IN, 2=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| J6 | borna de 2 vías | J'-17 J'-19 | patillas 1=5 V, 2=GND (de abajo arriba); la entrada de los cables, hacia el borde |
| JP1 | 2 pines + jumper | X-30 X-31 | pon el jumper para activarlo |
| JP2 | 2 pines + jumper | R-29 Q-29 | pon el jumper para activarlo |
| Q1 | IRL510 | A'-40 B'-40 C'-40 | patillas G, D, S de izquierda a derecha con las letras mirando hacia la fila 1; la aleta, hacia arriba |
| Q2 | IRL510 | A'-48 B'-48 C'-48 | patillas G, D, S de izquierda a derecha con las letras mirando hacia la fila 1; la aleta, hacia arriba |
| R1 | resistencia 100 kΩ | P-17 P-13 |  |
| R2 | resistencia 100 kΩ | C-9 C-5 |  |
| R3 | resistencia 330 Ω | X-5 B'-5 |  |
| R4 | resistencia 330 Ω | X-7 B'-7 |  |
| R5 | resistencia 330 Ω | X-11 B'-11 |  |
| R6 | resistencia 330 Ω | X-13 B'-13 |  |
| R7 | resistencia 330 Ω | V-40 Z-40 |  |
| R8 | resistencia 100 kΩ | A'-39 A'-35 |  |
| R9 | resistencia 330 Ω | V-48 Z-48 |  |
| R10 | resistencia 100 kΩ | A'-47 A'-43 |  |
| R11 | resistencia 10 kΩ | Y-31 C'-31 |  |
| R12 | resistencia 10 kΩ | X-29 T-29 |  |
| R13 | resistencia 330 Ω | A'-20 A'-24 |  |
| U1 | 74AHCT125 | patilla 1 en B'-23, hasta la 14 en E'-23 | muesca hacia arriba (fila alta); patilla 1 en B'-23 |
| U2 | 74HC14 | patilla 1 en V-23, hasta la 14 en Y-23 | muesca hacia arriba (fila alta); patilla 1 en V-23 |

## Hilos y puentes

Cada línea une dos agujeros de la misma red. **Puente** es una gota de estaño entre dos agujeros vecinos; **hilo** es
cable aislado por la cara de soldadura, de un agujero a otro (los que cruzan por debajo de la ideaspark están
permitidos). Los hilos se sueldan a la isleta de la patilla, y las patillas no se doblan hacia otros agujeros.

**+5V**

- puente E'-23 – E'-24
- puente E'-23 – F'-23
- hilo S-10 – S-12
- hilo F'-23 – G'-17
- hilo S-12 – G'-17
- hilo D-4 – S-10

**+3V3**

- puente Y-23 – Z-23
- hilo S-4 – S-6
- hilo O-4 – S-4
- hilo Z-23 – C'-31
- hilo S-33 – C'-31
- hilo S-6 – Y-23

**GND**

- puente B'-23 – B'-24
- puente E'-22 – F'-22
- hilo P-13 – R-13
- hilo R-5 – R-7
- hilo R-11 – R-13
- hilo Z-18 – B'-17
- hilo Q-26 – S-24
- hilo Z-18 – B'-20
- hilo O-5 – R-5
- hilo B'-20 – B'-23
- hilo E'-19 – E'-22
- hilo B'-20 – E'-19
- hilo G'-38 – J'-39
- hilo A'-43 – C'-40
- hilo R-7 – R-11
- hilo J'-15 – J'-19
- hilo V-17 – Z-18
- hilo C'-40 – G'-38
- hilo C'-48 – G'-46
- hilo E'-19 – J'-19
- hilo A'-35 – C'-40
- hilo A'-43 – C'-48
- hilo R-13 – V-17
- hilo J'-9 – J'-15
- hilo S-24 – V-17
- hilo F'-22 – J'-29
- hilo G'-38 – J'-29
- hilo C-5 – O-5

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

**CNT (GPIO35)**

- hilo D-14 – A'-24

**A·3V3, entre inversores**

- puente V-21 – V-22

**A·3V3, nodo de los diodos**

- puente W-4 – W-5
- puente W-5 – X-5
- hilo V-20 – W-5

**A·3V3, borna**

- hilo B'-5 – J'-5

**B·3V3, entre inversores**

- hilo V-18 – Y-18

**B·3V3, nodo de los diodos**

- puente W-6 – W-7
- puente W-7 – X-7
- hilo X-7 – Y-17

**B·3V3, borna**

- hilo B'-7 – J'-7

**A·5V, nodo de los diodos**

- puente W-10 – W-11
- puente W-11 – X-11
- hilo X-11 – B'-21

**A·5V, borna**

- hilo B'-11 – J'-11

**B·5V, nodo de los diodos**

- puente W-12 – W-13
- puente W-13 – X-13
- hilo X-13 – E'-17

**B·5V, borna**

- hilo B'-13 – J'-13

**A·OC, salida de U1**

- hilo V-40 – B'-18

**A·OC, puerta de Q1**

- puente Z-40 – A'-40
- puente A'-39 – A'-40

**A·OC, drenador de Q1**

- puente B'-38 – B'-39
- puente B'-39 – B'-40

**A·OC, borna**

- hilo D'-39 – J'-35

**B·OC, salida de U1**

- hilo V-48 – E'-20

**B·OC, puerta de Q2**

- puente Z-48 – A'-48
- puente A'-47 – A'-48

**B·OC, drenador de Q2**

- puente B'-46 – B'-47
- puente B'-47 – B'-48

**B·OC, borna**

- hilo D'-47 – J'-37

**IN, borna**

- puente X-29 – X-30
- hilo X-29 – J'-27

**IN, nodo de los diodos**

- puente R-29 – S-29
- puente S-28 – S-29
- puente S-29 – T-29
- hilo S-28 – Y-20

**Entrada, entre inversores**

- hilo Y-19 – Y-22

**Entrada, hacia GPIO35**

- hilo Y-21 – A'-20

**FILTRO**

- puente Q-28 – Q-29

**PULL-UP**

- puente X-31 – Y-31

**5 V para el sensor**

- puente I'-17 – J'-17

Total: 31 puentes y 59 hilos.

## Orden de montaje

1. Bajas primero: resistencias, diodos, fusibles y condensadores (el electrolítico, con su polaridad), con las
   resistencias y los diodos tumbados contra la placa.
2. Los dos IRL510, las bornas y los pines de JP1 y JP2.
3. Puentes y hilos de la alimentación y la masa.
4. **Antes de soldar la ideaspark**, con el multímetro: que +5V, +3V3 y GND no estén en corto entre sí, y continuidad
   de cada red soldada hasta ahora, contra la lista de arriba. Sin la ideaspark se mide más limpio, y un fallo se
   arregla sin tener que desoldarla.
5. La ideaspark, con el calce puesto: comprobar antes que el cable USB entra hasta el fondo con ella pinchada. Soldar
   primero dos pines de esquinas opuestas, mirar que queda paralela y en su sitio, y luego el resto. Quitar el calce
   y recortar los pines por la cara de soldadura a 1–2 mm (por debajo pasan hilos).
6. **Antes de poner los chips:** con el USB conectado, +5V y +3V3 en los agujeros de las patillas 14 y 7 de U1 y U2
   (ver «Cómo se probará» en [`adaptador.md`](adaptador.md)).
7. Soldar los chips y el resto de hilos, y repasar la continuidad de las redes que faltaban.

## Lo que está por confirmar

- La primera letra de la izquierda (ver arriba) y, con las piezas en la mano, que cada una entra en sus agujeros
  (sobre todo los 330 Ω y 100 kΩ, que se han puesto a 4 agujeros, y los diodos P6KE33A y los 1N5819 de 5).
- Es un primer reparto: sobran sitio y huecos, así que se puede cambiar. Se vuelve a lanzar el script y se rehace todo.
