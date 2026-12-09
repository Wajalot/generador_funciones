#!/usr/bin/env python3
"""Verifica con el analizador lógico que cada ráfaga saca exactamente N pulsos.

Para cada caso arranca una captura larga con sigrok-cli, pide `BURST N` cuando la
captura ya está en marcha y cuenta los flancos de subida: tienen que ser N, ni uno
más ni uno menos. Comprueba además que el primer y el último pulso tienen el
ancho que toca (el corte no puede recortar el pulso N), que la captura empezó
antes que la ráfaga y acabó después (si no, el caso no vale y se dice), que el
analizador muestreó a la velocidad pedida, que el firmware dice haber
sacado N pulsos (`PULSES` de `STATUS`) y, con --lazo, que el contador de la
placa (GPIO35, con un cable desde GPIO22) también ha contado N.

Uso (desde la raíz del repo):
    ~/.local/venvs/platformio/bin/python tools/verify_bursts.py [--port /dev/ttyUSB0] [--lazo]

Cableado: canal 1 del analizador (D0 en sigrok) -> GPIO22, GND -> GND.
Con --lazo, además, un cable de GPIO22 a GPIO35.
"""

import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_signal import BIT0, RATES, STALE_SAMPLES, Board, warm_up  # noqa: E402

# (frecuencia Hz, duty %, pulsos, nota)
CASES = [
    (1000, 50, 1, "un solo pulso"),
    (7.5, 50, 10, "YF-S201 a 1 L/min"),
    (1000, 50, 450, "un litro de YF-S201"),
    (40000, 50, 1, "lo corta startBurst, no la interrupción"),
    (40000, 50, 2, "ídem, con espera de un pulso"),
    (33333, 33.3, 1000, "frecuencia 'fea'"),
    (40000, 50, 30000, "justo una vuelta del contador de 16 bits"),
    (40000, 90, 30001, "una vuelta y uno; tramo bajo de 2,5 us"),
    (40000, 10, 100000, "varias vueltas; pulsos de 2,5 us"),
    (40000, 50, 1000000, "un millón: el objetivo de la especificación"),
]

PRE_S = 2.0          # captura antes de la ráfaga (sigrok tarda en arrancar)
START_WAIT_S = 1.2   # cuándo se pide la ráfaga, contado desde que se lanza sigrok
POST_S = 0.5         # captura tras el final previsto de la ráfaga
SAMPLES_PER_PHASE = 10

STATUS_RE = re.compile(r"RUNNING=(\d).*PULSES=(\d+)")
COUNT_RE = re.compile(r"TOTAL=(\d+)")


def pick_rate(freq, duty, max_rate):
    shortest = min(duty, 100 - duty) / 100 / freq
    want = SAMPLES_PER_PHASE / shortest
    return next((r for r in RATES if r >= want), RATES[-1]) if want <= max_rate else max_rate


