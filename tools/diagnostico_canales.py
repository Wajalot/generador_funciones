#!/usr/bin/env python3
"""Dice en qué canal del analizador lógico se ve la salida del generador.

Pone el generador a 1 kHz y 50 %, captura los 8 canales y repite con la salida
parada. El canal bien cableado da unos 400 flancos y un 50 % en alto, y luego un
0 % en alto con la salida parada. Un canal sin cable, o con el cable suelto, lee
en alto todo el rato: si sale así en los 8, el fallo es el cableado y no el
firmware.

Uso (desde la raíz del repo):
    ~/.local/venvs/platformio/bin/python tools/diagnostico_canales.py [--port /dev/ttyUSB0]
"""

import argparse
import glob
import os
import subprocess
import sys
import tempfile
import time

import serial

SAMPLERATE = 1_000_000
SAMPLES = 200_000


def capture(label):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "cap.bin")
        res = subprocess.run(
            ["sigrok-cli", "-d", "fx2lafw", "-C", "D0,D1,D2,D3,D4,D5,D6,D7",
             "--config", f"samplerate={SAMPLERATE}", "--samples", str(SAMPLES),
             "-O", "binary", "-o", out],
            capture_output=True, text=True, timeout=60)
        if res.returncode != 0:
            sys.exit(res.stderr)
        with open(out, "rb") as f:
            raw = f.read()
    print(f"== {label}")
    for b in range(8):
        bits = bytes((x >> b) & 1 for x in raw)
        high = 100 * bits.count(1) / len(bits)
        edges = bits.count(b"\x00\x01") + bits.count(b"\x01\x00")
        print(f"  D{b} (canal {b + 1}): alto {high:6.2f} %   flancos {edges}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", help="puerto serie (por defecto, el primer /dev/ttyUSB*)")
    args = ap.parse_args()
    port = args.port or next(iter(sorted(glob.glob("/dev/ttyUSB*"))), None)
    if not port:
        sys.exit("No hay ningún /dev/ttyUSB*: ¿está la placa conectada?")

    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, 115200, 1
    s.dtr = False  # sin tocar DTR/RTS al abrir: no reinicia la placa
    s.rts = False
    s.open()
    time.sleep(1.0)
    s.reset_input_buffer()

    def cmd(line):
        s.write((line + "\n").encode())
        return s.readline().decode(errors="replace").strip()

    try:
        print(cmd("FREQ 1000"), "|", cmd("DUTY 50"), "|", cmd("START"))
        time.sleep(0.3)
        capture("generador a 1 kHz y 50 % (el canal bueno: unos 400 flancos, 50 % en alto)")
        print(cmd("STOP"))
        time.sleep(0.3)
        capture("generador parado (el canal bueno: 0 % en alto)")
    finally:
        s.close()


if __name__ == "__main__":
    main()
