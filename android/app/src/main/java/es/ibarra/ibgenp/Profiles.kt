package es.ibarra.ibgenp

import org.json.JSONArray
import org.json.JSONObject

/**
 * A saved setting: frequency, duty and either a continuous output
 * ([pulses] null) or a burst of [pulses]. They live on the phone; the
 * generator only receives the commands.
 */
data class Profile(
    val name: String,
    val frequencyHz: Double,
    val dutyPercent: Double,
    val pulses: Long? = null,
    val builtIn: Boolean = false,
) {
    /** "7,5000 Hz · 50,00 % · continua" or "450 pulsos a 75,0000 Hz · 6 s". */
    fun description(): String {
        val f = formatFrequency(frequencyHz)
        return if (pulses == null) {
            "$f · ${formatPercent(dutyPercent)} · continua"
        } else {
            val what = if (pulses == 1L) "1 pulso" else "${formatGrouped(pulses)} pulsos"
            "$what a $f · ${formatPercent(dutyPercent)} · ${formatDuration(burstSeconds(pulses, frequencyHz))}"
        }
    }

    /** Null if it is fine; otherwise, what is wrong, to show as is. */
    fun problem(): String? = checkSetting(frequencyHz, dutyPercent, pulses)
}

/** Null if the generator will take these values; otherwise, why not, in plain words. */
fun checkSetting(frequencyHz: Double, dutyPercent: Double, pulses: Long?): String? = when {
    frequencyHz !in MIN_FREQUENCY_HZ..MAX_FREQUENCY_HZ -> "La frecuencia va de 0,1 Hz a 40 kHz."
    dutyPercent !in 0.0..100.0 -> "El ciclo de trabajo va de 0 a 100 %."
    pulses != null && pulses !in 1..MAX_BURST_PULSES -> "Los pulsos van de 1 a ${formatGrouped(MAX_BURST_PULSES)}."
    pulses != null && (dutyPercent <= 0.0 || dutyPercent >= 100.0) ->
        "Para una ráfaga, el ciclo de trabajo tiene que estar entre 0 y 100 %, sin llegar a ninguno de los dos."
    else -> null
}

/** Ready-made settings for the YF-S201 (K = 7,5 Hz por L/min) and a generic test. */
val BUILT_IN_PROFILES: List<Profile> = listOf(
    Profile("YF-S201 · 1 L/min", FlowMeter.frequencyHz(1.0, YF_S201_HZ_PER_LPM), 50.0, builtIn = true),
    Profile("YF-S201 · 10 L/min", FlowMeter.frequencyHz(10.0, YF_S201_HZ_PER_LPM), 50.0, builtIn = true),
    Profile("YF-S201 · 30 L/min (su máximo)", FlowMeter.frequencyHz(30.0, YF_S201_HZ_PER_LPM), 50.0, builtIn = true),
    Profile(
        "YF-S201 · 1 litro a 10 L/min",
        FlowMeter.frequencyHz(10.0, YF_S201_HZ_PER_LPM), 50.0,
        pulses = FlowMeter.pulses(1.0, YF_S201_HZ_PER_LPM), builtIn = true,
    ),
    Profile("Prueba · 1 kHz", 1000.0, 50.0, builtIn = true),
)

/** The user's profiles as JSON, for the phone's storage. Built-in ones are not stored. */
object ProfileCodec {
    fun encode(profiles: List<Profile>): String {
        val array = JSONArray()
        for (p in profiles.filterNot { it.builtIn }) {
            val o = JSONObject()
            o.put("name", p.name)
            o.put("frequencyHz", p.frequencyHz)
            o.put("dutyPercent", p.dutyPercent)
            if (p.pulses != null) o.put("pulses", p.pulses)
            array.put(o)
        }
        return array.toString()
    }

    /** Skips entries it cannot read instead of losing them all. */
    fun decode(json: String?): List<Profile> {
        if (json.isNullOrBlank()) return emptyList()
        val array = runCatching { JSONArray(json) }.getOrNull() ?: return emptyList()
        return (0 until array.length()).mapNotNull { i ->
            runCatching {
                val o = array.getJSONObject(i)
                Profile(
                    name = o.getString("name"),
                    frequencyHz = o.getDouble("frequencyHz"),
                    dutyPercent = o.getDouble("dutyPercent"),
                    pulses = if (o.has("pulses")) o.getLong("pulses") else null,
                )
            }.getOrNull()
        }
    }
}