def run_case(board, args, freq, duty, pulses):
    board.cmd("STOP", "OK STOP")
    board.cmd(f"FREQ {freq}", "OK FREQ")
    board.cmd(f"DUTY {duty}", "OK DUTY")
    total_before = None
    if args.lazo:
        total_before = int(COUNT_RE.search(board.cmd("COUNT", "COUNT"))[1])

    rate = pick_rate(freq, duty, args.max_rate)
    burst_s = pulses / freq
    duration = PRE_S + burst_s + POST_S + 1 / freq
    samples = int(rate * duration) + STALE_SAMPLES  # the first ones are left over (see verify_signal)
    # Each case is a fresh sigrok-cli run; warm up every time (see warm_up).
    warm_up(args, rate, force=True)
    timed_out = False
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "cap.bin")
        t0 = time.monotonic()
        proc = subprocess.Popen(
            ["sigrok-cli", "-d", args.driver, "-C", args.channel,
             "--config", f"samplerate={rate}", "--samples", str(samples),
             "-O", "binary", "-o", out],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(START_WAIT_S)
        board.cmd(f"BURST {pulses}", "OK BURST")
        try:
            _, err = proc.communicate(timeout=duration + 15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            timed_out = True
        elapsed = time.monotonic() - t0
        if not timed_out and (proc.returncode != 0 or not os.path.exists(out)):
            sys.exit(f"sigrok-cli falló:\n{err.strip()}")
        raw = b""
        if os.path.exists(out):
            with open(out, "rb") as f:
                raw = f.read()

    # Espera a que el firmware dé la ráfaga por acabada (como mucho, un periodo y algo).
    deadline = time.time() + 2 / freq + 2
    while True:
        m = STATUS_RE.search(board.cmd("STATUS", "STATUS"))
        if m[1] == "0" or time.time() > deadline:
            break
        time.sleep(0.05)
    running, emitted = int(m[1]), int(m[2])

    counted = None
    if args.lazo:
        counted = int(COUNT_RE.search(board.cmd("COUNT", "COUNT"))[1]) - total_before

    complete = len(raw) >= samples * 0.99
    bits = raw[STALE_SAMPLES:].translate(BIT0)
    rises = [m.start() + 1 for m in re.finditer(b"\x00\x01", bits)]
    problems = []
    # A capture at the right rate lasts `duration` plus about a second of start-up.
    # Much longer or much shorter means the analyzer sampled at another rate.
    if timed_out:
        problems.append("sigrok-cli no terminó a tiempo: muestreó a otra velocidad (no vale: repetir)")
    elif not (0.8 * duration <= elapsed <= 1.25 * duration + 4):
        problems.append(f"la captura duró {elapsed:.1f} s y debía durar unos {duration:.1f} s: "
                        "muestreó a otra velocidad (no vale: repetir)")
    if not complete:
        problems.append(f"captura incompleta ({len(raw)} de {samples} muestras)")
    if not rises:
        problems.append("sin flancos: ¿cable suelto?")
    else:
        if rises[0] < 0.1 * rate or bits[0] != 0:
            problems.append("la captura empezó tarde (no vale: repetir)")
        if bits[-1] != 0 or len(bits) - rises[-1] < rate / freq:
            problems.append("la captura acabó antes que la ráfaga (no vale: repetir)")
        else:
            # The first and last pulses must be as wide as the rest: the cut may
            # not clip pulse N. Tolerance: 2 samples plus 1 %.
            expected = duty / 100 / freq * rate
            for name, rise in (("primer", rises[0]), ("último", rises[-1])):
                width = bits.find(0, rise) - rise
                if abs(width - expected) > 2 + 0.01 * expected:
                    problems.append(f"{name} pulso de {width / rate * 1e6:.2f} us, "
                                    f"esperado {expected / rate * 1e6:.2f} us")
    return rate, len(rises), emitted, running, counted, problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", help="puerto serie (por defecto, el primer /dev/ttyUSB*)")
    ap.add_argument("--driver", default="fx2lafw", help="driver de sigrok del analizador")
    ap.add_argument("--channel", default="D0", help="canal de sigrok (D0 = canal 1 del analizador)")
    ap.add_argument("--max-rate", type=int, default=4_000_000,
                    help="tope de muestreo en Hz (más alto, más memoria y más carga del USB)")
    ap.add_argument("--lazo", action="store_true",
                    help="hay un cable de GPIO22 a GPIO35: comprobar también el contador")
    args = ap.parse_args()

    port = args.port or next(iter(sorted(glob.glob("/dev/ttyUSB*"))), None)
    if not port:
        sys.exit("No hay ningún /dev/ttyUSB*: ¿está la placa conectada?")
    board = Board(port)
    print(f"Placa en {port}. Midiendo con {args.driver} canal {args.channel}.\n")
    header = f"{'pedido':>26} | {'analizador':>10} | {'firmware':>8} | {'contador':>8} |"
    print(header)
    print("-" * (len(header) + 20))

    failures = 0
    for freq, duty, pulses, note in CASES:
        rate, seen, emitted, running, counted, problems = run_case(board, args, freq, duty, pulses)
        ok = not problems and seen == pulses and emitted == pulses and running == 0
        if counted is not None:
            ok = ok and counted == pulses
        failures += not ok
        asked = f"{pulses} a {freq:g} Hz {duty:g}%"
        cnt = "-" if counted is None else str(counted)
        print(f"{asked:>26} | {seen:>10} | {emitted:>8} | {cnt:>8} | {'OK' if ok else 'FALLO':5} "
              f"{note}{' — ' + '; '.join(problems) if problems else ''}"
              f"{' (sigue en marcha)' if running else ''}")

    board.cmd("STOP", "OK STOP")
    print(f"\n{'Todo OK' if failures == 0 else f'{failures} fallo(s)'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
