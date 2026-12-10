package es.ibarra.ibgenp

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp

private val CardShape = RoundedCornerShape(14.dp)

// ---------------------------------------------------------------- icons

/** Line icons on a 24 x 24 grid, 2 units thick with round ends, as iBDoe's. */
private fun lineIcon(name: String, vararg paths: String): ImageVector {
    val builder = ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f)
    for (d in paths) {
        builder.addPath(
            PathParser().parsePathString(d).toNodes(),
            stroke = SolidColor(Color.White),
            strokeLineWidth = 2f,
            strokeLineCap = StrokeCap.Round,
            strokeLineJoin = StrokeJoin.Round,
        )
    }
    return builder.build()
}

object LineIcons {
    val Pulse = lineIcon("pulse", "M2 17H5.5V7H10.5V17H13.5V7H18.5V17H22")
    // The dots are zero-length lines: the round ends make them dots.
    val Profiles = lineIcon("profiles", "M9 6H20M9 12H20M9 18H20", "M4.5 6H4.51M4.5 12H4.51M4.5 18H4.51")
    val Wifi = lineIcon(
        "wifi",
        "M2.5 9C7.8 4 16.2 4 21.5 9M5.8 12.6C9.3 9.5 14.7 9.5 18.2 12.6M9 16.1C10.7 14.7 13.3 14.7 15 16.1",
        "M12 19.5H12.01",
    )
}

// ---------------------------------------------------------------- header, sections, cards

/** The emblem and "iBGenP" (the i in magenta, as in iBDoe), with the connection chip. */
@Composable
fun Header(link: Link) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().padding(top = 2.dp, bottom = 8.dp),
    ) {
        Image(painterResource(R.drawable.ibgenp_emblem), contentDescription = null, modifier = Modifier.size(38.dp))
        Text(
            buildAnnotatedString {
                withStyle(SpanStyle(color = Magenta)) { append("i") }
                withStyle(SpanStyle(color = Cyan)) { append("BGenP") }
            },
            fontFamily = Condensed,
            fontSize = 28.sp,
            modifier = Modifier.padding(start = 10.dp).weight(1f),
        )
        LinkChip(link)
    }
}

@Composable
fun LinkChip(link: Link) {
    when (link) {
        is Link.Connected -> Chip("Conectado", Green, GreenDark)
        is Link.Connecting -> Chip("Conectando", Amber, AmberDark)
        is Link.Failed -> Chip("Sin conexión", Red, RedDark)
        Link.Idle -> Chip("En pausa", Muted, SurfaceColour)
    }
}

/** A small rounded label with a line, as iBDoe's GPS and Moto chips. */
@Composable
fun Chip(label: String, colour: Color, background: Color, onClick: (() -> Unit)? = null) {
    Text(
        label,
        color = colour,
        fontSize = 12.sp,
        fontWeight = FontWeight.Bold,
        modifier = Modifier
            .clip(RoundedCornerShape(99.dp))
            .background(background)
            .border(1.dp, colour, RoundedCornerShape(99.dp))
            .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier)
            .padding(horizontal = 10.dp, vertical = 4.dp),
    )
}

/** A section title: small, grey, in capitals. */
@Composable
fun Section(title: String) {
    Text(
        title.uppercase(),
        color = Muted,
        fontSize = 12.sp,
        fontWeight = FontWeight.Bold,
        letterSpacing = 0.06.em,
        modifier = Modifier.padding(start = 4.dp, top = 14.dp, bottom = 2.dp),
    )
}

@Composable
fun Card(modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(CardShape)
            .background(SurfaceColour)
            .border(1.dp, Line, CardShape)
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
        content = content,
    )
}

/**
 * A big line in the condensed font that never wraps: if it does not fit at
 * [maxSize], it shrinks just enough, as the board's screen picks the first
 * font that fits. Measured in one pass, so it does not flicker when the
 * number changes.
 */
@Composable
fun FitText(
    text: String,
    maxSize: TextUnit,
    colour: Color,
    modifier: Modifier = Modifier,
    fontFamily: FontFamily = Condensed,
) {
    val measurer = rememberTextMeasurer()
    val density = LocalDensity.current
    BoxWithConstraints(modifier.fillMaxWidth()) {
        val style = TextStyle(fontFamily = fontFamily, fontSize = maxSize, color = colour)
        val width = remember(text, maxSize, fontFamily, measurer, density) {
            measurer.measure(text, style, softWrap = false, maxLines = 1).size.width
        }
        val available = constraints.maxWidth
        // In pixels: since Android 14 big font scales are not linear (small
        // sizes grow more), so shrinking the sp in proportion falls short.
        val size = if (width > available && width > 0) {
            with(density) { (maxSize.toPx() * available * 0.98f / width).toSp() }
        } else {
            maxSize
        }
        Text(text, style = style.copy(fontSize = size), maxLines = 1, softWrap = false)
    }
}

@Composable
fun Detail(text: String) {
    Text(text, color = Muted, fontSize = 12.5.sp)
}

// ---------------------------------------------------------------- buttons

enum class Kind { PRIMARY, SECONDARY, DANGER, GO, STOP }

/**
 * A button: PRIMARY cyan (the main action), SECONDARY dark with a line,
 * DANGER magenta, and GO and STOP with the colours of the board's screen.
 */
