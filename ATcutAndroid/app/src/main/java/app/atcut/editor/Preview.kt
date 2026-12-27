package app.atcut.editor

import androidx.compose.foundation.layout.padding
import kotlin.math.abs
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.clipRect
import kotlin.math.sin
import kotlin.math.cos
import kotlin.math.atan2
import androidx.compose.ui.geometry.Offset
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.LaunchedEffect
import android.graphics.Bitmap
import android.graphics.Paint
import android.view.SurfaceView
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateRotation
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/* The video with titles, stickers and captions on top. Layers can be dragged, pinched and turned with two fingers. */

/** [bitmap] is null for a cover box and an overlay video: only their frames are drawn here, the pictures are made by the player. */
private class Placed(
    val id: Long, val bitmap: Bitmap?, val cx: Float, val cy: Float, val w: Float, val h: Float, val scale: Float, val rotation: Float, val alpha: Float,
    /** A stretch from an animation, on top of [scale]. */
    val sx: Float = 1f, val sy: Float = 1f,
)

/** Where every visible layer goes, in the pixels of a [width] x [height] box. */
private fun place(context: android.content.Context, project: Project, ms: Long, width: Int, height: Int): List<Placed> =
    project.layers.filter { ms >= it.startMs && ms < it.endMs }.sortedBy { if (it.kind == LayerKind.BLUR) 0 else if (it.kind == LayerKind.VIDEO) 1 else 2 }.map { layer ->
        val now = layer.at(ms)
        if (layer.kind == LayerKind.BLUR) {
            Placed(layer.id, null, now.x * width, now.y * height, layer.w * width, layer.h * height, now.scale, 0f, 1f)
        } else if (layer.kind == LayerKind.VIDEO) {
            val pose = layer.pose(ms)
            val (w, h) = videoSize(now.copy(scale = 1f), width.toFloat(), height.toFloat())
            Placed(layer.id, null, (now.x + pose.dx) * width, (now.y + pose.dy) * height, w, h, pose.scale * now.scale, now.rotation + pose.rotation, 1f)
        } else {
            val pose = layer.pose(ms)
            // Keyframed layers are drawn once at their largest size and shrunk from there.
            val drawn = if (layer.keys.isEmpty()) layer else layer.copy(scale = layer.keys.maxOf { it.scale })
            val bitmap = TextArt.layer(context, drawn, width, height, pose.reveal, ms - layer.startMs)
            Placed(
                layer.id, bitmap, (now.x + pose.dx) * width, (now.y + pose.dy) * height, bitmap.width.toFloat(), bitmap.height.toFloat(),
                pose.scale * now.scale / drawn.scale, now.rotation + pose.rotation, pose.alpha * layer.alpha, pose.sx, pose.sy,
            )
        }
    }

/** The caption lines on screen at [ms], placed like the layers so that they can be picked and dragged too. */
private fun placeCaptions(context: android.content.Context, style: CaptionStyle, lanes: List<List<TimedCap>>, ms: Long, width: Int, height: Int): List<Placed> =
    lanes.mapIndexedNotNull { lane, lines ->
        lines.firstOrNull { ms >= it.startMs && ms < it.endMs }?.takeIf { it.text.isNotBlank() }?.let { cap ->
            val pose = style.pose(cap, ms)
            val bitmap = TextArt.caption(context, cap, style, width, height, ms, pose.reveal)
            Placed(
                cap.id, bitmap, (style.x + pose.dx) * width, (style.laneY(lane) + pose.dy) * height,
                bitmap.width.toFloat(), bitmap.height.toFloat(), pose.scale, pose.rotation, pose.alpha, pose.sx, pose.sy,
            )
        }
    }

private fun DrawScope.stamp(paint: Paint, p: Placed) {
    val bitmap = p.bitmap ?: return
    drawIntoCanvas { canvas ->
        val native = canvas.nativeCanvas
        native.save()
        native.translate(p.cx, p.cy)
        native.rotate(p.rotation)
        native.scale(p.scale * p.sx, p.scale * p.sy)
        paint.alpha = (p.alpha.coerceIn(0f, 1f) * 255).toInt()
        native.drawBitmap(bitmap, -bitmap.width / 2f, -bitmap.height / 2f, paint)
        native.restore()
    }
}

