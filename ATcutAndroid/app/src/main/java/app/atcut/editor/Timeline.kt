package app.atcut.editor

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.Image
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.DragInteraction
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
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
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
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
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.AwaitPointerEventScope
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerId
import androidx.compose.ui.input.pointer.PointerInputChange
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInWindow
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.roundToLong

private val TRACK = 54.dp
private val LANE = 30.dp
/** How far a grip reaches outside the picked item: wide enough for a thumb. */
private val GRIP = 22.dp
private const val BASE_DP_PER_SECOND = 56f

/** One finger dragging one item. Everything is worked out from where things stood when it went down. */
private class Drag(
    val base: Project,
    val id: Long,
    /** -1 pulls the start, 1 the end, 0 moves the whole item. */
    val edge: Int,
    val span: Span,
    val scale: Float,
    val scrollStart: Int,
    val points: List<Long>,
    /** The place of a main track clip among the clips; -1 for everything else. */
    val index: Int,
    /** Where inside the item the finger went down, in pixels. */
    val grab: Float,
) {
    var finger by mutableFloatStateOf(0f)
    /** How far the finger has gone down, and how many places a title has moved in front of others because of it. */
    var fingerY = 0f
    var rows by mutableIntStateOf(0)
    val layer: Boolean = base.layers.any { it.id == id }
    var scrolled by mutableFloatStateOf(0f)
    var place by mutableIntStateOf(index)
    /** -1 or 1 while the finger waits at an edge of the screen. */
    var push by mutableIntStateOf(0)
    var stuck = false

    /** A main track clip being carried to another place: the track turns into a row of small squares. */
    val reordering: Boolean get() = index >= 0 && edge == 0
}

/** What the fingers are doing on the timeline. */
private class Hand(private val vm: EditorViewModel, private val scroll: ScrollState) {
    var scale = 1f
    var tile = 1f
    var stickPx = 0f
    var edgePx = 0f
    var rowPx = 1f
    var left = 0f
    var right = 0f
    var haptic: () -> Unit = {}
    var drag by mutableStateOf<Drag?>(null)
        private set

    fun pick(id: Long) {
        vm.selectedId = id
        haptic()
    }

    fun begin(id: Long, edge: Int, grab: Float): Boolean {
        if (drag != null) return false
        vm.hold()
        val base = vm.project
        val span = base.span(id)
        if (span == null) {
            vm.commit()
            return false
        }
        val index = base.clips.indexOfFirst { it.id == id }
        val playhead = vm.positionMs
        // The start of a clip stays where it is while it is trimmed, so only the playhead means something there.
        val points = if (index >= 0 && edge < 0) listOf(playhead) else base.snapPoints(id) + playhead
        drag = Drag(base, id, edge, span, scale, scroll.value, points, index, grab)
        return true
    }

    fun move(by: Offset, windowX: Float?) {
        val d = drag ?: return
        d.finger += by.x
        d.fingerY += by.y
        d.push = when {
            windowX == null || (d.index >= 0 && d.edge < 0) -> 0
            windowX < left + edgePx && d.finger < 0 -> -1
            windowX > right - edgePx && d.finger > 0 -> 1
            else -> 0
        }
        apply()
    }

    /** Scrolls on while the finger waits at an edge of the screen. */
    fun autoScroll(step: Float) {
        val d = drag ?: return
        if (d.push == 0) return
        val used = scroll.dispatchRawDelta(d.push * step)
        if (used != 0f) {
            d.scrolled += used
            apply()
        }
    }

