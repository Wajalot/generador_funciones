# Adaptador de salida y entrada

**Estado:** diseño del 10/12/2026, sin montar ni probar. Va en una PCB de JLCPCB, diseñada el 21/12/2026 y sin
pedir aún ([`pcb.md`](pcb.md)), con la ideaspark enchufada en ella y dos interruptores en lugar de los jumpers. El
esquema en KiCad está en [`hardware/adaptador/`](../hardware/adaptador/) (ver [El esquema en KiCad](#el-esquema-en-kicad)). Sustituye al
borrador de la especificación (apartado 4.3) y de la lista de materiales (apartado 2); al final se explica qué cambia y
por qué.

## Para qué sirve

La placa del generador solo sabe dar y leer señales de 3,3 V, con muy poca fuerza, y **sus pines se rompen con 5 V**.
El adaptador se pone en medio, entre la placa y el circuito que se prueba, y hace cuatro cosas:

1. **Saca la señal a 3,3 V o a 5 V**, según lo que espere el circuito. Así, el generador puede hacerse pasar por un
   sensor de 3,3 V (un ESP32) o de 5 V (un Arduino).
2. **Saca la señal como «colector abierto», hasta 24 V y 100 mA.** El adaptador no pone tensión: solo conecta la línea
   a masa en cada pulso, y la tensión la pone el circuito. Así se comporta un caudalímetro como el YF-S201, y así se
   puede manejar un relé de 24 V de continua.
3. **Protege la entrada del contador:** admite señales de 3,3 V a 24 V, aguanta hasta ±30 V sin romper nada y limpia
   los flancos lentos o con ruido.
4. **Da 5 V para alimentar un sensor**, como el YF-S201, con un fusible que se rearma solo.

Todas las salidas aguantan un cortocircuito permanente. Las lógicas también aguantan tensiones externas de hasta ±12 V
por error de conexión.

## Las bornas

| Borna | Qué es | Límites |
|---|---|---|
| **A·3V3** | Salida A (GPIO22) a 3,3 V, de empuje (da los dos niveles) | 330 Ω en serie; para entradas de circuitos, no para mover cargas |
| **A·5V** | Salida A a 5 V, de empuje | 330 Ω en serie; ídem |
| **A·OC** | Salida A en colector abierto. **Va al revés:** cuando A·3V3 está en alto, A·OC conecta a masa | Hasta 24 V y 100 mA. El circuito pone la resistencia a su tensión (pull-up) |
| **B·3V3, B·5V, B·OC** | Lo mismo para la salida B (GPIO27), reservada para la cuadratura o el sincronismo | Hoy el firmware no la usa: queda en bajo (y B·OC, abierta) |
| **IN** | Entrada del contador (GPIO35) | De 3,3 a 24 V; aguanta ±30 V. Señales de continua: **nunca los 24 VAC** |
| **5V** | Alimentación para un sensor | Hasta 100 mA, con fusible rearmable |
| **GND** (varias) | Masa común | Siempre unida a la del circuito |

Dos interruptores deslizantes en la entrada (SW1 y SW2, con la palanca por el borde de la placa):

- **PULL-UP:** pone 10 kΩ de IN a 3,3 V. Hace falta con sensores de colector abierto o contactos secos (un interruptor
  de láminas). Con señales que ya dan los dos niveles no hace falta, pero tampoco estorba.
- **FILTRO:** añade un condensador que se come los rebotes de un contacto mecánico. Limita la entrada a unos
  100–200 Hz: apagarlo (OFF) para todo lo demás.

| Lo que se conecta a IN | PULL-UP | FILTRO |
|---|---|---|
| Señal que da los dos niveles: el generador del ADALM2000, A·3V3 o A·5V, un sensor con salida de empuje | da igual (en reposo, ON) | OFF |
| Sensor de colector abierto (muchos de efecto Hall), o la salida A·OC | **ON** | OFF |
| Contacto mecánico: láminas, pulsador, relé | **ON** | **ON** |

FILTRO sin PULL-UP no tiene sentido con un contacto: la entrada quedaría al aire mientras está abierto. Con los dos
en ON, al abrirse el contacto la entrada tarda unos milisegundos en subir (20 kΩ cargando 100 nF).

**En reposo** (decidido por Joseba el 18/12/2026): **PULL-UP en ON** y **FILTRO en OFF**.
- Con el PULL-UP en ON, la entrada no queda al aire cuando no hay nada en IN: lee un 1 fijo en vez de contar ruido.
  Con una señal que ya da los dos niveles no estorba: es una carga de 10 kΩ.
- El FILTRO no va en ON por defecto porque falsea la medida sin avisar: con él, todo lo que pase de unos 100–200 Hz
  se pierde, y el YF-S201 da 7,5 Hz por L/min. Se enciende solo para contactos con rebotes.
- Las pruebas mandan sobre esto: cada una dice cómo van los interruptores.
- **En la caja:** las dos palancas asoman por un lado, con «ON» y «OFF» grabados y el recordatorio al lado.
- En la placa perforada (descartada) eran dos jumpers, JP1 y JP2.

## Cómo se une a la placa

**En la PCB** (decidido por Joseba el 20–21/12/2026), la ideaspark va enchufada en la misma placa, sobre dos tiras
hembra de 15 pines (J1): una herramienta de una sola pieza, y la ideaspark sale sin soldador. De sus 30 pines se usan
siete:

| Ideaspark | J1 | Adaptador |
|---|---|---|
| VIN (5 V del USB) | 1 | +5V |
| 3V3 | 2 | +3V3 |
| GND (las dos) | 3 y 4 | GND |
| GPIO27 | 11 | B |
| GPIO35 | 21 | Salida de la entrada, ya limpia y a 3,3 V |
| GPIO22 | 28 | A |

Los impares son la fila de la izquierda y los pares la de la derecha, contados desde el extremo del USB y vistos
desde la pantalla, con el USB abajo.

**En la placa perforada** (plan A, descartado el 20/12/2026), el reparto, con los agujeros de cada pieza y los hilos,
está en [`montaje.md`](montaje.md).
Para moverlas con calma en KiCad, [`hardware/montaje/perforada.kicad_pcb`](../hardware/montaje/perforada.kicad_pcb)
es la placa de 10 × 15 cm con los 37 × 55 agujeros y cada pieza con las patas en su agujero y las redes asignadas
(la genera `hardware/montaje/genera_pcb.py`). Hasta el 21/12/2026 estaba en el proyecto del esquema, como
`adaptador.kicad_pcb`; ahora ese sitio es de la PCB, y la perforada va suelta, fuera del proyecto.

Ahí, J1 era una tira de seis pines (1 VIN, 2 3V3, 3 GND, 4 GPIO22, 5 GPIO27 y 6 GPIO35), y los scripts de la
perforada siguen usando esa numeración (`EXPECTED_PERFORADA` en `comprueba_red.py`).

## El esquema, por bloques

Tres chips y dos transistores, todo de agujero pasante:

- **U1, 74AHCT125**, alimentado a 5 V: sus entradas entienden los 3,3 V de la placa, y saca 5 V. Lleva las dos salidas de
  5 V y el mando de los dos transistores.
- **U2, 74HC14**, alimentado a 3,3 V: seis inversores con disparador Schmitt. Van dos en cadena para cada salida de
  3,3 V, y dos para la entrada.
- **Q1 y Q2, IRL510:** los transistores de colector abierto (MOSFET de canal N, 100 V).

Los chips van soldados, sin zócalo: el único que había en Farnell venía de Estados Unidos con recargo. Si una
conexión equivocada rompe uno, el ESP32 queda detrás, protegido. El chip roto se desuelda (o se le cortan las patillas
y se sacan una a una) y se pone el de repuesto.

En los dibujos, `▲` es un diodo con el cátodo hacia arriba. En los diodos de verdad, el cátodo es el lado de la
franja.

### 1. Alimentación

```
VIN de la placa ──●── +5V ── U1 (pin 14) y borna 5V (por F3)
                  │
               100 nF + 10 µF a GND, junto a U1

3V3 de la placa ──●── +3V3 ── U2 (pin 14), los diodos de 3,3 V y el PULL-UP
                  │
               100 nF a GND, junto a U2
```

**VIN, medido el 10/12/2026:** 4,65 V entre VIN y GND con el USB enchufado y la placa en marcha (con el SZ02). Entre
el USB y VIN hay un diodo, que se come unas décimas. El 74AHCT125 está garantizado desde 4,5 V, así que vale, pero con
poco margen. Un cable USB largo o un hub flojo pueden bajarla, y también los picos de corriente de la WiFi. Si en las
pruebas se viera por debajo de 4,5 V, los 5 V saldrían de una fuente aparte (la Kiprim), unida por la masa.

### 2. Salidas lógicas de 3,3 V (A y B, iguales)

```
                                   +3V3
                                    │
                                    ▲ 1N5819
                                    │
GPIO22 ──●──▷o──▷o──────────────────●──[330 Ω]──○ A·3V3
         │  dos inversores          │
      [100 kΩ]  de U2 (74HC14)      ▲ 1N5819
         │                          │
        GND                        GND
```

- La resistencia de 100 kΩ deja la línea en bajo mientras el ESP32 arranca y aún no la maneja. Así no salen pulsos
  falsos al encender. Va una por salida, en GPIO22 y en GPIO27.
- Los 330 Ω limitan la corriente de un cortocircuito a unos 9 mA en las de 3,3 V y 14 mA en las de 5 V. El chip
  aguanta 25 mA, así que el corto puede ser permanente.
- Los dos diodos sujetan la patilla del chip entre 0 y 3,3 V si alguien mete tensión por la borna. Con 12 V, la
  corriente se queda en unos 25 mA, que se van por el diodo hacia la alimentación, y la placa los gasta.

### 3. Salidas lógicas de 5 V (A y B, iguales)

Igual que las de 3,3 V, pero con una puerta de U1 (74AHCT125, con su OE a masa) y con los diodos a +5V:

```
                              +5V
                               │
                               ▲ 1N5819
                               │
GPIO22 ──▷ U1 (74AHCT125) ─────●──[330 Ω]──○ A·5V
                               │
                               ▲ 1N5819
                               │
                              GND
```

### 4. Colector abierto (A y B, iguales)

```
                                   ○ A·OC  ← aquí pone el circuito su pull-up (hasta 24 V)
                                   │
                                [F1: MF-R010]  fusible rearmable, 100 mA
                                   │
                                   ●──────────────┐
                                   │              │
                                 D │              ▲ P6KE33A (TVS)
GPIO22 ──▷ U1 ──[330 Ω]──●──── G  Q1 (IRL510)     │
        (74AHCT125)      │       S │              │
                      [100 kΩ]     │              │
                         │         │              │
                        GND       GND            GND
```

- U1 da 5 V a la puerta del transistor: con 5 V, el IRL510 conduce de sobra (0,54 Ω). Con los 3,3 V del ESP32 se
  quedaría a medias.
- Los 330 Ω suavizan la carga de la puerta para no forzar el chip (la puerta tarda unos 80 ns en cargarse, nada a
  40 kHz). Los 100 kΩ dejan el transistor apagado mientras
  no lo maneja nadie.
- **El fusible rearmable** corta si alguien conecta la borna directamente al positivo de una fuente: se calienta, se
  abre y vuelve solo al quitar el fallo. El IRL510 aguanta los amperios del cortocircuito durante lo que tarda en
  saltar.
- **El TVS** se come los picos: el de una bobina de relé al apagarse, o un error de conexión. Empieza a conducir hacia
  los 33 V, por encima de los 24 V de trabajo y muy por debajo de los 100 V del transistor.
- **Va al revés que las salidas lógicas:** el pulso es un rato «a masa». Para contar pulsos da igual (salen los mismos
  y a la misma frecuencia), pero el ciclo de trabajo queda invertido: un 30 % en A·5V es un 70 % en A·OC.
- **Con una bobina** (un relé) conviene un diodo en paralelo con ella, como siempre. El TVS es solo la red de seguridad.
- **La velocidad la pone el circuito:** la subida depende de su pull-up, del cable y de la capacidad del TVS y del
  transistor (varios cientos de pF). Con un pull-up de 10 kΩ, hasta unos pocos kHz; con 1 kΩ, hasta los 40 kHz. Para
  frecuencias altas, mejor las salidas lógicas.
- **A masa no llega a cero:** el fusible tiene unos ohmios. Con 100 mA, la línea baja a unos 0,8 V; con la corriente
  de una entrada lógica (1 mA), a unos milivoltios.

### 5. Entrada del contador

```
                       PULL-UP (SW1)
                 +3V3 ──[10 kΩ]──┐
                                 │           +3V3
                                 │            │
                                 │            ▲ 1N4148
                                 │            │
IN ○─────────────────────────────●──[10 kΩ]───●──▷o──▷o──[330 Ω]──► GPIO35
                                              │   dos inversores
                                              ▲ 1N4148  de U2 (74HC14)
                                              │
                                             GND
                       FILTRO (SW2): 100 nF del nodo a GND
```

- **Un solo rango para todo.** La resistencia de 10 kΩ y los dos diodos dejan la entrada del 74HC14 en unos 3,9 V
  como mucho (3,3 V más lo que cae en el 1N4148). Una señal de 5, 12 o 24 V llega al chip como un 1 limpio, y lo que
  entra de más (unos 2,6 mA con 30 V) se va a la alimentación de 3,3 V, que lo absorbe. Con 30 V, la resistencia
  disipa unos 0,07 W: vale cualquiera.
- **Por qué 1N4148 y no Schottky:** los Schottky pequeños de patillas (BAT85, BAT4x) ya no se fabrican. El 1N4148 cae
  más (unos 0,65 V frente a 0,35 V), así que la entrada del chip llega a unos 3,9 V, algo por encima de su máximo de
  3,8 V (3,3 + 0,5). La hoja de datos lo permite si la corriente por la patilla no pasa de 20 mA, y aquí, aunque el
  chip se la reparta con el diodo, no llega a 3 mA.
  Para eso se subió la resistencia de 4,7 a 10 kΩ.
- **El disparador Schmitt** (74HC14) decide con histéresis: típicamente, sube a 1 hacia 1,8 V y no vuelve a 0 hasta
  bajar de 1,1 V. Así, una señal lenta o con ruido da un solo pulso por flanco, y no varios.
- Va **hasta alrededor de 1 MHz** sin el filtro, según el cálculo: la resistencia de 10 kΩ y unos 15–20 pF de los
  diodos, el chip y el cableado redondean los flancos (unos 150–200 ns). Es lo que pide la especificación, y está por
  medir con el ADALM2000.
- Con dos inversores en cadena, la señal llega a GPIO35 sin invertir: el ciclo de trabajo que mide es el de verdad.
- Los umbrales cambian de un chip a otro. Para ir sobrado, el nivel bajo de la señal tiene que quedar por debajo de
  medio voltio, como en casi toda la lógica y los colectores abiertos.

### Patillas de los chips

**U1, 74AHCT125** (patilla 14 a +5V, patilla 7 a GND). Sus cuatro OE (1, 4, 10 y 13) van a GND, porque se activan
en bajo.

| Puerta | Entrada | Salida | Para |
|---|---|---|---|
| 1 | 2 ← GPIO22 | 3 | A·5V |
| 2 | 5 ← GPIO22 | 6 | Puerta de Q1 (A·OC), por 330 Ω |
| 3 | 9 ← GPIO27 | 8 | B·5V |
| 4 | 12 ← GPIO27 | 11 | Puerta de Q2 (B·OC), por 330 Ω |

**U2, 74HC14** (patilla 14 a +3V3, patilla 7 a GND):

| Cadena | Primer inversor | Segundo inversor | Para |
|---|---|---|---|
| A·3V3 | entrada 1 ← GPIO22, salida 2 | entrada 3, salida 4 | A·3V3 |
| B·3V3 | entrada 5 ← GPIO27, salida 6 | entrada 9, salida 8 | B·3V3 |
| Contador | entrada 11 ← nodo de IN, salida 10 | entrada 13, salida 12 | GPIO35, por 330 Ω |

**IRL510** (TO-220), mirándolo de frente con las letras hacia ti: puerta, drenador y fuente, de izquierda a derecha.
**La aleta metálica es el drenador:** que no toque nada, y nunca un disipador unido a masa.

### 6. 5 V para un sensor

```
+5V ──[F3: MF-R010]──○ 5V
```

Es suficiente para un YF-S201, que gasta unos 15 mA. Si se cortocircuita, el fusible salta. Antes de saltar puede
tirar un instante de la alimentación y reiniciar la placa, pero no se rompe nada.

## El esquema en KiCad

En [`hardware/adaptador/`](../hardware/adaptador/), para KiCad 9:

- `adaptador.kicad_sch`, el esquema, y `adaptador.pdf`, el mismo esquema para verlo sin KiCad;
- `genera_esquema.py`, que escribe el esquema con los símbolos de las bibliotecas de KiCad. Si un día se edita a mano
  en KiCad, el script deja de valer: lo sobrescribiría;
- `genera_huellas.py`, que escribe las dos huellas propias en `Generador.pretty`;
- `comprueba_red.py`, que saca la lista de conexiones con `kicad-cli` y la compara, red a red, con la de este
  documento. Así se cazó, al dibujarlo, un cable que ponía la entrada en corto a masa;
- `adaptador.kicad_pcb`, la PCB, con los scripts que la generan (`fabrica.py` y los suyos): ver [`pcb.md`](pcb.md).

Las huellas son las de la PCB: las de la biblioteca de KiCad para cada pieza de la lista, y dos propias, en
`Generador.pretty` (la biblioteca «Generador» de `fp-lib-table`), que escribe `genera_huellas.py`: el fusible MF-R010,
con las medidas de su hoja de datos, y la ideaspark, con las medidas que tomó Joseba el 21/12/2026. Los
interruptores son los C&K OS102011MA1QN1, con la huella de KiCad para esa pieza.

## Lista de piezas

Las referencias son las del esquema. Los códigos son de Farnell, buscados el 10/12/2026 (los mismos en sus webs
europeas); los precios, en el carrito. La referencia del fabricante sirve también en Mouser, TME o DigiKey.

| Ref. | Pieza | Referencia | Hacen falta | Código Farnell | Se piden |
|---|---|---|---|---|---|
| U1 | Buffer cuádruple, entradas TTL, a 5 V | TI SN74AHCT125N, DIP-14 (vale también un 74HCT125, como el CD74HCT125E) | 1 | 3119387 | 2 |
| U2 | Seis inversores Schmitt | TI SN74HC14N, DIP-14 | 1 | 3120458 o 9591125 | 2 |
| Q1, Q2 | MOSFET N de nivel lógico, 100 V, TO-220 | Vishay IRL510PBF | 2 | 9102779 | 2–3 |
| F1, F2, F3 | Fusible rearmable, 100 mA, 60 V | Bourns MF-R010 | 3 | 9350365 | 5 |
| D9, D10 | TVS de 33 V, 600 W, unidireccional | Multicomp Pro P6KE33A | 2 | 3288607 | 3 |
| D1–D8 | Schottky de 1 A (salidas lógicas) | 1N5819 (ST) | 8 | 9801219 | 10 |
| D11, D12 | Diodo de señal (entrada) | 1N4148 (Vishay 1N4148-TAP o Multicomp Pro) | 2 | 2889103 o 2675146 | 5 |
| R3–R7, R9, R13 | Resistencia 330 Ω, 1 %, 0,6 W | Vishay MRS25 | 7 | 9467327 | 10 |
| R11, R12 | Resistencia 10 kΩ, 1 %, 0,6 W | Vishay MRS25 | 2 | 9463976 | 10 |
| R1, R2, R8, R10 | Resistencia 100 kΩ, 1 %, 0,6 W | Vishay MRS25 | 4 | 9463895 | 10 |
| C1, C3, C4 | Cerámico 100 nF, 50 V, patas a 5,08 mm | KEMET C052C104M5R5CA | 3 | 2938787 | 5 |
| C2 | Electrolítico 10 µF, 25 V, patas a 2,5 mm | Panasonic ECA1EM100 | 1 | 1907125 | 2 |
| J2, J3, J4 | Borna de tornillo de 3 vías, 5,08 mm | Phoenix MKDS 1,5/3-5,08 | 3 | 3041530 | 3 |
| J5, J6 | Borna de tornillo de 2 vías, 5,08 mm | Phoenix MKDS 1,5/2-5,08 | 2 | 3041529 | 2 |
| SW1, SW2 | Interruptor deslizante acodado, SPDT, para el borde de la placa, **patas a 2,0 mm** (no vale otro: la huella es la suya) | C&K OS102011MA1QN1 | 2 | 1201431 | 3 |
| J1 | Dos tiras hembra de 15 pines, 2,54 mm, para enchufar la ideaspark | — | 2 | — | del cajón |
| — | La PCB, de dos caras | JLCPCB | 1 | — | 5 (el mínimo) |

- **Las piezas DIP**, no las de montaje superficial: los 74HC14D y 74HCT125D («D» al final) no caben en la PCB, que es
  de agujero pasante.
- **Si no hay SN74AHCT125N** (Farnell no tenía el 21/12/2026), valen el CD74HCT125E o el SN74HCT125N: mismas patas y,
  a 5 V, entradas que leen bien los 3,3 V. No valen el 74HC125 (sin la T, no ve los 3,3 V como un 1 seguro) ni el
  74LS125 (en alto no llega a 5 V).
- **Sin zócalos:** los chips van soldados (ver [El esquema, por bloques](#el-esquema-por-bloques)).
- **Las resistencias MRS25** se venden de diez en diez. Con un surtido de 1/4 W en el cajón, no hace falta pedirlas:
  sirven todas.
- **Los repuestos** (la columna «Se piden») son para lo que se puede romper con un error de conexión: los chips, los
  diodos y los fusibles. El tercer IRL510 es opcional.
- A ojo, unos 15–20 € en Farnell, más la PCB de JLCPCB.

## Límites y reglas de uso

- **Nada de corriente alterna**, ni los 24 VAC de las electroválvulas: ni en la entrada (su pico, de unos 34 V, pasa
  de lo que aguanta), ni en el colector abierto, que es solo para continua. Una electroválvula de 24 VAC se maneja con
  un relé, y el relé, con A·OC.
- **Masas unidas** siempre. La corriente del colector abierto vuelve por la masa del adaptador: el cable de masa del
  circuito, a la borna GND junto a A·OC, no a la placa.
- **Las salidas lógicas dan señal, no fuerza:** con 330 Ω en serie, una carga de 1 kΩ ya se come una cuarta parte de
  la tensión. Para un LED o un relé, el colector abierto.
- **Con el analizador lógico**, que admite como mucho unos 5 V: las salidas de 3,3 y 5 V van directas. A·OC, con su
  pull-up a 5 V o menos.

## Qué cambia respecto al borrador

| Borrador | Ahora | Por qué |
|---|---|---|
| 74LVC2T45 para los niveles, con un puente para elegir 3,3 o 5 V | 74AHCT125 a 5 V y 74HC14 a 3,3 V, con bornas separadas | El 74LVC2T45 solo existe en montaje superficial (hace falta un adaptador a DIP). Con bornas separadas no hay puente que olvidar |
| BSS138 o 2N7000 para el colector abierto | IRL510 con fusible rearmable | El 2N7000 a 5 V deja pasar unos cientos de mA en un cortocircuito a 24 V: se quemaría antes de que saltara el fusible. El IRL510 aguanta amperios |
| Entrada con dos rangos y un puente (decisión abierta 2) | Un solo rango, con diodos y disparador Schmitt | Los diodos hacen el trabajo del divisor para cualquier tensión, y el Schmitt fija el umbral con histéresis. Se cierra la decisión |
| — | Borna de 5 V para un sensor | Para el YF-S201 de las pruebas, sin otra fuente |

## Cómo se probará, una vez montado

1. Se monta como dice [`montaje.md`](montaje.md): todas las piezas; GND, +5V y +3V3 por tramos, midiendo cada uno
   con el SZ02 (continuidad, y que no haya corto con las anteriores); con el USB, +5V y +3V3 en las patillas 14 y 7
   de cada chip; y las señales por tandas, cada una con su prueba.
2. Con chips, sin nada conectado: a 1 kHz, medir con el SZ02 (en AUTO) la tensión media de A·3V3 y A·5V. Con un ciclo
   del 50 %, debe salir la mitad del nivel.
3. Con el analizador lógico en A·3V3, A·5V y A·OC (con 4,7 kΩ a 5 V): `tools/verify_signal.py` debe dar OK. En A·OC,
   con el ciclo invertido.
4. Lazo de vuelta: de cada salida a IN. `tools/verify_counter.py` y `tools/verify_bursts.py --lazo` deben dar OK.
   De A·OC a IN, con PULL-UP en ON.
5. Cortocircuitos: cada salida lógica a GND durante un minuto, y A·OC a 24 V de la Kiprim, con el límite de corriente
   a 0,5 A. Después, repetir el paso 3.
6. Cuando llegue el ADALM2000: los flancos y la frecuencia máxima de la entrada.