@Composable
fun Preview(vm: EditorViewModel, modifier: Modifier = Modifier, hint: String = "", onEmpty: () -> Unit, onEdit: (Long) -> Unit) {
    val project = vm.project
    // The area around the video is grey and the frame itself black, so that each shape can be told apart.
    BoxWithConstraints(modifier.background(Stage), contentAlignment = Alignment.Center) {
        val ratio = project.shape
        val maxW = constraints.maxWidth.toFloat()
        val maxH = constraints.maxHeight.toFloat()
        val w = min(maxW, maxH * ratio)
        val h = w / ratio
        val density = LocalDensity.current
        val size = with(density) { Modifier.size(w.toDp(), h.toDp()) }
        Box(size.clipToBounds().background(Color.Black).testTag("preview")) {
            if (project.clips.isNotEmpty()) {
                val (bufferW, bufferH) = vm.previewSize
                // Without a fixed buffer the paused picture jumps out of place when a panel makes the view smaller.
                AndroidView(
                    factory = { SurfaceView(it).also(vm::attach) },
                    update = { it.holder.setFixedSize(bufferW, bufferH) },
                    modifier = Modifier.fillMaxSize(),
                )
            } else {
                Box(
                    Modifier.fillMaxSize().background(Panel).clickable(remember { MutableInteractionSource() }, null, onClick = onEmpty),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(label("Chạm để thêm video hoặc ảnh", "Tap to add videos or photos"), color = Muted, fontSize = 14.sp)
                }
            }
        }
        if (project.clips.isNotEmpty()) {
            Overlay(vm, w, h, onEdit)
            if (hint.isNotEmpty()) Text(
                hint, color = Color.White.copy(alpha = 0.8f), fontSize = 12.sp, textAlign = TextAlign.Center,
                modifier = Modifier.align(Alignment.TopCenter).padding(top = 10.dp, start = 40.dp, end = 40.dp),
            )
        }
    }
}

private val Stage = Color(0xFF141414)
private val Guide = Color(0xFF00E5F0)