    private fun apply() {
        val d = drag ?: return
        val pixels = d.finger + d.scrolled
        if (d.reordering) {
            val place = (d.index + (pixels / tile).roundToInt()).coerceIn(0, d.base.clips.lastIndex)
            if (place != d.place) {
                d.place = place
                haptic()
            }
            return
        }
        val rows = if (d.layer && d.edge == 0) (d.fingerY / rowPx).roundToInt() else 0
        if (rows != d.rows) {
            d.rows = rows
            haptic()
        }
        // A finger going up or down is choosing what is in front, not a time.
        val delta = if (rows != 0 && abs(pixels) < stickPx * 3) 0L else (pixels / d.scale).roundToLong()
        val edges = when (d.edge) {
            -1 -> listOf(d.span.from)
            1 -> listOf(d.span.to)
            else -> listOf(d.span.from, d.span.to)
        }
        val stuck = stick(delta, edges, d.points, (stickPx / d.scale).toLong())
        if (stuck != delta && !d.stuck) haptic()
        d.stuck = stuck != delta
        val moved = d.base.dragged(d.id, d.edge, if (delta == 0L) 0L else stuck)
        val next = if (rows == 0) moved else moved.restacked(d.id, rows)
        vm.live { next }
        if (d.index >= 0) {
            val before = d.span.to - d.span.from
            val now = next.clip(d.id)?.durationMs ?: before
            if (d.edge < 0) {
                // The clips after it close up, so the timeline moves along and the left edge stays under the finger.
                val target = d.scrollStart - (before - now) * d.scale
                scroll.dispatchRawDelta(target - scroll.value)
                vm.peek(d.span.from + (before - now).coerceAtLeast(0))
            } else {
                vm.peek(d.span.from + min(now, before) - 1)
            }
        }
    }

    fun end() {
        val d = drag ?: return
        drag = null
        if (d.reordering && d.place != d.index) vm.live { d.base.move(d.id, d.place - d.index) }
        val ms = (scroll.value / d.scale).roundToLong()
        vm.commit()
        vm.seek(ms)
    }
}

/** Where a node is, to know when a finger gets near the edge of the screen. */
private class Place {
    var at: LayoutCoordinates? = null

    fun windowX(local: Offset): Float? = at?.takeIf { it.isAttached }?.localToWindow(local)?.x
}

private enum class Touch { TAP, DRAG, LEAVE }

/** Watches a new finger until it is clear what it wants. The offset is how far it had gone when it started to drag. */
private suspend fun AwaitPointerEventScope.watch(down: PointerInputChange, mayDrag: Boolean, anyWay: Boolean): Pair<Touch, Offset> {
    while (true) {
        val event = awaitPointerEvent()
        if (event.changes.count { it.pressed } > 1) return Touch.LEAVE to Offset.Zero
        val change = event.changes.firstOrNull { it.id == down.id } ?: return Touch.LEAVE to Offset.Zero
        if (change.isConsumed) return Touch.LEAVE to Offset.Zero
        if (!change.pressed) {
            change.consume()
            return Touch.TAP to Offset.Zero
        }
        val far = change.position - down.position
        if (far.getDistance() > viewConfiguration.touchSlop) {
            if (!mayDrag || (!anyWay && abs(far.x) < abs(far.y))) return Touch.LEAVE to Offset.Zero
            change.consume()
            return Touch.DRAG to far
        }
    }
}

private suspend fun AwaitPointerEventScope.follow(id: PointerId, move: (Offset, Offset) -> Unit) {
    while (true) {
        val event = awaitPointerEvent()
        val change = event.changes.firstOrNull { it.id == id } ?: return
        if (!change.pressed) {
            change.consume()
            return
        }
        val by = change.positionChange()
        change.consume()
        move(by, change.position)
    }
}

/** The body of an item: a tap picks it; holding it, or dragging it once picked, moves it. */
private fun Modifier.body(hand: Hand, id: Long, mayDrag: () -> Boolean, anyWay: Boolean, place: Place, tap: () -> Unit): Modifier = pointerInput(id) {
    awaitEachGesture {
        val down = awaitFirstDown()
        val first = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis) { watch(down, mayDrag(), anyWay) }
        if (first != null && first.first == Touch.TAP) tap()
        if (first != null && first.first != Touch.DRAG) return@awaitEachGesture
        if (first == null) hand.pick(id)
        if (!hand.begin(id, 0, down.position.x)) return@awaitEachGesture
        try {
            if (first != null) hand.move(first.second, place.windowX(down.position))
            follow(down.id) { by, at -> hand.move(by, place.windowX(at)) }
        } finally {
            hand.end()
        }
    }
}

