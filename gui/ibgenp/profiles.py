"""Saved settings (profiles) and the flow meter calculator. The same rules and
the same JSON as the phone app (Profiles.kt, FlowMeter.kt), so that profiles
can be copied between the two."""

from __future__ import annotations

import json
import math
import os
import threading
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import formatting as fmt
from .protocol import (MAX_BURST_PULSES, MAX_FREQUENCY_HZ, MAX_PROFILE_NAME_BYTES, MIN_FREQUENCY_HZ,
                       ProfileItem)

# Flow meters such as the YF-S201 give a frequency proportional to the flow:
# f = K · Q, with K in Hz per L/min (7.5 for the YF-S201, from its datasheet).
# One litre is then K · 60 pulses (450 for the YF-S201). A real sensor differs
# from its datasheet: K is meant to be calibrated, so it is editable.
YF_S201_HZ_PER_LPM = 7.5


def flow_frequency_hz(litres_per_minute: float, hz_per_lpm: float) -> float:
    return litres_per_minute * hz_per_lpm


def pulses_per_litre(hz_per_lpm: float) -> float:
    return hz_per_lpm * 60.0


def flow_pulses(litres: float, hz_per_lpm: float) -> int:
    # Half up, as Kotlin's roundToLong (Python's round() would give 112 for 112,5).
    return int(litres * pulses_per_litre(hz_per_lpm) + 0.5)


def burst_seconds(pulses: int, frequency_hz: float) -> float:
    """How long a burst of `pulses` lasts at `frequency_hz`."""
    return pulses / frequency_hz


def check_setting(frequency_hz: float, duty_percent: float, pulses: int | None) -> str | None:
    """None if the generator will take these values; otherwise, why not, in plain words."""
    if not MIN_FREQUENCY_HZ <= frequency_hz <= MAX_FREQUENCY_HZ:
        return "La frecuencia va de 0,1 Hz a 40 kHz."
    if not 0.0 <= duty_percent <= 100.0:
        return "El ciclo de trabajo va de 0 a 100 %."
    if pulses is not None and not 1 <= pulses <= MAX_BURST_PULSES:
        return f"Los pulsos van de 1 a {fmt.grouped(MAX_BURST_PULSES)}."
    if pulses is not None and (duty_percent <= 0.0 or duty_percent >= 100.0):
        return ("Para una ráfaga, el ciclo de trabajo tiene que estar entre 0 y 100 %, "
                "sin llegar a ninguno de los dos.")
    return None


@dataclass(frozen=True)
class Profile:
    """A saved setting: frequency, duty and either a continuous output (pulses
    None) or a burst of `pulses`. The user's ones are shared between the PC
    and the phone through the board, which only keeps them."""
    name: str
    frequency_hz: float
    duty_percent: float
    pulses: int | None = None
    built_in: bool = False
    # For the sharing: when it last changed (ms since 1970; 0, before there
    # was sharing) and whether it is just the mark of a deleted one.
    modified: int = field(default=0, compare=False)
    deleted: bool = False

    def description(self) -> str:
        """"7,50000 Hz · 50,00 % · continua" or "450 pulsos a 75,0000 Hz · 50,00 % · 6 s"."""
        f = fmt.frequency(self.frequency_hz)
        if self.pulses is None:
            return f"{f} · {fmt.percent(self.duty_percent)} · continua"
        what = "1 pulso" if self.pulses == 1 else f"{fmt.grouped(self.pulses)} pulsos"
        seconds = burst_seconds(self.pulses, self.frequency_hz)
        return f"{what} a {f} · {fmt.percent(self.duty_percent)} · {fmt.duration(seconds)}"

    def problem(self) -> str | None:
        return check_setting(self.frequency_hz, self.duty_percent, self.pulses)


BUILT_IN_PROFILES: tuple[Profile, ...] = (
    Profile("YF-S201 · 1 L/min", flow_frequency_hz(1.0, YF_S201_HZ_PER_LPM), 50.0, built_in=True),
    Profile("YF-S201 · 10 L/min", flow_frequency_hz(10.0, YF_S201_HZ_PER_LPM), 50.0, built_in=True),
    Profile("YF-S201 · 30 L/min (su máximo)", flow_frequency_hz(30.0, YF_S201_HZ_PER_LPM), 50.0,
            built_in=True),
    Profile("YF-S201 · 1 litro a 10 L/min", flow_frequency_hz(10.0, YF_S201_HZ_PER_LPM), 50.0,
            pulses=flow_pulses(1.0, YF_S201_HZ_PER_LPM), built_in=True),
    Profile("Prueba · 1 kHz", 1000.0, 50.0, built_in=True),
)


def encode(profiles: list[Profile] | tuple[Profile, ...]) -> str:
    """The user's profiles as JSON. Built-in ones are not stored."""
    out = []
    for p in profiles:
        if p.built_in:
            continue
        item = {"name": p.name, "frequencyHz": p.frequency_hz, "dutyPercent": p.duty_percent}
        if p.pulses is not None:
            item["pulses"] = p.pulses
        if p.modified:
            item["modified"] = p.modified
        if p.deleted:
            item["deleted"] = True
        out.append(item)
    return json.dumps(out, ensure_ascii=False, indent=1)


