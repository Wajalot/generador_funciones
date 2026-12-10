# Guía de uso: qué es el generador y para qué sirve

En lenguaje llano. Escrita a partir de la explicación del 10/12/2026 y de las preguntas de Joseba. El detalle técnico está en `firmware/README.md` y en `docs/especificacion.md`.

## La idea en una frase

Es un aparato que **da golpecitos eléctricos (pulsos) a un ritmo exacto** y que, a la vez, **escucha y cuenta los pulsos** de otros aparatos. Tiene una **boca**, la salida (borna 22), y un **oído**, la entrada (borna 35).

Sirve porque muchísimos sensores hablan precisamente así, a pulsos:

- **Caudalímetro** (el YF-S201): cada pulso es un poquito de agua; cuanta más agua, más deprisa pulsa. Unos 450 pulsos por litro, y 7,5 pulsos por segundo por cada litro por minuto.
- **Anemómetro** de estación meteorológica: un pulso por vuelta de las cazoletas.
- **Pluviómetro** de cazoleta: un pulso cada vez que se vuelca, unos 0,28 mm de lluvia.
- **Contador de luz** con salida de pulsos: típicamente 1.000 pulsos por kWh.
- **Ventilador** de ordenador: dos pulsos por vuelta.
- **Rueda** de bici con imán: un pulso por vuelta.

Son valores típicos: el de cada aparato está en su hoja de datos.

El generador puede **hacerse pasar por cualquiera de ellos** (la boca) o **leerlos de verdad** (el oído). La boca y el oído son independientes: se puede simular un sensor y leer otro a la vez. Y uniendo la boca con el oído (un cable de la 22 a la 35), el aparato se comprueba a sí mismo.

## Dos palabras que salen todo el rato

- **Frecuencia:** cuántos pulsos por segundo (Hz). 37,5 Hz son 37,5 pulsos cada segundo.
- **Ciclo de trabajo:** qué parte de cada pulso está «encendida». Con el 50 %, mitad encendido y mitad apagado; con el 10 %, un toque cortito. Con el **100 %**, la salida se queda encendida todo el rato: una línea plana, sin pulsos y sin nada que contar. Con el 0 %, la línea plana apagada. Por eso el generador no acepta una ráfaga con 0 ni con 100 %.

## La boca: hacerse pasar por un sensor (o dar órdenes)

Dos formas de hablar:

- **Continuo:** pulsos sin parar a un ritmo fijo, hasta que se le dice que pare.
- **Ráfaga:** exactamente N pulsos, y se calla. Ni uno más ni uno menos, de 1 a un millón (comprobado con el analizador lógico).

### Ejemplo 1: probar el nodo del caudalímetro sin agua

Es para lo que nació. Se quita el caudalímetro y **la boca ocupa su lugar**: se conecta la salida 22 a la entrada del nodo y se unen las masas. El nodo recibe los pulsos como si pasara agua, y se puede programar y probar toda su lógica (litros, caudal, alarmas, cortes) sin agua.

| Para simular | Se pide al generador |
|---|---|
| Una fuga pequeña (0,1 L/min) | 0,75 Hz |
| Un grifo normal (5 L/min) | 37,5 Hz |
| El máximo del sensor (30 L/min) | 225 Hz |
| Exactamente 1 litro | Una ráfaga de 450 pulsos |
| Exactamente 10 litros | Una ráfaga de 4.500 pulsos |

Así se responden preguntas que con agua real son un rollo: ¿salta la alarma de fuga con un goteo?, ¿si pasan 10 litros, el nodo apunta 10,00?, ¿qué pasa si el agua se corta de golpe? Y la prueba es **repetible**: cada vez que cambia el programa del nodo, se le pasa la misma batería y se comparan los resultados.

Un aviso: el generador da una señal **perfecta**, siempre igual. El sensor real tiene sus imperfecciones (burbujas, turbulencias, ruido de un cable largo), así que la prueba final se hace una vez con agua de verdad.

### Ejemplo 2: dosificar con una bomba (química)

Un motor paso a paso avanza un pasito por cada pulso que recibe su driver. Un motor típico con su driver da una vuelta con 3.200 pulsos. Montado en una **bomba peristáltica**, y sabiendo cuántos mL saca por vuelta (se mide una vez), **una ráfaga dosifica una cantidad exacta**. El ritmo de los pulsos marca lo deprisa que echa.

### Ejemplo 3: mover un servo de modelismo (física)

