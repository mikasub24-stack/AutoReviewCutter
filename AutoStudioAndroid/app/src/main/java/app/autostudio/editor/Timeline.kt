package app.autostudio.editor

import android.content.Context
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.util.LruCache
import androidx.compose.foundation.Image
import kotlin.math.floor
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.runtime.derivedStateOf
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.draggable
import androidx.compose.foundation.gestures.rememberDraggableState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.collectIsDraggedAsState
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredWidth
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import kotlin.math.ceil
import kotlin.math.roundToInt
import kotlin.math.roundToLong

private val SECOND = 56.dp
private val TILE = 44.dp

private object Thumbs {
    private val cache = LruCache<String, ImageBitmap>(300)
    private val gate = Semaphore(2)

    fun cached(uri: String, ms: Long): ImageBitmap? = cache.get("$uri@$ms")

    suspend fun load(context: Context, uri: String, ms: Long): ImageBitmap? = cached(uri, ms) ?: gate.withPermit {
        withContext(Dispatchers.IO) {
            val retriever = MediaMetadataRetriever()
            try {
                retriever.setDataSource(context, Uri.parse(uri))
                retriever.getScaledFrameAtTime(ms * 1000, MediaMetadataRetriever.OPTION_CLOSEST_SYNC, 160, 160)
                    ?.asImageBitmap()?.also { cache.put("$uri@$ms", it) }
            } catch (e: Exception) {
                null
            } finally {
                retriever.release()
            }
        }
    }
}

@Composable
private fun Thumb(uri: String, ms: Long) {
    val context = LocalContext.current
    val image by produceState(Thumbs.cached(uri, ms), uri, ms) { value = Thumbs.load(context, uri, ms) }
    Box(Modifier.size(TILE, 52.dp)) {
        image?.let { Image(it, null, Modifier.fillMaxWidth().fillMaxHeight(), contentScale = ContentScale.Crop) }
    }
}

@Composable
private fun TrimHandle(modifier: Modifier, onStart: () -> Unit, onMove: (Float) -> Unit, onEnd: () -> Unit) {
    var moved by remember { mutableFloatStateOf(0f) }
    val state = rememberDraggableState { moved += it; onMove(moved) }
    Box(
        modifier
            .width(18.dp)
            .fillMaxHeight()
            .background(Color.White, RoundedCornerShape(4.dp))
            .draggable(state, Orientation.Horizontal, onDragStarted = { moved = 0f; onStart() }, onDragStopped = { onEnd() }),
        contentAlignment = Alignment.Center,
    ) {
        Box(Modifier.size(2.dp, 18.dp).background(Color.Black))
    }
}

@Composable
private fun ClipBlock(model: EditorViewModel, clip: Clip, pxPerMs: Float, startPx: Float, view: ScrollState, viewPx: Float) {
    val density = LocalDensity.current
    val width = with(density) { (clip.durationMs * pxPerMs).toDp() }
    val selected = model.selectedId == clip.id
    val shape = RoundedCornerShape(6.dp)
    var origin by remember { mutableStateOf(clip) }
    Box(
        Modifier
            .requiredWidth(width)
            .height(52.dp)
            .padding(horizontal = 0.5.dp)
            .clip(shape)
            .background(Raised)
            .border(2.dp, if (selected) Color.White else Color.Transparent, shape)
            .clickable { model.selectedId = if (selected) null else clip.id },
    ) {
        val tilePx = with(density) { TILE.toPx() }
        val count = ceil(clip.durationMs * pxPerMs / tilePx).toInt().coerceAtLeast(1)
        // Scroll position 0 puts the start of the timeline in the middle of the screen.
        val first by remember(startPx, count, viewPx) {
            derivedStateOf { floor((view.value - viewPx / 2 - startPx) / tilePx).toInt().coerceIn(0, count - 1) }
        }
        val last = (first + ceil(viewPx / tilePx).toInt() + 1).coerceAtMost(count - 1)
        for (i in first..last) {
            Box(Modifier.offset { IntOffset((i * tilePx).roundToInt(), 0) }) {
                val at = clip.startMs + (i * tilePx / pxPerMs * clip.speed).roundToLong()
                Thumb(clip.uri, at.coerceAtMost(clip.endMs - 1) / 500 * 500)
            }
        }
        val badges = listOfNotNull(
            if (clip.speed != 1f) "${clip.speed.toString().removeSuffix(".0")}x" else null,
            if (clip.text.isNotBlank()) "T" else null,
            if (clip.filter != Filter.NONE || clip.motion != Motion.NONE) "✦" else null,
        )
        if (badges.isNotEmpty()) {
            Text(
                badges.joinToString("  "),
                fontSize = 10.sp,
                modifier = Modifier.padding(start = 20.dp, top = 2.dp).background(Color(0xAA000000), shape).padding(horizontal = 4.dp),
            )
        }
        if (selected) {
            TrimHandle(
                Modifier.align(Alignment.CenterStart),
                onStart = { origin = model.project.clip(clip.id) ?: clip },
                onMove = { px ->
                    val delta = (px / pxPerMs * origin.speed).roundToLong()
                    model.live { it.trim(origin.id, origin.startMs + delta, origin.endMs) }
                },
                onEnd = model::commit,
            )
            TrimHandle(
                Modifier.align(Alignment.CenterEnd),
                onStart = { origin = model.project.clip(clip.id) ?: clip },
                onMove = { px ->
                    val delta = (px / pxPerMs * origin.speed).roundToLong()
                    model.live { it.trim(origin.id, origin.startMs, origin.endMs + delta) }
                },
                onEnd = model::commit,
            )
        }
    }
}

