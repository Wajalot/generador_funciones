package es.ibarra.ibgenp

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp

@Composable
fun ControlScreen(vm: GeneratorViewModel) {
    val s by vm.state.collectAsState()
    var frequencyText by rememberSaveable { mutableStateOf("") }
    var dutyText by rememberSaveable { mutableStateOf("") }
    var pulsesText by rememberSaveable { mutableStateOf("") }
    val on = s.connected

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Header(s.link)
        OutputBlock(s.output)

        Section("Entrada (GPIO35), medido")
        InputCard(s.counter, enabled = on, onClear = vm::clearCount)

        Section("Salida (GPIO22)")
        Card {
            NumberField(
                value = frequencyText, onValueChange = { frequencyText = it },
                label = "Frecuencia (Hz)", placeholder = "de 0,1 a 40.000",
                buttonText = "Cambiar", enabled = on,
                onSend = {
                    val hz = parseNumberEs(frequencyText)
                    when {
                        hz == null -> vm.notify("Escribe la frecuencia en Hz, por ejemplo 7,5 o 1000.")
                        hz !in MIN_FREQUENCY_HZ..MAX_FREQUENCY_HZ -> vm.notify("La frecuencia va de 0,1 Hz a 40 kHz.")
                        else -> vm.setFrequency(hz)
                    }
                },
            )
            NumberField(
                value = dutyText, onValueChange = { dutyText = it },
                label = "Ciclo de trabajo (%)", placeholder = "de 0 a 100",
                buttonText = "Cambiar", enabled = on,
                onSend = {
                    val pct = parseNumberEs(dutyText)
                    when {
                        pct == null -> vm.notify("Escribe el ciclo de trabajo en %, por ejemplo 50.")
                        pct !in 0.0..100.0 -> vm.notify("El ciclo de trabajo va de 0 a 100 %.")
                        else -> vm.setDuty(pct)
                    }
                },
            )
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                IbButton("Marcha", vm::start, Modifier.weight(1f), Kind.GO, enabled = on, big = true)
                IbButton("Paro", vm::stop, Modifier.weight(1f), Kind.STOP, enabled = on, big = true)
            }
        }

        Section("Ráfaga")
        Card {
            Detail("Un número exacto de pulsos, con la frecuencia y el ciclo de ahora, y se para.")
            NumberField(
                value = pulsesText, onValueChange = { pulsesText = it },
                label = "Pulsos", placeholder = "por ejemplo 450",
                buttonText = "Lanzar", enabled = on, wholeNumber = true,
                onSend = {
                    val n = parseCountEs(pulsesText)
                    val o = s.output
                    when {
                        n == null || n !in 1..MAX_BURST_PULSES ->
                            vm.notify("Los pulsos van de 1 a ${formatGrouped(MAX_BURST_PULSES)}.")
                        o != null && o.mode == OutputMode.BURST ->
                            vm.notify("Ya hay una ráfaga en marcha: espera a que acabe o párala.")
                        else -> vm.burst(n)
                    }
                },
            )
            val n = parseCountEs(pulsesText)
            val o = s.output
            if (n != null && n > 0 && o != null) {
                Detail("A ${formatFrequency(o.frequencyHz)}, durará ${formatDuration(burstSeconds(n, o.frequencyHz))}.")
            }
        }
    }
}

/** What GPIO22 puts out, as on the board: green while it runs, red when stopped. */
@Composable
private fun OutputBlock(output: OutputStatus?) {
    val colour = when (output?.mode) {
        null -> OfflineGrey
        OutputMode.STOPPED -> OutputRed
        else -> OutputGreen
    }
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(colour)
            .padding(horizontal = 16.dp, vertical = 12.dp),
    ) {
        val label = output?.let { "Salida · ${describeOutput(it).state}" } ?: "Salida"
        Text(label.uppercase(), color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.Bold,
            letterSpacing = 0.06.em)
        if (output == null) {
            Text("Sin datos del generador", color = Color.White, fontFamily = Condensed, fontSize = 30.sp)
            return@Column
        }
        val t = describeOutput(output)
        Text(t.frequency, color = Color.White, fontFamily = Condensed, fontSize = 48.sp)
        Text(t.detail, color = Color.White, fontFamily = Condensed, fontSize = 22.sp)
    }
}

/** What the counter reads on GPIO35. */
@Composable
private fun InputCard(counter: CounterStatus?, enabled: Boolean, onClear: () -> Unit) {
    Card {
        if (counter == null) {
            Text("Sin datos del generador", color = Muted)
            return@Card
        }
        val t = describeInput(counter)
        Column {
            Text(t.frequency, fontFamily = Condensed, fontSize = 30.sp, color = TextColour)
            if (t.duty.isNotEmpty()) Text(t.duty, fontSize = 17.sp, color = TextColour)
            Text(t.total, fontSize = 17.sp, color = TextColour)
        }
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
            Text(t.level, color = Muted, fontSize = 12.5.sp, modifier = Modifier.weight(1f))
            IbButton("Total a cero", onClear, kind = Kind.SECONDARY, enabled = enabled)
        }
    }
}
