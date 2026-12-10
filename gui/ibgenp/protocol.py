"""The generator's text protocol (firmware/README.md): one command per line, one
reply line per command. Pure Python, without Qt, tested on its own; the same
rules as the phone app (android/.../Protocol.kt)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

GENERATOR_PORT = 5025

MIN_FREQUENCY_HZ = 0.1
MAX_FREQUENCY_HZ = 40_000.0
MAX_BURST_PULSES = 4_294_967_295


class OutputMode(Enum):
    STOPPED = "STOPPED"
    CONTINUOUS = "CONTINUOUS"
    BURST = "BURST"


@dataclass(frozen=True)
class OutputStatus:
    """What STATUS reports: the values the hardware really outputs, after rounding."""
    frequency_hz: float
    duty_percent: float
    mode: OutputMode
    burst_emitted: int
    burst_requested: int
    profiles_rev: int | None = None   # None with a firmware that does not keep profiles


@dataclass(frozen=True)
class CounterStatus:
    """What COUNT reports about the counter input (GPIO35)."""
    total: int
    frequency_hz: float | None   # None without a signal
    duty_percent: float | None   # None when not measured (no signal, or above about 2 kHz)
    level_high: bool


@dataclass(frozen=True)
class ErrorReply:
    """An ERR line: `ERR BUSY FREQ` gives code BUSY and detail FREQ."""
    code: str
    detail: str


class ProtocolError(Exception):
    """A reply that does not have the expected shape."""


PING = "PING"
VERSION = "VERSION"
STATUS = "STATUS"
COUNT = "COUNT"
COUNT_CLEAR = "COUNT CLEAR"
START = "START"
STOP = "STOP"
WIFI_STATUS = "WIFI STATUS"


def _plain(value: float) -> str:
    # The firmware reads a decimal point; four decimals are below what it can do.
    return f"{value:.4f}"


def frequency(hz: float) -> str:
    return "FREQ " + _plain(hz)


def duty(percent: float) -> str:
    return "DUTY " + _plain(percent)


def burst(pulses: int) -> str:
    return f"BURST {pulses}"


def expected_head(command: str) -> str:
    """How the reply to `command` starts when it is not an ERR. Used to skip
    stray lines on the USB, such as the boot messages after a reset."""
    if command == PING:
        return "PONG"
    if command in (STATUS, COUNT, VERSION):
        return command + " "
    if command in ("WIFI", WIFI_STATUS):
        return "WIFI "
    if command == PROFILE_INFO:
        return "PROFILE INFO "
    if command.startswith("PROFILE GET "):
        return "PROFILE ITEM " + command.split(" ")[2] + " "
    if command.startswith("PROFILE PUT "):
        return "OK PROFILE"
    if command == COUNT_CLEAR:
        return "OK COUNT CLEAR"
    if command.startswith("WIFI "):
        return "OK WIFI"            # OK WIFI SSID, OK WIFI CONNECT...
    return "OK " + command.split(" ")[0]


def parse_error(line: str) -> ErrorReply | None:
    """None for a reply that is not an error."""
    if line != "ERR" and not line.startswith("ERR "):
        return None
    rest = line[3:].strip()
    code, _, detail = rest.partition(" ")
    return ErrorReply(code, detail)


def parse_fields(line: str, head: str) -> dict[str, str]:
    """The KEY=value fields of a reply that starts with `head`, read by name:
    the firmware may add new fields at the end. In WIFI STATUS, SSID goes last
    and may carry spaces: it is kept whole."""
    if not line.startswith(head + " "):
        raise ProtocolError(f"Se esperaba {head} y llegó: {line}")
    body = line[len(head) + 1:]
    body, sep, ssid = body.partition(" SSID=") if head == "WIFI" else (body, "", "")
    fields = {}
    for item in body.split(" "):
        key, eq, value = item.partition("=")
        if eq:
            fields[key] = value
    if sep:
        fields["SSID"] = ssid
    return fields


def _need(fields: dict[str, str], key: str) -> str:
    if key not in fields:
        raise ProtocolError(f"Falta {key} en la respuesta")
    return fields[key]


def _float(fields: dict[str, str], key: str) -> float:
    try:
        value = float(_need(fields, key))
    except ValueError:
        raise ProtocolError(f"{key} no es un número") from None
    if value != value or value in (float("inf"), float("-inf")):
        raise ProtocolError(f"{key} no es un número")
    return value


def _int(fields: dict[str, str], key: str) -> int:
    text = _need(fields, key)
    if not (text.isascii() and text.isdigit()):
        raise ProtocolError(f"{key} no es un número entero")
    return int(text)


def parse_status(line: str) -> OutputStatus:
    f = parse_fields(line, "STATUS")
    remaining = _int(f, "BURST")
    emitted = _int(f, "PULSES")
    # MODE and REQUESTED came in a later firmware. Without them, the mode is
    # guessed: wrong during the last pulse of a burst (BURST is already 0).
    mode_text = f.get("MODE")
    if mode_text is None:
        if remaining > 0:
            mode = OutputMode.BURST
        elif _need(f, "RUNNING") == "1":
            mode = OutputMode.CONTINUOUS
        else:
            mode = OutputMode.STOPPED
    else:
        try:
            mode = OutputMode(mode_text)
        except ValueError:
            raise ProtocolError(f"MODE desconocido: {mode_text}") from None
    requested = _int(f, "REQUESTED") if "REQUESTED" in f else remaining + emitted
    return OutputStatus(
        frequency_hz=_float(f, "FREQ"),
        duty_percent=_float(f, "DUTY"),
        mode=mode,
        burst_emitted=emitted,
        burst_requested=requested,
        profiles_rev=_int(f, "PREV") if "PREV" in f else None,
    )


# The profiles the board keeps for the apps (firmware/lib/ProfileList).
PROFILE_INFO = "PROFILE INFO"
MAX_PROFILE_NAME_BYTES = 64


@dataclass(frozen=True)
class ProfileItem:
    modified: int          # ms since 1970, when it last changed
    frequency_hz: float
    duty_percent: float
    pulses: int            # 0: continuous
    deleted: bool
    name: str


def profile_get(index: int) -> str:
    return f"PROFILE GET {index}"


def profile_put(item: ProfileItem) -> str:
    return (f"PROFILE PUT {item.modified} {item.frequency_hz!r} {item.duty_percent!r} "
            f"{item.pulses} {int(item.deleted)} {item.name}")


def parse_profile_count(line: str) -> int:
    return _int(parse_fields(line, "PROFILE INFO"), "COUNT")


def parse_profile_item(line: str) -> ProfileItem:
    # PROFILE ITEM <i> <modified> <hz> <duty> <pulses> <deleted> <name>
    parts = line.split(" ", 8)
    try:
        if len(parts) != 9 or parts[:2] != ["PROFILE", "ITEM"] or not parts[8]:
            raise ValueError
        return ProfileItem(int(parts[3]), float(parts[4]), float(parts[5]), int(parts[6]),
                           parts[7] == "1", parts[8])
    except ValueError:
        raise ProtocolError(f"Perfil que no se entiende: {line}") from None


def parse_count(line: str) -> CounterStatus:
    f = parse_fields(line, "COUNT")
    hz = _float(f, "FREQ")
    duty_text = _need(f, "DUTY")
    try:
        duty_value = None if duty_text == "-" else float(duty_text)
    except ValueError:
        duty_value = None
    return CounterStatus(
        total=_int(f, "TOTAL"),
        frequency_hz=hz if hz > 0.0 else None,
        duty_percent=duty_value,
        level_high=_need(f, "LEVEL") == "1",
    )


@dataclass(frozen=True)
class FirmwareVersion:
    """What VERSION reports: the firmware (git describe), when it was built, the
    flash slot and whether an image that came over WiFi is accepted."""
    firmware: str
    built: str
    slot: str
    check: str   # OK, PENDING or - (flashed over USB)

    def same_build(self, other: "FirmwareVersion") -> bool:
        return (self.firmware, self.built) == (other.firmware, other.built)


def parse_version(line: str) -> FirmwareVersion:
    f = parse_fields(line, "VERSION")
    return FirmwareVersion(
        firmware=_need(f, "FW"),
        built=_need(f, "BUILT"),
        slot=f.get("SLOT", "-"),
        check=f.get("CHECK", "-"),
    )


def parse_build_file(text: str) -> FirmwareVersion:
    """firmware/.pio/build/ideaspark/firmware_version.txt: the same fields as
    VERSION, without the head, for the image that was compiled."""
    return parse_version("VERSION " + text.strip())


@dataclass(frozen=True)
class WifiStatus:
    """The parts of WIFI STATUS the app uses. The network's name (SSID) is
    left out on purpose: the app never shows it."""
    station: str  # the lab network: JOINED, JOINING or OFF
    ip: str       # "-" when not joined
    rssi: str
    fallback: str  # the generator's own network: ON, OFF or NOKEY
    ota: str      # the updates over WiFi: ON, NOKEY, BUSY or OFF
    drops: str

    @property
    def joined(self) -> bool:
        return self.station == "JOINED"


def parse_wifi(line: str) -> WifiStatus:
    f = parse_fields(line, "WIFI")
    return WifiStatus(
        station=f.get("STA", "-"),
        ip=f.get("IP", "-"),
        rssi=f.get("RSSI", "-"),
        fallback=f.get("AP", "-"),
        ota=f.get("OTA", "-"),
        drops=f.get("DROPS", "-"),
    )
