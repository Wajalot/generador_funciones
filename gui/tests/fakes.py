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
