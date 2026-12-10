"""The two ways to reach the generator: TCP over the WiFi (port 5025) and the
USB serial port. Both carry the same protocol: a line out, a line back.

Blocking: the app uses them from a worker thread. Any failure, a timeout
included, closes the link: a late reply would otherwise be taken as the reply
to the next command. close() may be called from another thread to cut a
request that waits."""

from __future__ import annotations

import socket
import threading
import time
from dataclasses import dataclass

from . import protocol
from .protocol import ProtocolError

CONNECT_TIMEOUT_S = 3.0
REPLY_TIMEOUT_S = 2.0
SERIAL_BAUD = 115200
_MAX_LINE = 4096          # far longer than any reply; a guard against noise
_SERIAL_POLL_S = 0.1


class GeneratorFullError(ConnectionError):
    """The generator already has its four clients."""

    def __init__(self):
        super().__init__("El generador ya tiene 4 conexiones abiertas")


class Link:
    """What TcpLink and SerialLink share: opening with a PING check and the
    line-by-line requests."""

    def __init__(self, reply_timeout: float = REPLY_TIMEOUT_S):
        self.reply_timeout = reply_timeout
        self._lock = threading.Lock()
        self._buffer = bytearray()

    # --- the transport, in each subclass ---
    @property
    def where(self) -> str:
        raise NotImplementedError

    @property
    def is_open(self) -> bool:
        raise NotImplementedError

    def _open_transport(self) -> None:
        raise NotImplementedError

    def _close_transport(self) -> None:
        raise NotImplementedError

    def _write(self, data: bytes) -> None:
        raise NotImplementedError

    def _read_some(self, timeout: float) -> bytes:
        """Whatever arrives within `timeout` (maybe nothing). Raises if the link is gone."""
        raise NotImplementedError

    def _before_request(self) -> None:
        """Hook: the serial port drops stale input here."""

    def _accepts(self, command: str, line: str) -> bool:
        """Whether `line` is the reply to `command` (the USB skips stray lines)."""
        return True

    # --- shared ---
    def open(self) -> None:
        """Opens the link and checks that a generator answers (PING)."""
        with self._lock:
            self._close_transport()
            self._buffer.clear()
            try:
                self._open_transport()
            except BaseException:
                self._close_transport()
                raise
        # The generator takes four clients over TCP; the fifth gets ERR FULL and is closed.
        reply = self.request(protocol.PING)
        if reply != "PONG":
            self.close()
            error = protocol.parse_error(reply)
            if error is not None and error.code == "FULL":
                raise GeneratorFullError()
            raise ProtocolError(f"No contesta como el generador: {reply}")

    def request(self, command: str) -> str:
        """Sends `command` and returns its reply line, without the line end."""
        with self._lock:
            if not self.is_open:
                raise ConnectionError("Sin conexión")
            try:
                self._before_request()
                self._write((command + "\n").encode("utf-8"))
                deadline = time.monotonic() + self.reply_timeout
                while True:
                    line = self._read_line(deadline)
                    if self._accepts(command, line):
                        return line
            except (OSError, ProtocolError):
                self._close_transport()
                raise
            except Exception as e:   # pyserial, when closed from another thread mid-read
                self._close_transport()
                raise ConnectionError(f"Se cortó la conexión: {e}") from e

    def close(self) -> None:
        """Not under the lock on purpose: it can cut a request that waits."""
        self._close_transport()

    def _read_line(self, deadline: float) -> str:
        while True:
            end = self._buffer.find(b"\n")
            if end >= 0:
                raw = bytes(self._buffer[:end])
                del self._buffer[:end + 1]
                return raw.decode("utf-8", errors="replace").rstrip("\r")
            if len(self._buffer) > _MAX_LINE:
                raise ProtocolError("Llega una línea demasiado larga: no es el generador")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"{self.where} no contesta")
            self._buffer += self._read_some(remaining)


