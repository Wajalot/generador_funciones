"""Numbers in Spanish, as on the board's screen (firmware/lib/StatusView) and in
the phone app (Format.kt): decimal comma, a point every three digits and six
significant digits."""

from __future__ import annotations

import math


def grouped(value: int) -> str:
    """1234567 -> "1.234.567"."""
    sign = "-" if value < 0 else ""
    body = str(abs(value))
    out = []
    for i, c in enumerate(body):
        if i > 0 and (len(body) - i) % 3 == 0:
            out.append(".")
        out.append(c)
    return sign + "".join(out)


def frequency(hz: float) -> str:
    """1000.0 -> "1,00000 kHz"; 37.5 -> "37,5000 Hz". The same text as on the board."""
    if not math.isfinite(hz) or hz <= 0.0:
        return "0 Hz"
    units = ("Hz", "kHz", "MHz")
    unit = 0
    v = hz
    while unit < 2 and v >= 1000.0:
        v /= 1000.0
        unit += 1
    # Six significant digits: 1 to 3 before the comma. Rounding can carry
    # into one more digit (9,999996 -> 10,0000) or into the next unit
    # (999,9996 Hz -> 1,00000 kHz): try again with the new size.
    before = 1 if v < 10.0 else 2 if v < 100.0 else 3
    s = ""
    for _ in range(3):
        s = f"{v:.{6 - before}f}"
        got = s.index(".") if "." in s else len(s)
        if got <= before:
            return s.replace(".", ",") + " " + units[unit]
        if got > 3 and unit < 2:
            v /= 1000.0
            unit += 1
            before = 1
        else:
            before = got
    return s.replace(".", ",") + " " + units[unit]


def percent(value: float) -> str:
    """50.0 -> "50,00 %"."""
    return f"{value if math.isfinite(value) else 0.0:.2f} %".replace(".", ",")


def plain(value: float, decimals: int = 4) -> str:
    """A plain number for a text field: 7.5 -> "7,5"; 450.0 -> "450"."""
    s = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def duration(seconds: float) -> str:
    """6.0 -> "6 s"; 90.0 -> "1 min 30 s"; 7200.0 -> "2 h 0 min". How long a burst lasts."""
    if not math.isfinite(seconds) or seconds < 0:
        return "-"
    if seconds < 10:
        return plain(seconds, 1) + " s"
    total = round(seconds)
    h, rest = divmod(total, 3600)
    m, s = divmod(rest, 60)
    if h > 0:
        return f"{h} h {m} min"
    if m > 0:
        return f"{m} min {s} s"
    return f"{s} s"


def parse_number(text: str) -> float | None:
    """A typed number: "7,5" and "7.5" are both 7.5. With both signs, the comma is
    the decimal one and the points group thousands: "1.234,5" is 1234.5. None if
    it is not a plain number."""
    t = text.strip().replace(" ", "")
    if not t:
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    if t.count(".") > 1:
        return None
    # Python also reads "nan", "inf", "1e3" and "1_000": only plain digits here.
    if not t.isascii() or not all(c.isdigit() or c in ".-+" for c in t):
        return None
    try:
        value = float(t)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def parse_count(text: str) -> int | None:
    """A typed whole number; the points that group thousands are allowed."""
    t = text.strip().replace(" ", "").replace(".", "")
    if not t or not t.isdigit() or not t.isascii():
        return None
    value = int(t)
    return value if value <= 9_223_372_036_854_775_807 else None