/** A white handle at one end of the picked item; it drags at once. */
@Composable
private fun Grip(hand: Hand, id: Long, edge: Int, tag: String, modifier: Modifier) {
    val place = remember { Place() }
    Box(
        modifier.width(GRIP).fillMaxHeight().testTag(tag).onGloballyPositioned { place.at = it }.pointerInput(id, edge) {
            awaitEachGesture {
                val down = awaitFirstDown()
                down.consume()
                if (hand.begin(id, edge, 0f)) {
                    try {
                        follow(down.id) { by, at -> hand.move(by, place.windowX(at)) }
                    } finally {
                        hand.end()
                    }
                }
            }
        },
        contentAlignment = if (edge < 0) Alignment.CenterEnd else Alignment.CenterStart,
    ) {
        val shape = if (edge < 0) RoundedCornerShape(topStart = 6.dp, bottomStart = 6.dp) else RoundedCornerShape(topEnd = 6.dp, bottomEnd = 6.dp)
        Box(Modifier.width(13.dp).fillMaxHeight().background(Color.White, shape), contentAlignment = Alignment.Center) {
            Box(Modifier.width(2.dp).height(12.dp).background(Color.Black))
        }
    }
}

/** Anything on the timeline, [x] from the start of the scrolled content and [w] wide. */
@Composable
private fun Item(
    hand: Hand, id: Long, x: Dp, w: Dp, height: Dp, selected: Boolean, movesAtOnce: Boolean, grips: Boolean, tag: String,
    onTap: () -> Unit, y: Dp = 0.dp, upAndDown: Boolean = false, content: @Composable BoxScope.() -> Unit,
) {
    val tap by rememberUpdatedState(onTap)
    val direct by rememberUpdatedState(selected && movesAtOnce)
    val place = remember { Place() }
    Box(Modifier.offset(x = x - GRIP, y = y).width(w + GRIP * 2).height(height).zIndex(if (selected) 2f else 0f)) {
        Box(
            Modifier.offset(x = GRIP).width(w).fillMaxHeight().testTag(tag).onGloballyPositioned { place.at = it }
                .body(hand, id, { direct }, upAndDown, place) { tap() },
            content = content,
        )
        if (selected && grips) {
            Grip(hand, id, -1, "$tag-start", Modifier.align(Alignment.CenterStart))
            Grip(hand, id, 1, "$tag-end", Modifier.align(Alignment.CenterEnd))
        }
    }
}

private fun seconds(ms: Long): String = "%.1fs".format(java.util.Locale.ROOT, ms / 1000f)

@Composable
private fun Pill(text: String, modifier: Modifier = Modifier) {
    Text(text, color = Color.White, fontSize = 9.sp, maxLines = 1, modifier = modifier.clip(RoundedCornerShape(3.dp)).background(Color(0xB3000000)).padding(horizontal = 4.dp))
}

/** A title, sticker, caption or sound. */
@Composable
private fun BarFace(text: String, color: Color, selected: Boolean, length: Long, marks: List<Float> = emptyList(), fadeIn: Float = 0f, fadeOut: Float = 0f) {
    val density = LocalDensity.current
    Box(
        Modifier.fillMaxSize().padding(horizontal = 0.5.dp).clip(RoundedCornerShape(6.dp)).background(color)
            .drawWithContent {
                drawContent()
                if (fadeIn > 0f) drawLine(Color.White, Offset(0f, size.height), Offset(fadeIn, 0f), 3f)
                if (fadeOut > 0f) drawLine(Color.White, Offset(size.width - fadeOut, 0f), Offset(size.width, size.height), 3f)
            }
            .border(2.dp, if (selected) Color.White else Color.Transparent, RoundedCornerShape(6.dp)),
        contentAlignment = Alignment.CenterStart,
    ) {
        Text(text, color = Color.White, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(horizontal = 7.dp))
        marks.forEach { at ->
            Text("◆", color = Color.White, fontSize = 8.sp, modifier = Modifier.align(Alignment.BottomStart).offset(x = with(density) { at.toDp() } - 3.dp))
        }
        if (selected) Pill(seconds(length), Modifier.align(Alignment.TopEnd).padding(end = 3.dp, top = 1.dp))
    }
}

private fun laneNumbers(lanes: List<List<Long>>): Map<Long, Int> = buildMap { lanes.forEachIndexed { n, ids -> ids.forEach { put(it, n) } } }

