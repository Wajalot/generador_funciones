import pytest

from ibgenp import protocol as p
from ibgenp.protocol import ErrorReply, OutputMode, ProtocolError


def test_commands_use_a_decimal_point():
    assert p.frequency(7.5) == "FREQ 7.5000"
    assert p.frequency(0.1) == "FREQ 0.1000"
    assert p.duty(33.3) == "DUTY 33.3000"
    assert p.burst(450) == "BURST 450"
    assert p.burst(p.MAX_BURST_PULSES) == "BURST 4294967295"


def test_status_of_the_current_firmware():
    s = p.parse_status("STATUS FREQ=1000.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=0 PULSES=0 "
                       "MODE=CONTINUOUS REQUESTED=0")
    assert s.frequency_hz == 1000.0
    assert s.duty_percent == 50.0
    assert s.mode is OutputMode.CONTINUOUS


def test_a_burst_during_its_last_pulse_is_still_a_burst():
    # BURST is already 0 while the last pulse is out: MODE says the truth.
    s = p.parse_status("STATUS FREQ=0.1000 DUTY=50.000 RUNNING=1 BITS=20 BURST=0 PULSES=1 "
                       "MODE=BURST REQUESTED=1")
    assert s.mode is OutputMode.BURST
    assert (s.burst_emitted, s.burst_requested) == (1, 1)


def test_burst_progress():
    s = p.parse_status("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=216 PULSES=234 "
                       "MODE=BURST REQUESTED=450")
    assert s.mode is OutputMode.BURST
    assert (s.burst_emitted, s.burst_requested) == (234, 450)


def test_status_of_an_older_firmware_without_mode_or_requested():
    burst = p.parse_status("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=216 PULSES=234")
    assert burst.mode is OutputMode.BURST
    assert burst.burst_requested == 450
    running = p.parse_status("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=0 PULSES=0")
    assert running.mode is OutputMode.CONTINUOUS
    stopped = p.parse_status("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=0 BITS=16 BURST=0 PULSES=450")
    assert stopped.mode is OutputMode.STOPPED


def test_fields_added_later_are_ignored():
    s = p.parse_status("STATUS FREQ=10.0000 DUTY=20.000 RUNNING=0 BITS=18 BURST=0 PULSES=0 "
                       "MODE=STOPPED REQUESTED=0 NEW=7")
    assert s.mode is OutputMode.STOPPED


@pytest.mark.parametrize("line", [
    "ERR BUSY STATUS",
    "STATUS DUTY=50.000 RUNNING=0 BITS=16 BURST=0 PULSES=0",
    "STATUS FREQ=nan DUTY=50.000 RUNNING=0 BITS=16 BURST=0 PULSES=0",
    "STATUS FREQ=1 DUTY=50.000 RUNNING=0 BITS=16 BURST=-1 PULSES=0",
    "STATUS FREQ=1 DUTY=50.000 RUNNING=0 BITS=16 BURST=0 PULSES=0 MODE=FAST",
    "STATUSFREQ=1",
])
def test_broken_status_is_rejected(line):
    with pytest.raises(ProtocolError):
        p.parse_status(line)


def test_count_with_signal():
    c = p.parse_count("COUNT TOTAL=12345678 FREQ=998.52 DUTY=50.000 LEVEL=1")
    assert c.total == 12_345_678
    assert c.frequency_hz == 998.52
    assert c.duty_percent == 50.0
    assert c.level_high


def test_count_without_signal_or_without_duty():
    none = p.parse_count("COUNT TOTAL=0 FREQ=0 DUTY=- LEVEL=0")
    assert none.frequency_hz is None
    assert none.duty_percent is None
    assert not none.level_high
    fast = p.parse_count("COUNT TOTAL=5 FREQ=40000.002 DUTY=- LEVEL=1")
    assert fast.frequency_hz == 40000.002
    assert fast.duty_percent is None


def test_errors():
    assert p.parse_error("ERR BUSY FREQ") == ErrorReply("BUSY", "FREQ")
    assert p.parse_error("ERR BADARGS WIFI PASS") == ErrorReply("BADARGS", "WIFI PASS")
    assert p.parse_error("ERR FULL") == ErrorReply("FULL", "")
    assert p.parse_error("ERR TOOLONG") == ErrorReply("TOOLONG", "")
    assert p.parse_error("OK FREQ 7.5000") is None
    assert p.parse_error("ERRATIC") is None


def test_expected_heads():
    assert p.expected_head("PING") == "PONG"
    assert p.expected_head("STATUS") == "STATUS "
    assert p.expected_head("COUNT") == "COUNT "
    assert p.expected_head("VERSION") == "VERSION "
    assert p.expected_head("WIFI") == "WIFI "
    assert p.expected_head("WIFI STATUS") == "WIFI "
    assert p.expected_head("COUNT CLEAR") == "OK COUNT CLEAR"
    assert p.expected_head("WIFI CONNECT") == "OK WIFI"
    assert p.expected_head("FREQ 7.5000") == "OK FREQ"
    assert p.expected_head("BURST 450") == "OK BURST"
    assert p.expected_head("STOP") == "OK STOP"


def test_version_of_the_board_and_of_the_build():
    v = p.parse_version("VERSION FW=b7d8af0 BUILT=2026-12-10T11:50:35 SLOT=ota_1 CHECK=OK")
    assert (v.firmware, v.built, v.slot, v.check) == ("b7d8af0", "2026-12-10T11:50:35", "ota_1", "OK")
    built = p.parse_build_file("FW=b7d8af0 BUILT=2026-12-10T11:50:35\n")
    assert built.same_build(v)
    other = p.parse_build_file("FW=b7d8af0-dirty BUILT=2026-12-10T13:02:11")
    assert not other.same_build(v)
    old = p.parse_version("VERSION FW=3670e1d BUILT=2026-12-09T10:00:00")
    assert (old.slot, old.check) == ("-", "-")
    with pytest.raises(ProtocolError):
        p.parse_version("VERSION BUILT=2026-12-10T11:50:35")


def test_wifi_status_never_carries_the_network_name():
    line = ("WIFI STA=JOINED IP=10.50.0.11 RSSI=-47 AP=OFF OTA=ON BSSID=6A:D8:12:0F:74:B6 CH=1 "
            "DROPS=3 SSID=una red con espacios DROPS=9")
    w = p.parse_wifi(line)
    assert w.joined
    assert (w.ip, w.rssi, w.fallback, w.ota, w.drops) == ("10.50.0.11", "-47", "OFF", "ON", "3")
    assert "una red" not in repr(w)
    off = p.parse_wifi("WIFI STA=OFF IP=- AP=ON OTA=NOKEY")
    assert not off.joined
    assert off.ota == "NOKEY"
