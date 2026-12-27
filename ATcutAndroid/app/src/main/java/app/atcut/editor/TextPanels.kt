package app.atcut.editor

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.roundToInt

/* The title and caption tools: ready-made looks, fonts, style, effects, bubbles and animations. */

private val WHITE = -1
private val BLACK = 0xFF000000.toInt()

private fun argb(value: Long) = (value or 0xFF000000L).toInt()

/** Ready-made titles. Picking one replaces the whole look. */
private val LOOKS = listOf(
    TextStyle(),
    TextStyle("anton", argb(0xFFE14D), BLACK, 0.14f),
    TextStyle("montserrat", BLACK, BLACK, 0f, argb(0xFFE14D), false),
    TextStyle("paytone", WHITE, argb(0xFF4D5E), 0.16f),
    TextStyle("bevietnam", WHITE, BLACK, 0f, 0xCC000000.toInt(), false),
    TextStyle("bangers", argb(0xFF8A34), WHITE, 0.14f),
    TextStyle("lobster", argb(0xFF6FB5), WHITE, 0.1f),
    TextStyle("sigmar", argb(0x2FE0C8), BLACK, 0.14f),
    TextStyle("playfair", WHITE, BLACK, 0f, italic = true),
    TextStyle("oswald", WHITE, BLACK, 0f, argb(0xFF4D5E), false),
    TextStyle("pacifico", argb(0xB57CFF), WHITE, 0.1f),
    TextStyle("baloo", argb(0x5BE37D), BLACK, 0.14f),
    TextStyle("tiltneon", effect = TextFx.NEON_PINK),
    TextStyle("comfortaa", effect = TextFx.NEON_BLUE),
    TextStyle("paytone", effect = TextFx.SUNSET),
    TextStyle("sigmar", effect = TextFx.OCEAN),
    TextStyle("coiny", effect = TextFx.CANDY),
    TextStyle("playfair", effect = TextFx.GOLD, bold = true),
    TextStyle("bungee", effect = TextFx.RAINBOW),
    TextStyle("protestriot", effect = TextFx.FIRE),
    TextStyle("rowdies", effect = TextFx.ICE),
    TextStyle("bangers", effect = TextFx.COMIC),
    TextStyle("anton", effect = TextFx.DEEP_RED),
    TextStyle("rowdies", effect = TextFx.DEEP_BLUE),
    TextStyle("calistoga", effect = TextFx.RETRO),
    TextStyle("bevietnam", effect = TextFx.GLITCH, bold = true),
    TextStyle("itim", effect = TextFx.STICKER),
    TextStyle("fuzzybubbles", effect = TextFx.DOUBLE),
    TextStyle("montserrat", WHITE, effect = TextFx.HOLLOW, bold = true),
    TextStyle("greatvibes", effect = TextFx.SOFT),
    TextStyle("patrick", BLACK, strokeWidth = 0f, shadow = false, bubble = Bubble.SPEECH),
    TextStyle("mali", BLACK, strokeWidth = 0f, shadow = false, bubble = Bubble.CLOUD),
    TextStyle("bangers", BLACK, strokeWidth = 0f, shadow = false, bubble = Bubble.BURST, bubbleColor = argb(0xFFE14D)),
    TextStyle("mitr", WHITE, strokeWidth = 0f, shadow = false, bubble = Bubble.RIBBON, bubbleColor = argb(0xE0384B)),
    TextStyle("sriracha", BLACK, strokeWidth = 0f, shadow = false, bubble = Bubble.STICKY, bubbleColor = argb(0xFFF08A)),
    TextStyle("dancing", WHITE, strokeWidth = 0f, shadow = false, bubble = Bubble.HEART, bubbleColor = argb(0xFF4D7D), bold = true),
)

private val BUBBLE_COLORS = intArrayOf(WHITE, BLACK, argb(0xFFE14D), argb(0xFF8A34), argb(0xFF4D5E), argb(0xFF6FB5), argb(0x8B5CF6), argb(0x3B82F6), argb(0x2FE0C8), argb(0x5BE37D))

