#!/usr/bin/env python3
"""Verifica con el analizador lógico lo que sale de verdad por la salida del generador.

Para cada caso programa FREQ y DUTY por el puerto serie, captura con sigrok-cli
(analizador fx2lafw de 24 MHz / 8 canales) y compara lo medido con lo pedido y
con lo que el firmware dice que está generando.

Uso (desde la raíz del repo):
    ~/.local/venvs/platformio/bin/python tools/verify_signal.py [--port /dev/ttyUSB0]

Cableado: canal 1 del analizador (D0 en sigrok) -> GPIO22 de la placa, GND -> GND.
Requiere pyserial (está en el venv de PlatformIO) y sigrok-cli (sudo apt install sigrok-cli).
"""

import argparse
import glob
import os
import re
import subprocess
import sys
import tempfile
import time

import serial

# (frequency Hz, duty %, note)
CASES = [
    (0.75, 50, "YF-S201 0,1 L/min (fuga)"),
    (7.5, 50, "YF-S201 1 L/min"),
    (37.5, 50, "YF-S201 5 L/min (el firmware viejo daba 37)"),
    (225, 50, "YF-S201 30 L/min"),
    (1000, 10, ""),
    (1000, 50, ""),
    (1000, 90, ""),
    (10000, 50, ""),
    (33333, 33.3, "frecuencia 'fea' alta"),
    (40000, 50, "tope"),
]

# fx2lafw sample rates (Hz)
RATES = [20_000, 25_000, 50_000, 100_000, 200_000, 250_000, 500_000, 1_000_000,
         2_000_000, 3_000_000, 4_000_000, 6_000_000, 8_000_000, 12_000_000,
         16_000_000, 24_000_000]

FREQ_TOL = 1e-3   # 0.1 %: the planner guarantees < 0.06 %; the rest is analyzer crystal
DUTY_TOL = 0.5    # duty points; sampling-limited at the top of the range

BIT0 = bytes(b & 1 for b in range(256))
STATUS_RE = re.compile(r"FREQ=([\d.]+) DUTY=([\d.]+) RUNNING=(\d) BITS=(\d+)")


class Board:
    def __init__(self, port):
        self.ser = serial.Serial()
        self.ser.port = port
        self.ser.baudrate = 115200
        self.ser.timeout = 1
        # Don't toggle the CH340 auto-reset lines on open.
        self.ser.dtr = False
        self.ser.rts = False
        self.ser.open()
        for _ in range(15):
            time.sleep(0.3)
            self.ser.reset_input_buffer()
            self.ser.write(b"PING\n")
            if self._readline() == "PONG":
                return
        sys.exit(f"La placa no responde a PING en {port}")

    def _readline(self):
        return self.ser.readline().decode(errors="replace").strip()

    def cmd(self, line, expect):
        self.ser.write((line + "\n").encode())
        deadline = time.time() + 2
        while time.time() < deadline:
            reply = self._readline()
            if reply.startswith(expect) or reply.startswith("ERR"):
                if reply.startswith("ERR"):
                    sys.exit(f"'{line}' -> {reply}")
                return reply
        sys.exit(f"Sin respuesta a '{line}'")

    def status(self):
        m = STATUS_RE.search(self.cmd("STATUS", "STATUS"))
        return float(m[1]), float(m[2]), int(m[3]), int(m[4])


_last_rate = None


def warm_up(args, rate, force=False):
    """Throwaway capture at `rate`. With sigrok-cli 0.7.2 and this fx2lafw clone,
    a capture has sometimes come out at the sample rate of the previous one
    (seen on 09/12/2026, after a capture had to be killed). Warming up at the
    new rate first makes the real capture use it. A wrong rate can't turn into
    a false OK here: it changes the measured frequency by a factor of 1.3 or more."""
    global _last_rate
    if rate == _last_rate and not force:
        return
    _last_rate = None
    # 10 ms at the new rate; even if it runs at the slowest rate (20 kHz) it
    # takes 12 s at most.
    samples = max(rate // 100, 1000)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(["sigrok-cli", "-d", args.driver, "-C", args.channel,
                            "--config", f"samplerate={rate}", "--samples", str(samples),
                            "-O", "binary", "-o", os.path.join(tmp, "warm.bin")],
                           capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            sys.exit("sigrok-cli no terminó la captura de calentamiento: "
                     "desenchufa y enchufa el analizador y repite")
    _last_rate = rate


