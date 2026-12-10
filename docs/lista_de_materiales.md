# Lista de materiales — borrador

**Estado:** reescrita el 09/12/2026 con el nuevo alcance (el generador con su adaptador, y un ADALM2000 comprado), sacado de `docs/especificacion.md`. Ese mismo día, la placa pasó de la CYD a la ideaspark, que ya había, y el cable JST dejó de hacer falta. El plan anterior, de 135–290 € solo en el generador, está en el commit `4713a06`. Hay que leerlo con tres avisos:
- **Las piezas son candidatas.** Se confirman al dibujar el esquema del adaptador.
- **Los precios son orientativos.** El del ADALM2000 en Farnell España lo vio Joseba y yo no lo he podido comprobar; el de DigiKey España sí (305,69 € con IVA el 09/12/2026). El resto, de memoria y sin comprobar. Se verifican en vivo, con IVA y envío, al comprar.
- **Se compra lo que toca en cada momento.** Nada de comprarlo todo de golpe.

## Lo que ya hay

- La placa del generador: ideaspark ESP32 con pantalla de 1,14" (ESP32 clásico, pines Dupont, USB-C).
- El analizador lógico de 24 MHz, la fuente Kiprim programable (con KiBarra), el multímetro SZ02 y KiCad 9 en el PC.
- `sigrok-cli` 0.7.2, instalado el 09/12/2026.
- El broker MQTT del laboratorio, con InfluxDB y Grafana.
- La CYD (ESP32-2432S028), que queda sin uso en este proyecto.

## 1. Verificar los pulsos del generador

Nada que comprar. Bastan dos cables Dupont: de GPIO22 al canal 1 del analizador y de GND a GND. Si los cables del analizador acaban en hembra, van directos a los pines de la placa.

El cable JST de 1,25 mm para la CYD ya no hace falta (era la tarea #239 de Flujo, descartada).

## 2. Adaptador de salida y entrada

Una placa pequeña (perforada) en una caja comprada: niveles de 3,3 y 5 V, colector abierto hasta 24 V y entrada protegida para el contador.

| Qué | Pieza candidata | Cant. | € orient. |
|---|---|---|---|
| Traductor de niveles para GPIO22 y GPIO27, alimentado a 5 V | 74LVC2T45, con adaptador SMD a DIP | 1 (+1) | 1–3 |
| Colector abierto hasta 24 V y 100 mA | MOSFET N de 50–60 V (BSS138, o 2N7000 en TO-92) y TVS de 33 V | 2 | 1–2 |
| Protección de las salidas | Resistencias en serie, fusibles rearmables de ~100 mA y diodos de enclavamiento | 2 salidas | 1–3 |
| Entrada del contador (GPIO35) | Divisor, resistencia en serie y diodos de enclavamiento a 3,3 V y a GND, con puentes para los dos rangos | 1 | 1–2 |
| Conectores | Bornas de tornillo o tiras de pines para la protoboard | — | 2–5 |
| Caja | Caja de plástico pequeña, comprada | 1 | 2–6 |
| Material de prototipo | Placa perforada, cable y condensadores de desacoplo (100 nF) | — | 2–5 |
| **Subtotal** | | | **10–26** |

## 3. Interfaz

No hay que comprar nada. Se maneja desde el móvil con una app por WiFi, y la pantalla de 1,14" de la placa enseña el estado. Para usarlo fuera, sirve una batería externa por el USB, de las que ya haya en casa.

## 4. Banco

| Qué | Cuánto | Cuándo |
|---|---|---|
| **ADALM2000** | 298 € con IVA y envío gratis en Farnell España (visto por Joseba, sin comprobar por mí); 305,69 € en DigiKey España | **Comprado** el 10/12/2026; a la espera de que llegue |
| **OWON HDS242** | 135,99 € en Amazon (09/12/2026) | Cuando se instale el riego. Tarea #238 |
| Adaptador BNC del ADALM2000 (AD-M2KBNC-EBZ) | Unos 65–75 € con IVA (DigiKey Austria 54,01 € sin IVA; Farnell Finlandia 71,45 €) | Solo si hace falta |

## Total orientativo

| Cuándo | Qué | € orient. |
|---|---|---|
| **Ahora** | ADALM2000 (298) y adaptador (10–26) | **unos 308–324** |
| Cuando se instale el riego | OWON HDS242 | 136 |
| Solo si hace falta | Adaptador BNC | 65–75 |
| **Con el HDS242** | | **unos 444–460** |

**Frente al plan anterior** (instrumento completo propio, Hantek 6022BE y OWON HDS242, unos 360–515 €), el coste no baja. Lo que se ahorra es el trabajo de diseño analógico, la PCB y el problema de la caja; lo que se gana es un osciloscopio de 12 bits con entradas diferenciales y el Bode hecho.
