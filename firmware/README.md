# Firmware — ESP32-S3

Generador de pulsos por LEDC controlado por un protocolo de texto simple sobre USB serie. Diseñado para crecer (sweep, modulación, ondas arbitrarias) sin romper lo que ya funciona — ver `docs/` en la raíz del repo para el alcance completo del proyecto.

## Hardware

- Placa: ESP32-S3-DevKitC-1 genérica, N16R8 (16 MB flash / 8 MB PSRAM octal).
- Salida de pulsos: GPIO4 (nivel lógico 3,3 V; amplificación/offset fuera de la placa si el circuito bajo prueba lo necesita).
- **Puerto USB a usar: el nativo (USB-Serial-JTAG), no el segundo USB-C.** En las unidades probadas, el segundo puerto (etiquetado como "descarga serie"/CH340 en el anuncio) no tiene el TX del ESP32-S3 conectado — ni flashea ni saca consola. Verificado con pruebas directas, no es una suposición.

## Compilar, testear y flashear

```bash
# Entorno PlatformIO (crear una vez):
python3 -m venv ~/.local/venvs/platformio
~/.local/venvs/platformio/bin/pip install platformio
ln -sf ~/.local/venvs/platformio/bin/pio ~/.local/bin/pio

# Tests del parser de protocolo (corren en el host, sin placa):
pio test -e native

# Compilar el firmware:
pio run -e esp32-s3-n16r8
```

### Flasheo

El flasheo por el puerto USB nativo de este ESP32-S3 (revisión de chip v0.2) es **poco fiable con el stub loader por defecto de esptool**: falla de forma intermitente durante el borrado/escritura de flash (error típico: `Serial data stream stopped` o `chip stopped responding`). Es un problema conocido del periférico USB-Serial-JTAG bajo operaciones que bloquean la CPU, no de esta placa en concreto — se reprodujo igual en dos unidades distintas.

Lo que ayuda:
- **Usar un cable USB de datos bueno.** En las pruebas, un cable defectuoso era la causa de la mayoría de los fallos, tanto al flashear como al no ver respuesta por el puerto serie una vez arrancado.
- `--no-stub` en esptool (evita el stub, habla solo con el bootloader ROM) reduce mucho la tasa de fallo.
- Si aun así falla, simplemente reintentar — no es determinista.

```bash
python ~/.platformio/packages/tool-esptoolpy/esptool.py \
  --chip esp32s3 --port /dev/ttyACM0 --baud 115200 --no-stub write_flash \
  --flash_mode dio --flash_freq 80m --flash_size 16MB \
  0x0     .pio/build/esp32-s3-n16r8/bootloader.bin \
  0x8000  .pio/build/esp32-s3-n16r8/partitions.bin \
  0x10000 .pio/build/esp32-s3-n16r8/firmware.bin
```

`pio run -t upload` usa la configuración de `platformio.ini` (que ya incluye `--no-stub` y 115200 baud), pero en caso de fallo intermitente el comando de esptool de arriba, reintentado, es más predecible.

## Protocolo serie

Texto plano, un comando por línea (`\n`), 115200 baudios. Ver [`lib/SerialProtocol/SerialProtocol.h`](lib/SerialProtocol/SerialProtocol.h) para la referencia autoritativa.

| Comando | Respuesta | Descripción |
|---|---|---|
| `PING` | `PONG` | Comprobación de vida |
| `FREQ <hz>` | `OK FREQ <hz>` | Frecuencia (1–40000 Hz, se satura fuera de rango) |
| `DUTY <pct>` | `OK DUTY <pct>` | Ciclo de trabajo (0–100 %) |
| `START` | `OK START` | Activa la salida |
| `STOP` | `OK STOP` | Desactiva la salida |
| `STATUS` | `STATUS FREQ=.. DUTY=.. RUNNING=..` | Estado actual |
| (verbo desconocido) | `ERR UNKNOWN <verbo>` | |
| (args inválidos) | `ERR BADARGS <verbo>` | |

Pendiente de verificar con el analizador lógico: que la frecuencia/duty programados coincidan con lo que sale realmente por GPIO4 (LEDC en el ESP32-S3 puede redondear según la resolución de duty configurada).