@Composable
fun IbButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    kind: Kind = Kind.PRIMARY,
    enabled: Boolean = true,
    big: Boolean = false,
) {
    val (fg, bg, line) = when (kind) {
        Kind.PRIMARY -> Triple(Night, Cyan, null)
        Kind.SECONDARY -> Triple(TextColour, SurfaceColour, Line)
        Kind.DANGER -> Triple(MagentaSoft, MagentaDark, Magenta)
        Kind.GO -> Triple(Color.White, OutputGreen, null)
        Kind.STOP -> Triple(Color.White, OutputRed, null)
    }
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.heightIn(min = if (big) 56.dp else 48.dp),
        shape = CardShape,
        border = if (!enabled) BorderStroke(1.dp, Line) else line?.let { BorderStroke(1.dp, it) },
        contentPadding = PaddingValues(horizontal = 14.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = bg, contentColor = fg,
            disabledContainerColor = SurfaceColour, disabledContentColor = Dim,
        ),
    ) {
        Text(label, fontWeight = FontWeight.Bold, fontSize = if (big) 18.sp else 15.sp, maxLines = 1)
    }
}

/** Two or more options, one chosen: the chosen one in cyan. */
@Composable
fun Choice(label: String, selected: Boolean, onClick: () -> Unit) {
    if (selected) Chip(label, Cyan, CyanDark, onClick) else Chip(label, Muted, SurfaceColour, onClick)
}

// ---------------------------------------------------------------- fields

@Composable
fun ibFieldColours() = OutlinedTextFieldDefaults.colors(
    focusedBorderColor = Cyan,
    unfocusedBorderColor = Line,
    cursorColor = Cyan,
    focusedTextColor = TextColour,
    unfocusedTextColor = TextColour,
    focusedPlaceholderColor = Dim,
    unfocusedPlaceholderColor = Dim,
)

/**
 * A field's label, above the field rather than inside it: inside, a long one
 * ("Ciclo de trabajo (%)") wrapped onto two lines next to a button on a phone
 * with a big font, and the placeholder only showed once the field had focus.
 */
@Composable
fun FieldLabel(text: String) {
    Text(text, color = Muted, fontSize = 13.sp, modifier = Modifier.padding(start = 4.dp))
}

/** The box itself, without a label; TalkBack still reads [label]. */
@Composable
private fun InputBox(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier,
    placeholder: String,
    keyboardType: KeyboardType,
    onSend: (() -> Unit)?,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        // A hint that does not fit shrinks rather than losing its end ("de 0,1 a")
        placeholder = if (placeholder.isEmpty()) null else ({
            FitText(placeholder, MaterialTheme.typography.bodyLarge.fontSize, Dim, fontFamily = FontFamily.Default)
        }),
        singleLine = true,
        shape = RoundedCornerShape(12.dp),
        colors = ibFieldColours(),
        modifier = modifier.semantics { contentDescription = label },
        keyboardOptions = KeyboardOptions(
            keyboardType = keyboardType,
            imeAction = if (onSend != null) ImeAction.Send else ImeAction.Next,
        ),
        keyboardActions = KeyboardActions(onSend = { onSend?.invoke() }),
    )
}

private fun numberKeyboard(wholeNumber: Boolean) = if (wholeNumber) KeyboardType.Number else KeyboardType.Decimal

/** A text field with its label above (a name, an IP). */
@Composable
fun TextInput(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    keyboardType: KeyboardType = KeyboardType.Text,
    placeholder: String = "",
) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        FieldLabel(label)
        InputBox(value, onValueChange, label, Modifier.fillMaxWidth(), placeholder, keyboardType, null)
    }
}

/** A text field for a number, alone (for forms), with its label above. */
@Composable
fun NumberInput(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    wholeNumber: Boolean = false,
    onSend: (() -> Unit)? = null,
) {
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        FieldLabel(label)
        InputBox(value, onValueChange, label, Modifier.fillMaxWidth(), placeholder, numberKeyboard(wholeNumber), onSend)
    }
}

/** A number field and the button that sends it, under the field's label. */
@Composable
fun NumberField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    placeholder: String,
    buttonText: String,
    enabled: Boolean,
    onSend: () -> Unit,
    wholeNumber: Boolean = false,
) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        FieldLabel(label)
        Row(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.fillMaxWidth(),
        ) {
            InputBox(
                value, onValueChange, label, Modifier.weight(1f), placeholder, numberKeyboard(wholeNumber),
                onSend = { if (enabled) onSend() },
            )
            IbButton(buttonText, onSend, enabled = enabled)
        }
    }
}

// ---------------------------------------------------------------- bottom bar

/** iBDoe's bottom bar: a line icon and a word; the current one in cyan. */
@Composable
fun BottomBar(content: @Composable RowScope.() -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(NavBackground)
            .navigationBarsPadding()
            .padding(vertical = 6.dp),
        content = content,
    )
}

@Composable
fun RowScope.BarItem(label: String, icon: ImageVector, selected: Boolean, onClick: () -> Unit) {
    val colour = if (selected) Cyan else Muted
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier
            .weight(1f)
            .clip(RoundedCornerShape(12.dp))
            .clickable(onClick = onClick)
            .padding(top = 4.dp, bottom = 2.dp),
    ) {
        Icon(icon, contentDescription = null, tint = colour, modifier = Modifier.size(24.dp))
        Spacer(Modifier.width(2.dp))
        Text(label, color = colour, fontSize = 11.5.sp, fontWeight = FontWeight.Bold)
    }
}