@Composable
fun Timeline(
    vm: EditorViewModel, modifier: Modifier, onAdd: () -> Unit, onTransition: (Long) -> Unit, onTap: (Long) -> Unit,
    onCover: () -> Unit, onAddAudio: () -> Unit, onAddText: () -> Unit,
) {
    val project = vm.project
    val density = LocalDensity.current
    val haptics = LocalHapticFeedback.current
    var zoom by remember { mutableFloatStateOf(1f) }
    val total = project.durationMs
    val extent = maxOf(total, project.layers.maxOfOrNull { it.endMs } ?: 0L, project.sounds.maxOfOrNull { it.endOn(total) } ?: 0L, project.effects.maxOfOrNull { it.endMs } ?: 0L)
    val scroll = rememberScrollState()
    val hand = remember(vm) { Hand(vm, scroll) }
    val drag = hand.drag
    // Pixels per millisecond. While a finger is down it stays as it was, so things do not slide from under it.
    val base = with(density) { BASE_DP_PER_SECOND.dp.toPx() } / 1000f
    val scale = drag?.scale ?: timelineScale(base, zoom, extent)
    hand.scale = scale
    hand.tile = with(density) { TRACK.toPx() }
    hand.stickPx = with(density) { 8.dp.toPx() }
    hand.edgePx = with(density) { 36.dp.toPx() }
    hand.rowPx = with(density) { (LANE + 4.dp).toPx() }
    hand.haptic = { haptics.performHapticFeedback(HapticFeedbackType.LongPress) }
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
    LaunchedEffect(scroll, scale) { snapshotFlow { scroll.value }.collect { if (userScrolling && hand.drag == null) vm.seek((it / scale).roundToLong()) } }
    LaunchedEffect(scroll, scale, total) {
        withFrameNanos { }
        snapshotFlow { vm.positionMs to (hand.drag == null) }.collect { (ms, free) ->
            val target = (ms * scale).roundToInt()
            if (free && !userScrolling && abs(scroll.value - target) > 1) scroll.scrollTo(target)
        }
    }
    // Frames are only asked for while there is something to scroll.
    val pushing = drag != null && drag.push != 0
    LaunchedEffect(pushing) {
        if (!pushing) return@LaunchedEffect
        val step = with(density) { 7.dp.toPx() }
        while (true) {
            withFrameNanos { }
            hand.autoScroll(step)
        }
    }

    BoxWithConstraints(
        modifier.background(Bg)
            .onGloballyPositioned {
                hand.left = it.positionInWindow().x
                hand.right = hand.left + it.size.width
            }
            .pointerInput(Unit) {
                // Two fingers zoom; handled before the children so scrolling does not fight it.
                awaitEachGesture {
                    awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
                    while (true) {
                        val event = awaitPointerEvent(PointerEventPass.Initial)
                        if (event.changes.none { it.pressed }) break
                        if (event.changes.count { it.pressed } > 1) {
                            val change = event.calculateZoom()
                            if (change != 1f && hand.drag == null) zoom = (zoom * change).coerceIn(0.08f, 6f)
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
        fun onScreen(from: Long, to: Long) = to * scale >= window.first && from * scale <= window.second

        // Lanes are given out as things stood before a drag, so the item under the finger does not jump to another one.
        val source = drag?.base ?: project
        val lines = remember(project.clips) { project.timedCaptions() }
        // Rows of titles follow the finger once it moves something to the front or back.
        val piled = if (drag != null && drag.rows != 0) project.layers else source.layers
        val layerLane = remember(piled) { piled.map { it.id }.zip(stacked(piled, { it.startMs }, { it.endMs })).toMap() }
        val captionLane = remember(source.clips) { laneNumbers(captionLanes(source.timedCaptions()).map { lane -> lane.map { it.id } }) }
        val soundLane = remember(source.sounds, source.clips) {
            val length = source.durationMs
            laneNumbers(lanes(source.sounds, { it.startMs }, { it.endOn(length) }).map { lane -> lane.map { it.id } })
        }
        val effectLane = remember(source.effects) { laneNumbers(lanes(source.effects, { it.startMs }, { it.endMs }).map { lane -> lane.map { it.id } }) }
        val selected = vm.selectedId

        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            Box(Modifier.horizontalScroll(scroll)) {
                Column(Modifier.width(half * 2 + width(extent) + 80.dp).pointerInput(Unit) { detectTapGestures { vm.selectedId = null } }) {
                    Box(Modifier.padding(start = half)) { Ruler(total, scale, window) }

                    Box(Modifier.fillMaxWidth().height(TRACK)) {
                        val carried = drag?.takeIf { it.reordering }
                        // Before the start of the video, as in CapCut: its sound on or off, and its cover.
                        if (carried == null && project.clips.isNotEmpty()) {
                            Column(
                                Modifier.offset(x = half - 116.dp).width(48.dp).fillMaxHeight().clip(RoundedCornerShape(8.dp))
                                    .clickable { vm.edit { it.copy(muted = !it.muted) } },
                                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
                            ) {
                                Icon(
                                    painterResource(R.drawable.ic_volume), label("Tắt tiếng video", "Mute the video"),
                                    tint = if (project.muted) Mint else Color.White, modifier = Modifier.size(20.dp),
                                )
                                Text(
                                    if (project.muted) label("Bật tiếng", "Unmute") else label("Tắt tiếng", "Mute"),
                                    color = if (project.muted) Mint else Color.White, fontSize = 9.sp, maxLines = 1,
                                )
                            }
                            Box(
                                Modifier.offset(x = half - 62.dp).size(TRACK).clip(RoundedCornerShape(8.dp)).background(Raised).clickable(onClick = onCover),
                                contentAlignment = Alignment.BottomCenter,
                            ) {
                                val first = project.clips.first()
                                if (project.cover.isNotEmpty()) Thumb(project.cover, 0, true, Modifier.fillMaxSize())
                                else Thumb(first.uri, if (first.image) 0L else first.startMs / 1000 * 1000, first.image, Modifier.fillMaxSize())
                                Pill(label("Ảnh bìa", "Cover"), Modifier.padding(bottom = 3.dp))
                            }
                        }
                        var start = 0L
                        project.clips.forEachIndexed { index, clip ->
                            val from = start
                            start += clip.durationMs
                            key(clip.id) {
                                // One Item for both looks: the finger is held by it, so it must not be replaced.
                                val moving = carried?.id == clip.id
                                val picked = moving || (carried == null && selected == clip.id)
                                val x: Dp
                                val w: Dp
                                if (carried == null) {
                                    x = half + width(from)
                                    w = width(clip.durationMs)
                                } else {
                                    // Small squares around the finger; the others make room as it passes.
                                    val origin = half + width(carried.span.from) + with(density) { carried.grab.toDp() } - TRACK * (carried.index + 0.5f)
                                    val slot = when {
                                        moving -> carried.index
                                        index < carried.index -> if (index >= carried.place) index + 1 else index
                                        else -> if (index <= carried.place) index - 1 else index
                                    }
                                    val follows = if (moving) with(density) { (carried.finger + carried.scrolled).toDp() } else 0.dp
                                    x = origin + TRACK * slot.toFloat() + follows
                                    w = TRACK - 3.dp
                                }
                                Item(hand, clip.id, x, w, TRACK, picked, movesAtOnce = false, grips = carried == null, tag = "clip$index", onTap = { onTap(clip.id) }) {
                                    if (carried == null) ClipPictures(clip, from, scale, window, picked)
                                    else {
                                        Thumb(clip.uri, if (clip.image) 0L else clip.startMs / 1000 * 1000, clip.image, Modifier.fillMaxSize().clip(RoundedCornerShape(6.dp)))
                                        Pill(seconds(clip.durationMs), Modifier.align(Alignment.BottomCenter).padding(bottom = 2.dp))
                                        if (moving) Box(Modifier.fillMaxSize().border(2.dp, Mint, RoundedCornerShape(6.dp)))
                                    }
                                }
                            }
                        }
                        if (carried == null) {
                            var cut = 0L
                            project.clips.forEachIndexed { index, clip ->
                                // Out of the way of the grips of the picked clip.
                                if (index > 0 && selected != clip.id && selected != project.clips[index - 1].id) {
                                    Box(
                                        Modifier.align(Alignment.CenterStart).offset(x = half + width(cut) - 11.dp).zIndex(1f).size(22.dp).clip(RoundedCornerShape(5.dp))
                                            .background(if (clip.transition == Transition.NONE) Color.White else Mint).testTag("transition$index").clickable { onTransition(clip.id) },
                                        contentAlignment = Alignment.Center,
                                    ) {
                                        Icon(painterResource(R.drawable.ic_transition), label("Chuyển cảnh", "Transition"), tint = Color.Black, modifier = Modifier.size(14.dp))
                                    }
                                }
                                cut += clip.durationMs
                            }
                            val after = if (selected != null && selected == project.clips.lastOrNull()?.id) 30.dp else 8.dp
                            Box(
                                Modifier.align(Alignment.CenterStart).offset(x = half + width(total) + after).size(44.dp).clip(RoundedCornerShape(10.dp)).background(Color.White).clickable(onClick = onAdd),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(painterResource(R.drawable.ic_add), label("Thêm", "Add"), tint = Color.Black, modifier = Modifier.size(24.dp))
                            }
                        }
                    }
                    Spacer(Modifier.height(6.dp))

                    val room = width(total).coerceAtLeast(170.dp)
                    if (project.clips.isNotEmpty() && project.sounds.isEmpty()) {
                        AddRow(half, room, "♪", label("+ Thêm âm thanh", "+ Add audio"), onAddAudio)
                    }

                    // All titles share one box, so one that changes rows under the finger stays the same item.
                    val layerRows = layerLane.values.maxOrNull() ?: -1
                    if (layerRows >= 0) {
                        Box(Modifier.fillMaxWidth().height((LANE + 4.dp) * (layerRows + 1))) {
                            project.layers.forEachIndexed { index, layer ->
                                key(layer.id) {
                                    val color = when (layer.kind) {
                                        LayerKind.TEXT -> Color(0xFFB4572F)
                                        LayerKind.STICKER -> Color(0xFF8A5BC9)
                                        LayerKind.IMAGE -> Color(0xFF2F7D4F)
                                        LayerKind.BLUR -> Color(0xFF5A6270)
                                        LayerKind.VIDEO -> Color(0xFF2C6E8F)
                                    }
                                    val name = when {
                                        layer.kind == LayerKind.BLUR -> label("Che mờ", "Hidden")
                                        layer.kind == LayerKind.IMAGE && Library.isSticker(layer.uri) -> label("Nhãn dán", "Sticker")
                                        layer.kind == LayerKind.IMAGE -> label("Ảnh", "Image")
                                        layer.kind == LayerKind.VIDEO -> label("Video phủ", "Overlay video")
                                        else -> layer.text
                                    }
                                    val picked = selected == layer.id
                                    Item(
                                        hand, layer.id, half + width(layer.startMs), width(layer.durationMs).coerceAtLeast(6.dp), LANE, picked, movesAtOnce = true, grips = true,
                                        tag = "layer$index", onTap = { onTap(layer.id) }, y = (LANE + 4.dp) * (layerLane[layer.id] ?: 0), upAndDown = true,
                                    ) {
                                        BarFace(name, color, picked, layer.durationMs, marks = if (picked) layer.keys.map { it.t * scale } else emptyList())
                                    }
                                }
                            }
                        }
                    }

                    for (lane in 0..(effectLane.values.maxOrNull() ?: -1)) {
                        Box(Modifier.padding(bottom = 4.dp).fillMaxWidth().height(LANE)) {
                            project.effects.forEachIndexed { index, effect ->
                                if (effectLane[effect.id] == lane) key(effect.id) {
                                    val picked = selected == effect.id
                                    Item(hand, effect.id, half + width(effect.startMs), width(effect.durationMs).coerceAtLeast(6.dp), LANE, picked, movesAtOnce = true, grips = true, tag = "effect$index", onTap = { onTap(effect.id) }) {
                                        BarFace("✦ " + tr(effect.fx.vi, effect.fx.en), Color(0xFF6B4FC8), picked, effect.durationMs)
                                    }
                                }
                            }
                        }
                    }

                    for (lane in 0..(captionLane.values.maxOrNull() ?: -1)) {
                        Box(Modifier.padding(bottom = 4.dp).fillMaxWidth().height(LANE)) {
                            lines.forEachIndexed { index, cap ->
                                // A long film has hundreds of lines: only the ones in sight are built.
                                if (captionLane[cap.id] == lane && (cap.id == selected || cap.id == drag?.id || onScreen(cap.startMs, cap.endMs))) key(cap.id) {
                                    val picked = selected == cap.id
                                    Item(hand, cap.id, half + width(cap.startMs), width(cap.endMs - cap.startMs).coerceAtLeast(6.dp), LANE, picked, movesAtOnce = true, grips = true, tag = "caption$index", onTap = { onTap(cap.id) }) {
                                        BarFace(cap.text, Color(0xFF8C6A1E), picked, cap.endMs - cap.startMs)
                                    }
                                }
                            }
                        }
                    }

                    if (project.clips.isNotEmpty() && project.layers.isEmpty() && lines.isEmpty()) {
                        AddRow(half, room, "T", label("+ Thêm văn bản", "+ Add text"), onAddText)
                    }

                    for (lane in 0..(soundLane.values.maxOrNull() ?: -1)) {
                        Box(Modifier.padding(bottom = 4.dp).fillMaxWidth().height(LANE)) {
                            project.sounds.forEachIndexed { index, sound ->
                                if (soundLane[sound.id] == lane) key(sound.id) {
                                    val picked = selected == sound.id
                                    val length = (sound.endOn(total) - sound.startMs).coerceAtLeast(0)
                                    Item(hand, sound.id, half + width(sound.startMs), width(length).coerceAtLeast(6.dp), LANE, picked, movesAtOnce = true, grips = true, tag = "sound$index", onTap = { onTap(sound.id) }) {
                                        BarFace(
                                            (if (sound.loop) "♫  " else "") + sound.name, if (sound.loop) Color(0xFF2C4A8C) else Color(0xFF1F6F7A), picked, length,
                                            fadeIn = min(sound.fadeInMs, length) * scale, fadeOut = min(sound.fadeOutMs, length) * scale,
                                        )
                                    }
                                }
                            }
                        }
                    }
                    Spacer(Modifier.height(24.dp))
                }
            }
        }
        Clock(vm, Modifier.align(Alignment.TopStart))
        // The playhead stays in the middle; the timeline moves under it.
        Box(Modifier.align(Alignment.TopCenter).fillMaxHeight().width(2.dp).background(Color.White))
    }
}

/** Kept apart so the clock can tick without redrawing the whole timeline. */
@Composable
private fun Clock(vm: EditorViewModel, modifier: Modifier) {
    Text(
        "${timeLabel(vm.positionMs)} / ${timeLabel(vm.project.durationMs)}", color = Muted, fontSize = 11.sp, maxLines = 1,
        modifier = modifier.background(Bg).padding(start = 10.dp, end = 10.dp).height(18.dp),
    )
}

/** An empty track that asks to be filled. */
@Composable
private fun AddRow(half: Dp, room: Dp, mark: String, text: String, onClick: () -> Unit) {
    Box(Modifier.padding(bottom = 4.dp).fillMaxWidth().height(LANE)) {
        Box(Modifier.offset(x = half - 50.dp).width(40.dp).fillMaxHeight().background(Raised, RoundedCornerShape(6.dp)), contentAlignment = Alignment.Center) {
            Text(mark, color = Muted, fontSize = 14.sp)
        }
        Box(
            Modifier.offset(x = half).width(room).fillMaxHeight().clip(RoundedCornerShape(6.dp)).background(Raised).clickable(onClick = onClick),
            contentAlignment = Alignment.CenterStart,
        ) {
            Text(text, color = Muted, fontSize = 12.sp, maxLines = 1, modifier = Modifier.padding(start = 10.dp))
        }
    }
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

/** The frames of a clip, only the ones near the screen. */
@Composable
private fun BoxScope.ClipPictures(clip: Clip, startMs: Long, scale: Float, window: Pair<Int, Int>, selected: Boolean) {
    val density = LocalDensity.current
    val widthPx = clip.durationMs * scale
    val tile = with(density) { TRACK.toPx() }
    val leftPx = startMs * scale
    Box(Modifier.fillMaxSize().padding(horizontal = 0.75.dp).clip(RoundedCornerShape(5.dp)).background(Raised)) {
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
        if (tags.isNotEmpty()) Pill(tags, Modifier.padding(3.dp))
    }
    if (selected) {
        Box(Modifier.fillMaxSize().border(2.dp, Color.White, RoundedCornerShape(5.dp)))
        Pill(seconds(clip.durationMs), Modifier.align(Alignment.BottomStart).padding(3.dp))
    }
}
