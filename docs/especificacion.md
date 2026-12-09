# Especificación del generador — borrador para revisar

**Estado:** borrador del 09/12/2026, pendiente de revisar con Joseba. Las decisiones abiertas están al final. Las cifras marcadas como *objetivo* son metas de diseño que hay que medir; no son promesas.

## 1. Qué es y con qué criterio se diseña

Un generador de señales de banco propio, completo y verificado con instrumentos. Tiene que servir para los proyectos actuales (riego, humedad) y para los que vengan.

**Criterios:**
- **Versátil con márgenes, no «el número más alto en todo».** Cada especificación tiene un codo: hasta cierto punto el coste y la dificultad suben poco, y a partir de ahí se disparan. Cada cifra se pone en su codo, y aquí se explica dónde está.
- **Modular.** Motor, etapas de salida, entradas y panel van por separado, para que lo que haga falta mañana se añada sin rehacer lo demás.
- **Seguro por defecto.** Al encender, las salidas están apagadas, y cada perfil tiene límites de tensión: no se pueden meter 10 V en un nodo de 3,3 V por despiste.
- **Medido, no supuesto.** Cada especificación tiene su forma de verificarla (sección 9).

**Dónde compite y dónde no.** No compite en MHz con un generador comercial (un FY6900, o el generador de 25 MHz que traen algunos osciloscopios). Su terreno es otro:
- señales de baja frecuencia muy precisas y programables;
- pulsos y lógica con los niveles reales de cada sistema;
- ráfagas exactas;
- simulación de sensores (caudal, encoders, sensores analógicos lentos);
- control por script y uso portátil.

## 2. Usos que tiene que cubrir

| Uso | Qué pide |
|---|---|
| Caudalímetros de riego (YF-S201, FS400A) | Pulsos de 0,1 Hz a unos cientos de Hz, exactos; ráfagas de N pulsos («un litro exacto»); perfiles en L/min |
| Nodos de humedad | Tensión continua programable y rampas lentas, para simular un sensor analógico que se seca |
| Electrónica general (filtros, amplificadores, Schmitt, lógica) | Seno, cuadrada y triángulo con amplitud y offset; barridos; sincronismo para el osciloscopio |
| Estímulo-respuesta automático | Control por script; con el 6022BE por sigrok, diagramas de Bode |
| Sistemas de 12/24 V (coche, moto, automatización) | Salida en colector abierto hasta 30 V; entradas protegidas |
| Motores y encoders | Dos señales en cuadratura (A/B a 90°) |
| Experimentos de física y química | Seno de audio, dos canales con desfase (Lissajous), barridos |

## 3. Arquitectura

```
                 PC (scripts, GUI) ── USB ──┐
                                            │
┌───────────────────────────────────────────┴──┐  UART, 4 hilos   ┌─────────────────────┐
│ MOTOR: ESP32 clásico (DevKit)                │  (GND, 5 V,      │ PANEL: CYD          │
│  · temporizadores: pulsos, ráfagas (LEDC…)   │◄─────TX, RX)────►│  · pantalla táctil  │
│  · 2× AD9833 con reloj común (DDS)           │  mismo protocolo │  · encoder, botones │
│  · DAC de amplitud y offset                  │                  │  · microSD          │
│  · contador (PCNT), disparo, sincronismo     │                  └─────────────────────┘
└─────┬──────────────┬───────────────┬─────────┘
      │              │               │
  Etapa analógica  Etapa lógica   Entradas protegidas
  CH1, CH2 (BNC)   A, B, SYNC     CONTADOR, DISPARO (BNC)
```

- **El motor es el instrumento.** Se controla igual desde el PC que desde el panel, con el mismo protocolo, y se puede verificar él solo.
- **El panel es un cliente más.** Si la interfaz se cuelga, la salida no se entera.
- **Por qué dos placas.** Todo esto pide unos 20 pines; la CYD sola da 7 limpios. Las órdenes lentas (relés, selección de niveles, LEDs) van por un expansor I2C, para no gastar pines del motor.

