package app.atcut.editor

import kotlinx.coroutines.withContext
import kotlinx.coroutines.Dispatchers
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.runtime.withFrameMillis
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.LazyRow
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.runtime.produceState
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.testTag
import androidx.compose.material3.Icon
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.ln
import kotlin.math.pow
import kotlin.math.roundToInt

/* The tool panels that take the place of the bottom toolbar. */

enum class Tool { AUDIO, SPEED, VOLUME, FADE, FILTER, ADJUST, FX, MOTION, TRANSITION, RATIO, TEXT, STICKER, CAPTIONS, CAPTION_STYLE, VOICE, SFX, FRAME, COVER, VOICE_ALL, TRANSLATE, CUTOUT, CAPTION_TEXT, SOUND_FX, BEAUTY, ENHANCE, OVERLAY }

/** What a panel may ask the screen to do (things that need a system dialog). */
class PanelActions(
    val close: () -> Unit,
    val open: (Tool) -> Unit,
    val pickMusic: () -> Unit,
    val pickSound: () -> Unit,
    val record: () -> Unit,
    val captions: (String) -> Unit,
    val editCaption: (TimedCap) -> Unit,
)

private fun name(vi: String, en: String) = tr(vi, en)

private val VOICE_LANGUAGES = listOf(
    "vi" to "Tiếng Việt", "en" to "English", "zh" to "中文", "ja" to "日本語", "es" to "Español",
    "pt" to "Português", "fr" to "Français", "de" to "Deutsch", "th" to "ไทย", "id" to "Indonesia",
)

val CAPTION_LANGUAGES = listOf("auto" to ("Tự nhận diện" to "Auto detect"), "vi-VN" to ("Tiếng Việt" to "Vietnamese"), "en-US" to ("Tiếng Anh" to "English"), "zh-CN" to ("Tiếng Trung" to "Chinese"), "ja-JP" to ("Tiếng Nhật" to "Japanese"), "ko-KR" to ("Tiếng Hàn" to "Korean"))

private val TEXT_COLORS = intArrayOf(-1, 0xFF000000.toInt(), 0xFFFFE14D.toInt(), 0xFFFF8A34.toInt(), 0xFFFF4D5E.toInt(), 0xFFFF6FB5.toInt(), 0xFFB57CFF.toInt(), 0xFF4DA3FF.toInt(), 0xFF2FE0C8.toInt(), 0xFF5BE37D.toInt())
private val BOX_COLORS = intArrayOf(0, 0xCC000000.toInt(), 0xF2FFFFFF.toInt(), 0xFFFFE14D.toInt(), 0xFFFF4D5E.toInt(), 0xFF3B82F6.toInt(), 0xFF8B5CF6.toInt(), 0xFF12805C.toInt())

private val TEMPLATES = listOf(
    TextStyle(),
    TextStyle("anton", 0xFFFFE14D.toInt(), 0xFF000000.toInt(), 0.14f),
    TextStyle("montserrat", 0xFF000000.toInt(), 0xFF000000.toInt(), 0f, 0xFFFFE14D.toInt(), false),
    TextStyle("paytone", -1, 0xFFFF4D5E.toInt(), 0.16f),
    TextStyle("bevietnam", -1, 0xFF000000.toInt(), 0f, 0xCC000000.toInt(), false),
    TextStyle("bangers", 0xFFFF8A34.toInt(), -1, 0.14f),
    TextStyle("lobster", 0xFFFF6FB5.toInt(), -1, 0.1f),
    TextStyle("sigmar", 0xFF2FE0C8.toInt(), 0xFF000000.toInt(), 0.14f),
    TextStyle("playfair", -1, 0xFF000000.toInt(), 0f),
    TextStyle("oswald", -1, 0xFF000000.toInt(), 0f, 0xFFFF4D5E.toInt(), false),
    TextStyle("pacifico", 0xFFB57CFF.toInt(), -1, 0.1f),
    TextStyle("baloo", 0xFF5BE37D.toInt(), 0xFF000000.toInt(), 0.14f),
)