/** Choosing a bubble also keeps the words readable on it. */
private fun withBubble(s: TextStyle, bubble: Bubble): TextStyle {
    val solid = bubble != Bubble.NONE && bubble != Bubble.FRAME && bubble != Bubble.CORNERS
    return when {
        bubble == Bubble.MARKER -> s.copy(bubble = bubble, bubbleColor = if (s.bubbleColor == WHITE) argb(0xFFE14D) else s.bubbleColor, color = BLACK, strokeWidth = 0f, shadow = false, effect = TextFx.NONE, box = 0)
        solid && s.color == s.bubbleColor -> s.copy(bubble = bubble, color = if (s.bubbleColor == BLACK) WHITE else BLACK, strokeWidth = 0f, shadow = false, effect = TextFx.NONE, box = 0)
        solid -> s.copy(bubble = bubble, box = 0)
        // Without a bubble, black letters with nothing around them would get lost on a dark picture.
        s.bubble != Bubble.NONE && s.color == BLACK && s.strokeWidth == 0f -> s.copy(bubble = bubble, color = WHITE, strokeWidth = 0.12f, shadow = true)
        else -> s.copy(bubble = bubble)
    }
}

private val TILE = RoundedCornerShape(8.dp)

/** A grid of small pictures of styles. */
@Composable
private fun StyleGrid(styles: List<TextStyle>, selected: (TextStyle) -> Boolean, onPick: (TextStyle) -> Unit) {
    val context = LocalContext.current
    LazyVerticalGrid(
        GridCells.Adaptive(68.dp), Modifier.fillMaxSize().padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        items(styles.size) { i ->
            val style = styles[i]
            val picture = remember(style) { TextArt.render(context, "Aa", style, 52f, 400).asImageBitmap() }
            Box(
                Modifier.height(52.dp).clip(TILE).background(if (selected(style)) Mint.copy(alpha = 0.3f) else Raised).clickable { onPick(style) }.padding(4.dp).testTag("look-$i"),
                contentAlignment = Alignment.Center,
            ) {
                Image(picture, null, Modifier.fillMaxSize(), contentScale = ContentScale.Fit)
            }
        }
    }
}