## 4. Salidas analógicas CH1 y CH2

| Parámetro | Objetivo | Por qué ahí | Cómo (orientativo) |
|---|---|---|---|
| Formas | Seno, triángulo, cuadrada, pulso, DC; arbitraria más adelante | Lo que se espera de un generador de funciones | AD9833 para seno, triángulo y cuadrada; el pulso sale del temporizador del motor por la misma etapa |
| Seno | 0,1 Hz – 1 MHz con especificación completa; usable hasta ~5 MHz, con menos amplitud y pureza | 1 MHz cubre audio, ultrasonidos, filtros y sensores. Por encima hacen falta filtros de reconstrucción más finos, amplificadores más rápidos y un PCB cuidado | AD9833 con reloj de 25 MHz (llega a 12,5 MHz teóricos) |
| Triángulo | 0,1 Hz – 100 kHz | Por encima se nota el escalonado del DDS | AD9833 |
| Cuadrada | 0,1 Hz – 1 MHz, duty del 50 %; flancos < 100 ns a amplitud máxima (*objetivo*) | La cuadrada con duty variable y flancos rápidos es trabajo de las salidas lógicas | Salida de signo del AD9833, o pulso del motor |
| Resolución de frecuencia | 0,1 Hz | | Registro de 28 bits del AD9833 |
| Ventana de salida | **±10 V en alta impedancia** (±5 V sobre 50 Ω): hasta 20 Vpp, offset dentro de la ventana. *Decisión abierta: ver sección 11* | Es el estándar de los generadores comerciales e incluye el 0–10 V industrial | Tensiones de ±15 V, amplificador con buffer de corriente (~100 mA por canal) |
| Amplitud mínima | 10 mVpp | Para señales pequeñas (entradas de audio, sensores) | Atenuador conmutado por relé |
| Amplitud indicada | Para carga de 50 Ω o de alta impedancia, a elegir | Como en los comerciales; si no, la amplitud mostrada engaña | Firmware |
| Impedancia de salida | 50 Ω | Estándar; adapta cables coaxiales | Resistencia en serie |
| Protección | Cortocircuito permanente y tensión externa de hasta ±15 V sin daño (*objetivo*) | El fallo típico es conectar la salida donde no toca | Resistencia de potencia, limitación de corriente y diodos de enclavamiento a las tensiones de alimentación |
| Dos canales coherentes | Reloj común, desfase de 0 a 360° con resolución de 0,1° | Lissajous, circuitos sensibles a la fase, cuadratura analógica | Los dos AD9833 comparten reloj y arrancan con una orden simultánea; registro de fase de 12 bits |
| Pureza del seno | Armónicos ≤ −40 dBc hasta 1 MHz (*objetivo*) | Suficiente para filtros y audio. Con un osciloscopio de 8 bits se mide justo: ver la sección 9 | Filtro de reconstrucción |
| Precisión de amplitud | ±2 % a 1 kHz; planitud ±1 dB hasta 1 MHz (*objetivo*) | | Calibración guardada en la placa |

**Por qué ±10 V y no más.** Para llegar a ±10 V hacen falta tensiones de ±15 V, unos 100 mA por canal y disipar unos vatios: es asumible y es lo normal en un generador de banco. Ir más allá pide tensiones de ±18 V o más, otra etapa de potencia y otra caja. Para tensiones de 12/24 V ya está la salida en colector abierto.

## 5. Pulsos y salidas lógicas A y B

