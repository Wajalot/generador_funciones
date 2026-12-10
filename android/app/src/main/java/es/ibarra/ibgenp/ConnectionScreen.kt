package es.ibarra.ibgenp

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun ConnectionScreen(vm: GeneratorViewModel) {
    val s by vm.state.collectAsState()
    var target by rememberSaveable { mutableStateOf(s.target) }
    var otherHost by rememberSaveable { mutableStateOf(s.otherHost) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Header(s.link)

        Section("Estado")
        Card {
            val (text, colour) = when (val l = s.link) {
                is Link.Connected -> "Conectado con ${l.host}, puerto $GENERATOR_PORT." to Green
                is Link.Connecting -> "Conectando con ${l.host}..." to Amber
                is Link.Failed -> l.reason to Red
                Link.Idle -> "En pausa." to Muted
            }
            Text(text, color = colour, fontSize = 15.sp, fontWeight = FontWeight.Bold)
        }

        Section("Dónde está el generador")
        Card {
            TargetOption(target == Target.LAB, { target = Target.LAB },
                "Red del laboratorio", "$LAB_HOST · también desde fuera, con la VPN")
            TargetOption(target == Target.FALLBACK, { target = Target.FALLBACK },
                "Red propia del generador", "$FALLBACK_HOST · WiFi $FALLBACK_SSID")
            TargetOption(target == Target.OTHER, { target = Target.OTHER },
                "Otra dirección", "por si cambia la IP")
            if (target == Target.OTHER) {
                OutlinedTextField(
                    value = otherHost, onValueChange = { otherHost = it },
                    label = { Text("IP del generador") }, singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp), colors = ibFieldColours(),
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                )
            }
            IbButton("Conectar", { vm.setTarget(target, otherHost) }, Modifier.fillMaxWidth())
        }

        Section("Cómo funciona")
        Card {
            Detail(
                "El generador entra solo en la WiFi del laboratorio. Si no la encuentra, a los 20 segundos " +
                    "levanta su propia red, $FALLBACK_SSID: conecta el móvil a ella y elige «Red propia del " +
                    "generador». Android puede avisar de que esa WiFi no tiene Internet: dile que siga conectado."
            )
            Detail("La app solo se conecta mientras está en pantalla. El generador admite 4 conexiones a la vez.")
        }
    }
}

@Composable
private fun TargetOption(selected: Boolean, onClick: () -> Unit, title: String, detail: String) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .fillMaxWidth()
            .selectable(selected = selected, onClick = onClick, role = Role.RadioButton),
    ) {
        RadioButton(
            selected = selected, onClick = null,
            colors = RadioButtonDefaults.colors(selectedColor = Cyan, unselectedColor = Muted),
        )
        Column(Modifier.padding(start = 10.dp)) {
            Text(title, color = TextColour, fontSize = 15.sp, fontWeight = FontWeight.Bold)
            Detail(detail)
        }
    }
}
