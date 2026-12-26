package app.atcut.editor

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

// The colours follow the settings; reading them in a screen makes it redraw when they change.
val Bg: Color get() = BACKDROPS[Ui.backdrop].bg
val Panel: Color get() = BACKDROPS[Ui.backdrop].panel
val Raised: Color get() = BACKDROPS[Ui.backdrop].raised
val Mint: Color get() = ACCENTS[Ui.accent].first
val Blue: Color get() = ACCENTS[Ui.accent].second
val Muted = Color(0xFF8C919A)
val Danger = Color(0xFFFF6B6B)
val Brand: Brush get() = Brush.linearGradient(listOf(Mint, Blue))

fun label(vi: String, en: String) = tr(vi, en)

/** An icon with a word under it: the entries of the bottom toolbar. */
@Composable
fun ToolButton(icon: Int, text: String, onClick: () -> Unit, enabled: Boolean = true, active: Boolean = false) {
    val tint = when {
        !enabled -> Muted.copy(alpha = 0.4f)
        active -> Mint
        else -> Color.White
    }
    Column(
        Modifier.width(70.dp).clip(RoundedCornerShape(10.dp)).clickable(enabled = enabled, onClick = onClick).padding(vertical = 9.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(painterResource(icon), text, Modifier.size(23.dp), tint = tint)
        Spacer(Modifier.height(6.dp))
        Text(text, color = tint, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center)
    }
}

@Composable
fun IconAction(icon: Int, text: String, onClick: () -> Unit, enabled: Boolean = true) {
    IconButton(onClick = onClick, enabled = enabled) {
        Icon(painterResource(icon), text, Modifier.size(22.dp), tint = if (enabled) Color.White else Muted.copy(alpha = 0.35f))
    }
}

@Composable
fun Chip(text: String, selected: Boolean, onClick: () -> Unit) {
    Box(
        Modifier.clip(RoundedCornerShape(10.dp)).background(if (selected) Mint.copy(alpha = 0.18f) else Raised)
            .border(1.5.dp, if (selected) Mint else Color.Transparent, RoundedCornerShape(10.dp))
            .clickable(onClick = onClick).padding(horizontal = 14.dp, vertical = 10.dp),
    ) {
        Text(text, color = if (selected) Mint else Color.White, fontSize = 13.sp, maxLines = 1)
    }
}

@Composable
fun ChipRow(content: @Composable RowScope.() -> Unit) {
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 14.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
        content = content,
    )
}

@Composable
fun Swatch(color: Int, selected: Boolean, onClick: () -> Unit) {
    Box(
        Modifier.size(34.dp).clip(CircleShape).border(2.dp, if (selected) Mint else Color.Transparent, CircleShape)
            .clickable(onClick = onClick).padding(4.dp).clip(CircleShape).background(if (color == 0) Raised else Color(color)),
        contentAlignment = Alignment.Center,
    ) {
        if (color == 0) Text("×", color = Muted, fontSize = 16.sp)
    }
}

/** [onChange] while dragging, [onDone] once when the finger lifts (one undo step). */
@Composable
fun SliderRow(
    text: String,
    value: Float,
    range: ClosedFloatingPointRange<Float>,
    onChange: (Float) -> Unit,
    onDone: () -> Unit,
    format: (Float) -> String = { (it * 100).roundToInt().toString() },
) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp).height(44.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(text, color = Muted, fontSize = 12.sp, modifier = Modifier.width(86.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
        Slider(
            value = value.coerceIn(range.start, range.endInclusive),
            onValueChange = onChange,
            onValueChangeFinished = onDone,
            valueRange = range,
            modifier = Modifier.weight(1f).testTag("slider-$text"),
            colors = SliderDefaults.colors(thumbColor = Mint, activeTrackColor = Mint, inactiveTrackColor = Raised),
        )
        Text(format(value), color = Color.White, fontSize = 12.sp, modifier = Modifier.width(48.dp), textAlign = TextAlign.End)
    }
}

/** Title line of a tool panel with its "done" tick. */
@Composable
fun PanelHeader(title: String, onClose: () -> Unit, actions: @Composable RowScope.() -> Unit = {}) {
    Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(title, color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.weight(1f))
        actions()
        IconAction(R.drawable.ic_check, label("Xong", "Done"), onClose)
    }
}

@Composable
fun TextAction(text: String, onClick: () -> Unit, color: Color = Mint) {
    Text(
        text, color = color, fontSize = 13.sp, fontWeight = FontWeight.SemiBold,
        modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClick = onClick).padding(horizontal = 10.dp, vertical = 10.dp),
    )
}

@Composable
fun BigButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true) {
    Box(
        modifier.clip(RoundedCornerShape(12.dp)).background(if (enabled) Brand else Brush.linearGradient(listOf(Raised, Raised)))
            .clickable(enabled = enabled, onClick = onClick).padding(horizontal = 18.dp, vertical = 12.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text, color = if (enabled) Color(0xFF06110F) else Muted, fontSize = 14.sp, fontWeight = FontWeight.Bold, maxLines = 1)
    }
}