| Parámetro | Objetivo | Por qué ahí | Cómo (orientativo) |
|---|---|---|---|
| Frecuencia | 0,1 Hz – 1 MHz (el temporizador llega a más, con menos resolución de duty) | Cubre caudalímetros, encoders, buses lentos y lógica en general | LEDC con divisor fraccionario (ya funciona: `lib/LedcPlanner`) |
| Resolución temporal | 12,5 ns en ancho y periodo | Es el reloj de 80 MHz del ESP32; más fino pediría lógica programable | |
| Duty | 0–100 % | | |
| Niveles | 1,8 / 2,5 / 3,3 / 5 V, seleccionables, en contrafase | Los niveles lógicos reales de cualquier placa | Traductor de niveles alimentado a la tensión elegida |
| Colector abierto | Hasta 30 V y 100 mA | Imita a los sensores reales de 12/24 V sin que el generador saque más de 5 V | MOSFET |
| Flancos | < 10 ns en vacío (*objetivo*) | | |
| Protección | Cortocircuito permanente y tensión externa de hasta ±12 V (*objetivo*) | | Resistencia en serie, fusible rearmable y diodos de enclavamiento |
| Cuadratura | A y B con desfase ajustable (90° para encoders) | Simular encoders de motor | Dos canales LEDC del mismo temporizador con desfase |
| Ráfagas | N pulsos exactos, N hasta 10⁶, hasta al menos 100 kHz | «Un litro exacto» en un caudalímetro (~450 pulsos en el YF-S201) | Contador de pulsos (PCNT) o RMT |
| Sincronismo (SYNC) | Pulso al inicio de cada periodo, ráfaga o barrido; 3,3 o 5 V | Disparar el osciloscopio de forma estable | GPIO del motor con buffer |

Los mismos pulsos pueden salir también por CH1 o CH2, con los niveles alto y bajo que se quieran dentro de la ventana de ±10 V, aunque con flancos más lentos.

## 6. Entradas

| Entrada | Objetivo | Para qué |
|---|---|---|
| CONTADOR | Frecuencia de 0,1 Hz a 10 MHz (*objetivo*), periodo, duty y totalizador; 1 MΩ; umbral ajustable de 0 a 5 V; protegida hasta ±30 V | Medir la respuesta del circuito; contar los pulsos de un caudalímetro real (litros) |
| DISPARO / PUERTA | Arranca una ráfaga o un barrido, o abre y cierra la salida; protegida hasta ±30 V | Sincronizar con otro equipo o con el propio circuito |

## 7. Modos

- **Continuo, ráfaga y puerta.**
- **Barrido** lineal o logarítmico, de 10 ms a 1000 s, en analógico y en pulsos.
- **Modulación:**
  - FSK y PSK por hardware, con los dos registros de frecuencia y de fase del AD9833;
  - AM y FM por software, con la moduladora limitada a unos 100 Hz. Es un límite real: AM y FM rápidas pedirían otro hardware.
- **DC y rampas lentas**, para simular sensores analógicos (por ejemplo, el de humedad secándose, comprimido en minutos).
- **Arbitraria**, de DC a unos 20 kHz, para formas libres y para reproducir señales grabadas con el osciloscopio. *El hardware está por decidir* (DAC de audio por I2S o el DAC de offset).
- **Perfiles de aplicación:**
  - caudalímetro: eliges sensor y L/min, y el aparato calcula los Hz;
  - encoder en cuadratura;
  - sensor analógico;
  - y los que surjan.

## 8. Control, alimentación y mecánica

**Control:**
- **Panel:**
  - pantalla táctil de 2,8" (CYD), encoder con pulsador y un botón físico de ON/OFF por canal;
  - perfiles guardados en flash o en la microSD.
- **PC:**
  - por USB, con un protocolo tipo SCPI: `*IDN?`, consultas con `?` y la jerarquía `SOURce1:FREQuency…`, aunque las formas cortas que ya existen (`FREQ 1000`) siguen valiendo;
  - así lo usan PyVISA y los scripts como a cualquier aparato de laboratorio.
- **Remoto (más adelante):** WiFi, con web o MQTT, usando el mismo protocolo.