@Composable
private fun TemplateRow(selected: TextStyle, onPick: (TextStyle) -> Unit) {
    val context = LocalContext.current
    ChipRow {
        TEMPLATES.forEach { style ->
            val picture = remember(style) { TextArt.render(context, "Aa", style, 56f, 400).asImageBitmap() }
            Box(
                Modifier.size(62.dp, 44.dp).clip(RoundedCornerShape(8.dp)).background(if (selected == style) Mint.copy(alpha = 0.3f) else Raised).clickable { onPick(style) }.padding(4.dp),
                contentAlignment = Alignment.Center,
            ) {
                Image(picture, null, Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
            }
        }
    }
}

private val STICKERS = (
    "😀 😂 🤣 😍 🥰 😘 😎 🤩 😭 😡 😱 🤔 🙄 😴 🤯 🥳 😇 🤗 🤫 🫡 👍 👎 👏 🙏 💪 👀 👉 👈 👇 👆 ✌️ 🤝 ❤️ 🧡 💛 💚 💙 💜 🖤 💔 " +
        "🔥 ✨ ⭐ 🌟 💥 💯 ✅ ❌ ❓ ❗ ⚠️ 🔔 📌 📍 🎉 🎊 🎁 🏆 🥇 💰 💵 🛒 📱 🎬 🎵 🎤 📸 ▶️ ⏰ 🚀 🌈 ☀️ 🌙 ⚡ ❄️ 🌸 🌹 🍀 🐶 🐱 " +
        "🐼 🦊 🐸 🍔 🍜 🍕 🍰 ☕ 🧋 🍉 ⚽ 🏀 🚗 ✈️ 🏖️ 🏠 🇻🇳"
    ).split(' ').filter { it.isNotBlank() }

@Composable
fun ToolPanel(vm: EditorViewModel, tool: Tool, actions: PanelActions) {
    Column(Modifier.fillMaxWidth().background(Panel).padding(bottom = 6.dp)) {
        when (tool) {
            Tool.AUDIO -> AudioPanel(vm, actions)
            Tool.SPEED -> SpeedPanel(vm, actions)
            Tool.VOLUME -> VolumePanel(vm, actions)
            Tool.SOUND_FX -> SoundFxPanel(vm, actions)
            Tool.FADE -> FadePanel(vm, actions)
            Tool.FILTER -> FilterPanel(vm, actions)
            Tool.ADJUST -> AdjustPanel(vm, actions)
            Tool.BEAUTY -> BeautyPanel(vm, actions)
            Tool.ENHANCE -> EnhancePanel(vm, actions)
            Tool.FX -> FxPanel(vm, actions)
            Tool.MOTION -> MotionPanel(vm, actions)
            Tool.TRANSITION -> TransitionPanel(vm, actions)
            Tool.RATIO -> RatioPanel(vm, actions)
            Tool.TEXT -> TextPanel(vm, actions)
            Tool.OVERLAY -> OverlayPanel(vm, actions)
            Tool.STICKER -> StickerPanel(vm, actions)
            Tool.CAPTIONS -> CaptionsPanel(vm, actions)
            Tool.CAPTION_STYLE -> CaptionStylePanel(vm, actions)
            Tool.VOICE -> VoicePanel(vm, actions)
            Tool.SFX -> SfxPanel(vm, actions)
            Tool.FRAME -> FramePanel(vm, actions)
            Tool.CUTOUT -> CutoutPanel(vm, actions)
            Tool.COVER -> CoverPanel(vm, actions)
            Tool.VOICE_ALL -> VoiceAllPanel(vm, actions)
            Tool.TRANSLATE -> TranslatePanel(vm, actions)
            Tool.CAPTION_TEXT -> CaptionTextPanel(vm, actions)
        }
    }
}

@Composable
private fun NeedClip(title: String, actions: PanelActions) {
    PanelHeader(title, actions.close)
    Text(name("Hãy thêm video trước.", "Add a video first."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
}

@Composable
private fun ApplyAll(onClick: () -> Unit) = TextAction(name("Áp dụng tất cả", "Apply to all"), onClick)

@Composable
private fun AudioPanel(vm: EditorViewModel, actions: PanelActions) {
    PanelHeader(name("Âm thanh", "Audio"), actions.close)
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 8.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        ToolButton(R.drawable.ic_sfx, name("Tiếng động", "SFX"), { actions.open(Tool.SFX) })
        ToolButton(R.drawable.ic_music, name("Nhạc nền", "Music"), actions.pickMusic)
        ToolButton(R.drawable.ic_volume, name("Âm thanh", "Sound"), actions.pickSound)
        ToolButton(R.drawable.ic_mic, name(if (vm.recording) "Dừng ghi" else "Ghi âm", if (vm.recording) "Stop" else "Record"), actions.record, active = vm.recording)
        ToolButton(R.drawable.ic_voice, name("Giọng đọc", "Voice"), { actions.open(Tool.VOICE) })
    }
}

private const val MIN_SPEED = 0.1f
private const val MAX_SPEED = 10f

@Composable
private fun SpeedPanel(vm: EditorViewModel, actions: PanelActions) {
    val sound = vm.sound
    val clip = vm.current
    val speed = sound?.speed ?: clip?.speed
    if (speed == null || (sound == null && clip?.image == true)) return NeedClip(name("Tốc độ", "Speed"), actions)
    fun set(v: Float, done: Boolean) {
        if (sound != null) vm.live { p -> p.updateSound(sound.id) { it.copy(speed = v) } } else vm.liveClip { it.copy(speed = v) }
        if (done) vm.commit()
    }
    PanelHeader(name("Tốc độ", "Speed"), actions.close) {
        if (sound == null) ApplyAll { vm.setClip(all = true) { if (it.image) it else it.copy(speed = speed) } }
    }
    // The slider is logarithmic so the slow end has as much room as the fast end.
    val span = ln(MAX_SPEED / MIN_SPEED)
    SliderRow(
        name("Tốc độ", "Speed"), ln(speed / MIN_SPEED) / span, 0f..1f,
        onChange = { set((MIN_SPEED * (MAX_SPEED / MIN_SPEED).pow(it) * 20).roundToInt() / 20f, false) },
        onDone = vm::commit,
        format = { "%.2fx".format(java.util.Locale.ROOT, speed) },
    )
    ChipRow {
        for (v in floatArrayOf(0.25f, 0.5f, 0.75f, 1f, 1.25f, 1.5f, 2f, 3f, 5f, 10f)) {
            Chip("%sx".format(v.toString().removeSuffix(".0")), speed == v) { set(v, true) }
        }
    }
    if (sound == null) {
        Text(name("Đường cong tốc độ", "Speed curve"), color = Muted, fontSize = 12.sp, modifier = Modifier.padding(start = 16.dp, top = 4.dp))
        ChipRow { Curve.entries.forEach { c -> Chip(name(c.vi, c.en), false) { vm.curveClip(c) } } }
    }
}

@Composable
private fun VolumePanel(vm: EditorViewModel, actions: PanelActions) {
    val sound = vm.sound
    val volume = sound?.volume ?: vm.current?.volume ?: return NeedClip(name("Âm lượng", "Volume"), actions)
    PanelHeader(name("Âm lượng", "Volume"), actions.close) {
        if (sound == null) ApplyAll { vm.setClip(all = true) { it.copy(volume = volume) } }
    }
    SliderRow(
        name("Âm lượng", "Volume"), volume, 0f..3f,
        onChange = { v ->
            val value = (v * 20).roundToInt() / 20f
            if (sound != null) vm.live { p -> p.updateSound(sound.id) { it.copy(volume = value) } } else vm.liveClip { it.copy(volume = value) }
        },
        onDone = vm::commit,
        format = { "${(it * 100).roundToInt()}%" },
    )
}

/** Higher or lower, a voice effect and noise reduction, for a clip's own sound or for an added one. */
@Composable
private fun SoundFxPanel(vm: EditorViewModel, actions: PanelActions) {
    val title = name("Giọng và cao độ", "Voice and pitch")
    val sound = vm.sound
    val clip = vm.current
    if (sound == null && clip == null) return NeedClip(title, actions)
    if (sound == null && (clip!!.image || !clip.hasAudio)) {
        PanelHeader(title, actions.close)
        Text(name("Đoạn này không có tiếng.", "This clip has no sound."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
        return
    }
    val pitch = sound?.pitch ?: clip!!.pitch
    val effect = sound?.voiceFx ?: clip!!.voiceFx
    val denoise = sound?.denoise ?: clip!!.denoise
    fun set(value: Float = pitch, fx: VoiceFx = effect, clean: Boolean = denoise) {
        if (sound != null) vm.edit { p -> p.updateSound(sound.id) { it.copy(pitch = value, voiceFx = fx, denoise = clean) } }
        else vm.setClip { it.copy(pitch = value, voiceFx = fx, denoise = clean) }
    }
    PanelHeader(title, actions.close) {
        ApplyAll {
            if (sound != null) vm.edit { p -> p.copy(sounds = p.sounds.map { it.copy(pitch = pitch, voiceFx = effect, denoise = denoise) }) }
            else vm.setClip(all = true) { it.copy(pitch = pitch, voiceFx = effect, denoise = denoise) }
        }
    }
    SliderRow(
        name("Cao độ", "Pitch"), pitch, -12f..12f,
        onChange = { v ->
            val value = v.roundToInt().toFloat()
            if (sound != null) vm.live { p -> p.updateSound(sound.id) { it.copy(pitch = value) } } else vm.liveClip { it.copy(pitch = value) }
        },
        onDone = vm::commit,
        format = { v -> v.roundToInt().let { if (it > 0) "+$it" else "$it" } },
    )
    ChipRow { VoiceFx.entries.forEach { f -> Chip(name(f.vi, f.en), effect == f) { set(fx = f) } } }
    ChipRow { Chip(name("Giảm ồn", "Reduce noise"), denoise) { set(clean = !denoise) } }
}

@Composable
private fun FadePanel(vm: EditorViewModel, actions: PanelActions) {
    val sound = vm.sound ?: return NeedClip(name("Mờ dần", "Fade"), actions)
    PanelHeader(name("Mờ dần", "Fade"), actions.close)
    fun seconds(v: Float) = (v * 10).roundToInt() * 100L
    val shown = { v: Float -> "%.1fs".format(java.util.Locale.ROOT, v) }
    SliderRow(
        name("Nhỏ dần vào", "Fade in"), sound.fadeInMs / 1000f, 0f..5f,
        onChange = { v -> vm.live { p -> p.updateSound(sound.id) { it.copy(fadeInMs = seconds(v)) } } }, onDone = vm::commit, format = shown,
    )
    SliderRow(
        name("Nhỏ dần ra", "Fade out"), sound.fadeOutMs / 1000f, 0f..5f,
        onChange = { v -> vm.live { p -> p.updateSound(sound.id) { it.copy(fadeOutMs = seconds(v)) } } }, onDone = vm::commit, format = shown,
    )
}

@Composable
private fun FilterPanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Bộ lọc", "Filters"), actions)
    PanelHeader(name("Bộ lọc", "Filters"), actions.close) {
        ApplyAll { vm.setClip(all = true) { it.copy(filter = clip.filter, filterStrength = clip.filterStrength) } }
    }
    ChipRow { Filter.entries.forEach { f -> Chip(name(f.vi, f.en), clip.filter == f) { vm.setClip { it.copy(filter = f) } } } }
    if (clip.filter != Filter.NONE) {
        SliderRow(name("Cường độ", "Strength"), clip.filterStrength, 0f..1f, onChange = { v -> vm.liveClip { it.copy(filterStrength = v) } }, onDone = vm::commit)
    }
}

@Composable
private fun BeautyPanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Làm đẹp", "Retouch"), actions)
    val b = clip.beauty
    PanelHeader(name("Làm đẹp", "Retouch"), actions.close) {
        if (b != Beauty()) TextAction(name("Đặt lại", "Reset"), { vm.setClip { it.copy(beauty = Beauty()) } }, Muted)
        ApplyAll { vm.setClip(all = true) { it.copy(beauty = clip.beauty) } }
    }
    fun set(change: (Beauty) -> Beauty) = vm.liveClip { it.copy(beauty = change(it.beauty)) }
    SliderRow(name("Mịn da", "Smooth skin"), b.smooth, 0f..1f, onChange = { v -> set { it.copy(smooth = v) } }, onDone = vm::commit)
    SliderRow(name("Trắng da", "Brighten skin"), b.white, 0f..1f, onChange = { v -> set { it.copy(white = v) } }, onDone = vm::commit)
    SliderRow(name("Hồng hào", "Rosy"), b.rosy, 0f..1f, onChange = { v -> set { it.copy(rosy = v) } }, onDone = vm::commit)
}

@Composable
private fun EnhancePanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Chất lượng video", "Enhance"), actions)
    val e = clip.enhance
    PanelHeader(name("Chất lượng video", "Enhance"), actions.close) {
        TextAction(name("Tự động", "Auto"), { vm.setClip { it.copy(enhance = AUTO_ENHANCE) } })
        if (e != Enhance()) TextAction(name("Đặt lại", "Reset"), { vm.setClip { it.copy(enhance = Enhance()) } }, Muted)
        ApplyAll { vm.setClip(all = true) { it.copy(enhance = clip.enhance) } }
    }
    fun set(change: (Enhance) -> Enhance) = vm.liveClip { it.copy(enhance = change(it.enhance)) }
    SliderRow(name("Khử nhiễu hạt", "Denoise"), e.denoise, 0f..1f, onChange = { v -> set { it.copy(denoise = v) } }, onDone = vm::commit)
    SliderRow(name("Làm nét", "Sharpen"), e.crisp, 0f..1f, onChange = { v -> set { it.copy(crisp = v) } }, onDone = vm::commit)
    SliderRow(name("Rõ khối", "Clarity"), e.clarity, 0f..1f, onChange = { v -> set { it.copy(clarity = v) } }, onDone = vm::commit)
    SliderRow(name("Tươi màu", "Vivid"), e.vivid, 0f..1f, onChange = { v -> set { it.copy(vivid = v) } }, onDone = vm::commit)
}

private class Knob(val vi: String, val en: String, val min: Float, val get: (Adjust) -> Float, val set: (Adjust, Float) -> Adjust)

private val KNOBS = listOf(
    Knob("Độ sáng", "Brightness", -1f, { it.brightness }, { a, v -> a.copy(brightness = v) }),
    Knob("Tương phản", "Contrast", -1f, { it.contrast }, { a, v -> a.copy(contrast = v) }),
    Knob("Bão hoà", "Saturation", -1f, { it.saturation }, { a, v -> a.copy(saturation = v) }),
    Knob("Phơi sáng", "Exposure", -1f, { it.exposure }, { a, v -> a.copy(exposure = v) }),
    Knob("Nhiệt độ", "Warmth", -1f, { it.warmth }, { a, v -> a.copy(warmth = v) }),
    Knob("Sắc thái", "Tint", -1f, { it.tint }, { a, v -> a.copy(tint = v) }),
    Knob("Phai màu", "Faded", 0f, { it.fade }, { a, v -> a.copy(fade = v) }),
    Knob("Độ nét", "Sharpen", 0f, { it.sharpen }, { a, v -> a.copy(sharpen = v) }),
    Knob("Tối góc", "Vignette", 0f, { it.vignette }, { a, v -> a.copy(vignette = v) }),
    Knob("Nhiễu hạt", "Grain", 0f, { it.grain }, { a, v -> a.copy(grain = v) }),
)

@Composable
private fun AdjustPanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Chỉnh màu", "Adjust"), actions)
    var picked by remember { mutableIntStateOf(0) }
    val knob = KNOBS[picked]
    PanelHeader(name("Chỉnh màu", "Adjust"), actions.close) {
        TextAction(name("Đặt lại", "Reset"), { vm.setClip { it.copy(adjust = Adjust()) } }, Muted)
        ApplyAll { vm.setClip(all = true) { it.copy(adjust = clip.adjust) } }
    }
    ChipRow { KNOBS.forEachIndexed { i, k -> Chip(name(k.vi, k.en) + if (k.get(clip.adjust) != 0f) " •" else "", picked == i) { picked = i } } }
    SliderRow(name(knob.vi, knob.en), knob.get(clip.adjust), knob.min..1f, onChange = { v -> vm.liveClip { it.copy(adjust = knob.set(it.adjust, v)) } }, onDone = vm::commit)
}

