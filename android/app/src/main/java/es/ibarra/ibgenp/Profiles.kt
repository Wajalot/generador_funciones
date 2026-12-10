package es.ibarra.ibgenp

import org.json.JSONArray
import org.json.JSONObject

/**
 * A saved setting: frequency, duty and either a continuous output
 * ([pulses] null) or a burst of [pulses]. The user's ones are shared between
 * the phone and the PC through the board, which only keeps them.
 */
data class Profile(
    val name: String,
    val frequencyHz: Double,
    val dutyPercent: Double,
    val pulses: Long? = null,
    val builtIn: Boolean = false,
    /** For the sharing: ms since 1970 of the last change; 0, from before it. */
    val modified: Long = 0,
    /** Just the mark of a deleted one, so that it does not come back. */
    val deleted: Boolean = false,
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
            if (p.modified != 0L) o.put("modified", p.modified)
            if (p.deleted) o.put("deleted", true)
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
                    modified = o.optLong("modified", 0),
                    deleted = o.optBoolean("deleted", false),
                )
            }.getOrNull()
        }
    }
}

fun Profile.toItem() = ProfileItem(modified, frequencyHz, dutyPercent, pulses ?: 0, deleted, name)

fun ProfileItem.toProfile() = Profile(
    name, frequencyHz, dutyPercent, pulses.takeIf { it != 0L }, modified = modified, deleted = deleted,
)

/** Why [name] cannot be given to a profile; null if it can. */
fun nameProblem(name: String): String? = when {
    BUILT_IN_PROFILES.any { it.name == name } -> "Ya hay un perfil de serie con ese nombre: elige otro."
    name.toByteArray(Charsets.UTF_8).size > MAX_PROFILE_NAME_BYTES || name.any { it.isISOControl() } ->
        "Ese nombre es demasiado largo: acórtalo."
    else -> null
}

/** The ones the person sees, by name: the same order as on the PC. */
fun visibleProfiles(entries: List<Profile>): List<Profile> =
    entries.filterNot { it.deleted }.sortedWith(compareBy<Profile> { it.name.lowercase() }.thenBy { it.name })

/** A time for a change of [name], later than what it replaces even if the other device's clock runs ahead. */
fun stampFor(entries: List<Profile>, name: String, now: Long): Long =
    maxOf(now, (entries.filter { it.name == name }.maxOfOrNull { it.modified } ?: -1) + 1)

data class Merge(val entries: List<Profile>, val push: List<Profile>)

/**
 * The newest change of each name wins; on a tie, the board's, so that every
 * app ends up with the same (gui/ibgenp/profiles.py does the same).
 */
fun mergeProfiles(local: List<Profile>, board: List<Profile>): Merge {
    val builtIn = BUILT_IN_PROFILES.map { it.name }.toSet()
    val theirs = board.filter {
        it.name !in builtIn && it.dutyPercent.isFinite() && it.frequencyHz.isFinite() && it.frequencyHz > 0
    }.associateBy { it.name }
    val merged = LinkedHashMap<String, Profile>()
    local.forEach { merged[it.name] = it }
    for ((name, other) in theirs) {
        val mine = merged[name]
        if (mine == null || other.modified >= mine.modified) merged[name] = other
    }
    val push = merged.values.filter { p ->
        val other = theirs[p.name]
        // A mark of something the board never had is of no use to anybody.
        val newer = if (other == null) !p.deleted else p.modified > other.modified
        newer && nameProblem(p.name) == null
    }
    return Merge(merged.values.toList(), push)
}