**Alimentación:**
- **Entrada:** USB-C de 5 V y 3 A; portátil con una batería externa. Consumo *objetivo* por debajo de 10 W.
- **Tensiones internas:** ±15 V, generadas con un convertidor más una regulación lineal posterior, para que el ruido del convertidor no llegue a la señal.

**Mecánica:**
- **Caja con panel frontal:** pantalla, encoder y botones.
- **Conectores:**
  - BNC para CH1, CH2, SYNC, CONTADOR y DISPARO;
  - bornas o un conector para A y B, para ir a la protoboard.
- **Construcción:** prototipo de cada módulo en perforada y versión final en PCB (diseño en KiCad). Por encima de unos cientos de kHz, la perforada mete acoplamientos y ruido que el osciloscopio enseña.

## 9. Cómo se verifica

**Instrumentos del banco** (decididos el 09/12/2026):
- Hantek 6022BE: USB, 2 canales, 20 MHz, 48 MS/s, 8 bits; funciona con sigrok y OpenHantek6022;
- OWON HDS242 de mano: 2 canales, 40 MHz, 250 MS/s, 8 bits, con multímetro;
- analizador lógico de 24 MHz;
- fuente Kiprim programable.

| Qué | Con qué | Cómo |
|---|---|---|
| Frecuencia y duty de los pulsos | Analizador lógico y 6022BE | `tools/verify_signal.py`, ampliado al 6022BE con sigrok |
| Amplitud, offset y planitud | 6022BE y el multímetro del HDS242 | Barrido automático: lo programado frente a lo medido |
| Pureza del seno | FFT del 6022BE; en audio, la tarjeta de sonido del PC, si tiene entrada de línea | Armónicos por frecuencia. Con 8 bits, −40 dBc se mide justo; la tarjeta de sonido mide mucho más fino en su banda |
| Flancos | HDS242 (unos 9 ns de tiempo de subida propio) | Se acotan, no se miden: el flanco real sale de restar en cuadratura el tiempo de subida del osciloscopio. Medir flancos de pocos ns pediría un osciloscopio de 100 MHz o más |
| Desfase entre CH1 y CH2 | 6022BE | Medida de fase |
| Protecciones | Cortocircuito y tensión externa provocados | Con la Kiprim limitada en corriente; la salida debe seguir funcionando después |
| Contador | El propio generador y el 6022BE | Lazo cerrado: salida a entrada |
| Deriva | Horas de funcionamiento | Repetir las medidas en frío y en caliente |

## 10. Fuera de alcance

- **Funciones de osciloscopio:** se compra uno de verdad.
- **RF:** señal analógica garantizada por encima de unos 5 MHz.
- **Potencia:** para altavoces, un amplificador externo.
- **Alta tensión:** más de 30 V.
- **Aislamiento de red.**

## 11. Decisiones abiertas

1. **Ventana analógica: ±10 V (recomendado) o ±5 V.**
   - **±10 V** es el estándar de los generadores comerciales: 20 Vpp e incluye el 0–10 V industrial. Pide ±15 V, unos 100 mA por canal y disipar unos vatios.
   - **±5 V** es más sencillo y gasta menos.
2. **Batería interna o batería externa.**
   - La **externa** no cuesta nada.
   - La **interna** añade cargador, protección e indicador de carga: es un módulo más, factible.
3. **Aislar el USB del PC.** Recomendado si se puede. Evita bucles de masa entre el PC, el osciloscopio y el circuito, que meten ruido en las medidas. Cuesta un aislador USB (unos 10-15 €) y alimentar el aparato por su lado.
4. **Arbitraria de audio:** si se incluye, y con qué hardware.
5. **Caja:** impresa en 3D o metálica. ¿Hay impresora 3D?
6. **Arquitectura motor + panel:** confirmarla.

**Coste orientativo:** unos 200 € en componentes, PCB y caja, sin contar las placas que ya hay, repartidos por fases. El detalle está en `docs/lista_de_materiales.md`.