Un servo entiende pulsos 50 veces por segundo, y su posición depende de lo largo que sea cada pulso. A 50 Hz, el ciclo de trabajo del 5 % lo lleva a un extremo, el del 7,5 % al centro y el del 10 % al otro extremo (más o menos: cada servo tiene su recorrido).

### Ejemplo 4: estroboscopio (física)

Un LED que destella al mismo ritmo al que gira un ventilador hace que el ventilador **parezca quieto**. A 1.200 vueltas por minuto, que son 20 por segundo, se pone a 20 Hz con un ciclo de trabajo cortito (5 %). A 19,9 Hz parece girar muy despacio. Sirve para medir la velocidad de algo que gira sin tocarlo. El LED necesita un transistor de por medio: la boca sola no tiene fuerza para encenderlo.

### Ejemplo 5: comprobar la domótica

Con un contador de luz de pulsos metido en la domótica, una ráfaga de 1.000 pulsos debería apuntar **1 kWh exacto**. Si apunta otra cosa, el fallo está en la configuración.

## El oído: leer sensores de verdad

La entrada mide **cuántos pulsos** han llegado en total, **a qué ritmo** llegan y, si van despacio (hasta unos 2.000 por segundo), **su ciclo de trabajo**.

### Ejemplo 6: calibrar un caudalímetro real

El YF-S201 dice «450 pulsos por litro», pero cada unidad se desvía algo, y no es igual de fiel con poco chorro que con mucho (con poco suele contar de menos). Para saber cómo es el tuyo, el sensor real va **a la entrada 35** (no a la 22):

1. Se pone el contador a cero y se pasa **una jarra medida de 1 litro**. El total es el número real de pulsos por litro. Mientras pasa, el oído da también el ritmo, y con él se sabe a qué caudal se ha medido.
2. Se repite a unos cuantos caudales (por ejemplo 1, 3, 5, 10 y 20 L/min), cada uno tres veces, para ver si repite.
3. Con esos puntos se hace una **tabla de calibración** que el nodo guarda en su configuración y entre cuyos puntos interpola. Es más sencillo y más robusto que ajustar una ecuación.

⚠️ **Antes de conectarlo:** el YF-S201 se alimenta a 5 V y su salida suele dar pulsos de 5 V, que pueden romper el ESP32. Hasta que esté el adaptador:

- se mide con el multímetro la tensión de la salida, con el sensor alimentado, girando la turbina a mano o soplando;
- si llega a unos 5 V, un divisor de dos resistencias (10 kΩ y 20 kΩ) la deja en 3,3 V;
- si la salida solo «tira a masa», necesita además una resistencia a 3,3 V, porque la entrada 35 no tiene una propia;
- masas unidas, siempre.

### Ejemplo 7: frecuencímetro de banco

Para saber a qué ritmo pulsa cualquier circuito propio (un oscilador, un ventilador, la salida de otro microcontrolador): se conecta a la entrada y se lee en la pantalla.

## Un ejemplo en el riego: el chequeo de un sector

Con el generador, una batería USB y el móvil (por la red de respaldo del generador), en el jardín:

- **El oído vigila la tubería.** El caudalímetro de la tubería general va a la entrada 35, con el divisor:
  - **Todas las válvulas cerradas:** el total no debe moverse. Si cuenta, hay una **fuga**. Dejándolo una noche, por la mañana se sabe cuántos litros se han perdido.
  - **Se abre un sector** y se apuntan sus litros por minuto. Si un mes después da menos, hay **goteros atascados**; si da más, una **tubería rota** o un gotero arrancado.
  - Así se conoce el **consumo real** de cada sector, para ajustar los tiempos de riego.
- **La boca pone a prueba el controlador.** La salida 22 se hace pasar por el caudalímetro ante el controlador de riego, para comprobar sus defensas sin romper nada:
  - 30 L/min con el sector abierto (una tubería reventada): ¿cierra la válvula?;
  - cero pulsos con la válvula abierta (no llega agua): ¿avisa?;
  - una ráfaga de 4.500 pulsos (10 litros): ¿lo apunta bien?

⚠️ **El generador nunca se conecta a las electroválvulas**, que van a 24 V de alterna. Solo a sensores y a entradas de nodos.

### Por qué no dejar generadores fijos en el riego

Se planteó (10/12/2026) dejar uno fijo en la central, en modo demo, y otro junto a los caudalímetros, alimentados con la solar. Se descartó, por estos motivos:

