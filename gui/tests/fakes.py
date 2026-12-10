"""Fake generators for the tests: one over TCP and one over a pseudo-terminal
(a serial port without hardware). Each answers a line with what `reply` says:
None stays silent, CLOSE hangs up."""

from __future__ import annotations

import os
import socket
import threading
from typing import Callable

CLOSE = "<close>"

STATUS_STOPPED = ("STATUS FREQ=7.5000 DUTY=50.000 RUNNING=0 BITS=20 BURST=0 PULSES=0 "
                  "MODE=STOPPED REQUESTED=0")


def generator(line: str) -> str | None:
    """A minimal generator: PING, STATUS, a silent command and a goodbye."""
    if line == "PING":
        return "PONG"
    if line == "STATUS":
        return STATUS_STOPPED
    if line == "SILENCE":
        return None
    if line == "BYE":
        return CLOSE
    return f"ERR UNKNOWN {line}"


class FakeTcpGenerator:
    def __init__(self, reply: Callable[[str], str | None] = generator, clients: int = 1):
        self.reply = reply
        self.received: list[str] = []
        self.server = socket.create_server(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, args=(clients,), daemon=True)
        self._thread.start()

    def _serve(self, clients: int) -> None:
        for _ in range(clients):
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            with conn, conn.makefile("rb") as reader:
                for raw in reader:
                    line = raw.decode().rstrip("\n")
                    self.received.append(line)
                    answer = self.reply(line)
                    if answer is None:
                        continue
                    if answer == CLOSE:
                        break
                    try:
                        conn.sendall((answer + "\n").encode())
                    except OSError:
                        break

    def close(self) -> None:
        try:
            self.server.shutdown(socket.SHUT_RDWR)   # wakes up the accept() that waits
        except OSError:
            pass
        self.server.close()
        self._thread.join(1.0)


class FakeSerialGenerator:
    """The board on a pseudo-terminal: `path` opens like /dev/ttyUSB0."""

    def __init__(self, reply: Callable[[str], str | None] = generator):
        self.reply = reply
        self.received: list[str] = []
        self.master, self._slave = os.openpty()
        self.path = os.ttyname(self._slave)
        self._closed = False
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def say(self, text: str) -> None:
        """What the board sends on its own (boot messages and the like)."""
        os.write(self.master, text.encode("latin-1"))

    def _serve(self) -> None:
        buffer = b""
        while not self._closed:
            try:
                chunk = os.read(self.master, 1024)
            except OSError:
                return
            if not chunk:
                return
            buffer += chunk.replace(b"\r", b"")
            while b"\n" in buffer:
                raw, buffer = buffer.split(b"\n", 1)
                line = raw.decode()
                self.received.append(line)
                answer = self.reply(line)
                if answer is not None and answer != CLOSE:
                    os.write(self.master, (answer + "\n").encode())

    def close(self) -> None:
        self._closed = True
        for fd in (self._slave, self.master):
            try:
                os.close(fd)
            except OSError:
                pass


class GeneratorModel:
    """A generator that keeps its state, enough for the controller's tests.
    `log` keeps the commands that changed something, in order."""

    def __init__(self):
        self.freq = 1000.0
        self.duty = 50.0
        self.mode = "STOPPED"
        self.requested = 0
        self.emitted = 0
        self.total = 0
        self.log: list[str] = []
        self.hang_up_on_status = 0     # how many STATUS to answer by hanging up
        self.profiles: dict[str, tuple[int, str]] = {}   # name -> (modified, the fields)
        self.profiles_rev = 0

    def status(self) -> str:
        remaining = self.requested - self.emitted if self.mode == "BURST" else 0
        return (f"STATUS FREQ={self.freq:.4f} DUTY={self.duty:.3f} "
                f"RUNNING={0 if self.mode == 'STOPPED' else 1} BITS=16 BURST={remaining} "
                f"PULSES={self.emitted} MODE={self.mode} REQUESTED={self.requested} "
                f"PREV={self.profiles_rev}")

    def put_profile(self, fields: str) -> str:
        parts = fields.split(" ", 5)
        modified, name = int(parts[0]), parts[5]
        if name in self.profiles and modified <= self.profiles[name][0]:
            return "OK PROFILE KEPT"
        self.profiles[name] = (modified, fields)
        self.profiles_rev += 1
        return "OK PROFILE STORED"

    def __call__(self, line: str) -> str | None:
        if line == "PROFILE INFO":
            return f"PROFILE INFO COUNT={len(self.profiles)} REV={self.profiles_rev} MAX=48"
        if line.startswith("PROFILE GET "):
            index = int(line.split()[2])
            return f"PROFILE ITEM {index} {list(self.profiles.values())[index][1]}"
        if line.startswith("PROFILE PUT "):
            return self.put_profile(line[len("PROFILE PUT "):])
        verb, _, arg = line.partition(" ")
        if line == "PING":
            return "PONG"
        if line == "VERSION":
            return "VERSION FW=test BUILT=2026-12-10T12:00:00 SLOT=app0 CHECK=-"
        if line == "STATUS":
            if self.hang_up_on_status > 0:
                self.hang_up_on_status -= 1
                return CLOSE
            return self.status()
        if line == "COUNT":
            return f"COUNT TOTAL={self.total} FREQ=0 DUTY=- LEVEL=0"
        if line in ("WIFI", "WIFI STATUS"):
            return "WIFI STA=JOINED IP=127.0.0.1 RSSI=-40 AP=OFF OTA=ON DROPS=0 SSID=red secreta"
        self.log.append(line)
        if verb in ("FREQ", "DUTY"):
            if self.mode == "BURST":
                return f"ERR BUSY {verb}"
            value = float(arg)
            if verb == "FREQ":
                self.freq = value
            else:
                self.duty = value
            return f"OK {verb} {value:.4f}"
        if line == "START":
            self.mode = "CONTINUOUS"
            return "OK START"
        if line == "STOP":
            self.mode = "STOPPED"
            return "OK STOP"
        if verb == "BURST":
            if self.duty <= 0 or self.duty >= 100:
                return "ERR BADARGS BURST"
            self.mode, self.requested, self.emitted = "BURST", int(arg), 0
            return f"OK BURST {arg}"
        if line == "COUNT CLEAR":
            self.total = 0
            return "OK COUNT CLEAR"
        return f"ERR UNKNOWN {verb}"
