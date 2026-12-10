"""Updating the firmware over WiFi (OTA), from the app: the same steps as
tools/ota.py, with progress and a way to cancel.

1. Build the firmware (pio run -e ideaspark), or take the last build.
2. Look at the board: it answers, knows VERSION, has an OTA key, no burst.
3. Send the image with ArduinoOTA's protocol (the one of espota.py, written
   here again): an invitation by UDP to the board's port 3232, a challenge
   answered with an MD5 of the key, and the board fetches the image from the
   PC by TCP, port 3233.
4. Wait for the board to come back running the new image (FW and BUILT).
5. Wait for it to accept the image (CHECK=OK). A new image that does not get
   the network within 2 minutes goes back to the previous one on its own.

The key is OTA_PASSWORD in ~/.config/generador-funciones/wifi.env. It is
never shown, logged or sent: only the MD5 answer to the challenge travels.

Pure Python: the window runs it in a thread (ota_dialog.py)."""

from __future__ import annotations

import hashlib
import os
import secrets
import shutil
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import protocol as p
from .link import TcpLink
from .protocol import FirmwareVersion, OutputMode, OutputStatus, ProtocolError, WifiStatus

BOARD_OTA_PORT = 3232      # UDP, on the board
PC_PORT = 3233             # TCP, on the PC: the board comes for the image (the lab's firewall lets it)
FLASH = 0                  # ArduinoOTA's commands
AUTH = 200
CHUNK = 1024
INVITATION_TRIES = 10
INVITATION_WAIT_S = 3.0
ACCEPT_WAIT_S = 10.0       # for the board to connect to the PC after accepting
CHUNK_WAIT_S = 30.0        # espota waits 10 s: too little when the WiFi loses packets in bursts
RESULT_WAIT_S = 60.0       # for the final OK, after the last chunk
RETURN_S = 60.0            # for the board to answer again after restarting
CONFIRM_S = 150.0          # it accepts at 30 s with network; at 120 s it would go back
TRIES = 3                  # the WiFi to the board loses packets at times: an upload can be cut

ENV_FILE = Path.home() / ".config" / "generador-funciones" / "wifi.env"


class OtaError(Exception):
    """A failure, said in plain words for the person."""


class UploadCut(OtaError):
    """The upload was cut halfway: worth another try."""


class Cancelled(OtaError):
    def __init__(self):
        super().__init__("Cancelado.")


Never = lambda: False   # noqa: E731


# --- the image ---

def firmware_dir_guess() -> Path | None:
    """The firmware folder of the repository this app runs from, if it does."""
    here = Path(__file__).resolve().parents[2] / "firmware"
    return here if (here / "platformio.ini").exists() else None


def build_dir(firmware_dir: Path) -> Path:
    return firmware_dir / ".pio" / "build" / "ideaspark"


@dataclass(frozen=True)
class Image:
    path: Path
    data: bytes
    version: FirmwareVersion      # from firmware_version.txt, written by the build

    @property
    def md5(self) -> str:
        return hashlib.md5(self.data).hexdigest()


def load_image(firmware_dir: Path) -> Image:
    folder = build_dir(firmware_dir)
    image, version = folder / "firmware.bin", folder / "firmware_version.txt"
    if not image.exists() or not version.exists():
        raise OtaError(f"No hay firmware compilado en {folder}: compílalo primero.")
    try:
        return Image(image, image.read_bytes(), p.parse_build_file(version.read_text(encoding="utf-8")))
    except ProtocolError:
        raise OtaError(f"No se entiende {version}: compila otra vez.") from None


def find_pio() -> str | None:
    for candidate in (shutil.which("pio"),
                      str(Path.home() / ".local" / "venvs" / "platformio" / "bin" / "pio"),
                      str(Path.home() / ".platformio" / "penv" / "bin" / "pio")):
        if candidate and os.access(candidate, os.X_OK):
            return candidate
    return None