/** Plays one stretch of the video, for the things a still picture cannot show. */
@Composable
private fun Watch(vm: EditorViewModel, clip: Clip, before: Long, length: Long) {
    TextAction(name("▶ Xem thử", "▶ Watch"), {
        val i = vm.project.clips.indexOfFirst { it.id == clip.id }
        if (i >= 0) {
            val start = vm.project.startOf(i)
            vm.playRange((start - before).coerceAtLeast(0), start + length)
        }
    })
}

private val times = { v: Float -> "%.1fx".format(java.util.Locale.ROOT, v) }

/** The effects track: what is picked goes on the timeline at the playhead; a picked effect is changed in place. */
@Composable
private fun FxPanel(vm: EditorViewModel, actions: PanelActions) {
    if (vm.project.clips.isEmpty()) return NeedClip(name("Hiệu ứng", "Effects"), actions)
    val item = vm.effect
    var family by remember(item?.id) { mutableIntStateOf(item?.fx?.family ?: vm.fxFamily) }
    val families = listOf(name("Hiệu ứng video", "Video effects"), name("Hiệu ứng cơ thể", "Body effects"), name("Phong cách", "Looks"))
    PanelHeader(families[family], actions.close) {
        if (item != null) TextAction(name("▶ Xem thử", "▶ Watch"), { vm.watchEffect() })
    }
    ChipRow { families.forEachIndexed { i, t -> Chip(t, family == i) { family = i } } }
    LazyVerticalGrid(
        GridCells.Adaptive(96.dp), Modifier.height(if (item == null) 190.dp else 100.dp).padding(horizontal = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(Fx.entries.filter { it != Fx.NONE && it.family == family }) { f -> Chip(name(f.vi, f.en), item?.fx == f) { vm.applyEffect(f) } }
    }
    if (item != null) {
        SliderRow(name("Cường độ", "Strength"), item.strength, 0.1f..1f, onChange = { v -> vm.liveEffect { it.copy(strength = v) } }, onDone = vm::commit)
        SliderRow(name("Tốc độ", "Speed"), item.speed, 0.2f..3f, onChange = { v -> vm.liveEffect { it.copy(speed = v) } }, onDone = vm::commit, format = times)
    }
}

/** A clip's animation: how it comes in, how it leaves, or one movement over its whole length. */
@Composable
private fun MotionPanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Hiệu ứng động", "Animation"), actions)
    var tab by remember {
        mutableIntStateOf(if (clip.motion != Motion.NONE) 2 else if (clip.animIn == ClipAnim.NONE && clip.animOut != ClipAnim.NONE) 1 else 0)
    }
    var family by remember { mutableIntStateOf(0) }
    val context = LocalContext.current
    Row(Modifier.fillMaxWidth().padding(start = 12.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        listOf(name("Vào", "In"), name("Ra", "Out"), name("Kết hợp", "Combo")).forEachIndexed { i, title ->
            Text(
                title, color = if (tab == i) Color.White else Muted, fontSize = 15.sp, fontWeight = if (tab == i) FontWeight.Bold else FontWeight.Normal,
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { tab = i }.padding(horizontal = 12.dp, vertical = 10.dp),
            )
        }
        Spacer(Modifier.weight(1f))
        ApplyAll {
            vm.setClip(all = true) {
                it.copy(motion = clip.motion, motionStrength = clip.motionStrength, motionSpeed = clip.motionSpeed, animIn = clip.animIn, animInMs = clip.animInMs, animOut = clip.animOut, animOutMs = clip.animOutMs)
            }
        }
        IconAction(R.drawable.ic_check, name("Xong", "Done"), actions.close)
    }
    // What is picked plays at once, so that it is seen on the video itself.
    fun watch(from: Long, length: Long) {
        val i = vm.project.clips.indexOfFirst { it.id == clip.id }
        if (i >= 0) vm.playRange(vm.project.startOf(i) + from, vm.project.startOf(i) + from + length)
    }
    if (tab < 2) {
        val leaving = tab == 1
        val picked = if (leaving) clip.animOut else clip.animIn
        val span = if (leaving) clip.animOutMs else clip.animInMs
        val picture by produceState<IntArray?>(null, clip.uri, clip.startMs) {
            val thumb = Thumbs.load(context, clip.uri, if (clip.image) 0L else clip.startMs / 1000 * 1000, clip.image)
            value = thumb?.let { withContext(Dispatchers.Default) { squarePixels(it.asAndroidBitmap(), PREVIEW) } }
        }
        val clock by produceState(0L) { while (true) { withFrameMillis { value = it / 66 } } }
        ChipRow { listOf(name("Cơ bản", "Basic"), name("Mặt nạ", "Mask"), name("Ánh sáng, nhiễu", "Light and glitch")).forEachIndexed { i, t -> Chip(t, family == i) { family = i } } }
        LazyVerticalGrid(
            GridCells.Adaptive(76.dp), Modifier.height(if (picked == ClipAnim.NONE) 204.dp else 160.dp).padding(horizontal = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(listOf(ClipAnim.NONE) + ClipAnim.entries.filter { it != ClipAnim.NONE && it.family == family }) { anim ->
                AnimCard(anim, picture, leaving, picked == anim, { clock }) {
                    vm.setClip { if (leaving) it.copy(animOut = anim, motion = Motion.NONE) else it.copy(animIn = anim, motion = Motion.NONE) }
                    val length = minOf(span, clip.durationMs / 2)
                    if (anim != ClipAnim.NONE) watch(if (leaving) (clip.durationMs - length - 300).coerceAtLeast(0) else 0, length + 300)
                }
            }
        }
        if (picked != ClipAnim.NONE) {
            SliderRow(
                name("Thời lượng", "Duration"), span / 1000f, 0.1f..(clip.durationMs / 2000f).coerceIn(0.2f, 3f),
                onChange = { v -> vm.liveClip { if (leaving) it.copy(animOutMs = (v * 1000).toLong()) else it.copy(animInMs = (v * 1000).toLong()) } },
                onDone = vm::commit, format = { "%.1fs".format(java.util.Locale.ROOT, it) },
            )
        }
    } else {
        LazyVerticalGrid(GridCells.Adaptive(112.dp), Modifier.height(if (clip.motion == Motion.NONE) 204.dp else 120.dp).padding(horizontal = 14.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(Motion.entries) { m ->
                Chip(name(m.vi, m.en), clip.motion == m) {
                    vm.setClip { it.copy(motion = m, animIn = ClipAnim.NONE, animOut = ClipAnim.NONE) }
                    if (m != Motion.NONE) watch(0, clip.durationMs)
                }
            }
        }
        if (clip.motion != Motion.NONE) {
            SliderRow(name("Cường độ", "Strength"), clip.motionStrength, 0.2f..2.5f, onChange = { v -> vm.liveClip { it.copy(motionStrength = v) } }, onDone = vm::commit, format = times)
            SliderRow(name("Tốc độ", "Speed"), clip.motionSpeed, 0.3f..3f, onChange = { v -> vm.liveClip { it.copy(motionSpeed = v) } }, onDone = vm::commit, format = times)
        }
    }
}

private const val PREVIEW = 72

/** The middle square of a picture, [side] pixels each way. */
private fun squarePixels(source: android.graphics.Bitmap, side: Int): IntArray {
    val software = if (source.config == android.graphics.Bitmap.Config.HARDWARE) source.copy(android.graphics.Bitmap.Config.ARGB_8888, false) else source
    val square = minOf(software.width, software.height)
    val out = android.graphics.Bitmap.createBitmap(side, side, android.graphics.Bitmap.Config.ARGB_8888)
    android.graphics.Canvas(out).drawBitmap(
        software, android.graphics.Rect((software.width - square) / 2, (software.height - square) / 2, (software.width + square) / 2, (software.height + square) / 2),
        android.graphics.Rect(0, 0, side, side), android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG),
    )
    return IntArray(side * side).also { out.getPixels(it, 0, side, 0, 0, side, side) }
}

/** One choice with a small moving example made from the clip's own picture. [clock] ticks fifteen times a second. */
@Composable
private fun AnimCard(anim: ClipAnim, picture: IntArray?, leaving: Boolean, selected: Boolean, clock: () -> Long, onPick: () -> Unit) {
    val frame = remember { android.graphics.Bitmap.createBitmap(PREVIEW, PREVIEW, android.graphics.Bitmap.Config.ARGB_8888) }
    val pixels = remember { IntArray(PREVIEW * PREVIEW) }
    val paint = remember { android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG) }
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.clip(RoundedCornerShape(10.dp)).clickable(onClick = onPick)) {
        Box(
            Modifier.fillMaxWidth().aspectRatio(1f).clip(RoundedCornerShape(10.dp)).background(Raised)
                .border(2.dp, if (selected) Color.White else Color.Transparent, RoundedCornerShape(10.dp)).padding(3.dp),
            contentAlignment = Alignment.Center,
        ) {
            if (anim == ClipAnim.NONE) Text("⦸", color = Color.White, fontSize = 26.sp)
            else if (picture != null) androidx.compose.foundation.Canvas(Modifier.fillMaxSize().clip(RoundedCornerShape(8.dp))) {
                // A cycle of 24 ticks: the movement takes 14, then the picture rests.
                val tick = (clock() % 24).toInt()
                val part = (if (leaving) (tick - 6) / 14f else tick / 14f).coerceIn(0f, 1f)
                animFrame(picture, PREVIEW, PREVIEW, anim, if (leaving) part else 1f - part, leaving, tick / 15f, pixels)
                frame.setPixels(pixels, 0, PREVIEW, 0, 0, PREVIEW, PREVIEW)
                drawIntoCanvas { it.nativeCanvas.drawBitmap(frame, null, android.graphics.RectF(0f, 0f, size.width, size.height), paint) }
            }
        }
        Text(name(anim.vi, anim.en), color = if (selected) Color.White else Muted, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 3.dp))
    }
}

