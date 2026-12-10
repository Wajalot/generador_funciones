# The same cases as firmware/test/test_status_view and the phone's FormatTest:
# the PC has to show the numbers exactly as the board's screen does.

from ibgenp import formatting as fmt


def test_groups_thousands_with_points():
    assert fmt.grouped(0) == "0"
    assert fmt.grouped(999) == "999"
    assert fmt.grouped(1000) == "1.000"
    assert fmt.grouped(30001) == "30.001"
    assert fmt.grouped(1_000_000) == "1.000.000"
    assert fmt.grouped(4_294_967_295) == "4.294.967.295"
    assert fmt.grouped(9_223_372_036_854_775_807) == "9.223.372.036.854.775.807"
    assert fmt.grouped(-1234) == "-1.234"


def test_frequency_has_six_significant_digits_as_on_the_board():
    assert fmt.frequency(0.1) == "0,10000 Hz"
    assert fmt.frequency(0.75) == "0,75000 Hz"
    assert fmt.frequency(7.5) == "7,50000 Hz"
    assert fmt.frequency(37.5004) == "37,5004 Hz"
    assert fmt.frequency(225.0023) == "225,002 Hz"
    assert fmt.frequency(1000.0) == "1,00000 kHz"
    assert fmt.frequency(1799.856) == "1,79986 kHz"
    assert fmt.frequency(33333.3333) == "33,3333 kHz"
    assert fmt.frequency(40000.0) == "40,0000 kHz"
    assert fmt.frequency(512000.0) == "512,000 kHz"
    assert fmt.frequency(4e6) == "4,00000 MHz"


def test_frequency_rounding_carries_into_the_next_size_or_unit():
    assert fmt.frequency(9.999996) == "10,0000 Hz"
    assert fmt.frequency(99.99996) == "100,000 Hz"
    assert fmt.frequency(999.9996) == "1,00000 kHz"
    assert fmt.frequency(999999.6) == "1,00000 MHz"


def test_frequency_without_a_value():
    assert fmt.frequency(0.0) == "0 Hz"
    assert fmt.frequency(-5.0) == "0 Hz"
    assert fmt.frequency(float("nan")) == "0 Hz"


def test_percent_has_two_decimals():
    assert fmt.percent(50.0) == "50,00 %"
    assert fmt.percent(33.3) == "33,30 %"
    assert fmt.percent(0.0) == "0,00 %"
    assert fmt.percent(100.0) == "100,00 %"


def test_input_values_drop_trailing_zeros():
    assert fmt.plain(7.5) == "7,5"
    assert fmt.plain(450.0) == "450"
    assert fmt.plain(0.1) == "0,1"
    assert fmt.plain(33.33333) == "33,3333"


def test_durations():
    assert fmt.duration(6.0) == "6 s"
    assert fmt.duration(0.5) == "0,5 s"
    assert fmt.duration(60.0) == "1 min 0 s"
    assert fmt.duration(90.0) == "1 min 30 s"
    assert fmt.duration(7200.0) == "2 h 0 min"
    assert fmt.duration(float("inf")) == "-"


def test_numbers_typed_with_comma_or_point():
    assert fmt.parse_number("7,5") == 7.5
    assert fmt.parse_number("7.5") == 7.5
    assert fmt.parse_number(" 7,5 ") == 7.5
    assert fmt.parse_number("1000") == 1000.0
    assert fmt.parse_number("1.234,5") == 1234.5
    for bad in ("", "abc", "1.2.3", "NaN", "nan", "Infinity", "inf", "0x10", "1e3", "1_000", "٣"):
        assert fmt.parse_number(bad) is None, bad


def test_whole_numbers_may_group_thousands():
    assert fmt.parse_count("450") == 450
    assert fmt.parse_count("1.000.000") == 1_000_000
    for bad in ("4,5", "-3", "", "99999999999999999999", "٣"):
        assert fmt.parse_count(bad) is None, bad