class TcpLink(Link):
    """The generator over the WiFi (or the VPN)."""

    def __init__(self, host: str, port: int = protocol.GENERATOR_PORT,
                 connect_timeout: float = CONNECT_TIMEOUT_S, reply_timeout: float = REPLY_TIMEOUT_S):
        super().__init__(reply_timeout)
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout
        self._sock: socket.socket | None = None

    @property
    def where(self) -> str:
        return self.host if self.port == protocol.GENERATOR_PORT else f"{self.host}:{self.port}"

    @property
    def is_open(self) -> bool:
        return self._sock is not None

    def _open_transport(self) -> None:
        # Every address of the name in turn ("localhost" is ::1, then 127.0.0.1).
        last: OSError | None = None
        for family, kind, proto, _, address in socket.getaddrinfo(
                self.host, self.port, type=socket.SOCK_STREAM):
            s = socket.socket(family, kind, proto)
            self._sock = s     # kept before connecting, so that close() can cut it
            try:
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                s.settimeout(self.connect_timeout)
                s.connect(address)
                return
            except OSError as e:
                last = e
                self._close_transport()
        raise last or OSError(f"No se encuentra {self.host}")

    def _close_transport(self) -> None:
        s, self._sock = self._sock, None
        if s is None:
            return
        try:
            s.shutdown(socket.SHUT_RDWR)   # wakes up a recv() waiting in another thread
        except OSError:
            pass
        s.close()

    def _write(self, data: bytes) -> None:
        s = self._sock
        if s is None:
            raise ConnectionError("Sin conexión")
        s.settimeout(self.reply_timeout)
        s.sendall(data)

    def _read_some(self, timeout: float) -> bytes:
        s = self._sock
        if s is None:
            raise ConnectionError("Sin conexión")
        s.settimeout(timeout)
        data = s.recv(1024)
        if not data:
            raise ConnectionError("El generador cerró la conexión")
        return data


class SerialLink(Link):
    """The generator over the USB (the CH340 of the ideaspark)."""

    def __init__(self, port: str, reply_timeout: float = REPLY_TIMEOUT_S):
        super().__init__(reply_timeout)
        self.port = port
        self._serial = None

    @property
    def where(self) -> str:
        return self.port

    @property
    def is_open(self) -> bool:
        return self._serial is not None

    def _open_transport(self) -> None:
        import serial   # only needed for the USB
        # pyserial opens with DTR and RTS high, and they are never touched here:
        # lowering them resets the board through the CH340's auto-reset circuit
        # (once it was left in download mode, silent). exclusive: a second
        # program reading the same port would steal half of the replies.
        self._serial = serial.Serial(self.port, SERIAL_BAUD, timeout=_SERIAL_POLL_S,
                                     write_timeout=self.reply_timeout, exclusive=True)

    def _close_transport(self) -> None:
        s, self._serial = self._serial, None
        if s is None:
            return
        try:
            s.cancel_read()    # wakes up a read() waiting in another thread
        except Exception:
            pass
        try:
            s.close()
        except Exception:
            pass

    def _before_request(self) -> None:
        # Whatever is waiting is not the reply to this command (a boot message,
        # a late reply...).
        s = self._serial
        if s is not None:
            s.reset_input_buffer()
        self._buffer.clear()

    def _write(self, data: bytes) -> None:
        s = self._serial
        if s is None:
            raise ConnectionError("Sin conexión")
        s.write(data)
        s.flush()

    def _read_some(self, timeout: float) -> bytes:
        s = self._serial
        if s is None:
            raise ConnectionError("Sin conexión")
        return s.read(max(1, s.in_waiting))

    def _accepts(self, command: str, line: str) -> bool:
        # The USB also carries what the board says on its own: the boot ROM's
        # text after a reset (often garbage at this speed) and ERR INIT ...
        if line.startswith(protocol.expected_head(command)):
            return True
        error = protocol.parse_error(line)
        return error is not None and error.code != "INIT"


@dataclass(frozen=True)
class SerialPort:
    device: str
    description: str
    looks_like_generator: bool


def serial_ports() -> list[SerialPort]:
    """The serial ports there are, the CH340 ones (the ideaspark's) first."""
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    ports = []
    for p in list_ports.comports():
        ch340 = (p.vid, p.pid) == (0x1A86, 0x7523)
        text = "CH340 (la ideaspark)" if ch340 else (p.description or p.device)
        ports.append(SerialPort(p.device, text, ch340))
    ports.sort(key=lambda p: (not p.looks_like_generator, p.device))
    return ports
