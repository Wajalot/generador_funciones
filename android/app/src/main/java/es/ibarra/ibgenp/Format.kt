package es.ibarra.ibgenp

import java.util.Locale
import kotlin.math.roundToLong

// Numbers in Spanish, as on the board's screen (firmware/lib/StatusView):
// decimal comma, a point every three digits and six significant digits.

/** 1234567 -> "1.234.567". */
fun formatGrouped(value: Long): String {
    val digits = value.toString()
    val sign = if (digits.startsWith('-')) "-" else ""
    val body = digits.removePrefix("-")
    val out = StringBuilder(sign)
    body.forEachIndexed { i, c ->
        if (i > 0 && (body.length - i) % 3 == 0) out.append('.')
        out.append(c)
    }
    return out.toString()
}

/** 1000.0 -> "1,00000 kHz"; 37.5 -> "37,5000 Hz". The same text as on the board. */
fun formatFrequency(hz: Double): String {
    if (!hz.isFinite() || hz <= 0.0) return "0 Hz"
    val units = arrayOf("Hz", "kHz", "MHz")
    var unit = 0
    var v = hz
    while (unit < 2 && v >= 1000.0) {
        v /= 1000.0
        unit++
    }
    // Six significant digits: 1 to 3 before the comma. Rounding can carry
    // into one more digit (9,999996 -> 10,0000) or into the next unit
    // (999,9996 Hz -> 1,00000 kHz): try again with the new size.
    var before = if (v < 10.0) 1 else if (v < 100.0) 2 else 3
    var s = ""
    repeat(3) {
        s = String.format(Locale.ROOT, "%.${6 - before}f", v)
        val got = s.indexOf('.').let { if (it < 0) s.length else it }
        if (got <= before) return s.replace('.', ',') + " " + units[unit]
        if (got > 3 && unit < 2) {
            v /= 1000.0
            unit++
            before = 1
        } else {
            before = got
        }
    }
    return s.replace('.', ',') + " " + units[unit]
}

/** 50.0 -> "50,00 %". */
fun formatPercent(percent: Double): String =
    String.format(Locale.ROOT, "%.2f %%", if (percent.isFinite()) percent else 0.0).replace('.', ',')

/** A plain number for a text field: 7.5 -> "7,5"; 450.0 -> "450". Up to [decimals] decimals. */
fun formatInput(v: Double, decimals: Int = 4): String {
    val s = String.format(Locale.ROOT, "%.${decimals}f", v).trimEnd('0').trimEnd('.')
    return s.replace('.', ',')
}

/** 6.0 -> "6 s"; 90.0 -> "1 min 30 s"; 7200.0 -> "2 h 0 min". For how long a burst lasts. */
fun formatDuration(seconds: Double): String {
    if (!seconds.isFinite() || seconds < 0) return "-"
    if (seconds < 10) return formatInput(seconds, 1) + " s"
    val total = seconds.roundToLong()
    val h = total / 3600
    val m = (total % 3600) / 60
    val s = total % 60
    return when {
        h > 0 -> "$h h $m min"
        m > 0 -> "$m min $s s"
        else -> "$s s"
    }
}

/**
 * A number typed on the phone. The Spanish keyboard may send a decimal comma
 * or a point: "7,5" and "7.5" are both 7.5. With both, the comma is the
 * decimal one and the points group thousands: "1.234,5" is 1234.5. Null if
 * it is not a number.
 */
fun parseNumberEs(text: String): Double? {
    var t = text.trim().replace(" ", "")
    if (t.isEmpty()) return null
    if (',' in t) t = t.replace(".", "").replace(',', '.')
    if (t.count { it == '.' } > 1) return null
    // Kotlin also reads "NaN", "Infinity" and hexadecimal: only plain digits here.
    if (!t.all { it.isDigit() || it == '.' || it == '-' || it == '+' }) return null
    return t.toDoubleOrNull()?.takeIf { it.isFinite() }
}

/** A whole number typed on the phone; the points that group thousands are allowed. */
fun parseCountEs(text: String): Long? {
    val t = text.trim().replace(" ", "").replace(".", "")
    if (t.isEmpty() || !t.all { it.isDigit() }) return null
    return t.toLongOrNull()
}