@Composable
private fun FontGrid(selected: String, onPick: (String) -> Unit) {
    val context = LocalContext.current
    LazyVerticalGrid(
        GridCells.Adaptive(104.dp), Modifier.fillMaxSize().padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        items(FONTS, key = { it.first }) { (id, title) ->
            val family = remember(id) { FontFamily(TextArt.face(context, id)) }
            Box(
                Modifier.height(40.dp).clip(TILE).background(if (selected == id) Mint.copy(alpha = 0.22f) else Raised).clickable { onPick(id) }.padding(horizontal = 6.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(title, color = if (selected == id) Mint else Color.White, fontSize = 15.sp, fontFamily = family, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

/** A grid of named choices. */
@Composable
private fun <T> NameGrid(items: List<T>, label: (T) -> String, selected: T, onPick: (T) -> Unit, modifier: Modifier = Modifier) {
    LazyVerticalGrid(
        GridCells.Adaptive(92.dp), modifier.padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        items(items.size) { i ->
            val item = items[i]
            Box(
                Modifier.height(38.dp).clip(TILE).background(if (selected == item) Mint.copy(alpha = 0.22f) else Raised).clickable { onPick(item) }.padding(horizontal = 4.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(label(item), color = if (selected == item) Mint else Color.White, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

/** Colours, outline, background, bold and friends, alignment and spacing. */
@Composable
private fun ColumnStyle(style: TextStyle, set: ((TextStyle) -> TextStyle) -> Unit, live: ((TextStyle) -> TextStyle) -> Unit, done: () -> Unit) {
    Colors(tr("Chữ", "Fill"), TEXT_COLORS, style.color) { c -> set { it.copy(color = c, effect = if (it.effect == TextFx.HOLLOW) it.effect else TextFx.NONE) } }
    Colors(tr("Viền", "Outline"), intArrayOf(0) + TEXT_COLORS, if (style.strokeWidth == 0f) 0 else style.stroke) { c ->
        set { if (c == 0) it.copy(strokeWidth = 0f, effect = TextFx.NONE) else it.copy(stroke = c, strokeWidth = if (it.strokeWidth == 0f) 0.12f else it.strokeWidth, effect = TextFx.NONE) }
    }
    Colors(tr("Nền", "Box"), BOX_COLORS, style.box) { c -> set { it.copy(box = c, bubble = if (c != 0) Bubble.NONE else it.bubble) } }
    ChipRow {
        Chip("B", style.bold) { set { it.copy(bold = !it.bold) } }
        Chip("I", style.italic) { set { it.copy(italic = !it.italic) } }
        Chip("U", style.underline) { set { it.copy(underline = !it.underline) } }
        Chip(tr("Trái", "Left"), style.align == 0) { set { it.copy(align = 0) } }
        Chip(tr("Giữa", "Centre"), style.align == 1) { set { it.copy(align = 1) } }
        Chip(tr("Phải", "Right"), style.align == 2) { set { it.copy(align = 2) } }
        Chip(tr("Bóng chữ", "Shadow"), style.shadow) { set { it.copy(shadow = !it.shadow) } }
    }
    SliderRow(tr("Viền chữ", "Outline"), style.strokeWidth, 0f..0.3f, onChange = { v -> live { it.copy(strokeWidth = v) } }, onDone = done)
    SliderRow(tr("Giãn chữ", "Letter space"), style.spacing, -0.05f..0.5f, onChange = { v -> live { it.copy(spacing = v) } }, onDone = done)
    SliderRow(tr("Giãn dòng", "Line space"), style.leading, 0.7f..2f, onChange = { v -> live { it.copy(leading = v) } }, onDone = done, format = { "%.1f".format(java.util.Locale.ROOT, it) })
}

@Composable
private fun EffectGrid(style: TextStyle, set: ((TextStyle) -> TextStyle) -> Unit) {
    val samples = TextFx.entries.map { fx -> TextStyle("paytone", effect = fx, strokeWidth = if (fx == TextFx.NONE) 0.12f else 0f) }
    StyleGrid(samples, { it.effect == style.effect }) { picked ->
        set {
            if (picked.effect == TextFx.NONE) it.copy(effect = TextFx.NONE)
            // An effect brings its own colours; a filled bubble behind dark letters stays.
            else it.copy(effect = picked.effect, color = WHITE, box = 0)
        }
    }
}

@Composable
private fun BubbleGrid(style: TextStyle, set: ((TextStyle) -> TextStyle) -> Unit) {
    Column {
        Colors(tr("Màu nền", "Colour"), BUBBLE_COLORS, style.bubbleColor) { c ->
            set { withBubble(it.copy(bubbleColor = c, bubble = if (it.bubble == Bubble.NONE) Bubble.ROUND else it.bubble), if (it.bubble == Bubble.NONE) Bubble.ROUND else it.bubble) }
        }
        val samples = Bubble.entries.map { b ->
            val colored = TextStyle("bevietnam", strokeWidth = 0f, shadow = false, bubbleColor = style.bubbleColor)
            if (b == Bubble.NONE) colored else withBubble(colored, b)
        }
        StyleGrid(samples, { it.bubble == style.bubble }) { picked -> set { withBubble(it, picked.bubble) } }
    }
}

/** Way in, way out and what repeats; [watch] plays the part that shows the choice (0 in, 1 out, 2 repeat). */
@Composable
private fun MotionChoices(
    anim: Anim, animOut: Anim, loop: Loop, typing: Boolean, inMs: Long, outMs: Long,
    onIn: (Anim) -> Unit, onOut: (Anim) -> Unit, onLoop: (Loop) -> Unit, watch: (Int) -> Unit,
    time: (@Composable (Boolean) -> Unit)? = null,
) {
    var part by remember { mutableIntStateOf(0) }
    Column {
        ChipRow {
            Chip(tr("Vào", "In") + if (anim != Anim.NONE) " •" else "", part == 0) { part = 0 }
            Chip(tr("Ra", "Out") + if (animOut != Anim.NONE) " •" else "", part == 1) { part = 1 }
            Chip(tr("Vòng lặp", "Loop") + if (loop != Loop.NONE) " •" else "", part == 2) { part = 2 }
        }
        val ways = Anim.entries.filter { typing || it != Anim.TYPE }
        if (part < 2 && time != null && (if (part == 0) anim else animOut) != Anim.NONE) time(part == 1)
        when (part) {
            0 -> NameGrid(ways, { tr(it.vi, it.en) }, anim, { onIn(it); if (it != Anim.NONE) watch(0) }, Modifier.fillMaxSize())
            1 -> NameGrid(ways, { tr(it.vi, it.en) }, animOut, { onOut(it); if (it != Anim.NONE) watch(1) }, Modifier.fillMaxSize())
            else -> NameGrid(Loop.entries, { tr(it.vi, it.en) }, loop, { onLoop(it); if (it != Loop.NONE) watch(2) }, Modifier.fillMaxSize())
        }
    }
}

/** The animations of a title, sticker, picture or overlay video. */
@Composable
fun LayerMotion(vm: EditorViewModel, layer: Layer, modifier: Modifier = Modifier) {
    Box(modifier) {
        MotionChoices(
            layer.anim, layer.animOut, layer.loop, layer.kind == LayerKind.TEXT, layer.animMs, layer.animOutMs,
            { a -> vm.setLayer { it.copy(anim = a) } }, { a -> vm.setLayer { it.copy(animOut = a) } }, { l -> vm.setLayer { it.copy(loop = l) } },
            watch = { part ->
                val length = minOf(layer.durationMs, 2000L)
                if (part == 1) vm.playRange(layer.endMs - length, layer.endMs) else vm.playRange(layer.startMs, layer.startMs + length)
            },
        ) { out ->
            SliderRow(
                tr("Thời gian", "Time"), (if (out) layer.animOutMs else layer.animMs) / 1000f, 0.1f..2f,
                onChange = { v ->
                    val ms = (v * 100).roundToInt() * 10L
                    vm.liveLayer { if (out) it.copy(animOutMs = ms) else it.copy(animMs = ms) }
                },
                onDone = vm::commit,
                format = { "%.1fs".format(java.util.Locale.ROOT, it) },
            )
        }
    }
}

private val TEXT_PANEL = 214.dp

@Composable
fun TextPanel(vm: EditorViewModel, actions: PanelActions) {
    val layer = vm.layer ?: return run {
        PanelHeader(tr("Chữ", "Text"), actions.close)
        Text(tr("Chọn một dòng chữ trên khung xem hoặc dòng thời gian.", "Select a title on the preview or the timeline."), color = Muted, fontSize = 13.sp, modifier = Modifier.padding(16.dp))
    }
    var tab by remember { mutableIntStateOf(0) }
    val words = layer.kind == LayerKind.TEXT
    PanelHeader(if (words) tr("Chữ", "Text") else tr("Lớp phủ", "Overlay"), actions.close)
    fun style(change: (TextStyle) -> TextStyle) = vm.setLayer { it.copy(style = change(it.style)) }
    fun live(change: (TextStyle) -> TextStyle) = vm.liveLayer { it.copy(style = change(it.style)) }
    val tabs = if (words) listOf("looks", "font", "style", "effect", "bubble", "motion", "place") else listOf("motion", "place")
    val names = mapOf(
        "looks" to tr("Mẫu", "Templates"), "font" to tr("Phông chữ", "Font"), "style" to tr("Phong cách", "Style"), "effect" to tr("Hiệu ứng", "Effects"),
        "bubble" to tr("Bong bóng", "Bubble"), "motion" to tr("Hiệu ứng động", "Animation"), "place" to tr("Cỡ và chỗ", "Size"),
    )
    if (words) InputField(layer.text, tr("Nhập chữ", "Type here"), { text -> vm.liveLayer { it.copy(text = text) } })
    ChipRow { tabs.forEachIndexed { i, t -> Chip(names.getValue(t), tab == i) { tab = i } } }
    Box(Modifier.fillMaxWidth().height(if (words) TEXT_PANEL else 190.dp)) {
        when (tabs.getOrElse(tab) { tabs[0] }) {
            "looks" -> StyleGrid(LOOKS, { it == layer.style }) { picked -> style { picked } }
            "font" -> FontGrid(layer.style.font) { id -> style { it.copy(font = id) } }
            "style" -> Column(Modifier.verticalScroll(rememberScrollState())) { ColumnStyle(layer.style, ::style, ::live, vm::commit) }
            "effect" -> EffectGrid(layer.style, ::style)
            "bubble" -> BubbleGrid(layer.style, ::style)
            "motion" -> LayerMotion(vm, layer)
            else -> Column(Modifier.verticalScroll(rememberScrollState())) {
                val now = layer.at(vm.positionMs)
                SliderRow(tr("Cỡ", "Size"), now.scale, 0.2f..4f, onChange = { v -> vm.liveLayerPose { it.copy(scale = v) } }, onDone = vm::commit)
                SliderRow(tr("Ngang", "Sideways"), now.x, 0f..1f, onChange = { v -> vm.liveLayerPose { it.copy(x = v) } }, onDone = vm::commit)
                SliderRow(tr("Dọc", "Up and down"), now.y, 0f..1f, onChange = { v -> vm.liveLayerPose { it.copy(y = v) } }, onDone = vm::commit)
                SliderRow(tr("Xoay", "Rotate"), now.rotation, -180f..180f, onChange = { v -> vm.liveLayerPose { it.copy(rotation = v) } }, onDone = vm::commit, format = { "${it.roundToInt()}°" })
                SliderRow(tr("Độ đậm", "Opacity"), layer.alpha, 0.05f..1f, onChange = { v -> vm.liveLayer { it.copy(alpha = v) } }, onDone = vm::commit)
                SliderRow(
                    tr("Thời lượng", "Length"), layer.durationMs / 1000f, 0.5f..30f,
                    onChange = { v -> vm.liveLayer { it.copy(durationMs = (v * 1000).toLong()) } }, onDone = vm::commit,
                    format = { "%.1fs".format(java.util.Locale.ROOT, it) },
                )
            }
        }
    }
}

/** The same tools for all the caption lines at once. */
@Composable
fun CaptionStylePanel(vm: EditorViewModel, actions: PanelActions) {
    val cs = vm.project.captionStyle
    var tab by remember { mutableIntStateOf(0) }
    PanelHeader(tr("Kiểu phụ đề", "Caption style"), { actions.open(Tool.CAPTIONS) })
    fun set(change: (CaptionStyle) -> CaptionStyle) = vm.edit { it.copy(captionStyle = change(it.captionStyle)) }
    fun live(change: (CaptionStyle) -> CaptionStyle) = vm.live { it.copy(captionStyle = change(it.captionStyle)) }
    fun style(change: (TextStyle) -> TextStyle) = set { it.copy(style = change(it.style)) }
    fun liveStyle(change: (TextStyle) -> TextStyle) = live { it.copy(style = change(it.style)) }
    val names = listOf(
        tr("Mẫu", "Templates"), tr("Phông chữ", "Font"), tr("Phong cách", "Style"), tr("Hiệu ứng", "Effects"),
        tr("Bong bóng", "Bubble"), tr("Hiệu ứng động", "Animation"), tr("Vị trí và cỡ", "Position"),
    )
    ChipRow { names.forEachIndexed { i, t -> Chip(t, tab == i) { tab = i } } }
    Box(Modifier.fillMaxWidth().height(TEXT_PANEL)) {
        when (tab) {
            0 -> StyleGrid(LOOKS, { it == cs.style }) { picked -> style { picked } }
            1 -> FontGrid(cs.style.font) { id -> style { it.copy(font = id) } }
            2 -> Column(Modifier.verticalScroll(rememberScrollState())) {
                ChipRow { Chip(tr("Tô màu từ đang nói", "Karaoke highlight"), cs.karaoke) { set { it.copy(karaoke = !it.karaoke) } } }
                Colors(tr("Từ đang nói", "Spoken"), TEXT_COLORS, cs.highlight) { c -> set { it.copy(highlight = c, karaoke = true) } }
                ColumnStyle(cs.style, ::style, ::liveStyle, vm::commit)
            }
            3 -> EffectGrid(cs.style, ::style)
            4 -> BubbleGrid(cs.style, ::style)
            5 -> MotionChoices(
                cs.anim, cs.animOut, cs.loop, true, ANIM_MS, ANIM_MS,
                { a -> set { it.copy(anim = a) } }, { a -> set { it.copy(animOut = a) } }, { l -> set { it.copy(loop = l) } },
                watch = { _ ->
                    val lines = vm.project.timedCaptions()
                    (lines.firstOrNull { vm.positionMs >= it.startMs && vm.positionMs < it.endMs } ?: lines.firstOrNull())?.let { vm.playRange(it.startMs, it.endMs) }
                },
            )
            else -> Column(Modifier.verticalScroll(rememberScrollState())) {
                SliderRow(tr("Cỡ chữ", "Size"), cs.size, 0.6f..2.2f, onChange = { v -> live { it.copy(size = v) } }, onDone = vm::commit)
                SliderRow(tr("Cao / thấp", "Height"), cs.y, 0.08f..0.94f, onChange = { v -> live { it.copy(y = v) } }, onDone = vm::commit)
                SliderRow(tr("Trái / phải", "Sideways"), cs.x, 0.05f..0.95f, onChange = { v -> live { it.copy(x = v) } }, onDone = vm::commit)
            }
        }
    }
}