/** CapCut-style timeline: the playhead stays in the middle and the track scrolls under it. */
@Composable
fun Timeline(model: EditorViewModel, onAdd: () -> Unit, onTransition: (Long) -> Unit, onMusic: () -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth().height(92.dp)) {
        val half = maxWidth / 2
        val density = LocalDensity.current
        var zoom by remember { mutableFloatStateOf(1f) }
        val pxPerMs = timelineScale(with(density) { SECOND.toPx() } / 1000f, zoom, model.project.durationMs)
        val viewPx = with(density) { maxWidth.toPx() }
        val scroll = rememberScrollState()
        val dragged by scroll.interactionSource.collectIsDraggedAsState()
        var userScrolling by remember { mutableStateOf(false) }

        LaunchedEffect(dragged) { if (dragged) userScrolling = true }
        LaunchedEffect(scroll, pxPerMs) {
            snapshotFlow { Triple(scroll.value, scroll.isScrollInProgress, dragged) }.collect { (value, moving, holding) ->
                if (userScrolling) {
                    model.seek((value / pxPerMs).roundToLong())
                    if (!moving && !holding) userScrolling = false
                }
            }
        }
        LaunchedEffect(model.positionMs, model.project, scroll.maxValue) {
            if (!userScrolling) scroll.scrollTo((model.positionMs * pxPerMs).roundToInt())
        }

        // Two fingers zoom the timeline; one finger still scrolls it.
        val pinch = Modifier.pointerInput(Unit) {
            awaitEachGesture {
                awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
                do {
                    val event = awaitPointerEvent(PointerEventPass.Initial)
                    if (event.changes.count { it.pressed } >= 2) {
                        zoom = (zoom * event.calculateZoom()).coerceIn(0.1f, 6f)
                        event.changes.forEach { it.consume() }
                    }
                } while (event.changes.any { it.pressed })
            }
        }
        Row(pinch.horizontalScroll(scroll).fillMaxHeight(), verticalAlignment = Alignment.Top) {
            Spacer(Modifier.width(half))
            Column(Modifier.padding(top = 6.dp)) {
                Row {
                    model.project.clips.forEachIndexed { i, clip ->
                        Box(Modifier.zIndex(if (model.selectedId == clip.id) 1f else 0f)) {
                            ClipBlock(model, clip, pxPerMs, model.project.startOf(i) * pxPerMs, scroll, viewPx)
                            if (i > 0 && model.selectedId != clip.id && model.selectedId != model.project.clips[i - 1].id) {
                                Box(
                                    Modifier
                                        .align(Alignment.CenterStart)
                                        .offset(x = (-11).dp)
                                        .size(22.dp)
                                        .background(if (clip.transition == Transition.NONE) Color.White else Mint, RoundedCornerShape(4.dp))
                                        .clickable { onTransition(clip.id) },
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Icon(painterResource(R.drawable.ic_transition), stringResource(R.string.transition), Modifier.size(16.dp), tint = Color.Black)
                                }
                            }
                        }
                    }
                }
                model.project.music?.let { music ->
                    val width = with(density) { (model.project.durationMs * pxPerMs).toDp() }
                    Text(
                        "♪ " + music.name,
                        fontSize = 11.sp,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier
                            .padding(top = 4.dp)
                            .requiredWidth(width)
                            .height(22.dp)
                            .background(Color(0xFF2F5A8F), RoundedCornerShape(4.dp))
                            .clickable(onClick = onMusic)
                            .padding(horizontal = 8.dp, vertical = 2.dp),
                    )
                }
            }
            Box(
                Modifier.padding(top = 10.dp, start = 8.dp).size(44.dp).background(Color.White, RoundedCornerShape(8.dp)).clickable(onClick = onAdd),
                contentAlignment = Alignment.Center,
            ) {
                Icon(painterResource(R.drawable.ic_add), stringResource(R.string.add_video), tint = Color.Black)
            }
            Spacer(Modifier.width(if (half > 52.dp) half - 52.dp else 0.dp))
        }
        Box(Modifier.align(Alignment.Center).width(2.dp).fillMaxHeight().background(Color.White))
    }
}