@Composable
private fun Overlay(vm: EditorViewModel, frameWidth: Float, frameHeight: Float, onEdit: (Long) -> Unit) {
    val context = LocalContext.current
    val paint = remember { Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG) }
    val outline = remember { Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; color = android.graphics.Color.WHITE } }
    val knob = remember { Paint(Paint.ANTI_ALIAS_FLAG).apply { textAlign = Paint.Align.CENTER } }
    // Where the frame lies inside the area that takes the gestures.
    val frameW by rememberUpdatedState(frameWidth.toInt())
    val frameH by rememberUpdatedState(frameHeight.toInt())
    val project by rememberUpdatedState(vm.project)
    val captions = remember(vm.project.clips) { captionLanes(vm.project.timedCaptions()) }
    val lanes by rememberUpdatedState(captions)
    val edit by rememberUpdatedState(onEdit)
    // The shape of each file, for the outline around the video.
    val aspects = remember { mutableStateMapOf<String, Float>() }
    val files = vm.project.clips.map { it.uri }.toSet()
    LaunchedEffect(files) {
        for (c in vm.project.clips) {
            if (c.uri in aspects) continue
            Thumbs.load(context, c.uri, if (c.image) 0L else c.startMs / 1000 * 1000, c.image)?.let { aspects[c.uri] = it.width.toFloat() / it.height }
        }
    }

    Canvas(
        Modifier.fillMaxSize().pointerInput(Unit) {
            awaitEachGesture {
                val first = awaitFirstDown(requireUnconsumed = false)
                val width = frameW
                val height = frameH
                val origin = Offset((size.width - width) / 2f, (size.height - height) / 2f)
                // Everything below is in the pixels of the frame.
                val down = first.position - origin
                if (width < 2 || height < 2) return@awaitEachGesture
                // What is under the finger: the last drawn one wins. A small one gets a finger-sized area.
                val reach = 24.dp.toPx()
                val inset = 13.dp.toPx()
                val shown = place(context, project, vm.positionMs, width, height) + placeCaptions(context, project.captionStyle, lanes, vm.positionMs, width, height)
                val under = project.clips.getOrNull(project.indexAt(vm.positionMs))

                // The buttons on the corners of what is already picked come first.
                val picked = shown.firstOrNull { it.id == vm.selectedId }
                val box = picked?.let { Frame(it.cx, it.cy, it.w * it.scale / 2, it.h * it.scale / 2, it.rotation) }
                val corner = box?.let { f ->
                    Corner.entries.firstOrNull { (down - f.corner(it.sx, it.sy, width.toFloat(), height.toFloat(), inset)).getDistance() <= 22.dp.toPx() }
                }
                if (box != null && corner != null) {
                    val id = vm.selectedId ?: return@awaitEachGesture
                    first.consume()
                    vm.pause()
                    // Three corners are buttons; the fourth resizes and turns.
                    if (corner != Corner.SCALE) {
                        while (true) {
                            val event = awaitPointerEvent()
                            event.changes.forEach { it.consume() }
                            if (event.changes.none { it.pressed }) break
                        }
                        when (corner) {
                            Corner.DELETE -> vm.removeSelected()
                            Corner.COPY -> vm.duplicateSelected()
                            else -> edit(id)
                        }
                        return@awaitEachGesture
                    }
                    val middle = Offset(box.cx, box.cy)
                    val from = down - middle
                    val length = max(from.getDistance(), 1f)
                    val angle = atan2(from.y, from.x)
                    val layer = project.layer(id)
                    val start = layer?.at(vm.positionMs)
                    val style = project.captionStyle
                    var changed = false
                    while (true) {
                        val event = awaitPointerEvent()
                        val change = event.changes.firstOrNull { it.id == first.id } ?: break
                        change.consume()
                        if (!change.pressed) break
                        val to = change.position - origin - middle
                        val factor = to.getDistance() / length
                        var turn = Math.toDegrees((atan2(to.y, to.x) - angle).toDouble()).toFloat()
                        if (turn > 180f) turn -= 360f
                        if (turn < -180f) turn += 360f
                        changed = true
                        when {
                            layer != null && start != null -> {
                                val at = vm.positionMs
                                vm.live { p -> p.updateLayer(id) { l -> l.posed(at) { it.copy(scale = (start.scale * factor).coerceIn(0.2f, 6f), rotation = start.rotation + turn) } } }
                            }
                            else -> vm.live { p -> p.copy(captionStyle = style.copy(size = (style.size * factor).coerceIn(0.6f, 2.2f))) }
                        }
                    }
                    if (changed) vm.commit()
                    return@awaitEachGesture
                }

                val hit = shown.lastOrNull {
                    val rx = max(it.w * it.scale / 2, reach)
                    val ry = max(it.h * it.scale / 2, reach)
                    hypot((down.x - it.cx) / rx, (down.y - it.cy) / ry) <= 1.2f
                }
                val again = hit != null && vm.selectedId == hit.id
                if (hit != null) {
                    vm.pause()
                    vm.selectedId = hit.id
                }
                val target = vm.selectedId?.let { project.layer(it) }
                val line = vm.selectedId?.let { id -> lanes.any { lane -> lane.any { it.id == id } } } == true
                // A drag, a pinch or a twist on the video itself moves, zooms and turns the picture.
                val picture = if (target == null && !line && (vm.selectedId == null || vm.selectedId == under?.id)) under else null
                var turned = picture?.tilt ?: 0f
                // The finger's own values are kept, so that a snapped picture can still be pulled away.
                var zoomed = picture?.zoom ?: 1f
                var movedX = picture?.panX ?: 0f
                var movedY = picture?.panY ?: 0f
                var moved = 0f
                var changed = false
                while (true) {
                    val event = awaitPointerEvent()
                    if (event.changes.none { it.pressed }) break
                    if (target == null && picture == null && !line) continue
                    val pan = event.calculatePan()
                    val zoom = event.calculateZoom()
                    val turn = event.calculateRotation()
                    moved += pan.getDistance()
                    val two = event.changes.count { it.pressed } > 1
                    if ((target != null || line) && hit == null && !two) continue
                    if (moved > viewConfiguration.touchSlop || two) {
                        changed = true
                        if (target != null) {
                            val at = vm.positionMs
                            vm.live { p ->
                                p.updateLayer(target.id) { layer ->
                                    layer.posed(at) {
                                        it.copy(
                                            x = (it.x + pan.x / width).coerceIn(0f, 1f),
                                            y = (it.y + pan.y / height).coerceIn(0f, 1f),
                                            scale = (it.scale * zoom).coerceIn(0.2f, 6f),
                                            rotation = it.rotation + turn,
                                        )
                                    }
                                }
                            }
                        } else if (line) {
                            // All lines share one place and size, so dragging one moves them all.
                            vm.live { p ->
                                val s = p.captionStyle
                                p.copy(
                                    captionStyle = s.copy(
                                        x = (s.x + pan.x / width).coerceIn(0.05f, 0.95f),
                                        y = (s.y + pan.y / height).coerceIn(0.08f, 0.94f),
                                        size = (s.size * zoom).coerceIn(0.6f, 2.2f),
                                    ),
                                )
                            }
                        } else if (picture != null) {
                            if (vm.selectedId != picture.id) {
                                vm.pause()
                                vm.selectedId = picture.id
                            }
                            turned += turn
                            zoomed = (zoomed * zoom).coerceIn(0.2f, 6f)
                            movedX = (movedX + pan.x / width).coerceIn(-1.5f, 1.5f)
                            movedY = (movedY + pan.y / height).coerceIn(-1.5f, 1.5f)
                            vm.live { p ->
                                p.update(picture.id) {
                                    it.copy(
                                        zoom = if (abs(zoomed - 1f) < 0.035f) 1f else zoomed,
                                        panX = if (abs(movedX) < 0.018f) 0f else movedX,
                                        panY = if (abs(movedY) < 0.012f) 0f else movedY,
                                        tilt = settledAngle(turned),
                                    )
                                }
                            }
                        }
                    }
                    event.changes.forEach { if (it.positionChange() != Offset.Zero) it.consume() }
                }
                if (changed) vm.commit()
                else if (moved < viewConfiguration.touchSlop) {
                    // A second tap on a title or a caption opens its text; a tap on the video picks it, as in CapCut.
                    if (hit != null) {
                        if (again) edit(hit.id)
                    } else if (target != null || line) vm.selectedId = null
                    else if (under != null) {
                        vm.pause()
                        vm.selectedId = if (vm.selectedId == under.id) null else under.id
                    }
                }
            }
        },
    ) {
        val ms = vm.positionMs
        val width = frameWidth.toInt()
        val height = frameHeight.toInt()
        if (width < 2 || height < 2) return@Canvas
        val current = vm.project
        val left = (size.width - width) / 2f
        val top = (size.height - height) / 2f
        val shown = place(context, current, ms, width, height) + placeCaptions(context, current.captionStyle, lanes, ms, width, height)
        val picked = shown.firstOrNull { it.id == vm.selectedId }
        val under = current.clips.getOrNull(current.indexAt(ms))
        val video = under?.takeIf { vm.selectedId == it.id }

        // Titles and pictures stop at the edge of the frame; the outlines of what is picked do not.
        clipRect(left, top, left + width, top + height) {
            translate(left, top) { shown.forEach { stamp(paint, it) } }
        }

        // The middle lines show when the video has snapped to the middle.
        if (video != null || vm.sizing) {
            val clip = video ?: under
            val length = 46.dp.toPx()
            val thick = 2.dp.toPx()
            if (clip != null && clip.panX == 0f) {
                drawRect(Guide, Offset(size.width / 2 - thick / 2, 0f), Size(thick, length))
                drawRect(Guide, Offset(size.width / 2 - thick / 2, size.height - length), Size(thick, length))
            }
            if (clip != null && clip.panY == 0f) {
                drawRect(Guide, Offset(0f, size.height / 2 - thick / 2), Size(length, thick))
                drawRect(Guide, Offset(size.width - length, size.height / 2 - thick / 2), Size(length, thick))
            }
        }

        // The picked video gets a teal outline, which may reach outside the frame.
        if (video != null) {
            val f = aspects[video.uri]?.let { pictureFrame(video, it, current.canvas, width.toFloat(), height.toFloat()) }
            if (f != null) translate(left + f.cx, top + f.cy) {
                rotate(f.rotation, Offset.Zero) {
                    drawRect(Guide.copy(alpha = 0.65f), Offset(-f.halfW, -f.halfH), Size(f.halfW * 2, f.halfH * 2), style = Stroke(2.dp.toPx()))
                }
            }
            return@Canvas
        }

        // A picked title or picture gets a frame with buttons on its corners.
        val frame = picked?.let { Frame(it.cx, it.cy, it.w * it.scale / 2, it.h * it.scale / 2, it.rotation) } ?: return@Canvas
        translate(left, top) {
            drawIntoCanvas { canvas ->
                val native = canvas.nativeCanvas
                native.save()
                native.translate(frame.cx, frame.cy)
                native.rotate(frame.rotation)
                outline.strokeWidth = 1.5f * density
                native.drawRect(-frame.halfW, -frame.halfH, frame.halfW, frame.halfH, outline)
                native.restore()
                val radius = 11.dp.toPx()
                for (corner in Corner.entries) {
                    val at = frame.corner(corner.sx, corner.sy, width.toFloat(), height.toFloat(), 13.dp.toPx())
                    knob.color = 0xE6000000.toInt()
                    native.drawCircle(at.x, at.y, radius, knob)
                    knob.color = android.graphics.Color.WHITE
                    knob.textSize = 13.dp.toPx()
                    native.drawText(corner.mark, at.x, at.y + 4.5f * density, knob)
                }
            }
        }
    }
}
