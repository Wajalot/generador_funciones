import time

import pytest

from ibgenp.controller import Controller, Phase, Place
from ibgenp.link import TcpLink
from ibgenp.profiles import BUILT_IN_PROFILES, Profile
from ibgenp.protocol import OutputMode
from ibgenp.texts import Target

from fakes import FakeTcpGenerator, GeneratorModel


def wait_until(condition, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.01)
    return False


class Bench:
    """A controller pointed at a fake generator, with what it said."""

    def __init__(self, port: int):
        self.snapshots = []
        self.messages = []
        self.controller = Controller(
            Place(Target.OTHER, "127.0.0.1"), self.snapshots.append, self.messages.append,
            link_factory=lambda place: TcpLink(place.where, port, connect_timeout=0.5, reply_timeout=0.5),
            poll_s=0.05, retry_s=0.2)

    @property
    def now(self):
        return self.controller.snapshot


@pytest.fixture
def bench():
    made = []

    def make(model=None, clients=1):
        model = model or GeneratorModel()
        g = FakeTcpGenerator(model, clients=clients)
        b = Bench(g.port)
        made.append((g, b))
        b.controller.start()
        return model, g, b

    yield make
    for g, b in made:
        b.controller.stop()
        g.close()


def test_connects_and_shows_the_state(bench):
    _, _, b = bench()
    assert wait_until(lambda: b.now.connected and b.now.output and b.now.wifi)
    assert b.now.output.frequency_hz == 1000.0
    assert b.now.counter.total == 0
    assert b.now.version.firmware == "test"
    assert b.now.wifi.ota == "ON"
    assert all("secreta" not in repr(s) for s in b.snapshots)   # the network name never gets out


def test_a_profile_starts_from_scratch(bench):
    model, _, b = bench()
    assert wait_until(lambda: b.now.connected)
    [litre] = [p for p in BUILT_IN_PROFILES if p.pulses]
    b.controller.start_profile(litre)
    assert wait_until(lambda: b.now.output and b.now.output.mode is OutputMode.BURST)
    assert model.log == ["STOP", "FREQ 75.0000", "DUTY 50.0000", "BURST 450"]
    assert b.now.output.burst_requested == 450


def test_an_error_stops_the_commands_and_is_explained(bench):
    model, _, b = bench()
    model.mode, model.requested = "BURST", 10
    assert wait_until(lambda: b.now.connected)
    b.controller.send("FREQ 10.0000", "DUTY 20.0000")
    assert wait_until(lambda: b.messages)
    assert "párala" in b.messages[0]
    assert model.log == ["FREQ 10.0000"]


def test_a_profile_the_generator_would_refuse_is_not_sent(bench):
    model, _, b = bench()
    assert wait_until(lambda: b.now.connected)
    b.controller.start_profile(Profile("mal", 10.0, 100.0, pulses=5))
    assert "entre 0 y 100 %" in b.messages[0]
    time.sleep(0.2)
    assert model.log == []


def test_one_hiccup_reconnects_without_showing_a_failure(bench):
    model, _, b = bench(clients=2)
    assert wait_until(lambda: b.now.connected and b.now.output)
    model.hang_up_on_status = 1
    assert wait_until(lambda: model.hang_up_on_status == 0)
    assert wait_until(lambda: b.now.connected and b.now.output)
    assert all(s.phase is not Phase.FAILED for s in b.snapshots)


def test_a_generator_that_is_gone_is_explained(bench):
    model, g, b = bench()
    assert wait_until(lambda: b.now.connected)
    g.close()
    model.hang_up_on_status = 99
    assert wait_until(lambda: b.now.phase is Phase.FAILED)
    assert b.now.output is None
    assert wait_until(lambda: "No se llega" in b.now.reason)


def test_hold_lets_the_generator_go_until_release(bench):
    _, _, b = bench(clients=2)
    assert wait_until(lambda: b.now.connected)
    b.controller.hold("Actualizando el firmware")
    assert wait_until(lambda: b.now.phase is Phase.HELD)
    assert b.now.reason == "Actualizando el firmware"
    b.controller.send("START")
    assert "Espera" in b.messages[-1]
    b.controller.release()
    assert wait_until(lambda: b.now.connected and b.now.output)


def test_no_commands_without_a_connection():
    messages = []
    c = Controller(Place(Target.OTHER, ""), lambda s: None, messages.append)
    c.send("START")
    assert messages == ["No hay conexión con el generador."]


def test_an_empty_address_is_explained():
    snapshots = []
    c = Controller(Place(Target.OTHER, "  "), snapshots.append, lambda m: None, retry_s=0.1)
    c.start()
    try:
        assert wait_until(lambda: c.snapshot.phase is Phase.FAILED)
        assert "Escribe la dirección" in c.snapshot.reason
    finally:
        c.stop()


def test_moving_to_another_generator(bench):
    _, _, first = bench()
    second_model = GeneratorModel()
    second_model.freq = 7.5
    second = FakeTcpGenerator(second_model)
    try:
        assert wait_until(lambda: first.now.connected)
        first.controller._link_factory = lambda place: TcpLink(place.where, second.port, reply_timeout=0.5)
        first.controller.set_place(Place(Target.OTHER, "localhost"))
        assert wait_until(lambda: first.now.where == "localhost" and first.now.output
                          and first.now.output.frequency_hz == 7.5)
        assert "PING" in second.received
    finally:
        first.controller.stop()
        second.close()
