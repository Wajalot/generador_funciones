"""Everything the app says about the generator, in plain Spanish (as the phone
app, Texts.kt). Pure Python, tested on its own."""

from __future__ import annotations

import errno
import socket
from dataclasses import dataclass
from enum import Enum

from . import formatting as fmt
from .link import GeneratorFullError
from .protocol import CounterStatus, ErrorReply, OutputMode, OutputStatus, ProtocolError

LAB_HOST = "10.50.0.11"
FALLBACK_HOST = "192.168.4.1"
FALLBACK_SSID = "generador-4238"
DEFAULT_SERIAL = "/dev/ttyUSB0"


class Target(Enum):
    """Where the app looks for the generator."""
    LAB = "LAB"
    FALLBACK = "FALLBACK"
    OTHER = "OTHER"
    USB = "USB"


def host_for(target: Target, other_host: str) -> str:
    if target is Target.LAB:
        return LAB_HOST
    if target is Target.FALLBACK:
        return FALLBACK_HOST
    return other_host.strip()


@dataclass(frozen=True)
class OutputTexts:
    state: str
    frequency: str
    detail: str


def describe_output(o: OutputStatus) -> OutputTexts:
    """The output block, as on the board: the state, the frequency and the duty
    or the burst's progress."""
    state = {OutputMode.STOPPED: "Parada", OutputMode.CONTINUOUS: "En marcha",
             OutputMode.BURST: "Ráfaga en marcha"}[o.mode]
    if o.mode is OutputMode.BURST:
        detail = f"Ráfaga {fmt.grouped(o.burst_emitted)} de {fmt.grouped(o.burst_requested)}"
    else:
        detail = f"Ciclo de trabajo {fmt.percent(o.duty_percent)}"
    return OutputTexts(state, fmt.frequency(o.frequency_hz), detail)


@dataclass(frozen=True)
class InputTexts:
    frequency: str
    duty: str     # empty when there is nothing to say
    total: str
    level: str


def describe_input(c: CounterStatus) -> InputTexts:
    """The counter block, as on the board."""
    if c.frequency_hz is None:
        frequency, duty = "Entrada: sin señal", ""
    else:
        frequency = f"Entrada {fmt.frequency(c.frequency_hz)}"
        # Above about 2 kHz the counter divides the edges and only sees the rising ones.
        duty = (f"Ciclo de trabajo {fmt.percent(c.duty_percent)}" if c.duty_percent is not None
                else "Ciclo de trabajo: hasta 2 kHz")
    total = f"Total {fmt.grouped(c.total)} " + ("pulso" if c.total == 1 else "pulsos")
    level = "La entrada está en alto" if c.level_high else "La entrada está en bajo"
    return InputTexts(frequency, duty, total, level)


def _too_many_clients() -> str:
    return ("El generador ya tiene 4 conexiones abiertas (el móvil, otro PC...). "
            "Cierra alguna y vuelve a intentarlo.")


def explain_error(e: ErrorReply) -> str:
    """What an ERR reply means, for the person at the PC."""
    if e.code == "BUSY":
        if e.detail.startswith("WIFI"):
            return "Hay una ráfaga en marcha: espera a que acabe o párala."
        return "Hay una ráfaga en marcha: párala (Paro) antes de cambiar la frecuencia o el ciclo de trabajo."
    if e.code == "BADARGS":
        if e.detail == "BURST":
            return ("Para una ráfaga, el ciclo de trabajo tiene que estar entre 0 y 100 %, "
                    "sin llegar a ninguno de los dos.")
        return f"El generador no aceptó ese valor ({e.detail})."
    if e.code == "HW":
        return (f"El generador avisa de un fallo raro al arrancar (ERR HW {e.detail}). "
                "La salida arranca igual, como mucho un periodo tarde.")
    if e.code == "UNKNOWN":
        return f"El generador no conoce la orden {e.detail}: ¿tiene un firmware antiguo?"
    if e.code == "FULL":
        return _too_many_clients()
    return f"El generador contestó: ERR {e.code} {e.detail}".strip()


def explain_link_failure(e: Exception, target: Target, where: str) -> str:
    """Why the app could not talk to the generator at `where` (a host or a serial port)."""
    if not where:
        return "Escribe la dirección del generador en la conexión." if target is not Target.USB \
            else "Elige el puerto USB del generador."
    if isinstance(e, GeneratorFullError):
        return _too_many_clients()
    if isinstance(e, ProtocolError):
        return f"En {where} contesta algo que no es el generador."
    if target is Target.USB:
        # pyserial wraps the OSError of open() in a SerialException with the same errno.
        code = getattr(e, "errno", None)
        if isinstance(e, PermissionError) or code in (errno.EACCES, errno.EPERM):
            return f"No hay permiso para abrir {where}: tu usuario tiene que estar en el grupo dialout."
        if code in (errno.EBUSY, errno.EAGAIN):   # EAGAIN: the lock of exclusive=True
            return f"{where} lo tiene abierto otro programa. Ciérralo y vuelve a intentarlo."
        if isinstance(e, FileNotFoundError) or code in (errno.ENOENT, errno.ENXIO, errno.ENODEV):
            return (f"No está {where}. ¿Está enchufada la placa? Con un cable solo de carga no aparece, "
                    "y en el cuarto puerto del hub Realtek tampoco.")
        if isinstance(e, TimeoutError):
            return f"Por {where} no contesta el generador. ¿Es su puerto? ¿Lo tiene abierto otro programa?"
        return f"No se puede usar {where}: {e}"
    if isinstance(e, socket.gaierror):
        return f"No se encuentra {where}. Mejor con la IP, como {LAB_HOST}."
    if isinstance(e, OSError):
        if target is Target.LAB:
            return (f"No se llega a {where}. ¿Está el PC en la red del laboratorio (o con la VPN) "
                    "y el generador encendido?")
        if target is Target.FALLBACK:
            return (f"No se llega a {where}. Conecta el PC a la WiFi {FALLBACK_SSID}: aparece cuando "
                    "el generador no encuentra la del laboratorio.")
        return f"No se llega a {where}. ¿Es la dirección buena y está el generador encendido?"
    return f"Fallo inesperado: {e or type(e).__name__}"
