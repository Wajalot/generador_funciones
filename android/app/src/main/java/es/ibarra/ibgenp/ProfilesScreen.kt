package es.ibarra.ibgenp

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun ProfilesScreen(vm: GeneratorViewModel) {
    val s by vm.state.collectAsState()
    var editing by rememberSaveable { mutableStateOf(false) }
    var toDelete by remember { mutableStateOf<Profile?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Header(s.link)

        if (editing) {
            Section("Nuevo perfil")
            ProfileEditor(
                onSave = { p -> vm.saveProfile(p); editing = false },
                onCancel = { editing = false },
                notify = vm::notify,
            )
        } else {
            IbButton("Nuevo perfil", { editing = true }, Modifier.fillMaxWidth())
        }

        Section("Perfiles")
        Detail("«Arrancar» detiene la salida y la vuelve a poner en marcha con el perfil: continua, o la ráfaga entera.")
        for (p in s.profiles) {
            ProfileCard(p, enabled = s.connected, onStart = { vm.startProfile(p) }, onDelete = { toDelete = p })
        }
    }

    toDelete?.let { p ->
        AlertDialog(
            onDismissRequest = { toDelete = null },
            containerColor = SurfaceColour,
            title = { Text("¿Borrar «${p.name}»?", color = TextColour) },
            text = { Text("Se borra de este móvil. No se puede deshacer.", color = Muted) },
            confirmButton = {
                TextButton(onClick = { vm.deleteProfile(p); toDelete = null }) { Text("Borrar", color = Magenta) }
            },
            dismissButton = { TextButton(onClick = { toDelete = null }) { Text("Cancelar", color = Cyan) } },
        )
    }
}

@Composable
private fun ProfileCard(p: Profile, enabled: Boolean, onStart: () -> Unit, onDelete: () -> Unit) {
    Card {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(p.name, color = TextColour, fontSize = 15.sp, fontWeight = FontWeight.Bold)
                Detail(p.description())
            }
            if (p.builtIn) Chip("De serie", Muted, SurfaceColour)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            IbButton("Arrancar", onStart, enabled = enabled)
            if (!p.builtIn) IbButton("Borrar", onDelete, kind = Kind.DANGER)
        }
    }
}

@Composable
private fun ProfileEditor(onSave: (Profile) -> Unit, onCancel: () -> Unit, notify: (String) -> Unit) {
    var name by rememberSaveable { mutableStateOf("") }
    var isBurst by rememberSaveable { mutableStateOf(false) }
    var frequencyText by rememberSaveable { mutableStateOf("") }
    var dutyText by rememberSaveable { mutableStateOf("50") }
    var pulsesText by rememberSaveable { mutableStateOf("") }

    Card {
        OutlinedTextField(
            value = name, onValueChange = { name = it }, label = { Text("Nombre") },
            singleLine = true, modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(12.dp), colors = ibFieldColours(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Text),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Choice("Continua", !isBurst) { isBurst = false }
            Choice("Ráfaga", isBurst) { isBurst = true }
        }
        NumberInput(frequencyText, { frequencyText = it }, "Frecuencia (Hz)")
        NumberInput(dutyText, { dutyText = it }, "Ciclo de trabajo (%)")
        if (isBurst) NumberInput(pulsesText, { pulsesText = it }, "Pulsos", wholeNumber = true)

        HorizontalDivider(color = Line)
        FlowCalculator(
            onFrequency = { frequencyText = formatInput(it) },
            onPulses = { pulsesText = it.toString(); isBurst = true },
        )
        HorizontalDivider(color = Line)

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            IbButton("Guardar", {
                val hz = parseNumberEs(frequencyText)
                val pct = parseNumberEs(dutyText)
                val pulses = if (isBurst) parseCountEs(pulsesText) else null
                when {
                    name.isBlank() -> notify("Ponle un nombre al perfil.")
                    hz == null -> notify("Escribe la frecuencia en Hz.")
                    pct == null -> notify("Escribe el ciclo de trabajo en %.")
                    isBurst && pulses == null -> notify("Escribe cuántos pulsos lleva la ráfaga.")
                    else -> {
                        val p = Profile(name.trim(), hz, pct, pulses)
                        val problem = p.problem()
                        if (problem != null) notify(problem) else onSave(p)
                    }
                }
            })
            IbButton("Cancelar", onCancel, kind = Kind.SECONDARY)
        }
    }
}

/**
 * From a flow to a frequency, and from litres to pulses, with the flow
 * meter's factor K (7,5 Hz por L/min for the YF-S201).
 */
@Composable
private fun FlowCalculator(onFrequency: (Double) -> Unit, onPulses: (Long) -> Unit) {
    var factorText by rememberSaveable { mutableStateOf(formatInput(YF_S201_HZ_PER_LPM)) }
    var flowText by rememberSaveable { mutableStateOf("") }
    var litresText by rememberSaveable { mutableStateOf("") }
    val k = parseNumberEs(factorText)?.takeIf { it > 0 }

    Text("Calculadora de caudalímetro", color = TextColour, fontSize = 15.sp, fontWeight = FontWeight.Bold)
    Detail(
        "K es lo que da el sensor por cada L/min: 7,5 Hz en el YF-S201, según su hoja de datos. " +
            "Cada sensor real se aparta algo: si lo has calibrado, pon el tuyo."
    )
    NumberInput(factorText, { factorText = it }, "K (Hz por L/min)")

    NumberInput(flowText, { flowText = it }, "Caudal (L/min)")
    val flow = parseNumberEs(flowText)
    if (k != null && flow != null && flow > 0) {
        val hz = FlowMeter.frequencyHz(flow, k)
        ResultRow("= ${formatFrequency(hz)}") { onFrequency(hz) }
    }

    NumberInput(litresText, { litresText = it }, "Litros")
    val litres = parseNumberEs(litresText)
    if (k != null && litres != null && litres > 0) {
        val pulses = FlowMeter.pulses(litres, k)
        ResultRow("= ${formatGrouped(pulses)} pulsos (${formatInput(FlowMeter.pulsesPerLitre(k), 2)} por litro)") {
            onPulses(pulses)
        }
    }
}

@Composable
private fun ResultRow(text: String, onUse: () -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(text, color = Cyan, fontFamily = Condensed, fontSize = 20.sp, modifier = Modifier.weight(1f))
        IbButton("Usar", onUse, kind = Kind.SECONDARY, modifier = Modifier.height(40.dp))
    }
}
