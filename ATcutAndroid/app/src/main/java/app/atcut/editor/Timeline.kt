package app.atcut.editor

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.DragInteraction
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.roundToLong

private val TRACK = 54.dp
private val LANE = 28.dp
private const val BASE_DP_PER_SECOND = 56f

/** What a timeline bar can ask for. */
private class BarActions(val move: (Long) -> Unit, val resizeStart: (Long) -> Unit, val resizeEnd: (Long) -> Unit, val done: () -> Unit)

@Composable
fun Timeline(vm: EditorViewModel, modifier: Modifier, onAdd: () -> Unit, onTransition: (Long) -> Unit, onCaption: (TimedCap) -> Unit) {
    val project = vm.project
    val density = LocalDensity.current
    var zoom by remember { mutableFloatStateOf(1f) }
    val total = project.durationMs
    // Pixels per millisecond.
    val base = with(density) { BASE_DP_PER_SECOND.dp.toPx() } / 1000f
    val scale = timelineScale(base, zoom, max(total, project.layers.maxOfOrNull { it.endMs } ?: 0))
    val scroll = rememberScrollState()
    var userScrolling by remember { mutableStateOf(false) }

    LaunchedEffect(scroll) {
        scroll.interactionSource.interactions.collect {
            if (it is DragInteraction.Start) {
                userScrolling = true
                vm.pause()
            }
        }
    }
    LaunchedEffect(scroll) { snapshotFlow { scroll.isScrollInProgress }.collect { if (!it) userScrolling = false } }
    LaunchedEffect(scroll, scale) { snapshotFlow { scroll.value }.collect { if (userScrolling) vm.seek((it / scale).roundToLong()) } }
    LaunchedEffect(scroll, scale, total) {
        withFrameNanos { }
        snapshotFlow { vm.positionMs }.collect { ms ->
            val target = (ms * scale).roundToInt()
            if (!userScrolling && abs(scroll.value - target) > 1) scroll.scrollTo(target)
        }
    }

    BoxWithConstraints(
        modifier.background(Bg).pointerInput(Unit) {
            // Two fingers zoom; handled before the children so scrolling does not fight it.
            awaitEachGesture {
                awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
                while (true) {
                    val event = awaitPointerEvent(PointerEventPass.Initial)
                    if (event.changes.none { it.pressed }) break
                    if (event.changes.count { it.pressed } > 1) {
                        val change = event.calculateZoom()
                        if (change != 1f) zoom = (zoom * change).coerceIn(0.08f, 6f)
                        event.changes.forEach { it.consume() }
                    }
                }
            }
        },
    ) {
        val viewport = constraints.maxWidth
        val half = with(density) { (viewport / 2).toDp() }
        // Which part is on screen, in big steps so scrolling does not recompose all the time.
        val window by remember(scale, viewport) {
            derivedStateOf {
                val step = 240
                val left = (scroll.value - viewport / 2) / step * step
                (left - step) to (left + viewport + step * 2)
            }
        }
        fun width(ms: Long): Dp = with(density) { (ms * scale).toDp() }

        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            Box(Modifier.horizontalScroll(scroll)) {
                Column(Modifier.padding(horizontal = half).width(width(total) + 56.dp)) {
                    Ruler(total, scale, window)
                    Row(Modifier.height(TRACK), verticalAlignment = Alignment.CenterVertically) {
                        var start = 0L
                        project.clips.forEachIndexed { index, clip ->
                            ClipBlock(vm, clip, index, start, scale, window, onTransition)
                            start += clip.durationMs
                        }
                        Box(
                            Modifier.padding(start = 8.dp).size(44.dp).clip(RoundedCornerShape(10.dp)).background(Color.White).clickable(onClick = onAdd),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(painterResource(R.drawable.ic_add), label("Thêm", "Add"), tint = Color.Black, modifier = Modifier.size(24.dp))
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    layerLanes(project.layers).forEach { lane ->
                        Box(Modifier.height(LANE + 4.dp)) {
                            lane.forEach { layer ->
                                val color = when (layer.kind) {
                                    LayerKind.TEXT -> Color(0xFFB4572F)
                                    LayerKind.STICKER -> Color(0xFF8A5BC9)
                                    LayerKind.IMAGE -> Color(0xFF2F7D4F)
                                    LayerKind.BLUR -> Color(0xFF5A6270)
                                }
                                Bar(
                                    vm, layer.id, layer.startMs, layer.durationMs, scale,
                                    when {
                                        layer.kind == LayerKind.BLUR -> label("Che mờ", "Hidden")
                                        layer.kind == LayerKind.IMAGE && Library.isSticker(layer.uri) -> label("Nhãn dán", "Sticker")
                                        layer.kind == LayerKind.IMAGE -> label("Ảnh", "Image")
                                        else -> layer.text
                                    } + if (layer.keys.isNotEmpty()) "  ◆" else "", color,
                                    BarActions(
                                        move = { d -> vm.live { p -> p.updateLayer(layer.id) { it.copy(startMs = (it.startMs + d).coerceAtLeast(0)) } } },
                                        resizeStart = { d ->
                                            vm.live { p ->
                                                p.updateLayer(layer.id) {
                                                    val shift = d.coerceIn(-it.startMs, it.durationMs - 200)
                                                    it.copy(startMs = it.startMs + shift, durationMs = it.durationMs - shift)
                                                }
                                            }
                                        },
                                        resizeEnd = { d -> vm.live { p -> p.updateLayer(layer.id) { it.copy(durationMs = (it.durationMs + d).coerceAtLeast(200)) } } },
                                        done = vm::commit,
                                    ),
                                )
                            }
                        }
                    }
                    CaptionLane(vm, scale, window, onCaption)
                    soundRows(project.sounds.filterNot { it.loop }).forEach { lane ->
                        Box(Modifier.height(LANE + 4.dp)) {
                            lane.forEach { s ->
                                Bar(
                                    vm, s.id, s.startMs, s.durationMs, scale, s.name, Color(0xFF1F6F7A),
                                    BarActions(
                                        move = { d -> vm.live { p -> p.updateSound(s.id) { it.copy(startMs = (it.startMs + d).coerceAtLeast(0)) } } },
                                        resizeStart = { d ->
                                            vm.live { p ->
                                                p.updateSound(s.id) {
                                                    val src = (d * it.speed.toDouble()).roundToLong().coerceIn(-it.inMs, it.outMs - it.inMs - 200)
                                                    it.copy(inMs = it.inMs + src, startMs = (it.startMs + (src / it.speed.toDouble()).roundToLong()).coerceAtLeast(0))
                                                }
                                            }
                                        },
                                        resizeEnd = { d ->
                                            vm.live { p -> p.updateSound(s.id) { it.copy(outMs = (it.outMs + (d * it.speed.toDouble()).roundToLong()).coerceIn(it.inMs + 200, it.sourceMs)) } }
                                        },
                                        done = vm::commit,
                                    ),
                                )
                            }
                        }
                    }
                    project.sounds.filter { it.loop }.forEach { music ->
                        Box(
                            Modifier.padding(top = 2.dp).width(width(total)).height(LANE).clip(RoundedCornerShape(6.dp)).background(Color(0xFF2C4A8C))
                                .border(2.dp, if (vm.selectedId == music.id) Color.White else Color.Transparent, RoundedCornerShape(6.dp))
                                .clickable { vm.selectedId = music.id },
                            contentAlignment = Alignment.CenterStart,
                        ) {
                            Text("♫  " + music.name, color = Color.White, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(horizontal = 8.dp))
                        }
                    }
                    Spacer(Modifier.height(24.dp))
                }
            }
        }
        // The playhead stays in the middle; the timeline moves under it.
        Box(Modifier.align(Alignment.TopCenter).fillMaxHeight().width(2.dp).background(Color.White))
    }
}

/** Lanes where titles and stickers that overlap in time sit one above the other. */
private fun layerLanes(layers: List<Layer>): List<List<Layer>> {
    val lanes = mutableListOf<MutableList<Layer>>()
    for (l in layers.sortedBy { it.startMs }) {
        val lane = lanes.firstOrNull { it.last().endMs <= l.startMs }
        if (lane != null) lane += l else lanes += mutableListOf(l)
    }
    return lanes
}

@Composable
private fun Ruler(total: Long, scale: Float, window: Pair<Int, Int>) {
    val density = LocalDensity.current
    // A label about every 70 dp.
    val wanted = with(density) { 70.dp.toPx() } / scale
    val step = longArrayOf(500, 1000, 2000, 5000, 10_000, 15_000, 30_000, 60_000, 120_000, 300_000, 600_000, 1_800_000).firstOrNull { it >= wanted } ?: 3_600_000L
    Box(Modifier.height(18.dp)) {
        val first = max(0L, (window.first / scale).toLong() / step)
        val last = min(total / step, (window.second / scale).toLong() / step)
        for (i in first..last) {
            val ms = i * step
            val s = ms / 1000
            val text = if (ms % 1000 == 0L) "%02d:%02d".format(java.util.Locale.ROOT, s / 60, s % 60) else "%.1fs".format(java.util.Locale.ROOT, ms / 1000f)
            Text(text, color = Muted, fontSize = 9.sp, modifier = Modifier.offset(x = with(density) { (ms * scale).toDp() }))
        }
    }
}

@Composable
internal fun Thumb(uri: String, ms: Long, image: Boolean, modifier: Modifier) {
    val context = LocalContext.current
    val bitmap by produceState(Thumbs.cached(uri, ms), uri, ms) { value = Thumbs.load(context, uri, ms, image) }
    val picture = bitmap
    if (picture != null) Image(picture, null, modifier, contentScale = ContentScale.Crop) else Box(modifier.background(Raised))
}

@Composable
private fun ClipBlock(vm: EditorViewModel, clip: Clip, index: Int, startMs: Long, scale: Float, window: Pair<Int, Int>, onTransition: (Long) -> Unit) {
    val density = LocalDensity.current
    val widthPx = clip.durationMs * scale
    val width = with(density) { widthPx.toDp() }
    val selected = vm.selectedId == clip.id
    val tile = with(density) { TRACK.toPx() }
    val leftPx = startMs * scale
    Box(Modifier.width(width).height(TRACK)) {
        Box(
            Modifier.fillMaxSize().padding(horizontal = 0.75.dp).clip(RoundedCornerShape(5.dp)).background(Raised)
                .pointerInput(clip.id) { detectTapGestures { vm.selectedId = if (vm.selectedId == clip.id) null else clip.id } },
        ) {
            val from = max(0, ((window.first - leftPx) / tile).toInt())
            val to = min(((widthPx - 1) / tile).toInt(), ((window.second - leftPx) / tile).toInt())
            for (i in from..to) {
                val inClip = (i * tile / scale).toLong()
                val source = if (clip.image) 0L else (clip.startMs + (inClip * clip.speed.toDouble()).toLong()) / 1000 * 1000
                Thumb(clip.uri, source, clip.image, Modifier.offset(x = with(density) { (i * tile).toDp() }).size(TRACK))
            }
            val tags = buildList {
                if (clip.speed != 1f) add("%.2gx".format(java.util.Locale.ROOT, clip.speed))
                if (clip.volume == 0f) add("🔇")
                if (clip.fx != Fx.NONE) add("✦")
                if (clip.placed || !clip.crop.none) add("⛶")
            }.joinToString(" ")
            if (tags.isNotEmpty()) {
                Text(tags, color = Color.White, fontSize = 9.sp, modifier = Modifier.padding(3.dp).clip(RoundedCornerShape(3.dp)).background(Color(0x99000000)).padding(horizontal = 4.dp))
            }
        }
        if (selected) {
            Box(Modifier.fillMaxSize().border(2.dp, Color.White, RoundedCornerShape(5.dp)))
            val current by rememberUpdatedState(clip)
            Handle(Modifier.align(Alignment.CenterStart), "‹") { dx, done ->
                if (done) vm.commit() else {
                    val c = current
                    val delta = (dx / scale * c.speed).roundToLong()
                    vm.live { p -> if (c.image) p.trim(c.id, 0, (c.endMs - delta).coerceAtLeast(300)) else p.trim(c.id, c.startMs + delta, c.endMs) }
                }
            }
            Handle(Modifier.align(Alignment.CenterEnd), "›") { dx, done ->
                if (done) vm.commit() else {
                    val c = current
                    val delta = (dx / scale * c.speed).roundToLong()
                    vm.live { p -> p.trim(c.id, c.startMs, c.endMs + delta) }
                }
            }
        }
        if (index > 0) {
            Box(
                Modifier.align(Alignment.CenterStart).offset(x = (-11).dp).size(22.dp).clip(RoundedCornerShape(5.dp))
                    .background(if (clip.transition == Transition.NONE) Color.White else Mint).clickable { onTransition(clip.id) },
                contentAlignment = Alignment.Center,
            ) {
                Icon(painterResource(R.drawable.ic_transition), label("Chuyển cảnh", "Transition"), tint = Color.Black, modifier = Modifier.size(14.dp))
            }
        }
    }
}

/** A white grip at an end of the selected clip. [onDrag] gets pixels, then done=true. */
@Composable
private fun Handle(modifier: Modifier, glyph: String, onDrag: (Float, Boolean) -> Unit) {
    val drag by rememberUpdatedState(onDrag)
    Box(
        modifier.width(16.dp).fillMaxHeight().background(Color.White, RoundedCornerShape(4.dp)).pointerInput(Unit) {
            var pending = 0f
            detectHorizontalDragGestures(
                onDragStart = { pending = 0f },
                onDragEnd = { drag(0f, true) },
                onDragCancel = { drag(0f, true) },
            ) { change, amount ->
                change.consume()
                pending += amount
                if (abs(pending) >= 3f) {
                    drag(pending, false)
                    pending = 0f
                }
            }
        },
        contentAlignment = Alignment.Center,
    ) {
        Text(glyph, color = Color.Black, fontSize = 16.sp)
    }
}

/** A title, sticker or sound: tap to select; once selected, drag the middle to move it and the ends to resize. */
@Composable
private fun Bar(vm: EditorViewModel, id: Long, startMs: Long, durationMs: Long, scale: Float, text: String, color: Color, actions: BarActions) {
    val density = LocalDensity.current
    val selected = vm.selectedId == id
    val act by rememberUpdatedState(actions)
    Box(
        Modifier.offset(x = with(density) { (startMs * scale).toDp() }).width(with(density) { (durationMs * scale).toDp() }.coerceAtLeast(14.dp)).height(LANE)
            .clip(RoundedCornerShape(6.dp)).background(color)
            .border(2.dp, if (selected) Color.White else Color.Transparent, RoundedCornerShape(6.dp))
            .pointerInput(id) { detectTapGestures { vm.selectedId = if (vm.selectedId == id) null else id } }
            .pointerInput(id, selected, scale) {
                if (!selected) return@pointerInput
                var mode = 0
                var rest = 0f
                detectDragGestures(
                    onDragStart = { at ->
                        val edge = min(18.dp.toPx(), size.width / 3f)
                        mode = if (at.x < edge) 1 else if (at.x > size.width - edge) 2 else 0
                        rest = 0f
                    },
                    onDragEnd = { act.done() },
                    onDragCancel = { act.done() },
                ) { change, amount ->
                    change.consume()
                    rest += amount.x
                    val ms = (rest / scale).toLong()
                    if (ms != 0L) {
                        rest -= ms * scale
                        when (mode) {
                            1 -> act.resizeStart(ms)
                            2 -> act.resizeEnd(ms)
                            else -> act.move(ms)
                        }
                    }
                }
            },
        contentAlignment = Alignment.CenterStart,
    ) {
        Text(text, color = Color.White, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(horizontal = 9.dp))
        if (selected) {
            Box(Modifier.align(Alignment.CenterStart).width(5.dp).height(LANE).background(Color.White))
            Box(Modifier.align(Alignment.CenterEnd).width(5.dp).height(LANE).background(Color.White))
        }
    }
}

@Composable
private fun CaptionLane(vm: EditorViewModel, scale: Float, window: Pair<Int, Int>, onCaption: (TimedCap) -> Unit) {
    val density = LocalDensity.current
    val lines = remember(vm.project.clips) { vm.project.timedCaptions() }
    if (lines.isEmpty()) return
    Box(Modifier.height(LANE + 4.dp)) {
        lines.filter { it.endMs * scale >= window.first && it.startMs * scale <= window.second }.forEach { cap ->
            Box(
                Modifier.offset(x = with(density) { (cap.startMs * scale).toDp() }).width(with(density) { ((cap.endMs - cap.startMs) * scale).toDp() }.coerceAtLeast(6.dp))
                    .height(LANE).padding(end = 1.dp).clip(RoundedCornerShape(5.dp)).background(Color(0xFF8C6A1E)).clickable { onCaption(cap) },
                contentAlignment = Alignment.CenterStart,
            ) {
                Text(cap.text, color = Color.White, fontSize = 10.sp, maxLines = 1, modifier = Modifier.padding(horizontal = 5.dp))
            }
        }
    }
}