def build(firmware_dir: Path, on_line: Callable[[str], None], cancelled: Callable[[], bool] = Never) -> None:
    """pio run -e ideaspark, line by line."""
    pio = find_pio()
    if pio is None:
        raise OtaError("No se encuentra PlatformIO (pio) para compilar.")
    proc = subprocess.Popen([pio, "run", "-e", "ideaspark"], cwd=firmware_dir, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace")
    tail: list[str] = []
    try:
        for line in proc.stdout:
            line = line.rstrip()
            tail = (tail + [line])[-40:]
            on_line(line)
            if cancelled():
                proc.terminate()
                raise Cancelled()
    finally:
        proc.stdout.close()
        proc.wait()
    if proc.returncode != 0:
        raise OtaError("No compila: no se manda nada. Mira los detalles.")


# --- the key ---

def read_key(env_file: Path = ENV_FILE) -> str:
    """OTA_PASSWORD, with the same rules as tools/wifi_alta.py. The messages never carry the key."""
    try:
        mode = env_file.stat().st_mode
    except FileNotFoundError:
        raise OtaError(f"No existe {env_file}: la clave de las actualizaciones va ahí (OTA_PASSWORD).") from None
    if mode & 0o077:
        raise OtaError(f"{env_file} lo pueden leer otros usuarios: chmod 600 {env_file}")
    values = {}
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    key = values.get("OTA_PASSWORD", "")
    if not key:
        raise OtaError(f"Falta OTA_PASSWORD en {env_file}.")
    if not (8 <= len(key.encode()) <= 63 and key.isascii() and key.isprintable()):
        raise OtaError("OTA_PASSWORD no vale: tienen que ser de 8 a 63 caracteres ASCII imprimibles.")
    return key


# --- the board, through the text protocol ---

@dataclass(frozen=True)
class BoardState:
    version: FirmwareVersion
    output: OutputStatus
    wifi: WifiStatus


def look_at_board(host: str, port: int = p.GENERATOR_PORT) -> BoardState:
    """What has to be known before sending anything."""
    link = TcpLink(host, port, connect_timeout=5, reply_timeout=5)
    try:
        link.open()
        version_line = link.request(p.VERSION)
        if not version_line.startswith("VERSION "):
            raise OtaError("La placa no conoce VERSION: su firmware es anterior a las actualizaciones por "
                           "WiFi. Grábalo por USB una vez.")
        state = BoardState(p.parse_version(version_line), p.parse_status(link.request(p.STATUS)),
                           p.parse_wifi(link.request(p.WIFI_STATUS)))
    except OtaError:
        raise
    except (OSError, ProtocolError) as e:
        raise OtaError(f"No se puede hablar con la placa en {host}: {e}") from None
    finally:
        link.close()
    if state.wifi.ota == "NOKEY":
        raise OtaError("La placa no tiene clave de actualizaciones: cárgala por USB con "
                       "tools/wifi_alta.py --solo-ota.")
    if state.output.mode is OutputMode.BURST or state.wifi.ota == "BUSY":
        raise OtaError("Hay una ráfaga en marcha y la placa no se actualiza durante una: "
                       "espera a que acabe o párala.")
    if state.wifi.ota != "ON":
        raise OtaError(f"La placa no escucha actualizaciones (OTA={state.wifi.ota}).")
    return state


def _ask_version(host: str, port: int, timeout: float) -> FirmwareVersion | None:
    """VERSION, or None if the board does not answer now."""
    link = TcpLink(host, port, connect_timeout=timeout, reply_timeout=timeout)
    try:
        link.open()
        return p.parse_version(link.request(p.VERSION))
    except (OSError, ProtocolError):
        return None
    finally:
        link.close()


def _sleep(seconds: float, cancelled: Callable[[], bool]) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if cancelled():
            raise Cancelled()
        time.sleep(min(0.1, max(0.0, end - time.monotonic())))


def wait_until_it_answers(host: str, port: int = p.GENERATOR_PORT, timeout: float = RETURN_S,
                          cancelled: Callable[[], bool] = Never) -> None:
    """After a cut upload the board may wait a while for the rest."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if _ask_version(host, port, 3) is not None:
            return
        _sleep(2, cancelled)
    raise OtaError(f"La placa no contesta desde hace {timeout:.0f} s: mírala por USB.")


def wait_return(host: str, expected: FirmwareVersion, port: int = p.GENERATOR_PORT,
                timeout: float = RETURN_S, first_wait: float = 3.0,
                cancelled: Callable[[], bool] = Never) -> FirmwareVersion:
    """Until the board answers again after restarting; it must run `expected`."""
    _sleep(first_wait, cancelled)
    end = time.monotonic() + timeout
    while True:
        version = _ask_version(host, port, 3)
        if version is not None:
            break
        if time.monotonic() > end:
            raise OtaError(f"La placa no ha vuelto en {timeout:.0f} s: mírala por USB.")
        _sleep(2, cancelled)
    if not version.same_build(expected):
        raise OtaError(f"No corre la imagen que se mandó: sigue con {version.firmware} "
                       f"({version.built}). Mírala por USB.")
    return version


def wait_confirmation(host: str, expected: FirmwareVersion, port: int = p.GENERATOR_PORT,
                      timeout: float = CONFIRM_S, every: float = 5.0,
                      on_version: Callable[[FirmwareVersion, float], None] = lambda v, s: None,
                      cancelled: Callable[[], bool] = Never) -> FirmwareVersion:
    """Until the board accepts the image (CHECK=OK). If it went back, the old
    image says CHECK=OK too: that is why FW and BUILT are compared."""
    started = time.monotonic()
    while time.monotonic() - started < timeout:
        version = _ask_version(host, port, 3)
        if version is not None:
            on_version(version, time.monotonic() - started)
            if not version.same_build(expected):
                raise OtaError("La placa ha vuelto a la imagen anterior: la nueva no consiguió red a tiempo, "
                               "o se reinició antes de aceptarla.")
            if version.check == "OK":
                return version
            if version.check != "PENDING":
                raise OtaError(f"La placa dice CHECK={version.check}: no está esperando confirmar la imagen.")
        _sleep(every, cancelled)
    raise OtaError(f"La placa no ha dado por buena la imagen en {timeout:.0f} s: mira su VERSION.")


# --- sending the image (ArduinoOTA's protocol) ---

def _answer(key: str, nonce: str, cnonce: str) -> str:
    """The board's check: MD5 of MD5(key), its nonce and ours."""
    key_md5 = hashlib.md5(key.encode()).hexdigest()
    return hashlib.md5(f"{key_md5}:{nonce}:{cnonce}".encode()).hexdigest()


def _invite(host: str, board_port: int, message: bytes, tries: int, wait: float,
            cancelled: Callable[[], bool]) -> tuple[socket.socket, tuple, str]:
    """Sends the invitation until the board answers. Returns the UDP socket,
    the board's address and its answer."""
    try:
        address = socket.getaddrinfo(host, board_port, socket.AF_INET, socket.SOCK_DGRAM)[0][4]
    except socket.gaierror:
        raise OtaError(f"No se encuentra {host}.") from None
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.settimeout(wait)
    for _ in range(tries):
        if cancelled():
            udp.close()
            raise Cancelled()
        try:
            udp.sendto(message, address)
            return udp, address, udp.recv(64).decode(errors="replace").strip()
        except TimeoutError:
            continue
        except OSError as e:
            udp.close()
            raise OtaError(f"No se puede mandar la invitación a {host}: {e}") from None
    udp.close()
    raise OtaError(f"La placa no contesta a la invitación (UDP {board_port}). ¿Deja pasar el cortafuegos "
                   f"el UDP {board_port} del PC a {host}? ¿Sigue encendida?")


def send_image(host: str, key: str, image: Image,
               progress: Callable[[int, int], None] = lambda sent, total: None,
               cancelled: Callable[[], bool] = Never,
               board_port: int = BOARD_OTA_PORT, pc_port: int = PC_PORT,
               invitation_tries: int = INVITATION_TRIES, invitation_wait: float = INVITATION_WAIT_S,
               accept_wait: float = ACCEPT_WAIT_S, chunk_wait: float = CHUNK_WAIT_S,
               result_wait: float = RESULT_WAIT_S) -> None:
    """Sends `image`. Raises UploadCut if the upload was cut (worth retrying)
    and OtaError for the rest, explained. Cancelling closes the connection:
    the board drops what it got and keeps its firmware."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Right after another update the port is still in TIME_WAIT for a minute.
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listener.bind(("0.0.0.0", pc_port))
        listener.listen(1)
    except OSError as e:
        listener.close()
        raise OtaError(f"El PC no puede abrir su puerto TCP {pc_port} ({e}): ¿lo usa otro programa?") from None
    pc_port = listener.getsockname()[1]
    connection = None
    try:
        size = len(image.data)
        udp, address, reply = _invite(host, board_port, f"{FLASH} {pc_port} {size} {image.md5}\n".encode(),
                                      invitation_tries, invitation_wait, cancelled)
        try:
            if reply.startswith("AUTH "):
                nonce = reply[5:].strip()
                cnonce = secrets.token_hex(16)
                udp.sendto(f"{AUTH} {cnonce} {_answer(key, nonce, cnonce)}\n".encode(), address)
                try:
                    reply = udp.recv(64).decode(errors="replace").strip()
                except TimeoutError:
                    raise OtaError("La placa no contesta a la clave.") from None
            if reply != "OK":
                if "Authentication" in reply:
                    raise OtaError("La clave no vale: la de la placa no es la OTA_PASSWORD de este PC "
                                   "(cárgala con tools/wifi_alta.py --solo-ota).")
                raise OtaError(f"La placa contesta algo inesperado a la invitación: {reply}")
        finally:
            udp.close()

        listener.settimeout(accept_wait)
        try:
            connection, _ = listener.accept()
        except TimeoutError:
            raise UploadCut(f"La placa aceptó, pero no vino a por la imagen (TCP {pc_port} del PC). Si se "
                            f"repite, mira que el cortafuegos deje pasar las conexiones de la placa al PC, "
                            f"puerto {pc_port}.") from None
        connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        connection.settimeout(chunk_wait)
        heard = b""
        sent = 0
        progress(0, size)
        try:
            while sent < size:
                if cancelled():
                    raise Cancelled()
                chunk = image.data[sent:sent + CHUNK]
                connection.sendall(chunk)
                # One chunk at a time: the board answers each with the bytes it wrote.
                answer = connection.recv(32)
                if not answer:
                    raise UploadCut("La placa cortó la conexión a mitad de la subida.")
                heard = (heard + answer)[-64:]
                sent += len(chunk)
                progress(sent, size)
            end = time.monotonic() + result_wait
            while b"OK" not in heard:
                if time.monotonic() > end:
                    raise UploadCut("La placa recibió la imagen pero no dijo OK.")
                connection.settimeout(max(0.1, end - time.monotonic()))
                answer = connection.recv(64)
                if not answer:
                    break
                heard = (heard + answer)[-128:]
        except TimeoutError:
            raise UploadCut("La subida se ha cortado: la placa dejó de contestar.") from None
        except OSError as e:
            raise UploadCut(f"La subida se ha cortado ({e}).") from None
        if b"OK" not in heard:
            text = heard.decode(errors="replace").strip(" 0123456789")
            raise OtaError(f"La placa no aceptó la imagen{': ' + text if text else ''}.")
    finally:
        if connection is not None:
            connection.close()
        listener.close()


# --- everything, step by step ---

STEPS = ("Compilar", "Mirar la placa", "Mandar la imagen", "Esperar a que vuelva", "Esperar a que la acepte")


@dataclass
class Plan:
    host: str
    firmware_dir: Path
    compile_first: bool = True
    env_file: Path | None = None     # None: ENV_FILE

    def key_file(self) -> Path:
        return self.env_file or ENV_FILE
    port: int = p.GENERATOR_PORT


class Reporter:
    """What the job tells the window. All of it is called from the job's thread."""

    def step(self, index: int, state: str, text: str = "") -> None:
        """state: running, done, skipped or failed."""

    def progress(self, done: float | None) -> None:
        """0..1, or None for "busy, no percentage"."""

    def log(self, line: str) -> None:
        pass


def run(plan: Plan, report: Reporter, cancelled: Callable[[], bool] = Never,
        send=send_image) -> FirmwareVersion:
    """The whole update. Returns the version the board runs at the end."""
    current = 0

    def start(i, text=""):
        nonlocal current
        current = i
        report.step(i, "running", text)

    try:
        key = read_key(plan.key_file())    # first: without it there is nothing to do

        start(0)
        if plan.compile_first:
            report.progress(None)
            build(plan.firmware_dir, report.log, cancelled)
            report.step(0, "done")
        else:
            report.step(0, "skipped", "Se manda lo último compilado")
        image = load_image(plan.firmware_dir)
        report.log(f"Imagen: FW={image.version.firmware} BUILT={image.version.built}, "
                   f"{len(image.data):,} bytes".replace(",", "."))

        start(1)
        board = look_at_board(plan.host, plan.port)
        report.log(f"La placa corre FW={board.version.firmware} BUILT={board.version.built}")
        if board.version.same_build(image.version):
            report.log("Ojo: la placa ya corre esta misma imagen; se manda igual.")
        if board.output.mode is OutputMode.CONTINUOUS:
            report.log("Aviso: la salida está en marcha; la actualización la para.")
        report.step(1, "done", f"Corre {board.version.firmware}")

        start(2)
        for attempt in range(1, TRIES + 1):
            if attempt > 1:
                report.log(f"Intento {attempt} de {TRIES}, cuando la placa vuelva a contestar...")
                report.progress(None)
                wait_until_it_answers(plan.host, plan.port, cancelled=cancelled)
            try:
                send(plan.host, key, image,
                     progress=lambda sent, total: report.progress(sent / total if total else None),
                     cancelled=cancelled)
                break
            except UploadCut as e:
                report.log(str(e))
                if attempt == TRIES:
                    raise OtaError(f"La subida se ha cortado {TRIES} veces: la WiFi hasta la placa pierde "
                                   f"demasiados paquetes ahora mismo. La placa sigue con el firmware de "
                                   f"antes.") from None
        report.step(2, "done")

        start(3)
        report.progress(None)
        version = wait_return(plan.host, image.version, plan.port, cancelled=cancelled)
        report.log(f"Ha vuelto: FW={version.firmware} SLOT={version.slot} CHECK={version.check}")
        report.step(3, "done")

        start(4, "Unos 30 s con red")

        def seen(v: FirmwareVersion, seconds: float) -> None:
            report.progress(min(seconds / 30.0, 1.0) if v.check == "PENDING" else 1.0)

        version = wait_confirmation(plan.host, image.version, plan.port, on_version=seen,
                                    cancelled=cancelled)
        report.progress(1.0)
        report.step(4, "done", f"CHECK={version.check}")
        report.log("Actualizada y confirmada.")
        return version
    except OtaError as e:
        report.step(current, "failed", str(e))
        raise
