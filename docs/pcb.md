# La PCB del adaptador

**Estado:** diseñada el 21/12/2026, comprobada en papel y **pedida a JLCPCB el 24/12/2026** (5 placas, envío de 10
a 12 días laborables; cómo se pidió, en [Cómo pedirla](#cómo-pedirla-en-jlcpcb)). Los interruptores, comprados el
mismo día. El
circuito, las bornas y la lista de piezas están en [`adaptador.md`](adaptador.md); aquí, la placa.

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
Las bornas alternan A y B (A·OC, B·OC, A·5V…), así que algunos cruces son inevitables. Se hacen sin vías: la pista
baja a la otra cara por una patilla pasante y sube por otra. Por debajo van 59 mm de pista, casi todo los dos raíles
de los diodos de protección (+5V y +3V3) y el tramo de A que pasa bajo la alimentación de 3,3 V.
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

**La prueba en papel.** Imprimir `adaptador_1a1.pdf` **al 100 %** (sin «ajustar a la página») y medir la raya de
50 mm. Después, pinchar en el papel las piezas que haya: sobre todo las tiras con la ideaspark encima, los fusibles,
el electrolítico (C2: las fuentes dan 2,0 o 2,5 mm entre patas, y la huella está a 2,5) y las bornas.

**Hecha el 24/12/2026, todo encaja.** La raya, medida con calibre, da 50 mm. Sobre corcho entraron en su sitio la
ideaspark en sus tiras (USB por el borde, antena sobre el hueco), los dos chips, C1–C4, los diodos, los P6KE33A, los
IRL510, los fusibles y las bornas, y una resistencia de muestra (el resto son iguales). Solo faltaron los
interruptores, que no había: están comprobados contra la hoja de datos.

**Los interruptores, ya comprobados** (22/12/2026) contra la hoja de datos de C&K (serie OS, página I-42, la del
OS102011MA1QN1):

- **La huella cuadra:** tres patillas a 2,0 mm (agujeros de 0,8 mm en la hoja; la huella los hace de 0,9), dos patas
  de sujeción de 1,5 mm separadas 8,2 mm, el cuerpo de 8,6 mm y la palanca asomando por el borde.
- **El lado del ON también:** en la posición 1, con la palanca hacia el extremo de la patilla 1, se unen la 1 y el
  común (la 2). La función va en la patilla 1 (R11 en PULL-UP, C4 en FILTRO), así que ON es ese extremo, el de abajo,
  hacia las bornas, que es donde lo pone la serigrafía.

Hay que comprar ese modelo exacto (o el `…QN1C`, igual pero con la palanca para más temperatura): otro interruptor
deslizante, aunque se parezca, puede tener las patas a 2,54 mm o la palanca en otro sitio. El `…QS1` es la versión
que une las tres patillas un instante al cambiar; aquí no hace daño, pero no hace falta.

## Cómo pedirla en JLCPCB

En jlcpcb.com, «Pedir ahora» (o «Cotizar ahora» en la página de PCBs FR-4) y «Añadir archivo Gerber», con
`adaptador_jlcpcb.zip`. Lee él solo las dos capas y el tamaño (100 × 100 mm), y enseña la placa en 2D, en 3D y por
capas: conviene mirarla antes de seguir.

Las opciones, con los nombres de su web en español el 22/12/2026 (pueden cambiar):

| Opción | Qué poner |
|---|---|
| Material base | FR-4 |
| Capas, Dimensiones | 2 y 100 × 100 mm: los lee del zip |
| Cantidad | 5 (el mínimo) |
| Tipo de producto | Electrónica industrial/de consumo |
| Diseño diferente | 1 |
| Formato de entrega | PCB individual |
| Grosor de PCB | 1.6 mm |
| Color de PCB, Serigrafía | Verde y blanca (el verde es el más barato y el más rápido) |
| Tipo de material | FR4 TG135 |
| Acabado superficial | **HASL (con plomo)**, que va con el estaño de Joseba (Sn60Pb38Cu2) y no sube el precio. **No OSP**, que viene marcado: es una capa orgánica que pierde soldabilidad con los meses, y de las 5 placas se guardan 4 |
| Peso exterior de cobre | 1 oz |
| Vía cobertura y las otras opciones de vías | Como vengan: la placa no tiene vías |
| Tamaño mínimo del orificio | Como venga (0,3 mm): el agujero más pequeño de la placa es de 0,8 mm |
| Tolerancia del contorno | ±0,2 mm (Regular) |
| Confirm Production file | Yes, si se quiere ver y aprobar los ficheros como los ha preparado su ingeniería antes de fabricar. El pedido del 24/12/2026 fue con No (se quedó así sin querer): no hace falta, porque su ingeniería los revisa igual y pregunta por correo si algo no le cuadra |
| Marca en PCB | **Eliminar marca**: no imprimen su número de pedido. El 22/12/2026 era gratis |
| Prueba eléctrica | Prueba completa de la sonda voladora |
| Dedos de oro, agujeros almenados, Edge Plating, Blind Slots, UL Marking, Humidity Indicator Card | No |
| Ensamblaje de PCB, Plantilla | Desactivados: la montamos nosotros, y todo es de agujero pasante |

**El precio, el 22/12/2026:** 1,87 € las 5 placas (es una oferta), en 2 días de fabricación, y un cupón de
bienvenida lo descontaba entero. El envío elegido es **Global Standard Direct Line**, por IOSS (JLCPCB cobra el IVA
al pagar), de 10 a 12 días laborables, por 1,50 $. El pago sumaba además **6,16 $ de «Derechos e impuestos
aduaneros»**, que JLCPCB cobra por adelantado: 0,74 $ de IVA, 3,25 $ del arancel provisional que la UE cobra a los
paquetes pequeños desde julio de 2026 y 2,17 $ de la tasa de gestión de la Unión (desde noviembre de 2026). Con eso
están pagados los tres cargos de la UE; que la empresa de reparto no cobre nada más al entregarlo no está
garantizado, aunque no debería. Los envíos rápidos (DHL, UPS, FedEx) eran bastante
más caros, y sin DDP cobran a la entrega el arancel, su gestión y, en España, un recargo por el control RAEE.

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

  Con `--proyecto`, escribe la placa en el proyecto y lo que se entrega en `fabricacion/`, pero solo lo que cambia.
  La placa sale igual byte a byte en cada pasada. Lo único que varía es la fecha que KiCad pone en los Gerber, que
  no cuenta al comparar, y el ruido de las vistas en 3D, que se copian solo cuando cambia la placa. Así, si git
  marca un cambio en `fabricacion/`, es que la placa ha cambiado de verdad.
- **`genera_placa.py`**: dónde va cada pieza (`PLACE`), el contorno, los agujeros y la serigrafía.
- **`rutas.py`**: el enrutador, escrito para esta placa:
  - va por una rejilla de 0,635 mm;
  - le cuesta cada codo y cada vía (una vía, como 25 mm de pista: así cruza por las patillas pasantes);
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
