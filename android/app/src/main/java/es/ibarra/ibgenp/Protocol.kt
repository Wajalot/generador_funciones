package es.ibarra.ibgenp

import java.util.Locale

// The generator's text protocol, as described in firmware/README.md: one
// command per line, one reply line per command. Pure Kotlin, without Android,
// so that it is tested on the PC (app/src/test).

const val GENERATOR_PORT = 5025

const val MIN_FREQUENCY_HZ = 0.1
const val MAX_FREQUENCY_HZ = 40_000.0
const val MAX_BURST_PULSES = 4_294_967_295L

enum class OutputMode { STOPPED, CONTINUOUS, BURST }

/** What STATUS reports: the values the hardware really outputs, after rounding. */
data class OutputStatus(
    val frequencyHz: Double,
    val dutyPercent: Double,
    val mode: OutputMode,
    val burstEmitted: Long,
    val burstRequested: Long,
)

/** What COUNT reports about the counter input (GPIO35). */
data class CounterStatus(
    val total: Long,
    /** Measured frequency; null without a signal. */
    val frequencyHz: Double?,
    /** Measured duty; null when it is not measured (no signal, or above about 2 kHz). */
    val dutyPercent: Double?,
    val levelHigh: Boolean,
)

/** An ERR line: `ERR BUSY FREQ` gives code BUSY and detail FREQ. */
data class ErrorReply(val code: String, val detail: String)

/** Thrown when a reply does not have the expected shape. */
class ProtocolException(message: String) : Exception(message)

object Commands {
    const val PING = "PING"
    const val STATUS = "STATUS"
    const val COUNT = "COUNT"
    const val COUNT_CLEAR = "COUNT CLEAR"
    const val START = "START"
    const val STOP = "STOP"

    fun frequency(hz: Double) = "FREQ " + plain(hz)
    fun duty(percent: Double) = "DUTY " + plain(percent)
    fun burst(pulses: Long) = "BURST $pulses"

    // The firmware reads a decimal point; four decimals are below what it can do.
    private fun plain(v: Double) = String.format(Locale.ROOT, "%.4f", v)
}

/** Null for a reply that is not an error. */
fun parseError(line: String): ErrorReply? {
    if (line != "ERR" && !line.startsWith("ERR ")) return null
    val rest = line.removePrefix("ERR").trim()
    val code = rest.substringBefore(' ')
    val detail = if (' ' in rest) rest.substringAfter(' ') else ""
    return ErrorReply(code, detail)
}

/**
 * The KEY=value fields of a reply that starts with [head], read by name: the
 * firmware may add new fields at the end.
 */
fun parseFields(line: String, head: String): Map<String, String> {
    if (!line.startsWith("$head ")) throw ProtocolException("Se esperaba $head y llegó: $line")
    return line.removePrefix("$head ").split(' ')
        .filter { '=' in it }
        .associate { it.substringBefore('=') to it.substringAfter('=') }
}

private fun Map<String, String>.need(key: String): String =
    this[key] ?: throw ProtocolException("Falta $key en la respuesta")

private fun Map<String, String>.double(key: String): Double =
    need(key).toDoubleOrNull() ?: throw ProtocolException("$key no es un número")

private fun Map<String, String>.long(key: String): Long =
    need(key).toLongOrNull() ?: throw ProtocolException("$key no es un número entero")

fun parseStatus(line: String): OutputStatus {
    val f = parseFields(line, "STATUS")
    val remaining = f.long("BURST")
    val emitted = f.long("PULSES")
    // MODE and REQUESTED came in a later firmware. Without them, the mode is
    // guessed: wrong during the last pulse of a burst (BURST is already 0).
    val mode = when (f["MODE"]) {
        "STOPPED" -> OutputMode.STOPPED
        "CONTINUOUS" -> OutputMode.CONTINUOUS
        "BURST" -> OutputMode.BURST
        null -> when {
            remaining > 0 -> OutputMode.BURST
            f.need("RUNNING") == "1" -> OutputMode.CONTINUOUS
            else -> OutputMode.STOPPED
        }
        else -> throw ProtocolException("MODE desconocido: ${f["MODE"]}")
    }
    val requested = if ("REQUESTED" in f) f.long("REQUESTED") else remaining + emitted
    return OutputStatus(
        frequencyHz = f.double("FREQ"),
        dutyPercent = f.double("DUTY"),
        mode = mode,
        burstEmitted = emitted,
        burstRequested = requested,
    )
}

fun parseCount(line: String): CounterStatus {
    val f = parseFields(line, "COUNT")
    val hz = f.double("FREQ")
    return CounterStatus(
        total = f.long("TOTAL"),
        frequencyHz = if (hz > 0.0) hz else null,
        dutyPercent = f.need("DUTY").let { if (it == "-") null else it.toDoubleOrNull() },
        levelHigh = f.need("LEVEL") == "1",
    )
}
