package es.ibarra.ibgenp

import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight

// The look of iBDoe (AK550-APP, Ui.java), so that Joseba's apps feel the same:
// the colours of the iB logo on a night background.
val Night = Color(0xFF0B1220)
val SurfaceColour = Color(0xFF141D2E)
val Line = Color(0xFF26324A)
val TextColour = Color(0xFFF2F6FC)
val Muted = Color(0xFF9AA8BE)
val Dim = Color(0xFF6B7A93)
val Cyan = Color(0xFF00A9FF)
val CyanDark = Color(0xFF0E2A40)
val Magenta = Color(0xFFFF04E1)
val MagentaSoft = Color(0xFFFF7DEB)
val MagentaDark = Color(0xFF2A0D27)
val Green = Color(0xFF36D399)
val GreenDark = Color(0xFF0F2A22)
val Amber = Color(0xFFFFB547)
val AmberDark = Color(0xFF2E2310)
val Red = Color(0xFFFF5C6C)
val RedDark = Color(0xFF2E1218)
val NavBackground = Color(0xFF0F1828)

// The board's screen (firmware/lib/StatusDisplay), Joseba's design: the
// output block is green while it runs and red when it is stopped.
val OutputGreen = Color(0xFF008232)
val OutputRed = Color(0xFFAA1414)
val OfflineGrey = Color(0xFF2A3346)

/**
 * Big numbers, read at a glance (iBDoe's "big" text). Carried inside the app:
 * Android's sans-serif-condensed is missing on some phones (Joseba's realme
 * fell back to its own wide, regular font). Noto Sans Display Condensed Bold,
 * OFL 1.1 (android/fonts/OFL.txt).
 */
val Condensed = FontFamily(Font(R.font.noto_sans_display_condensed_bold, FontWeight.Bold))

val IbColorScheme = darkColorScheme(
    primary = Cyan,
    onPrimary = Night,
    primaryContainer = CyanDark,
    onPrimaryContainer = Cyan,
    secondary = Magenta,
    onSecondary = Color.White,
    tertiary = Magenta,
    background = Night,
    onBackground = TextColour,
    surface = SurfaceColour,
    onSurface = TextColour,
    surfaceVariant = SurfaceColour,
    onSurfaceVariant = Muted,
    outline = Line,
    outlineVariant = Line,
    error = Red,
    // Material 3 paints cards, dialogs and bars with these, grey by default.
    surfaceContainerLowest = Night,
    surfaceContainerLow = SurfaceColour,
    surfaceContainer = SurfaceColour,
    surfaceContainerHigh = SurfaceColour,
    surfaceContainerHighest = Line,
    inverseSurface = Color(0xFF1F2A40),
    inverseOnSurface = TextColour,
)