@Composable
private fun TransitionPanel(vm: EditorViewModel, actions: PanelActions) {
    // The transition belongs to the clip that comes in, so the first clip can only use the ones that need no clip before.
    val clip = vm.current ?: return NeedClip(name("Chuyển cảnh", "Transition"), actions)
    val first = vm.project.clips.firstOrNull()?.id == clip.id
    PanelHeader(name("Chuyển cảnh", "Transition"), actions.close) {
        if (clip.transition != Transition.NONE) Watch(vm, clip, 700, clip.transitionMs + 500)
        ApplyAll { vm.edit { p -> p.copy(clips = p.clips.mapIndexed { i, c -> if (i == 0) c else c.copy(transition = clip.transition, transitionMs = clip.transitionMs) }) } }
    }
    LazyVerticalGrid(GridCells.Adaptive(104.dp), Modifier.height(if (clip.transition == Transition.NONE) 180.dp else 140.dp).padding(horizontal = 14.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(Transition.entries.filter { !first || !it.usesPrevious }) { t -> Chip(name(t.vi, t.en), clip.transition == t) { vm.setClip { it.copy(transition = t) } } }
    }
    if (clip.transition != Transition.NONE) {
        SliderRow(
            name("Thời lượng", "Length"), clip.transitionMs / 1000f, 0.2f..2f,
            onChange = { v -> vm.liveClip { it.copy(transitionMs = (v * 10).roundToInt() * 100L) } }, onDone = vm::commit,
            format = { "%.1fs".format(java.util.Locale.ROOT, it) },
        )
    }
}

val Ratio.title: String get() = if (this == Ratio.ORIGINAL) tr("Bản gốc", "Original") else label

@Composable
private fun RatioPanel(vm: EditorViewModel, actions: PanelActions) {
    PanelHeader(name("Tỷ lệ", "Ratio"), actions.close)
    LazyRow(
        contentPadding = PaddingValues(horizontal = 14.dp), horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.Bottom, modifier = Modifier.padding(bottom = 4.dp),
    ) {
        items(Ratio.entries) { r -> RatioCard(r, vm.project.ratio == r) { vm.setRatio(r) } }
    }
    ChipRow { Canvas.entries.forEach { c -> Chip(name(c.vi, c.en), vm.project.canvas == c) { vm.edit { it.copy(canvas = c) } } } }
}

/** A card of the shape it stands for, with its name under it. */
@Composable
private fun RatioCard(ratio: Ratio, selected: Boolean, onPick: () -> Unit) {
    val shape = if (ratio == Ratio.ORIGINAL) 1f else ratio.w.toFloat() / ratio.h
    val root = kotlin.math.sqrt(shape)
    val width = (44f * root).coerceIn(32f, 76f).dp
    val height = (44f / root).coerceIn(36f, 66f).dp
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.clip(RoundedCornerShape(10.dp)).clickable(onClick = onPick)) {
        Box(
            Modifier.size(width, height).clip(RoundedCornerShape(10.dp)).background(Raised)
                .border(2.dp, if (selected) Color.White else Color.Transparent, RoundedCornerShape(10.dp)),
            contentAlignment = Alignment.Center,
        ) {
            val inside = (18f * root).coerceIn(9f, 34f).dp to (18f / root).coerceIn(7f, 30f).dp
            if (ratio == Ratio.ORIGINAL) Text("⛶", color = Color.White, fontSize = 18.sp)
            else Box(Modifier.size(inside.first, inside.second).border(1.5.dp, Color.White, RoundedCornerShape(3.dp)))
        }
        Text(ratio.title, color = if (selected) Color.White else Muted, fontSize = 11.sp, modifier = Modifier.padding(top = 4.dp), maxLines = 1)
    }
}

