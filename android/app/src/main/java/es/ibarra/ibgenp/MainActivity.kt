package es.ibarra.ibgenp

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {
    private val viewModel: GeneratorViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = IbColorScheme) {
                IbGenPApp(viewModel)
            }
        }
    }

    // Connected only while on screen: the generator takes four clients, and a
    // phone in a pocket should not hold one.
    override fun onStart() {
        super.onStart()
        viewModel.resume()
    }

    override fun onStop() {
        viewModel.pause()
        super.onStop()
    }
}

private enum class Screen(val label: String, val icon: ImageVector) {
    CONTROL("Control", LineIcons.Pulse),
    PROFILES("Perfiles", LineIcons.Profiles),
    CONNECTION("Conexión", LineIcons.Wifi),
}

@Composable
fun IbGenPApp(vm: GeneratorViewModel) {
    var screen by rememberSaveable { mutableStateOf(Screen.CONTROL) }
    val snackbar = remember { SnackbarHostState() }

    LaunchedEffect(vm) {
        vm.messages.collect { snackbar.showSnackbar(it) }
    }

    Scaffold(
        containerColor = Night,
        snackbarHost = {
            SnackbarHost(snackbar) { data ->
                Snackbar(
                    shape = RoundedCornerShape(14.dp),
                    containerColor = CyanDark,
                    contentColor = TextColour,
                ) { Text(data.visuals.message) }
            }
        },
        bottomBar = {
            BottomBar {
                for (s in Screen.entries) {
                    BarItem(s.label, s.icon, selected = screen == s) { screen = s }
                }
            }
        },
    ) { padding ->
        Box(Modifier.padding(padding)) {
            when (screen) {
                Screen.CONTROL -> ControlScreen(vm)
                Screen.PROFILES -> ProfilesScreen(vm)
                Screen.CONNECTION -> ConnectionScreen(vm)
            }
        }
    }
}
