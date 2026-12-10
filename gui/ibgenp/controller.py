"""The worker that talks to the generator, as the phone app's view model:
STATUS and COUNT twice a second, the person's commands in order, and the
reconnections. Pure Python with a thread; the window gets the results through
two callbacks (the Qt side turns them into signals).

One thread owns the link, so the polls and the commands never cross."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, replace
from enum import Enum
from typing import Callable

from . import protocol as p
from .link import Link, SerialLink, TcpLink
from .profiles import Profile, ProfileBook, from_item, to_item
from .protocol import CounterStatus, FirmwareVersion, OutputStatus, ProtocolError, WifiStatus
from .texts import DEFAULT_SERIAL, Target, explain_error, explain_link_failure, host_for

log = logging.getLogger(__name__)

POLL_S = 0.5          # STATUS and COUNT, twice a second
RETRY_S = 3.0         # a new try after a failed connection
WIFI_EVERY_S = 10.0   # WIFI STATUS, for the signal and whether updates over WiFi are on


@dataclass(frozen=True)
class Place:
    """Where the app looks for the generator."""
    target: Target = Target.LAB
    other_host: str = ""
    serial_port: str = DEFAULT_SERIAL

    @property
    def where(self) -> str:
        if self.target is Target.USB:
            return self.serial_port.strip()
        return host_for(self.target, self.other_host)


def make_link(place: Place) -> Link:
    if place.target is Target.USB:
        return SerialLink(place.where)
    return TcpLink(place.where)


class Phase(Enum):
    IDLE = "IDLE"
    CONNECTING = "CONNECTING"
    CONNECTED = "CONNECTED"
    FAILED = "FAILED"
    HELD = "HELD"         # let go on purpose (an update over WiFi is running)


@dataclass(frozen=True)
class Snapshot:
    """Everything the window shows about the generator."""
    phase: Phase = Phase.IDLE
    where: str = ""
    reason: str = ""      # why it failed or why it is held
    output: OutputStatus | None = None
    counter: CounterStatus | None = None
    version: FirmwareVersion | None = None
    wifi: WifiStatus | None = None
    via_usb: bool = False

    @property
    def connected(self) -> bool:
        return self.phase is Phase.CONNECTED


class Controller:
    def __init__(self, place: Place,
                 on_snapshot: Callable[[Snapshot], None],
                 on_message: Callable[[str], None],
                 link_factory: Callable[[Place], Link] = make_link,
                 poll_s: float = POLL_S, retry_s: float = RETRY_S, wifi_every_s: float = WIFI_EVERY_S,
                 book: ProfileBook | None = None, on_profiles: Callable[[], None] = lambda: None):
        self._on_snapshot = on_snapshot
        self._on_message = on_message
        self._link_factory = link_factory
        self._poll_s = poll_s
        self._retry_s = retry_s
        self._wifi_every_s = wifi_every_s

        self._cv = threading.Condition()
        self._woken = False
        self._running = False
        self._place = place
        self._place_changed = False
        self._held: str | None = None
        self._actions: deque[tuple[str, ...]] = deque()
        self._link: Link | None = None
        self._book = book
        self._on_profiles = on_profiles
        self._synced_rev: int | None = None   # None: the profiles have to be shared again
        self._full_told = False
        self._thread: threading.Thread | None = None
        self.snapshot = Snapshot(where=place.where, via_usb=place.target is Target.USB)

    # --- from the window's thread ---
    @property
    def place(self) -> Place:
        return self._place

    def start(self) -> None:
        if self._thread is not None:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="ibgenp-generator", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        with self._cv:
            self._running = False
            self._wake()
        self._cut()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    def set_place(self, place: Place) -> None:
        """Looks for the generator somewhere else; the worker reconnects at once."""
        with self._cv:
            self._place = place
            self._place_changed = True
            self._actions.clear()
            self._wake()
        self._cut()

    def hold(self, reason: str) -> None:
        """Lets the generator go (and its connection slot) until release()."""
        with self._cv:
            self._held = reason
            self._actions.clear()
            self._wake()
        self._cut()

    def release(self) -> None:
        with self._cv:
            self._held = None
            self._wake()

    def send(self, *commands: str) -> None:
        """Sends `commands` in order and stops at the first ERR, which is
        explained to the person. Then asks for fresh values."""
        if self._held is not None:
            self._on_message("Espera a que acabe la actualización.")
            return
        if not self.snapshot.connected:
            self._on_message("No hay conexión con el generador.")
            return
        with self._cv:
            self._actions.append(tuple(commands))
            self._wake()

    def sync_profiles(self) -> None:
        """The person saved or deleted a profile: share it as soon as possible."""
        with self._cv:
            self._synced_rev = None
            self._wake()

    def set_frequency(self, hz: float) -> None:
        self.send(p.frequency(hz))

    def set_duty(self, percent: float) -> None:
        self.send(p.duty(percent))

    def start_output(self) -> None:
        self.send(p.START)

    def stop_output(self) -> None:
        self.send(p.STOP)

    def burst(self, pulses: int) -> None:
        self.send(p.burst(pulses))

    def clear_count(self) -> None:
        self.send(p.COUNT_CLEAR)

    def start_profile(self, profile: Profile) -> None:
        """Starts `profile` from scratch: stop, frequency, duty, then continuous or the burst."""
        problem = profile.problem()
        if problem is not None:
            self._on_message(problem)
            return
        run = p.START if profile.pulses is None else p.burst(profile.pulses)
        self.send(p.STOP, p.frequency(profile.frequency_hz), p.duty(profile.duty_percent), run)

    # --- internals ---
    def _wake(self) -> None:
        self._woken = True
        self._cv.notify_all()

    def _cut(self) -> None:
        link = self._link
        if link is not None:
            link.close()   # also cuts a request that waits in the worker

    def _wait(self, seconds: float | None) -> None:
        """Waits `seconds` (None: until woken), or less if something asks for the worker."""
        with self._cv:
            self._cv.wait_for(lambda: self._woken, seconds)
            self._woken = False

    def _interrupted(self) -> bool:
        """The failure was ours: a new place, a hold or the app closing."""
        with self._cv:
            return not self._running or self._place_changed or self._held is not None

    def _publish(self, **changes) -> None:
        self.snapshot = replace(self.snapshot, **changes)
        self._on_snapshot(self.snapshot)

    def _fail(self, reason: str) -> None:
        self._publish(phase=Phase.FAILED, reason=reason, output=None, counter=None,
                      version=None, wifi=None)

    def _close_link(self) -> None:
        link, self._link = self._link, None
        if link is not None:
            link.close()

    def _run(self) -> None:
        # One failed poll (a WiFi hiccup) reconnects at once and keeps the
        # values on screen; only a second failure in a row shows the error.
        retry_at_once = True
        next_wifi = 0.0
        try:
            while True:
                with self._cv:
                    if not self._running:
                        return
                    place = self._place
                    changed, self._place_changed = self._place_changed, False
                    held = self._held
                if changed:
                    self._close_link()
                    retry_at_once = True
                    self._publish(phase=Phase.IDLE, where=place.where, reason="", output=None,
                                  counter=None, version=None, wifi=None,
                                  via_usb=place.target is Target.USB)
                if held is not None:
                    self._close_link()
                    self._publish(phase=Phase.HELD, reason=held, output=None, counter=None, wifi=None)
                    self._wait(None)
                    continue

                if self._link is None or not self._link.is_open:
                    if not self._connect(place):
                        self._wait(self._retry_s)
                        continue
                    next_wifi = 0.0

                with self._cv:
                    action = self._actions.popleft() if self._actions else None
                if action is not None:
                    self._do(action)
                    continue          # and poll at once: fresh values

                try:
                    wifi_due = time.monotonic() >= next_wifi
                    self._poll(wifi_due)
                    if wifi_due:
                        next_wifi = time.monotonic() + self._wifi_every_s
                    retry_at_once = True
                except Exception as e:
                    self._close_link()
                    if self._interrupted():
                        continue
                    log.warning("poll of %s failed: %s", place.where, e)
                    if retry_at_once:
                        retry_at_once = False
                        self._publish(phase=Phase.CONNECTING)
                        continue
                    self._fail(f"Se perdió la conexión con {place.where}. Reintentando...")
                    self._wait(self._retry_s)
                    continue
                self._wait(self._poll_s)
        finally:
            self._close_link()

    def _connect(self, place: Place) -> bool:
        where = place.where
        self._publish(phase=Phase.CONNECTING, where=where, reason="",
                      via_usb=place.target is Target.USB)
        try:
            if not where:
                raise ValueError("sin dirección")
            self._link = self._link_factory(place)
            self._link.open()
            version = self._ask_version()
        except Exception as e:
            self._close_link()
            if self._interrupted():
                return False
            log.warning("connection to %s failed: %s", where, e)
            self._fail(explain_link_failure(e, place.target, where))
            return False
        if self._interrupted():     # the place changed while connecting
            self._close_link()
            return False
        self._synced_rev = None
        self._publish(phase=Phase.CONNECTED, version=version)
        return True

    def _ask_version(self) -> FirmwareVersion | None:
        reply = self._link.request(p.VERSION)
        if p.parse_error(reply) is not None:
            return None        # a firmware older than VERSION
        try:
            return p.parse_version(reply)
        except ProtocolError:
            return None

    def _poll(self, with_wifi: bool) -> None:
        output = p.parse_status(self._link.request(p.STATUS))
        counter = p.parse_count(self._link.request(p.COUNT))
        changes = dict(output=output, counter=counter)
        if with_wifi:
            reply = self._link.request(p.WIFI_STATUS)
            if p.parse_error(reply) is None:
                changes["wifi"] = p.parse_wifi(reply)
        self._publish(**changes)
        # Not during a burst: the board does not write its flash then.
        if (self._book is not None and output.profiles_rev is not None
                and output.profiles_rev != self._synced_rev and output.mode is not p.OutputMode.BURST):
            self._share_profiles(output.profiles_rev)

    def _share_profiles(self, rev: int) -> None:
        # Marked first: a save while this runs sets it back to None.
        self._synced_rev = rev
        count = p.parse_profile_count(self._link.request(p.PROFILE_INFO))
        board = [from_item(p.parse_profile_item(self._link.request(p.profile_get(i))))
                 for i in range(count)]
        try:
            push, changed = self._book.sync(board)
        except OSError as e:       # the file on the PC: not the generator's fault
            self._on_message(f"No se pudieron guardar los perfiles: {e}")
            return
        if changed:
            self._on_profiles()
        for profile in push:
            error = p.parse_error(self._link.request(p.profile_put(to_item(profile))))
            if error is None:
                continue
            if error.code == "BUSY":
                self._synced_rev = None
            elif error.code != "FULL":
                self._on_message(explain_error(error))
            elif not self._full_told:
                self._full_told = True
                self._on_message("La placa no tiene sitio para más perfiles: borra alguno para compartir los nuevos.")
            return

    def _do(self, commands: tuple[str, ...]) -> None:
        try:
            for command in commands:
                error = p.parse_error(self._link.request(command))
                if error is not None:
                    self._on_message(explain_error(error))
                    return
        except (OSError, ProtocolError):
            self._close_link()
            if not self._interrupted():
                self._on_message("Se perdió la conexión: la orden puede no haber llegado.")
