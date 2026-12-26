package app.autostudio.editor

import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

enum class Tool(@StringRes val title: Int, val forClip: Boolean) {
    SPEED(R.string.speed, true),
    VOLUME(R.string.volume, true),
    FILTER(R.string.filter, true),
    EFFECT(R.string.effect, true),
    TRANSITION(R.string.transition, true),
    TEXT(R.string.text, true),
    MUSIC(R.string.music, false),
    RATIO(R.string.ratio, false),
}

@StringRes
fun Filter.label(): Int = when (this) {
    Filter.NONE -> R.string.none
    Filter.VIVID -> R.string.filter_vivid
    Filter.WARM -> R.string.filter_warm
    Filter.COOL -> R.string.filter_cool
    Filter.MONO -> R.string.filter_mono
    Filter.SEPIA -> R.string.filter_sepia
    Filter.VINTAGE -> R.string.filter_vintage
    Filter.CINEMA -> R.string.filter_cinema
    Filter.BRIGHT -> R.string.filter_bright
    Filter.FADE -> R.string.filter_fade
}

@StringRes
fun Motion.label(): Int = when (this) {
    Motion.NONE -> R.string.none
    Motion.ZOOM_IN -> R.string.motion_zoom_in
    Motion.ZOOM_OUT -> R.string.motion_zoom_out
    Motion.PAN -> R.string.motion_pan
    Motion.SHAKE -> R.string.motion_shake
    Motion.PULSE -> R.string.motion_pulse
    Motion.SWING -> R.string.motion_swing
}

@StringRes
fun Transition.label(): Int = when (this) {
    Transition.NONE -> R.string.none
    Transition.FADE_BLACK -> R.string.tr_fade
    Transition.FLASH_WHITE -> R.string.tr_flash
    Transition.ZOOM -> R.string.tr_zoom
    Transition.SLIDE -> R.string.tr_slide
}

/** A small picture of what a filter does to a few typical colours. */
@Composable
private fun Swatch(filter: Filter, selected: Boolean, onClick: () -> Unit) {
    val rows = ColorMath.rows(filter)
    val sample = listOf(0x6EA8FE, 0xE8B48C, 0x57A55A, 0xD9534F).map { rgb ->
        val v = ColorMath.apply(rows, (rgb shr 16 and 255) / 255f, (rgb shr 8 and 255) / 255f, (rgb and 255) / 255f)
        Color(v[0], v[1], v[2])
    }
    val shape = RoundedCornerShape(8.dp)
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.clickable(onClick = onClick)) {
        Box(Modifier.size(60.dp).clip(shape).background(Brush.linearGradient(sample)).border(2.dp, if (selected) Mint else Color.Transparent, shape))
        Text(stringResource(filter.label()), fontSize = 11.sp, color = if (selected) Mint else Color.White, modifier = Modifier.padding(top = 4.dp))
    }
}

@Composable
private fun LabeledSlider(label: String, value: Float, range: ClosedFloatingPointRange<Float>, onChange: (Float) -> Unit, onDone: () -> Unit) {
    Row(Modifier.padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, fontSize = 12.sp, modifier = Modifier.width(96.dp))
        Slider(value = value, onValueChange = onChange, onValueChangeFinished = onDone, valueRange = range, modifier = Modifier.weight(1f))
        Text("${(value * 100).roundToInt()}%", fontSize = 12.sp, color = Muted, modifier = Modifier.padding(start = 8.dp).width(44.dp))
    }
}

