# La PCB del adaptador

**Estado:** diseñada el 21/12/2026, **sin pedir**. Antes de pedirla faltan dos comprobaciones (ver
[Antes de pedirla](#antes-de-pedirla)). El circuito, las bornas y la lista de piezas están en
[`adaptador.md`](adaptador.md); aquí, la placa.

## Cómo es

![La placa vista desde arriba, en 3D](../hardware/adaptador/fabricacion/render_arriba.png)

- **100 × 100 mm, dos caras, todo de agujero pasante.** 100 × 100 es el tamaño más grande al precio mínimo de JLCPCB.
- **La ideaspark va enchufada arriba**, en dos tiras hembra de 15 pines (J1), con la pantalla hacia arriba y el USB
  saliendo por el borde izquierdo. Bajo su antena, la placa tiene un hueco: ni cobre ni fibra debajo.
- **Las bornas, delante**, con los cables entrando por el borde: colector abierto, 5 V, 3,3 V, 5 V para un sensor y
  entrada. Cada etapa de salida va en una columna justo encima de su borna.
- **Los dos interruptores, PULL-UP y FILTRO, en el borde derecho**, con la palanca asomando.
- **Cuatro agujeros M3**, para patas o separadores. El de arriba a la izquierda va algo más abajo, porque la esquina
  queda bajo la ideaspark.
- **La serigrafía** dice:
  - el nombre de cada borna y de cada interruptor, con ON y OFF;
  - en la esquina libre de arriba a la derecha, los límites de cada borna;
  - entre las tiras de la ideaspark (se ve al montar, antes de enchufarla), el valor de cada pieza.

Las pistas van en filas y columnas, con las esquinas a 45°, y la cara de abajo es casi entera un plano de masa.
Las bornas alternan A y B (A·OC, B·OC, A·5V…), así que algunos cruces son inevitables: hay 7 vías, y 48 mm de
pista por debajo, sobre todo los dos raíles de los diodos de protección.
La vista con cada red de su color (en discontinuo, lo que va por abajo) está en
[`vista.png`](../hardware/adaptador/fabricacion/vista.png).

**Los IRL510 van de espaldas a propósito:** su aleta metálica es el drenador, que llega a 24 V. Así mira al diodo
de protección, que está en el mismo drenador, y no a las resistencias de puerta: si se doblan, no pasa nada.

## Los ficheros

En [`hardware/adaptador/fabricacion/`](../hardware/adaptador/fabricacion/):

| Fichero | Para qué |
|---|---|
| `adaptador_jlcpcb.zip` | Lo que se sube a JLCPCB: los Gerber y los taladros |
| `adaptador_1a1.pdf` | La placa a tamaño real en un A4, para la prueba en papel |
| `render_arriba.png`, `render_abajo.png` | Cómo queda, en 3D |
| `vista.png` | Las pistas, cada red de su color |

La placa en sí es [`hardware/adaptador/adaptador.kicad_pcb`](../hardware/adaptador/adaptador.kicad_pcb), en el mismo
proyecto de KiCad que el esquema.

## Antes de pedirla

1. **Hacia qué lado es ON en los interruptores.** Está **sin comprobar**: no se pudo leer la hoja de datos del
   C&K OS102011MA1QN1 (la web de Littelfuse bloquea las descargas automáticas). La serigrafía pone ON en el extremo
   de la patilla 1, que es lo normal: el contacto se mueve con la palanca y une el común (2) con la patilla del lado
   hacia el que la empujas. Se comprueba en la hoja de datos (enlace en la ficha de Farnell 1201431) o, con un
   interruptor en la mano, con el polímetro en continuidad. Si fuera al revés, se cambia `ON_AT_PIN1` en
   `genera_placa.py` y se vuelve a generar.
2. **La prueba en papel.** Imprimir `adaptador_1a1.pdf` **al 100 %** (sin «ajustar a la página») y medir la raya de
   50 mm. Después, pinchar en el papel las piezas que haya: sobre todo las tiras con la ideaspark encima, los
   fusibles, el electrolítico (C2: las fuentes dan 2,0 o 2,5 mm entre patas, y la huella está a 2,5) y las bornas.

## Cómo pedirla en JLCPCB

En jlcpcb.com, «Order now», y se sube `adaptador_jlcpcb.zip`. Lee él solo el tamaño (100 × 100 mm) y las dos caras.
Del resto del formulario, lo que hace falta:

| Opción | Qué poner |
|---|---|
| Base Material | FR-4 |
| Layers | 2 |
| PCB Qty | 5 (el mínimo) |
| PCB Thickness | 1.6 mm |
| PCB Color | El que guste (el verde suele ser el más barato y el más rápido) |
| Surface Finish | HASL (con plomo) para soldar a mano con estaño de plomo; LeadFree HASL si se suelda sin plomo |
| Outer Copper Weight | 1 oz |
| Mark on PCB (el número de pedido) | «Specify a location»: va en el hueco de la cara de abajo donde pone JLCJLCJLCJLC |

Lo demás, como venga. Los nombres de las opciones son los de su formulario a finales de 2026 y pueden cambiar. **El
precio no está comprobado:** la cifra de unos 15 € más el envío es la que vio Joseba.

## Cómo montarla

De lo más bajo a lo más alto, para que la placa apoye bien en la mesa al soldar cada pieza:

1. Las resistencias.
2. Los diodos. **Ojo a la banda**, que es el cátodo y va donde la serigrafía marca la «K»: 1N4148 (D11, D12),
   1N5819 (D1–D8) y P6KE33A (D9, D10).
3. Los condensadores de 100 nF (C1, C3, C4).
4. Los chips, **con la muesca como en la serigrafía**: el 74(A)HCT125 en U1 y el 74HC14 en U2. Van soldados, sin
   zócalo.
5. Los fusibles (F1–F3) y el electrolítico C2, **con la pata larga (+) en el agujero cuadrado**.
6. Los IRL510, con la aleta hacia la franja marcada de la serigrafía (hacia las bornas).
7. Las tiras hembra de J1: se sueldan **con la ideaspark enchufada**, para que queden rectas y a la medida.
8. Las bornas y los interruptores.

Después, las pruebas de [`adaptador.md`](adaptador.md#cómo-se-probará-una-vez-montado). Antes de enchufar nada, con el
polímetro: que no haya continuidad entre +5V, +3V3 y GND.

## Cómo se genera

Todo sale del esquema, con scripts de [`hardware/adaptador/`](../hardware/adaptador/):

- **`fabrica.py`** hace la cadena entera en medio minuto:
  - la placa con las piezas colocadas;
  - las pistas;
  - el DRC de KiCad, comprobando también la placa contra el esquema (tiene que salir a cero, o se para);
  - los Gerber y los taladros, el PDF a tamaño real y las vistas en 3D.

  Con `--proyecto`, escribe la placa en el proyecto y lo que se entrega en `fabricacion/`.
- **`genera_placa.py`**: dónde va cada pieza (`PLACE`), el contorno, los agujeros y la serigrafía.
- **`rutas.py`**: el enrutador, escrito para esta placa:
  - va por una rejilla de 0,635 mm;
  - le cuesta cada codo y cada vía;
  - la cara de abajo le sale cara, para que quede de plano de masa;
  - las masas van por planos en las dos caras.
- **`busca_placa.py`**: una búsqueda automática de la colocación. Da cifras algo mejores, pero deja las piezas
  desordenadas, así que se quedó la colocación a mano. Sirve para probar ideas.
- **`genera_huellas.py`**: las dos huellas propias. El fusible va con las medidas de su hoja de datos. La ideaspark,
  con las que tomó Joseba el 21/12/2026: 60 × 31,5 mm, el pin 1 a 11 mm del borde del USB y 7 mm de antena.

**No se edita la placa a mano en KiCad:** la siguiente vez que se genere, se perdería el cambio. Se cambia el script
y se vuelve a generar. Para mirarla, abrirla en KiCad sí, claro.

Reglas, para que JLCPCB la haga sin pegas (están en `adaptador.kicad_pro`, y el DRC de KiCad comprueba las mismas):

| Regla | Valor | El límite de JLCPCB, en dos caras |
|---|---|---|
| Separación entre cobres | 0,25 mm | 0,127 mm |
| Pistas de señal / de alimentación | 0,3 / 0,45 mm | 0,127 mm |
| Vías (diámetro / taladro) | 0,7 / 0,35 mm | taladro de 0,3 mm |
| Cobre al borde | 0,5 mm | 0,3 mm |
| Texto de serigrafía (alto / trazo) | 1,0 / 0,15 mm | 1,0 / 0,15 mm, para que se lea |

Los límites de JLCPCB son los de su web de capacidades, de memoria y sin comprobar de nuevo. Se ha dejado margen de
sobra en todos.

En `adaptador.kicad_dru` hay una regla de más: **las patillas de masa pueden ir con un solo radio de alivio térmico
por cara**. Todas son pasantes y se unen al plano por las dos caras. En dos de ellas (U1.7 y U1.13), las pistas no
dejan sitio para el segundo radio por arriba, pero por abajo van completas.

La placa perforada del plan A (descartado) está en
[`hardware/montaje/perforada.kicad_pcb`](../hardware/montaje/perforada.kicad_pcb), fuera del proyecto.
