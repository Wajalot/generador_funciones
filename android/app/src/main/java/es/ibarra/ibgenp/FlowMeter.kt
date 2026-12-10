package es.ibarra.ibgenp

import kotlin.math.roundToLong

// Flow meters such as the YF-S201 give a frequency proportional to the flow:
// f = K · Q, with K in Hz per L/min (7.5 for the YF-S201, from its datasheet).
// One litre is then K · 60 pulses (450 for the YF-S201). A real sensor
// differs from its datasheet: K is meant to be calibrated, so it is editable.

const val YF_S201_HZ_PER_LPM = 7.5

object FlowMeter {
    fun frequencyHz(litresPerMinute: Double, hzPerLpm: Double) = litresPerMinute * hzPerLpm

    fun pulsesPerLitre(hzPerLpm: Double) = hzPerLpm * 60.0

    fun pulses(litres: Double, hzPerLpm: Double): Long = (litres * pulsesPerLitre(hzPerLpm)).roundToLong()
}

/** How long a burst of [pulses] lasts at [frequencyHz]. */
fun burstSeconds(pulses: Long, frequencyHz: Double) = pulses / frequencyHz
