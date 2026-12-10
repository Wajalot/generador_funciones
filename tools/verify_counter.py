#!/usr/bin/env python3
"""Verifica el contador de la placa (GPIO35) con la salida del propio generador.

Necesita un cable de GPIO22 (salida) a GPIO35 (contador). Para cada caso pone
la salida en marcha y compara lo que mide el contador (`COUNT`) con lo que dice
el generador (`STATUS`): los dos usan el mismo cristal, así que la frecuencia
tiene que coincidir casi exacta (tolerancia de 100 ppm) y el duty, cuando se
mide (hasta 2 kHz; por encima el contador divide y no lo da), con 0,1 puntos.
Después comprueba el total con ráfagas exactas (sin vuelta y con varias vueltas
del contador de 16 bits), el nivel (LEVEL) y COUNT CLEAR.

No necesita el analizador. Uso (desde la raíz del repo):
    ~/.local/venvs/platformio/bin/python tools/verify_counter.py [--port /dev/ttyUSB0]
"""

import argparse
import glob
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_signal import Board  # noqa: E402

# (frecuencia Hz, duty %, nota)
CASES = [
    (0.75, 50, "YF-S201 0,1 L/min: periodo mayor que la ventana de 1 s"),
    (7.5, 50, "YF-S201 1 L/min"),
    (37.5, 25, ""),
    (225, 50, "YF-S201 30 L/min"),
    (1000, 10, ""),
    (1000, 90, ""),
    (1800, 50, "con duty, cerca del límite de 2 kHz"),
    (2000, 50, "en el límite: con o sin duty, según la estimación"),
    (3000, 50, "prescaler 2"),
    (5000, 50, "prescaler 4"),
    (10000, 50, "prescaler 8"),
    (20000, 50, "prescaler 16"),
    (33333, 33.3, "prescaler 32; frecuencia 'fea'"),
    (40000, 50, "prescaler 32; tope"),
]
# (pulsos, frecuencia Hz) de las ráfagas que tiene que contar exactas
BURSTS = [(450, 1000), (30000, 40000), (100000, 40000)]

FREQ_TOL = 100e-6   # mismo cristal: solo cuantización y el redondeo de la ventana
DUTY_TOL = 0.1      # puntos
# El contador mide el duty sin prescaler, hasta 2000 Hz según su propia
# estimación de la frecuencia, que baila un ±0,5 %: por debajo de DUTY_SURE_HZ
# tiene que darlo; por encima de NO_DUTY_SURE_HZ, no; entre los dos, vale todo.
DUTY_SURE_HZ = 1990
NO_DUTY_SURE_HZ = 2020

COUNT_RE = re.compile(r"TOTAL=(\d+) FREQ=([\d.e+-]+) DUTY=(\S+) LEVEL=(\d)")


def count(board):
    m = COUNT_RE.search(board.cmd("COUNT", "COUNT"))
    duty = None if m[3] == "-" else float(m[3])
    return int(m[1]), float(m[2]), duty, int(m[4])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", help="puerto serie (por defecto, el primer /dev/ttyUSB*)")
    args = ap.parse_args()
    port = args.port or next(iter(sorted(glob.glob("/dev/ttyUSB*"))), None)
    if not port:
        sys.exit("No hay ningún /dev/ttyUSB*: ¿está la placa conectada?")
    board = Board(port)

    # ¿Hay lazo?
    board.cmd("STOP", "OK STOP")
    board.cmd("FREQ 1000", "OK FREQ")
    board.cmd("DUTY 50", "OK DUTY")
    board.cmd("COUNT CLEAR", "OK COUNT CLEAR")
    board.cmd("START", "OK START")
    time.sleep(1.0)
    if count(board)[0] == 0:
        board.cmd("STOP", "OK STOP")
        sys.exit("El contador no ve nada: falta el cable de GPIO22 a GPIO35 (o está suelto).")

    failures = 0
    print(f"Placa en {port}. Contador en GPIO35, con un cable desde GPIO22.\n")
    hdr = f"{'pedido':>17} | {'generador':>22} | {'contador':>22} | {'err frec':>9} {'err duty':>8}"
    print(hdr)
    print("-" * len(hdr))
    for freq, duty, note in CASES:
        board.cmd("STOP", "OK STOP")
        board.cmd(f"FREQ {freq}", "OK FREQ")
        board.cmd(f"DUTY {duty}", "OK DUTY")
        board.cmd("START", "OK START")
        # Two whole 1 s windows after the first full period, and the prescaler settled.
        time.sleep(max(3.0, 3.0 / freq + 2.2))
        m = re.search(r"FREQ=([\d.]+) DUTY=([\d.]+)", board.cmd("STATUS", "STATUS"))
        g_freq, g_duty = float(m[1]), float(m[2])
        _, c_freq, c_duty, _ = count(board)

        problems = []
        ferr = (c_freq - g_freq) / g_freq if c_freq else None
        if ferr is None:
            problems.append("sin medida")
        elif abs(ferr) > FREQ_TOL:
            problems.append("frecuencia")
        derr = None
        if c_duty is not None and freq < NO_DUTY_SURE_HZ:
            derr = c_duty - g_duty
            if abs(derr) > DUTY_TOL:
                problems.append("duty")
        elif c_duty is None and freq <= DUTY_SURE_HZ:
            problems.append("sin duty")
        elif c_duty is not None:
            problems.append("duty con prescaler (no debería darlo)")
        failures += bool(problems)
        ftxt = "-" if ferr is None else f"{ferr * 1e6:+.1f} ppm"
        dtxt = "-" if derr is None else f"{derr:+.3f}"
        ctxt = f"{c_freq:.4f} Hz {('-' if c_duty is None else f'{c_duty:.2f}%'):>7}"
        print(f"{freq:>8g} Hz {duty:>4g}% | {g_freq:>11.4f} Hz {g_duty:>6.2f}% | {ctxt:>22} | "
              f"{ftxt:>9} {dtxt:>8} {'OK' if not problems else 'FALLO ' + ', '.join(problems)}  {note}")

    print()
    for pulses, freq in BURSTS:
        board.cmd("STOP", "OK STOP")
        board.cmd(f"FREQ {freq}", "OK FREQ")
        board.cmd("DUTY 50", "OK DUTY")
        board.cmd("COUNT CLEAR", "OK COUNT CLEAR")
        board.cmd(f"BURST {pulses}", "OK BURST")
        time.sleep(pulses / freq + 0.5)
        total = count(board)[0]
        ok = total == pulses
        failures += not ok
        print(f"Ráfaga de {pulses} a {freq:g} Hz: el contador cuenta {total} {'OK' if ok else 'FALLO'}")

    board.cmd("STOP", "OK STOP")
    board.cmd("FREQ 1000", "OK FREQ")
    board.cmd("START", "OK START")
    board.cmd("DUTY 100", "OK DUTY")
    time.sleep(0.2)
    high = count(board)[3]
    board.cmd("STOP", "OK STOP")
    time.sleep(0.2)
    low = count(board)[3]
    board.cmd("COUNT CLEAR", "OK COUNT CLEAR")
    cleared = count(board)[0]
    for label, ok in [(f"LEVEL con DUTY 100: {high}", high == 1), (f"LEVEL parado: {low}", low == 0),
                      (f"TOTAL tras COUNT CLEAR: {cleared}", cleared == 0)]:
        failures += not ok
        print(f"{label} {'OK' if ok else 'FALLO'}")

    print(f"\n{'Todo OK' if not failures else f'{failures} fallo(s)'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