- **En la central no hace falta otro aparato.** La central puede llevar su propio **modo prueba** en el programa, que se invente los pulsos por dentro. Para probar también el cable y la entrada, basta una patilla libre unida a su propia entrada con una resistencia. Además, un simulador conectado para siempre a la instalación real podría, por un fallo o un olvido, meter pulsos falsos: la central creería que pasa agua y **taparía una fuga de verdad**, o cortaría un sector sin motivo.
- **Junto a los caudalímetros no verificaría nada nuevo.** Leería los mismos pulsos del mismo sensor que ya lee el nodo; si el sensor miente, los dos mienten igual. La referencia independiente buena es **el contador general del agua**: si la suma de los sectores no cuadra con él, hay una fuga o un caudalímetro que mide mal. Y vigilar la tendencia de cada sector, con avisos, es programa en la central y en el servidor.
- **La solar no le va.** Este aparato tiene la WiFi siempre encendida y la pantalla iluminada: gasta bastante más que un nodo pensado para panel solar. Además, no tiene caja estanca y su entrada aún no está protegida.

El generador se queda como **herramienta portátil**: en el banco para desarrollar y, cuando haga falta, al jardín (al poner en marcha la instalación, tras un cambio o para diagnosticar algo).

## Cómo se maneja hoy

1. Se conecta la boca o el oído al circuito y **se unen las masas**.
2. Se le dan órdenes de texto desde el PC, por USB o por WiFi (puerto 5025 de la 10.50.0.11):
   - `FREQ 37.5`: ritmo de 37,5 pulsos por segundo;
   - `DUTY 50`: ciclo de trabajo del 50 %;
   - `START` y `STOP`: arrancar y parar;
   - `BURST 450`: una ráfaga de 450 pulsos;
   - `COUNT` y `COUNT CLEAR`: ver la cuenta de la entrada y ponerla a cero;
   - `STATUS`: lo que está haciendo la salida.
3. Se mira el resultado en el circuito y en la pantalla:
   - **arriba, lo que sale**, sobre verde si está en marcha y rojo si está parado. Son valores calculados: los que salen de verdad tras el redondeo;
   - **en medio, lo que lee la entrada**, medido;
   - **abajo, la IP**.

Con la app del móvil, **iBGenP**, se hace lo mismo con botones:
- arriba ves lo que sale, en verde o rojo como en la pantalla de la placa;
- debajo, lo que lee la entrada;
- luego los mandos: frecuencia, ciclo de trabajo, Marcha, Paro y ráfaga.

En «Perfiles» guardas ajustes con nombre («caudal 5 L/min», «fuga», «1 litro») y los arrancas con un toque. La calculadora del caudalímetro te dice cuántos Hz son 5 L/min, o cuántos pulsos son 2 litros, para tu sensor. Los perfiles son los mismos en el PC y en el móvil: los guarda el generador, y cada app los recoge al conectarse. La app solo se conecta mientras la tienes en pantalla. Y con un pequeño programa en el PC se pueden encadenar pruebas solas.

## ¿Hace falta el analizador lógico?

**Para usar el generador, no.** El analizador fue el árbitro externo para demostrar que el generador dice la verdad, y ya lo demostró: lo que enseña es lo que sale, con un error de unas 50 partes por millón. Es como un reloj que se desvía un segundo cada cinco horas y media. Al lado del ±10 % de un caudalímetro, no es nada.

**Sigue haciendo falta en tres casos:**

- **cuando se toca el programa del generador**, para repetir las pruebas y confirmar que no se ha roto nada (el 10/12/2026 cazó un fallo que solo apareció al añadir la pantalla);
- **para ver la forma de una señal en el tiempo**, no solo sus números: cada pulso, si hay alguno raro, o cómo van dos señales una respecto a la otra;
- **para espiar las conversaciones de los nodos**, como lo que un sensor le dice al microcontrolador. Eso el generador no lo hace.

Lo analógico (ondas suaves, filtros, respuesta en frecuencia) es cosa del ADALM2000.

## Límites, para no llevarse sustos

- **Solo pulsos de encendido y apagado**, a 3,3 V y hasta 40.000 por segundo. Ondas senoidales, no.
- **La boca tiene muy poca fuerza:** da la señal, no mueve cosas. Un motor, un relé o un LED potente necesitan un transistor o un driver de por medio.
- **El oído solo aguanta 3,3 V.** Más tensión puede romper el ESP32. Hasta que esté el adaptador, solo señales de 3,3 V, o con un divisor.
- **Una sola salida** por ahora. La segunda, para señales dobles tipo encoder, queda para cuando haga falta.