@Composable
private fun FontRow(selected: String, onPick: (String) -> Unit) {
    val context = LocalContext.current
    ChipRow {
        FONTS.forEach { (id, title) ->
            val family = remember(id) { FontFamily(TextArt.face(context, id)) }
            Box(
                Modifier.clip(RoundedCornerShape(10.dp)).background(if (selected == id) Mint.copy(alpha = 0.18f) else Raised).clickable { onPick(id) }.padding(horizontal = 14.dp, vertical = 8.dp),
            ) {
                Text(title, color = if (selected == id) Mint else Color.White, fontSize = 15.sp, fontFamily = family, maxLines = 1)
            }
        }
    }
}

@Composable
private fun Colors(title: String, colors: IntArray, selected: Int, onPick: (Int) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(title, color = Muted, fontSize = 12.sp, modifier = Modifier.padding(start = 16.dp).width(62.dp))
        ChipRow { colors.forEach { c -> Swatch(c, selected == c) { onPick(c) } } }
    }
}

@Composable
private fun InputField(value: String, hint: String, onChange: (String) -> Unit, modifier: Modifier = Modifier) {
    TextField(
        value = value,
        onValueChange = onChange,
        placeholder = { Text(hint, color = Muted) },
        maxLines = 3,
        shape = RoundedCornerShape(10.dp),
        colors = TextFieldDefaults.colors(
            focusedContainerColor = Raised, unfocusedContainerColor = Raised, focusedTextColor = Color.White, unfocusedTextColor = Color.White,
            focusedIndicatorColor = Color.Transparent, unfocusedIndicatorColor = Color.Transparent, cursorColor = Mint,
        ),
        modifier = modifier.fillMaxWidth().padding(horizontal = 14.dp),
    )
}

