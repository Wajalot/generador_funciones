package es.ibarra.ibgenp

import java.io.IOException
import java.net.UnknownHostException

// Everything the app says, in plain Spanish. Pure Kotlin, tested on the PC.

const val LAB_HOST = "10.50.0.11"
const val FALLBACK_HOST = "192.168.4.1"
const val FALLBACK_SSID = "generador-4238"

/** Where the app looks for the generator. */
enum class Target { LAB, FALLBACK, OTHER }

fun hostFor(target: Target, otherHost: String) = when (target) {
    Target.LAB -> LAB_HOST
    Target.FALLBACK -> FALLBACK_HOST
    Target.OTHER -> otherHost.trim()
}

/** The output block, as on the board: the state, the frequency and the duty or the burst's progress. */
data class OutputTexts(val state: String, val frequency: String, val detail: String)

fun describeOutput(o: OutputStatus) = OutputTexts(
    state = when (o.mode) {
        OutputMode.STOPPED -> "Parada"
        OutputMode.CONTINUOUS -> "En marcha"
        OutputMode.BURST -> "Ráfaga en marcha"
    },
    frequency = formatFrequency(o.frequencyHz),
    detail = if (o.mode == OutputMode.BURST) {
        "Ráfaga ${formatGrouped(o.burstEmitted)} de ${formatGrouped(o.burstRequested)}"
    } else {
        "Ciclo de trabajo ${formatPercent(o.dutyPercent)}"
    },
)

/** The counter block, as on the board. [duty] is empty when there is nothing to say. */
data class InputTexts(val frequency: String, val duty: String, val total: String, val level: String)

fun describeInput(c: CounterStatus) = InputTexts(
    frequency = c.frequencyHz?.let { "Entrada ${formatFrequency(it)}" } ?: "Entrada: sin señal",
    // Above about 2 kHz the counter divides the edges and only sees the rising ones.
    duty = when {
        c.frequencyHz == null -> ""
        c.dutyPercent != null -> "Ciclo de trabajo ${formatPercent(c.dutyPercent)}"
        else -> "Ciclo de trabajo: hasta 2 kHz"
    },
    total = "Total ${formatGrouped(c.total)} " + if (c.total == 1L) "pulso" else "pulsos",
    level = if (c.levelHigh) "La entrada está en alto" else "La entrada está en bajo",
)

/** What an ERR reply means, for the person holding the phone. */
fun explainError(e: ErrorReply): String = when (e.code) {
    "BUSY" -> if (e.detail.startsWith("WIFI")) {
        "Hay una ráfaga en marcha: espera a que acabe o párala."
    } else {
        "Hay una ráfaga en marcha: párala (Paro) antes de cambiar la frecuencia o el ciclo de trabajo."
    }
    "BADARGS" -> if (e.detail == "BURST") {
        "Para una ráfaga, el ciclo de trabajo tiene que estar entre 0 y 100 %, sin llegar a ninguno de los dos."
    } else {
        "El generador no aceptó ese valor (${e.detail})."
    }
    "HW" -> "El generador avisa de un fallo raro al arrancar (ERR HW ${e.detail}). La salida arranca igual, como mucho un periodo tarde."
    "UNKNOWN" -> "El generador no conoce la orden ${e.detail}: ¿tiene un firmware antiguo?"
    "FULL" -> tooManyClients()
    else -> "El generador contestó: ERR ${e.code} ${e.detail}".trim()
}

private fun tooManyClients() =
    "El generador ya tiene 4 conexiones abiertas (el PC, otro móvil...). Cierra alguna y vuelve a intentarlo."

/** Why the app could not talk to the generator at [host]. */
fun explainLinkFailure(e: Exception, target: Target, host: String): String = when {
    host.isEmpty() -> "Escribe la dirección del generador en Conexión."
    e is GeneratorFullException -> tooManyClients()
    e is ProtocolException -> "En $host contesta algo que no es el generador."
    e is UnknownHostException -> "No se encuentra $host. Mejor con la IP, como 10.50.0.11."
    e is IOException -> when (target) {
        Target.LAB -> "No se llega a $host. ¿Está el móvil en la WiFi del laboratorio (o con la VPN) y el generador encendido?"
        Target.FALLBACK -> "No se llega a $host. Conecta el móvil a la WiFi $FALLBACK_SSID: aparece cuando el generador no encuentra la del laboratorio."
        Target.OTHER -> "No se llega a $host. ¿Es la dirección buena y está el generador encendido?"
    }
    else -> "Fallo inesperado: ${e.message ?: e.javaClass.simpleName}"
}