@Composable
fun ToolPanel(model: EditorViewModel, tool: Tool, onPickMusic: () -> Unit, onClose: () -> Unit) {
    val clip = model.current
    if (tool.forClip && clip == null) return
    val project = model.project

    fun set(change: (Clip) -> Clip) {
        val id = clip?.id ?: return
        model.edit { it.update(id, change) }
    }

    fun liveSet(change: (Clip) -> Clip) {
        val id = clip?.id ?: return
        model.live { it.update(id, change) }
    }

    Column(Modifier.fillMaxWidth().background(Panel).padding(bottom = 10.dp)) {
        Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(tool.title), fontWeight = FontWeight.Bold)
            Spacer(Modifier.weight(1f))
            if (clip != null && tool.forClip && tool != Tool.TEXT) {
                TextButton(onClick = {
                    model.edit { p ->
                        when (tool) {
                            Tool.SPEED -> p.updateAll { it.copy(speed = clip.speed) }
                            Tool.VOLUME -> p.updateAll { it.copy(volume = clip.volume) }
                            Tool.FILTER -> p.updateAll { it.copy(filter = clip.filter) }
                            Tool.EFFECT -> p.updateAll { it.copy(motion = clip.motion) }
                            Tool.TRANSITION -> p.updateAll { it.copy(transition = clip.transition) }
                            else -> p
                        }
                    }
                }) { Text(stringResource(R.string.apply_all)) }
            }
            IconAction(R.drawable.ic_check, stringResource(R.string.close), onClick = onClose)
        }
        Column(Modifier.heightIn(max = 190.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            when (tool) {
                Tool.SPEED -> ChipRow {
                    SPEEDS.forEach { s -> Chip("${s.toString().removeSuffix(".0")}x", clip!!.speed == s) { set { it.copy(speed = s) } } }
                }

                Tool.VOLUME -> LabeledSlider(stringResource(R.string.volume), clip!!.volume, 0f..2f, { v -> liveSet { it.copy(volume = v) } }, model::commit)

                Tool.FILTER -> ChipRow { Filter.entries.forEach { f -> Swatch(f, clip!!.filter == f) { set { it.copy(filter = f) } } } }

                Tool.EFFECT -> ChipRow { Motion.entries.forEach { m -> Chip(stringResource(m.label()), clip!!.motion == m) { set { it.copy(motion = m) } } } }

                Tool.TRANSITION -> ChipRow { Transition.entries.forEach { t -> Chip(stringResource(t.label()), clip!!.transition == t) { set { it.copy(transition = t) } } } }

                Tool.TEXT -> {
                    OutlinedTextField(
                        value = clip!!.text,
                        onValueChange = { v -> liveSet { it.copy(text = v.take(160)) } },
                        placeholder = { Text(stringResource(R.string.text_hint)) },
                        maxLines = 2,
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp),
                    )
                    ChipRow {
                        Chip(stringResource(R.string.pos_top), clip.textPos == TextPos.TOP) { set { it.copy(textPos = TextPos.TOP) } }
                        Chip(stringResource(R.string.pos_center), clip.textPos == TextPos.CENTER) { set { it.copy(textPos = TextPos.CENTER) } }
                        Chip(stringResource(R.string.pos_bottom), clip.textPos == TextPos.BOTTOM) { set { it.copy(textPos = TextPos.BOTTOM) } }
                        listOf(0xFFFFFFFF, 0xFFFFE14D, 0xFFFF5C5C, 0xFF22D3C5, 0xFF7CFF6B, 0xFF000000).forEach { argb ->
                            val value = argb.toInt()
                            Box(
                                Modifier.size(30.dp).clip(CircleShape).background(Color(value))
                                    .border(2.dp, if (clip.textColor == value) Mint else Muted, CircleShape)
                                    .clickable { set { it.copy(textColor = value) } },
                            )
                        }
                    }
                    LabeledSlider(stringResource(R.string.size), clip.textSize, 0.6f..2.2f, { v -> liveSet { it.copy(textSize = v) } }, model::commit)
                }

                Tool.MUSIC -> {
                    val music = project.music
                    ChipRow {
                        Chip(stringResource(if (music == null) R.string.music_add else R.string.music_change), false, onPickMusic)
                        if (music != null) {
                            Chip(stringResource(R.string.music_remove), false) { model.edit { it.copy(music = null) } }
                            Text(music.name, fontSize = 12.sp, color = Muted, maxLines = 1)
                        }
                    }
                    if (music != null) {
                        LabeledSlider(
                            stringResource(R.string.music_volume), music.volume, 0f..1.5f,
                            { v -> model.live { p -> p.copy(music = p.music?.copy(volume = v)) } }, model::commit,
                        )
                    }
                }

                Tool.RATIO -> {
                    ChipRow { Ratio.entries.forEach { r -> Chip(r.label, project.ratio == r) { model.edit { it.copy(ratio = r) } } } }
                    ChipRow {
                        Chip(stringResource(R.string.fit), !project.crop) { model.edit { it.copy(crop = false) } }
                        Chip(stringResource(R.string.fill), project.crop) { model.edit { it.copy(crop = true) } }
                    }
                }
            }
        }
    }
}