@Composable
private fun TextPanel(vm: EditorViewModel, actions: PanelActions) {
    val layer = vm.layer ?: return run {
        PanelHeader(name("Chữ", "Text"), actions.close)
        Text(name("Chọn một dòng chữ trên khung xem hoặc dòng thời gian.", "Select a title on the preview or the timeline."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
    }
    var tab by remember { mutableIntStateOf(0) }
    PanelHeader(name(if (layer.kind == LayerKind.TEXT) "Chữ" else "Lớp phủ", if (layer.kind == LayerKind.TEXT) "Text" else "Overlay"), actions.close)
    fun style(change: (TextStyle) -> TextStyle) = vm.setLayer { it.copy(style = change(it.style)) }
    val tabs = if (layer.kind == LayerKind.TEXT) listOf(name("Kiểu", "Style"), name("Phông", "Font"), name("Hiệu ứng chữ", "Animation"), name("Cỡ và chỗ", "Size"))
    else listOf(name("Hiệu ứng", "Animation"), name("Cỡ và chỗ", "Size"))
    if (layer.kind == LayerKind.TEXT) {
        InputField(layer.text, name("Nhập chữ", "Type here"), { text -> vm.liveLayer { it.copy(text = text) } })
    }
    ChipRow { tabs.forEachIndexed { i, t -> Chip(t, tab == i) { tab = i } } }
    Column(Modifier.height(132.dp).verticalScroll(rememberScrollState())) {
        when (tabs.getOrElse(tab) { tabs[0] }) {
            name("Kiểu", "Style") -> {
                TemplateRow(layer.style) { picked -> style { picked } }
                Colors(name("Chữ", "Fill"), TEXT_COLORS, layer.style.color) { c -> style { it.copy(color = c) } }
                Colors(name("Viền", "Outline"), intArrayOf(0) + TEXT_COLORS, if (layer.style.strokeWidth == 0f) 0 else layer.style.stroke) { c ->
                    style { if (c == 0) it.copy(strokeWidth = 0f) else it.copy(stroke = c, strokeWidth = if (it.strokeWidth == 0f) 0.12f else it.strokeWidth) }
                }
                Colors(name("Nền", "Box"), BOX_COLORS, layer.style.box) { c -> style { it.copy(box = c) } }
            }
            name("Phông", "Font") -> FontRow(layer.style.font) { id -> style { it.copy(font = id) } }
            name("Hiệu ứng chữ", "Animation"), name("Hiệu ứng", "Animation") -> {
                ChipRow {
                    Anim.entries.filter { layer.kind == LayerKind.TEXT || it != Anim.TYPE }.forEach { a -> Chip(name(a.vi, a.en), layer.anim == a) { vm.setLayer { it.copy(anim = a) } } }
                }
                if (layer.anim != Anim.NONE) {
                    SliderRow(
                        name("Thời gian", "Time"), layer.animMs / 1000f, 0.1f..2f,
                        onChange = { v -> vm.liveLayer { it.copy(animMs = (v * 100).roundToInt() * 10L) } }, onDone = vm::commit,
                        format = { "%.1fs".format(java.util.Locale.ROOT, it) },
                    )
                    TextAction(name("▶ Xem thử", "▶ Watch"), { vm.playRange(layer.startMs, layer.startMs + minOf(layer.durationMs, layer.animMs * 4)) })
                }
            }
            else -> {
                val now = layer.at(vm.positionMs)
                SliderRow(name("Cỡ", "Size"), now.scale, 0.2f..4f, onChange = { v -> vm.liveLayerPose { it.copy(scale = v) } }, onDone = vm::commit)
                SliderRow(name("Ngang", "Sideways"), now.x, 0f..1f, onChange = { v -> vm.liveLayerPose { it.copy(x = v) } }, onDone = vm::commit)
                SliderRow(name("Dọc", "Up and down"), now.y, 0f..1f, onChange = { v -> vm.liveLayerPose { it.copy(y = v) } }, onDone = vm::commit)
                SliderRow(name("Độ đậm", "Opacity"), layer.alpha, 0.05f..1f, onChange = { v -> vm.liveLayer { it.copy(alpha = v) } }, onDone = vm::commit)
                if (layer.kind == LayerKind.TEXT) {
                    SliderRow(name("Viền chữ", "Outline"), layer.style.strokeWidth, 0f..0.3f, onChange = { v -> vm.liveLayer { it.copy(style = it.style.copy(strokeWidth = v)) } }, onDone = vm::commit)
                    ChipRow { Chip(name("Bóng chữ", "Shadow"), layer.style.shadow) { style { it.copy(shadow = !it.shadow) } } }
                }
                SliderRow(name("Xoay", "Rotate"), now.rotation, -180f..180f, onChange = { v -> vm.liveLayerPose { it.copy(rotation = v) } }, onDone = vm::commit, format = { "${it.roundToInt()}°" })
                SliderRow(
                    name("Thời lượng", "Length"), layer.durationMs / 1000f, 0.5f..30f,
                    onChange = { v -> vm.liveLayer { it.copy(durationMs = (v * 1000).toLong()) } }, onDone = vm::commit,
                    format = { "%.1fs".format(java.util.Locale.ROOT, it) },
                )
            }
        }
    }
}

/** The tabs of an overlay video, in this order. */
const val OVERLAY_BLEND = 0
const val OVERLAY_SOUND = 1
const val OVERLAY_SCREEN = 2
const val OVERLAY_ANIMATION = 3
const val OVERLAY_PLACE = 4

private val percent: (Float) -> String = { "${(it * 100).roundToInt()}%" }

@Composable
private fun OverlayPanel(vm: EditorViewModel, actions: PanelActions) {
    val layer = vm.layer?.takeIf { it.kind == LayerKind.VIDEO } ?: return run {
        PanelHeader(name("Lớp phủ", "Overlay"), actions.close)
        Text(name("Chọn một video lớp phủ trên khung xem hoặc dòng thời gian.", "Select an overlay video on the preview or the timeline."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
    }
    PanelHeader(name("Lớp phủ", "Overlay"), actions.close)
    val tabs = listOf(name("Hoà trộn", "Blend"), name("Âm lượng", "Volume"), name("Phông xanh", "Green screen"), name("Hiệu ứng", "Animation"), name("Cỡ và chỗ", "Size"))
    ChipRow { tabs.forEachIndexed { i, t -> Chip(t, vm.overlayTab == i) { vm.overlayTab = i } } }
    Column(Modifier.height(132.dp).verticalScroll(rememberScrollState())) {
        when (vm.overlayTab) {
            OVERLAY_BLEND -> {
                ChipRow { Blend.entries.forEach { b -> Chip(name(b.vi, b.en), layer.blend == b) { vm.setLayer { it.copy(blend = b) } } } }
                SliderRow(name("Độ đậm", "Opacity"), layer.alpha, 0.05f..1f, onChange = { v -> vm.liveLayer { it.copy(alpha = v) } }, onDone = vm::commit, format = percent)
            }
            OVERLAY_SOUND -> if (!layer.hasAudio) {
                Text(name("Video này không có tiếng.", "This video has no sound."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
            } else {
                SliderRow(name("Âm lượng", "Volume"), layer.volume, 0f..2f, onChange = { v -> vm.liveLayer { it.copy(volume = v) } }, onDone = vm::commit, format = percent)
            }
            OVERLAY_SCREEN -> {
                ChipRow {
                    Chip(name("Tắt", "Off"), layer.chroma == 0) { vm.setLayer { it.copy(chroma = 0) } }
                    Chip(name("Xanh lá", "Green"), layer.chroma == 0xFF00B140.toInt()) { vm.setLayer { it.copy(chroma = 0xFF00B140.toInt()) } }
                    Chip(name("Xanh dương", "Blue"), layer.chroma == 0xFF0047BB.toInt()) { vm.setLayer { it.copy(chroma = 0xFF0047BB.toInt()) } }
                    Chip(name("Tự dò màu", "Find the colour"), false) { vm.findOverlayScreen() }
                }
                if (layer.chroma != 0) {
                    SliderRow(name("Mức xoá", "Strength"), layer.chromaLevel, 0f..1f, onChange = { v -> vm.liveLayer { it.copy(chromaLevel = v) } }, onDone = vm::commit, format = percent)
                }
            }
            OVERLAY_ANIMATION -> {
                ChipRow { Anim.entries.filter { it != Anim.TYPE }.forEach { a -> Chip(name(a.vi, a.en), layer.anim == a) { vm.setLayer { it.copy(anim = a) } } } }
                if (layer.anim != Anim.NONE) {
                    SliderRow(
                        name("Thời gian", "Time"), layer.animMs / 1000f, 0.1f..2f,
                        onChange = { v -> vm.liveLayer { it.copy(animMs = (v * 100).roundToInt() * 10L) } }, onDone = vm::commit,
                        format = { "%.1fs".format(java.util.Locale.ROOT, it) },
                    )
                    TextAction(name("▶ Xem thử", "▶ Watch"), { vm.playRange(layer.startMs, layer.startMs + minOf(layer.durationMs, layer.animMs * 4)) })
                }
            }
            else -> {
                val now = layer.at(vm.positionMs)
                SliderRow(name("Cỡ", "Size"), now.scale, 0.2f..4f, onChange = { v -> vm.liveLayerPose { it.copy(scale = v) } }, onDone = vm::commit)
                SliderRow(name("Ngang", "Sideways"), now.x, 0f..1f, onChange = { v -> vm.liveLayerPose { it.copy(x = v) } }, onDone = vm::commit)
                SliderRow(name("Dọc", "Up and down"), now.y, 0f..1f, onChange = { v -> vm.liveLayerPose { it.copy(y = v) } }, onDone = vm::commit)
                SliderRow(name("Xoay", "Rotate"), now.rotation, -180f..180f, onChange = { v -> vm.liveLayerPose { it.copy(rotation = v) } }, onDone = vm::commit, format = { "${it.roundToInt()}°" })
            }
        }
    }
}

/** A picture of the app's own library, loaded off the main thread. */
@Composable
private fun AssetPicture(uri: String, modifier: Modifier) {
    val context = LocalContext.current
    val bitmap by produceState(Thumbs.cached(uri, 0), uri) { value = Thumbs.load(context, uri, 0, true) }
    val picture = bitmap
    if (picture != null) Image(picture, null, modifier, contentScale = ContentScale.Fit) else Box(modifier)
}

@Composable
private fun StickerPanel(vm: EditorViewModel, actions: PanelActions) {
    val context = LocalContext.current
    val groups = remember { Library.stickers(context) }
    // The group after the last one is the emoji.
    var tab by remember { mutableIntStateOf(0) }
    PanelHeader(name("Nhãn dán", "Stickers"), actions.close)
    ChipRow {
        groups.forEachIndexed { i, g -> Chip(name(g.vi, g.en), tab == i) { tab = i } }
        Chip("Emoji", tab == groups.size) { tab = groups.size }
    }
    val group = groups.getOrNull(tab)
    if (group == null) {
        LazyVerticalGrid(GridCells.Adaptive(46.dp), Modifier.height(200.dp).padding(horizontal = 10.dp)) {
            items(STICKERS) { s ->
                Box(Modifier.size(46.dp).clip(RoundedCornerShape(8.dp)).clickable { vm.addSticker(s) }, contentAlignment = Alignment.Center) {
                    Text(s, fontSize = 26.sp)
                }
            }
        }
    } else {
        LazyVerticalGrid(GridCells.Adaptive(76.dp), Modifier.height(200.dp).padding(horizontal = 10.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(group.ids) { id ->
                Box(Modifier.height(66.dp).clip(RoundedCornerShape(8.dp)).background(Raised).clickable { vm.addArt(id) }.padding(6.dp), contentAlignment = Alignment.Center) {
                    AssetPicture(Library.stickerUri(id), Modifier.fillMaxSize())
                }
            }
        }
    }
}

@Composable
private fun SfxPanel(vm: EditorViewModel, actions: PanelActions) {
    val context = LocalContext.current
    val sounds = remember { Library.sounds(context) }
    DisposableEffect(Unit) { onDispose { Library.stop() } }
    PanelHeader(name("Tiếng động", "Sound effects"), actions.close)
    LazyColumn(Modifier.height(210.dp)) {
        items(sounds, key = { it.id }) { s ->
            Row(Modifier.fillMaxWidth().clickable { Library.play(context, s.id) }.padding(start = 16.dp, end = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(painterResource(R.drawable.ic_play), name("Nghe thử", "Listen"), Modifier.size(18.dp), tint = Mint)
                Text(name(s.vi, s.en), color = Color.White, fontSize = 14.sp, modifier = Modifier.weight(1f).padding(start = 12.dp))
                Text("%.1fs".format(java.util.Locale.ROOT, s.ms / 1000f), color = Muted, fontSize = 12.sp)
                TextAction(name("+ Thêm", "+ Add"), { vm.addEffectSound(s) })
            }
        }
    }
}

@Composable
private fun FramePanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Phóng và cắt khung", "Zoom and crop"), actions)
    var tab by remember { mutableIntStateOf(0) }
    PanelHeader(name("Phóng và cắt khung", "Zoom and crop"), actions.close) {
        TextAction(name("Đặt lại", "Reset"), { vm.setClip { it.copy(zoom = 1f, panX = 0f, panY = 0f, tilt = 0f, crop = Edges()) } }, Muted)
        ApplyAll { vm.setClip(all = true) { it.copy(zoom = clip.zoom, panX = clip.panX, panY = clip.panY, tilt = clip.tilt, crop = clip.crop) } }
    }
    ChipRow { listOf(name("Phóng và vị trí", "Zoom and position"), name("Cắt cạnh", "Crop edges")).forEachIndexed { i, t -> Chip(t, tab == i) { tab = i } } }
    Column(Modifier.height(150.dp).verticalScroll(rememberScrollState())) {
        if (tab == 0) {
            SliderRow(name("Phóng", "Zoom"), clip.zoom, 0.2f..4f, onChange = { v -> vm.liveClip { it.copy(zoom = v) } }, onDone = vm::commit)
            SliderRow(name("Ngang", "Sideways"), clip.panX, -1f..1f, onChange = { v -> vm.liveClip { it.copy(panX = v) } }, onDone = vm::commit)
            SliderRow(name("Dọc", "Up and down"), clip.panY, -1f..1f, onChange = { v -> vm.liveClip { it.copy(panY = v) } }, onDone = vm::commit)
            SliderRow(name("Xoay", "Rotate"), clip.tilt, -180f..180f, onChange = { v -> vm.liveClip { it.copy(tilt = settledAngle(v)) } }, onDone = vm::commit, format = { "${it.roundToInt()}°" })
            Text(name("Cũng có thể kéo, chụm, xoay ngay trên video.", "You can also drag, pinch or twist right on the video."), color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 16.dp))
        } else {
            val c = clip.crop
            fun set(next: Edges) = vm.liveClip { it.copy(crop = next) }
            SliderRow(name("Trái", "Left"), c.left, 0f..0.45f, onChange = { v -> set(c.copy(left = v)) }, onDone = vm::commit)
            SliderRow(name("Phải", "Right"), c.right, 0f..0.45f, onChange = { v -> set(c.copy(right = v)) }, onDone = vm::commit)
            SliderRow(name("Trên", "Top"), c.top, 0f..0.45f, onChange = { v -> set(c.copy(top = v)) }, onDone = vm::commit)
            SliderRow(name("Dưới", "Bottom"), c.bottom, 0f..0.45f, onChange = { v -> set(c.copy(bottom = v)) }, onDone = vm::commit)
        }
    }
}

private val BACK_COLORS = listOf(0xFF000000, 0xFFFFFFFF, 0xFF8E8E93, 0xFF00B140, 0xFF1E5BFF, 0xFFE5383B, 0xFFFFC300, 0xFFFF6FA5, 0xFF7B2CBF).map { it.toInt() }

@Composable
private fun CutoutPanel(vm: EditorViewModel, actions: PanelActions) {
    val clip = vm.current ?: return NeedClip(name("Xoá nền", "Remove background"), actions)
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> uri?.let(vm::setBackground) }
    fun choosePhoto() = picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
    PanelHeader(name("Xoá nền", "Remove background"), actions.close) {
        if (clip.cutout != Cutout.NONE) {
            ApplyAll {
                vm.setClip(all = true) {
                    it.copy(cutout = clip.cutout, behind = clip.behind, backColor = clip.backColor, backUri = clip.backUri, keyColor = clip.keyColor, keyLevel = clip.keyLevel)
                }
            }
        }
    }
    ChipRow { Cutout.entries.forEach { c -> Chip(name(c.vi, c.en), clip.cutout == c) { vm.chooseCutout(c) } } }
    Column(Modifier.height(160.dp).verticalScroll(rememberScrollState())) {
        if (clip.cutout == Cutout.NONE) {
            Text(
                name("Tách người: tự nhận ra người trong video. Phông xanh: xoá một màu nền trơn.", "Person: finds the people in your video. Green screen: removes one plain color."),
                color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
            )
        } else {
            Text(name("Nền mới", "New background"), color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp))
            ChipRow {
                if (clip.cutout == Cutout.PERSON) Chip(name("Làm mờ", "Blur"), clip.behind == Behind.BLUR) { vm.setClip { it.copy(behind = Behind.BLUR) } }
                Chip(name("Màu", "Color"), clip.behind == Behind.COLOR) { vm.setClip { it.copy(behind = Behind.COLOR) } }
                Chip(name("Ảnh", "Photo"), clip.behind == Behind.PICTURE) {
                    if (clip.backUri.isEmpty()) choosePhoto() else vm.setClip { it.copy(behind = Behind.PICTURE) }
                }
                if (clip.behind == Behind.PICTURE) TextAction(name("Đổi ảnh", "Change photo"), ::choosePhoto)
            }
            if (clip.behind == Behind.COLOR) {
                ChipRow { BACK_COLORS.forEach { color -> Swatch(color, clip.backColor == color) { vm.setClip { it.copy(backColor = color) } } } }
            }
            if (clip.cutout == Cutout.SCREEN) {
                ChipRow {
                    Text(name("Màu phông", "Screen color"), color = Muted, fontSize = 12.sp)
                    Swatch(clip.keyColor, true) { vm.findScreen() }
                    TextAction(name("Dò lại", "Detect again"), vm::findScreen)
                    TextAction(name("Xanh lá", "Green"), { vm.setClip { it.copy(keyColor = 0xFF00B140.toInt()) } })
                    TextAction(name("Xanh dương", "Blue"), { vm.setClip { it.copy(keyColor = 0xFF0047BB.toInt()) } })
                }
                SliderRow(name("Độ mạnh", "Strength"), clip.keyLevel, 0f..1f, onChange = { v -> vm.liveClip { it.copy(keyLevel = v) } }, onDone = vm::commit)
            }
        }
    }
}

@Composable
private fun CoverPanel(vm: EditorViewModel, actions: PanelActions) {
    val layer = vm.layer?.takeIf { it.kind == LayerKind.BLUR }
    PanelHeader(name("Che mờ phụ đề, logo", "Hide subtitles or logo"), actions.close) {
        TextAction(name("+ Thêm vùng", "+ Add box"), vm::addCover)
    }
    if (layer == null) {
        Text(name("Chạm vào vùng che trên video để chỉnh.", "Tap a box on the video to change it."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
        return
    }
    ChipRow {
        Cover.entries.forEach { c -> Chip(name(c.vi, c.en), layer.cover == c) { vm.setLayer { it.copy(cover = c) } } }
        TextAction(name("Xoá vùng này", "Delete box"), { vm.edit { it.remove(layer.id) } }, Danger)
    }
    SliderRow(name("Rộng", "Width"), layer.w, 0.05f..1f, onChange = { v -> vm.liveLayer { it.copy(w = v) } }, onDone = vm::commit)
    SliderRow(name("Cao", "Height"), layer.h, 0.02f..0.6f, onChange = { v -> vm.liveLayer { it.copy(h = v) } }, onDone = vm::commit)
    SliderRow(name("Ngang", "Sideways"), layer.x, 0f..1f, onChange = { v -> vm.liveLayer { it.copy(x = v) } }, onDone = vm::commit)
    SliderRow(name("Dọc", "Up and down"), layer.y, 0f..1f, onChange = { v -> vm.liveLayer { it.copy(y = v) } }, onDone = vm::commit)
    Text(name("Kéo khung trắng trên video tới đúng chỗ cần che.", "Drag the white frame on the video onto what you want to hide."), color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp))
}

@Composable
private fun CaptionsPanel(vm: EditorViewModel, actions: PanelActions) {
    val lines = remember(vm.project.clips) { vm.project.timedCaptions() }
    var language by remember { mutableStateOf(Prefs.captionLanguage) }
    var again by remember { mutableStateOf(false) }
    PanelHeader(name("Phụ đề", "Captions"), actions.close) {
        if (lines.isNotEmpty()) {
            TextAction(name("Kiểu chữ", "Style"), { actions.open(Tool.CAPTION_STYLE) })
            TextAction("SRT", { vm.exportSubtitles(plain = false) })
            TextAction("TXT", { vm.exportSubtitles(plain = true) })
        }
    }
    if (lines.isEmpty() || again) {
        Text(name("Ngôn ngữ người nói", "Spoken language"), color = Muted, fontSize = 12.sp, modifier = Modifier.padding(start = 16.dp, top = 4.dp))
        ChipRow { CAPTION_LANGUAGES.forEach { (code, title) -> Chip(name(title.first, title.second), language == code) { language = code; Prefs.captionLanguage = code } } }
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            BigButton(name("✦ Tạo phụ đề tự động", "✦ Auto captions"), { again = false; actions.captions(language) }, Modifier.weight(1f), enabled = vm.project.clips.isNotEmpty())
            Box(Modifier.clip(RoundedCornerShape(12.dp)).background(Raised).clickable { vm.edit { it.addCaption(vm.positionMs, name("Phụ đề mới", "New caption")) } }.padding(horizontal = 16.dp, vertical = 12.dp)) {
                Text(name("+ Dòng", "+ Line"), color = Color.White, fontSize = 14.sp)
            }
        }
    } else {
        LazyColumn(Modifier.height(150.dp)) {
            items(lines, key = { it.id }) { cap ->
                Row(Modifier.fillMaxWidth().clickable { vm.seek(cap.startMs); actions.editCaption(cap) }.padding(horizontal = 16.dp, vertical = 9.dp)) {
                    Text(timeLabel(cap.startMs), color = Mint, fontSize = 12.sp, modifier = Modifier.width(62.dp))
                    Text(cap.text, color = Color.White, fontSize = 13.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                }
            }
        }
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 8.dp)) {
            TextAction(name("Đọc tất cả", "Read all"), { actions.open(Tool.VOICE_ALL) })
            TextAction(name("Dịch", "Translate"), { actions.open(Tool.TRANSLATE) })
            TextAction(name("+ Thêm dòng", "+ Add line"), { vm.edit { it.addCaption(vm.positionMs, name("Phụ đề mới", "New caption")) } })
            TextAction(name("Nhận lại", "Recognize again"), { again = true })
            TextAction(name("Xoá hết", "Delete all"), { vm.edit { p -> p.updateAll { it.copy(captions = emptyList()) } } }, Danger)
        }
    }
}

@Composable
private fun CaptionTextPanel(vm: EditorViewModel, actions: PanelActions) {
    val cap = vm.caption ?: return run { PanelHeader(name("Sửa phụ đề", "Edit caption"), actions.close) }
    val focus = remember { FocusRequester() }
    PanelHeader(name("Sửa phụ đề", "Edit caption"), actions.close) {
        TextAction(name("Kiểu chữ", "Style"), { actions.open(Tool.CAPTION_STYLE) })
        TextAction(name("Xoá dòng", "Delete line"), { vm.removeSelected() }, Danger)
    }
    InputField(cap.text, name("Nhập phụ đề", "Caption text"), { vm.liveCaption(it) }, Modifier.focusRequester(focus).testTag("caption-text"))
    LaunchedEffect(cap.id) { focus.requestFocus() }
}

@Composable
private fun CaptionStylePanel(vm: EditorViewModel, actions: PanelActions) {
    val cs = vm.project.captionStyle
    var tab by remember { mutableIntStateOf(0) }
    PanelHeader(name("Kiểu phụ đề", "Caption style"), { actions.open(Tool.CAPTIONS) })
    fun set(change: (CaptionStyle) -> CaptionStyle) = vm.edit { it.copy(captionStyle = change(it.captionStyle)) }
    fun live(change: (CaptionStyle) -> CaptionStyle) = vm.live { it.copy(captionStyle = change(it.captionStyle)) }
    ChipRow { listOf(name("Màu", "Colors"), name("Phông", "Font"), name("Vị trí và cỡ", "Position"), name("Chạy chữ", "Animation")).forEachIndexed { i, t -> Chip(t, tab == i) { tab = i } } }
    Column(Modifier.height(140.dp).verticalScroll(rememberScrollState())) {
        when (tab) {
            0 -> {
                Colors(name("Chữ", "Fill"), TEXT_COLORS, cs.style.color) { c -> set { it.copy(style = it.style.copy(color = c)) } }
                Colors(name("Từ đang nói", "Spoken"), TEXT_COLORS, cs.highlight) { c -> set { it.copy(highlight = c, karaoke = true) } }
                Colors(name("Nền", "Box"), BOX_COLORS, cs.style.box) { c -> set { it.copy(style = it.style.copy(box = c)) } }
            }
            1 -> FontRow(cs.style.font) { id -> set { it.copy(style = it.style.copy(font = id)) } }
            2 -> {
                SliderRow(name("Cỡ chữ", "Size"), cs.size, 0.6f..2.2f, onChange = { v -> live { it.copy(size = v) } }, onDone = vm::commit)
                SliderRow(name("Cao / thấp", "Height"), cs.y, 0.08f..0.94f, onChange = { v -> live { it.copy(y = v) } }, onDone = vm::commit)
                SliderRow(name("Trái / phải", "Sideways"), cs.x, 0.05f..0.95f, onChange = { v -> live { it.copy(x = v) } }, onDone = vm::commit)
                SliderRow(name("Viền chữ", "Outline"), cs.style.strokeWidth, 0f..0.3f, onChange = { v -> live { it.copy(style = it.style.copy(strokeWidth = v)) } }, onDone = vm::commit)
            }
            else -> {
                ChipRow { Chip(name("Tô màu từ đang nói", "Karaoke highlight"), cs.karaoke) { set { it.copy(karaoke = !it.karaoke) } } }
                ChipRow { Anim.entries.forEach { a -> Chip(name(a.vi, a.en), cs.anim == a) { set { it.copy(anim = a) } } } }
            }
        }
    }
}

/** Language and voice chips; returns the chosen voice. */
@Composable
private fun voicePicker(vm: EditorViewModel): Voice? {
    // Each language is named in its own words, so that whoever speaks it finds it.
    val languages = remember(vm.voices) {
        VOICE_LANGUAGES.filter { (code, _) -> vm.voices.any { it.language.startsWith(code) } }
    }
    var language by remember { mutableStateOf(languageCode().takeIf { code -> languages.any { it.first == code } } ?: "en") }
    var picked by remember { mutableStateOf<Voice?>(null) }
    var pickedHere by remember { mutableStateOf<Voice?>(null) }
    val phone = language == ON_PHONE
    val voices = vm.voices.filter { it.language.startsWith(language) }
    val own = vm.studio.voices.orEmpty()
    val voice = if (phone) pickedHere?.takeIf { it in own } ?: own.firstOrNull() else picked?.takeIf { it in voices } ?: voices.firstOrNull()
    DisposableEffect(Unit) { onDispose { vm.stopVoicePreview() } }
    ChipRow {
        Chip(tr("Trên máy · Nhân bản giọng", "On this phone · Copy a voice"), phone) { language = ON_PHONE }
        languages.forEach { (code, title) -> Chip(title, language == code) { language = code } }
    }
    if (phone) {
        PhoneVoices(vm, voice) { pickedHere = it }
        return voice
    }
    LazyVerticalGrid(
        GridCells.Adaptive(132.dp), Modifier.height(132.dp).padding(horizontal = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(voices, key = { it.type }) { v ->
            // A tap picks the voice and lets you hear it.
            Chip((if (vm.previewing == v.type) "… " else if (voice == v) "▶ " else "") + v.name, voice == v) {
                picked = v
                vm.previewVoice(v)
            }
        }
    }
    return voice
}

@Composable
private fun VoicePanel(vm: EditorViewModel, actions: PanelActions) {
    val from = vm.layer?.takeIf { it.kind == LayerKind.TEXT }
    val line = vm.caption
    var text by remember(from?.id, line?.id) { mutableStateOf(from?.text ?: line?.text.orEmpty()) }
    PanelHeader(name("Giọng đọc", "Text to speech"), actions.close)
    InputField(text, name("Nhập lời cần đọc", "Type what to say"), { text = it })
    val voice = voicePicker(vm)
    BigButton(
        name("Đọc và đặt vào dòng thời gian", "Speak and add to timeline"),
        { voice?.let { vm.speak(text, it, from?.startMs ?: line?.startMs ?: vm.positionMs) } },
        Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp),
        enabled = text.isNotBlank() && voice != null,
    )
}

@Composable
private fun VoiceAllPanel(vm: EditorViewModel, actions: PanelActions) {
    val count = remember(vm.project.clips) { vm.project.timedCaptions().size }
    var mute by remember { mutableStateOf(false) }
    PanelHeader(name("Đọc tất cả phụ đề", "Read all captions"), { actions.open(Tool.CAPTIONS) })
    val voice = voicePicker(vm)
    ChipRow { Chip(name("Tắt tiếng video gốc", "Mute the video"), mute) { mute = !mute } }
    BigButton(
        name("Đọc các dòng phụ đề", "Read the lines") + " ($count)",
        { voice?.let { vm.speakAll(it, mute); actions.open(Tool.CAPTIONS) } },
        Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp),
        enabled = count > 0 && voice != null,
    )
}

private const val ON_PHONE = "phone"

private val TRANSLATIONS = listOf(
    "vi" to "Tiếng Việt", "en" to "English", "zh-CN" to "中文", "ja" to "日本語", "ko" to "한국어",
    "th" to "ไทย", "id" to "Indonesia", "es" to "Español", "fr" to "Français", "de" to "Deutsch",
)

@Composable
private fun TranslatePanel(vm: EditorViewModel, actions: PanelActions) {
    var target by remember { mutableStateOf(if (languageCode() == "vi") "vi" else "en") }
    var both by remember { mutableStateOf(false) }
    PanelHeader(name("Dịch phụ đề", "Translate captions"), { actions.open(Tool.CAPTIONS) })
    ChipRow { TRANSLATIONS.forEach { (code, title) -> Chip(title, target == code) { target = code } } }
    ChipRow {
        Chip(name("Thay chữ gốc", "Replace"), !both) { both = false }
        Chip(name("Giữ cả hai dòng", "Keep both lines"), both) { both = true }
    }
    BigButton(
        name("Dịch", "Translate"), { vm.translateCaptions(target, both); actions.open(Tool.CAPTIONS) },
        Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp),
    )
}
