import threading
import time

import pytest

from ibgenp import protocol as p
from ibgenp.link import GeneratorFullError, SerialLink, TcpLink
from ibgenp.protocol import OutputMode, ProtocolError

from fakes import FakeSerialGenerator, FakeTcpGenerator


@pytest.fixture
def fakes():
    made = []
    yield made
    for f in made:
        f.close()


def tcp(fakes, reply=None, **kw):
    g = FakeTcpGenerator(reply) if reply else FakeTcpGenerator()
    fakes.append(g)
    link = TcpLink("127.0.0.1", g.port, reply_timeout=kw.get("reply_timeout", 0.5))
    return g, link


# --- TCP, the same cases as the phone's LineClientTest ---

def test_connects_and_asks(fakes):
    g, link = tcp(fakes)
    link.open()
    assert link.is_open
    assert p.parse_status(link.request("STATUS")).mode is OutputMode.STOPPED
    assert link.request("NOPE") == "ERR UNKNOWN NOPE"
    assert g.received == ["PING", "STATUS", "NOPE"]
    link.close()


def test_the_fifth_client_is_told(fakes):
    _, link = tcp(fakes, lambda line: "ERR FULL")
    with pytest.raises(GeneratorFullError):
        link.open()
    assert not link.is_open


def test_something_that_is_not_the_generator(fakes):
    _, link = tcp(fakes, lambda line: "HELLO")
    with pytest.raises(ProtocolError):
        link.open()
    assert not link.is_open


def test_a_late_reply_closes_the_connection(fakes):
    # Otherwise the late reply would be taken as the next command's.
    _, link = tcp(fakes)
    link.open()
    with pytest.raises(TimeoutError):
        link.request("SILENCE")
    assert not link.is_open
    with pytest.raises(ConnectionError):
        link.request("STATUS")


def test_the_generator_closing(fakes):
    _, link = tcp(fakes)
    link.open()
    with pytest.raises(ConnectionError):
        link.request("BYE")
    assert not link.is_open


def test_close_cuts_a_request_that_waits(fakes):
    _, link = tcp(fakes, reply_timeout=10.0)
    link.open()
    failed = []
    t = threading.Thread(target=lambda: failed.append(_error_of(link.request, "SILENCE")))
    t.start()
    time.sleep(0.2)
    started = time.monotonic()
    link.close()
    t.join(2.0)
    assert not t.is_alive()
    assert isinstance(failed[0], OSError)
    assert time.monotonic() - started < 2.0


def test_nobody_listening(fakes):
    g, link = tcp(fakes)
    g.close()
    with pytest.raises(OSError):
        link.open()
    assert not link.is_open


def test_it_can_open_again_after_a_failure(fakes):
    g = FakeTcpGenerator(clients=2)
    fakes.append(g)
    link = TcpLink("127.0.0.1", g.port, reply_timeout=0.5)
    link.open()
    with pytest.raises(ConnectionError):
        link.request("BYE")
    link.open()
    assert link.request("PING") == "PONG"
    link.close()


# --- USB, on a pseudo-terminal ---

def usb(fakes, reply=None, **kw):
    g = FakeSerialGenerator(reply) if reply else FakeSerialGenerator()
    fakes.append(g)
    return g, SerialLink(g.path, reply_timeout=kw.get("reply_timeout", 0.5))


def test_usb_connects_and_asks(fakes):
    g, link = usb(fakes)
    link.open()
    assert p.parse_status(link.request("STATUS")).mode is OutputMode.STOPPED
    assert link.request("NOPE") == "ERR UNKNOWN NOPE"
    link.close()


def test_usb_skips_what_the_board_says_on_its_own(fakes):
    # After a reset the boot ROM talks at 74880 baud (garbage at 115200), then
    # the firmware may say ERR INIT ...: none of it is a reply.
    def chatty(line):
        if line == "STATUS":
            g.say("\x00\xfe\xf8ets Jun  8 2016 00:22:57\r\n\r\nrst:0x1 (POWERON_RESET)\r\n")
            g.say("ERR INIT DISPLAY\n")
            return "STATUS FREQ=1000.0000 DUTY=25.000 RUNNING=1 BITS=16 BURST=0 PULSES=0 " \
                   "MODE=CONTINUOUS REQUESTED=0"
        if line == "FREQ 10.0000":
            return "ERR BUSY FREQ"
        return "PONG" if line == "PING" else None
    g, link = usb(fakes, chatty)
    link.open()
    s = p.parse_status(link.request("STATUS"))
    assert (s.mode, s.duty_percent) == (OutputMode.CONTINUOUS, 25.0)
    assert link.request(p.frequency(10.0)) == "ERR BUSY FREQ"
    link.close()


def test_usb_drops_stale_input_before_asking(fakes):
    g, link = usb(fakes)
    link.open()
    g.say("STATUS FREQ=1.0000 DUTY=1.000 RUNNING=0 BITS=20 BURST=0 PULSES=0 MODE=STOPPED REQUESTED=0\n")
    time.sleep(0.1)
    assert p.parse_status(link.request("STATUS")).frequency_hz == 7.5
    link.close()


def test_usb_without_the_generator(fakes):
    _, link = usb(fakes, lambda line: None)
    with pytest.raises(TimeoutError):
        link.open()
    assert not link.is_open


def test_usb_port_that_does_not_exist():
    link = SerialLink("/dev/ttyNOSUCHPORT")
    with pytest.raises(OSError):
        link.open()
    assert not link.is_open


def test_usb_port_taken_by_another_ibgenp(fakes):
    g, first = usb(fakes)
    first.open()
    second = SerialLink(g.path, reply_timeout=0.5)
    with pytest.raises(OSError):
        second.open()
    first.close()


def test_usb_close_cuts_a_request_that_waits(fakes):
    _, link = usb(fakes, reply_timeout=10.0)
    link.open()
    failed = []
    t = threading.Thread(target=lambda: failed.append(_error_of(link.request, "SILENCE")))
    t.start()
    time.sleep(0.2)
    started = time.monotonic()
    link.close()
    t.join(2.0)
    assert not t.is_alive()
    assert isinstance(failed[0], OSError)
    assert time.monotonic() - started < 2.0


def _error_of(fn, *args):
    try:
        fn(*args)
    except Exception as e:
        return e
    return None