def decode(text: str | None) -> list[Profile]:
    """Skips entries it cannot read instead of losing them all."""
    if not text or not text.strip():
        return []
    try:
        items = json.loads(text)
    except ValueError:
        return []
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        try:
            pulses = item.get("pulses")
            out.append(Profile(
                name=str(item["name"]),
                frequency_hz=float(item["frequencyHz"]),
                duty_percent=float(item["dutyPercent"]),
                pulses=None if pulses is None else int(pulses),
                modified=int(item.get("modified", 0)),
                deleted=item.get("deleted") is True,
            ))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    return out


def default_store() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "ibgenp" / "perfiles.json"


class ProfileStore:
    """The user's profiles in a JSON file (by default ~/.config/ibgenp/perfiles.json)."""

    def __init__(self, path: Path | None = None):
        self.path = path or default_store()

    def load(self) -> list[Profile]:
        try:
            return decode(self.path.read_text(encoding="utf-8"))
        except OSError:
            return []

    def save(self, user_profiles: list[Profile]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(encode(user_profiles), encoding="utf-8")
        tmp.replace(self.path)   # never a half-written file


def to_item(p: Profile) -> ProfileItem:
    return ProfileItem(p.modified, p.frequency_hz, p.duty_percent, p.pulses or 0, p.deleted, p.name)


def from_item(item: ProfileItem) -> Profile:
    return Profile(item.name, item.frequency_hz, item.duty_percent, item.pulses or None,
                   modified=item.modified, deleted=item.deleted)


def _fits_the_board(p: Profile) -> bool:
    return (len(p.name.encode("utf-8")) <= MAX_PROFILE_NAME_BYTES and p.name.isprintable()
            and math.isfinite(p.frequency_hz) and math.isfinite(p.duty_percent)
            and 0 <= (p.pulses or 0) <= MAX_BURST_PULSES)


def merge(local: list[Profile], board: list[Profile]) -> tuple[list[Profile], list[Profile]]:
    """The newest change of each name wins; on a tie, the board's, so that every
    app ends up with the same. Returns the merged list and what the board lacks."""
    built_in = {b.name for b in BUILT_IN_PROFILES}
    merged = {p.name: p for p in local}
    theirs = {p.name: p for p in board
              if p.name not in built_in and math.isfinite(p.duty_percent)
              and math.isfinite(p.frequency_hz) and p.frequency_hz > 0}
    for name, other in theirs.items():
        mine = merged.get(name)
        if mine is None or other.modified >= mine.modified:
            merged[name] = other
    push = []
    for p in merged.values():
        other = theirs.get(p.name)
        # A mark of something the board never had is of no use to anybody.
        newer = not p.deleted if other is None else p.modified > other.modified
        if newer and _fits_the_board(p):
            push.append(p)
    return list(merged.values()), push


class ProfileBook:
    """The profiles the window shows: the built-in ones and the user's, kept in
    a store. Deleted ones stay as marks, for the sharing. The window and the
    worker that shares them both use it, hence the lock."""

    def __init__(self, store: ProfileStore, clock_ms=lambda: int(time.time() * 1000)):
        self.store = store
        self._clock_ms = clock_ms
        self._lock = threading.Lock()
        self.entries: list[Profile] = store.load()

    @property
    def user(self) -> list[Profile]:
        # By name: the same order on the PC and on the phone.
        return sorted((p for p in self.entries if not p.deleted), key=lambda p: (p.name.casefold(), p.name))

    @property
    def all(self) -> list[Profile]:
        return list(BUILT_IN_PROFILES) + self.user

    def _stamp(self, name: str) -> int:
        # Later than what it replaces, even if the other device's clock runs ahead.
        before = [p.modified for p in self.entries if p.name == name]
        return max([self._clock_ms()] + [m + 1 for m in before])

    def _keep(self, entries: list[Profile]) -> None:
        self.store.save(entries)
        self.entries = entries

    def save(self, profile: Profile) -> str:
        """Saves `profile`, replacing a profile of the user with the same name.
        Returns what to tell the person; ValueError if it cannot be saved."""
        name = profile.name.strip()
        if any(b.name == name for b in BUILT_IN_PROFILES):
            raise ValueError("Ya hay un perfil de serie con ese nombre: elige otro.")
        if len(name.encode("utf-8")) > MAX_PROFILE_NAME_BYTES or not name.isprintable():
            raise ValueError("Ese nombre es demasiado largo: acórtalo.")
        with self._lock:
            new = replace(profile, name=name, built_in=False, deleted=False, modified=self._stamp(name))
            self._keep([u for u in self.entries if u.name != name] + [new])
        return f"Perfil «{name}» guardado."

    def delete(self, name: str) -> None:
        with self._lock:
            stamp = self._stamp(name)
            self._keep([replace(u, deleted=True, modified=stamp) if u.name == name else u
                        for u in self.entries])

    def sync(self, board: list[Profile]) -> tuple[list[Profile], bool]:
        """Merges what the board has. Returns what to send to it, and whether
        what the person sees has changed."""
        with self._lock:
            before = self.user
            entries, push = merge(self.entries, board)
            if [(p, p.modified) for p in entries] != [(p, p.modified) for p in self.entries]:
                self._keep(entries)
            return push, self.user != before