def capture(args, freq):
    want = min(2000 * freq, args.max_rate)  # ~2000 samples per period, capped
    rate = next(r for r in RATES if r >= want)
    duration = max(6.0 / freq, 0.5)         # at least 6 periods or half a second
    samples = int(rate * duration)
    warm_up(args, rate)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "cap.bin")
        cmd = ["sigrok-cli", "-d", args.driver, "-C", args.channel,
               "--config", f"samplerate={rate}", "--samples", str(samples),
               "-O", "binary", "-o", out]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=duration + 30)
        except subprocess.TimeoutExpired:
            sys.exit("sigrok-cli no terminó a tiempo: el analizador ha muestreado a otra "
                     "velocidad (fallo conocido). Repite; si sigue, desenchufa y enchufa el analizador")
        if res.returncode != 0 or not os.path.exists(out):
            sys.exit(f"sigrok-cli falló:\n{res.stderr.strip()}")
        with open(out, "rb") as f:
            raw = f.read()
    if len(raw) < samples * 0.99:
        sys.exit(f"Captura incompleta ({len(raw)} de {samples} muestras): baja --max-rate")
    return raw, rate


def measure(raw, rate):
    """Returns (frequency or None if no full period, duty %)."""
    bits = raw.translate(BIT0)
    rises = [m.start() + 1 for m in re.finditer(b"\x00\x01", bits)]
    if len(rises) < 2:
        return None, 100.0 * bits.count(1) / max(len(bits), 1)
    span = rises[-1] - rises[0]
    return (len(rises) - 1) * rate / span, 100.0 * bits.count(1, rises[0], rises[-1]) / span


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", help="puerto serie (por defecto, el primer /dev/ttyUSB*)")
    ap.add_argument("--channel", default="D0", help="canal de sigrok (D0 = canal 1 del analizador)")
    ap.add_argument("--driver", default="fx2lafw")
    ap.add_argument("--max-rate", type=int, default=12_000_000, help="tope de muestreo en Hz")
    args = ap.parse_args()

    port = args.port or next(iter(sorted(glob.glob("/dev/ttyUSB*"))), None)
    if not port:
        sys.exit("No hay ningún /dev/ttyUSB*: ¿está la placa conectada?")
    board = Board(port)
    print(f"Placa en {port}. Midiendo con {args.driver} canal {args.channel}.\n")

    failures = 0
    hdr = (f"{'pedido':>16} | {'el firmware dice':>24} | {'medido':>18} | "
           f"{'err frec':>9} {'err duty':>8}")
    print(hdr)
    print("-" * len(hdr))
    for freq, duty, note in CASES:
        board.cmd(f"FREQ {freq}", "OK FREQ")
        board.cmd(f"DUTY {duty}", "OK DUTY")
        board.cmd("START", "OK START")
        time.sleep(max(2.0 / freq, 0.2))
        fw_freq, fw_duty, _, fw_bits = board.status()
        m_freq, m_duty = measure(*capture(args, freq))

        if m_freq is None:
            ok, ferr_txt, derr_txt = False, "sin flancos", ""
        else:
            ferr = (m_freq - freq) / freq
            derr = m_duty - fw_duty
            ok = abs(ferr) <= FREQ_TOL and abs(derr) <= DUTY_TOL
            ferr_txt, derr_txt = f"{100 * ferr:+.4f}%", f"{derr:+.2f}"
        failures += not ok
        m_txt = "-" if m_freq is None else f"{m_freq:.4f}"
        print(f"{freq:>9g} Hz {duty:>4g}% | {fw_freq:>11.4f} Hz {fw_duty:>6.2f}% {fw_bits:>2}b | "
              f"{m_txt:>11} {m_duty:>6.2f}% | {ferr_txt:>9} {derr_txt:>8} "
              f"{'OK' if ok else 'FALLO'}  {note}")

    # Levels: duty 0 / 100 must be constant, STOP must leave the line low.
    print()
    for label, setup, expected in [("DUTY 0", ["DUTY 0"], 0.0), ("DUTY 100", ["DUTY 100"], 100.0),
                                   ("STOP", ["DUTY 50", "STOP"], 0.0)]:
        board.cmd("FREQ 1000", "OK FREQ")
        board.cmd("START", "OK START")
        for c in setup:
            board.cmd(c, "OK")
        time.sleep(0.2)
        m_freq, m_duty = measure(*capture(args, 1000))
        ok = m_freq is None and abs(m_duty - expected) < 0.01
        failures += not ok
        print(f"{label:>9}: línea en alto el {m_duty:.2f}% del tiempo "
              f"(esperado {expected:.0f}%) {'OK' if ok else 'FALLO'}")

    board.cmd("STOP", "OK STOP")
    print(f"\n{'Todo OK' if not failures else f'{failures} fallo(s)'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
