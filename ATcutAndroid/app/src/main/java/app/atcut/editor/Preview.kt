package app.atcut.editor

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

/** [bitmap] is null for a cover box: only its frame is drawn here, the video itself is changed by the player. */
private class Placed(val id: Long, val bitmap: Bitmap?, val cx: Float, val cy: Float, val w: Float, val h: Float, val scale: Float, val rotation: Float, val alpha: Float)

/** Where every visible layer goes, in the pixels of a [width] x [height] box. */
private fun place(context: android.content.Context, project: Project, ms: Long, width: Int, height: Int): List<Placed> =
    project.layers.filter { ms >= it.startMs && ms < it.endMs }.sortedBy { if (it.kind == LayerKind.BLUR) 0 else 1 }.map { layer ->
        val now = layer.at(ms)
        if (layer.kind == LayerKind.BLUR) {
            Placed(layer.id, null, now.x * width, now.y * height, layer.w * width, layer.h * height, now.scale, 0f, 1f)
        } else {
            val pose = poseAt(layer.anim, ms - layer.startMs, layer.durationMs, layer.animMs)
            // Keyframed layers are drawn once at their largest size and shrunk from there.
            val drawn = if (layer.keys.isEmpty()) layer else layer.copy(scale = layer.keys.maxOf { it.scale })
            val bitmap = TextArt.layer(context, drawn, width, height, pose.reveal, ms - layer.startMs)
            Placed(
                layer.id, bitmap, (now.x + pose.dx) * width, (now.y + pose.dy) * height, bitmap.width.toFloat(), bitmap.height.toFloat(),
                pose.scale * now.scale / drawn.scale, now.rotation + pose.rotation, pose.alpha * layer.alpha,
            )
        }
    }

/** The caption lines on screen at [ms], placed like the layers so that they can be picked and dragged too. */
private fun placeCaptions(context: android.content.Context, style: CaptionStyle, lanes: List<List<TimedCap>>, ms: Long, width: Int, height: Int): List<Placed> =
    lanes.mapIndexedNotNull { lane, lines ->
        lines.firstOrNull { ms >= it.startMs && ms < it.endMs }?.takeIf { it.text.isNotBlank() }?.let { cap ->
            val pose = poseAt(style.anim, ms - cap.startMs, cap.endMs - cap.startMs)
            val bitmap = TextArt.caption(context, cap, style, width, height, ms, pose.reveal)
            Placed(
                cap.id, bitmap, (style.x + pose.dx) * width, (style.laneY(lane) + pose.dy) * height,
                bitmap.width.toFloat(), bitmap.height.toFloat(), pose.scale, pose.rotation, pose.alpha,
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
        native.scale(p.scale, p.scale)
        paint.alpha = (p.alpha.coerceIn(0f, 1f) * 255).toInt()
        native.drawBitmap(bitmap, -bitmap.width / 2f, -bitmap.height / 2f, paint)
        native.restore()
    }
}

@Composable
fun Preview(vm: EditorViewModel, modifier: Modifier = Modifier, onEmpty: () -> Unit, onEdit: (Long) -> Unit) {
    val project = vm.project
    BoxWithConstraints(modifier.background(Color.Black), contentAlignment = Alignment.Center) {
        val ratio = project.ratio.w.toFloat() / project.ratio.h
        val maxW = constraints.maxWidth.toFloat()
        val maxH = constraints.maxHeight.toFloat()
        val w = min(maxW, maxH * ratio)
        val h = w / ratio
        val density = LocalDensity.current
        val size = with(density) { Modifier.size(w.toDp(), h.toDp()) }
        Box(size.clipToBounds().testTag("preview")) {
            if (project.clips.isNotEmpty()) {
                val (bufferW, bufferH) = vm.previewSize
                // Without a fixed buffer the paused picture jumps out of place when a panel makes the view smaller.
                AndroidView(
                    factory = { SurfaceView(it).also(vm::attach) },
                    update = { it.holder.setFixedSize(bufferW, bufferH) },
                    modifier = Modifier.fillMaxSize(),
                )
                Overlay(vm, onEdit)
            } else {
                Box(
                    Modifier.fillMaxSize().background(Panel).clickable(remember { MutableInteractionSource() }, null, onClick = onEmpty),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(label("Chạm để thêm video hoặc ảnh", "Tap to add videos or photos"), color = Muted, fontSize = 14.sp)
                }
            }
        }
    }
}

@Composable
private fun Overlay(vm: EditorViewModel, onEdit: (Long) -> Unit) {
    val context = LocalContext.current
    val paint = remember { Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG) }
    val outline = remember { Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; color = android.graphics.Color.WHITE } }
    val project by rememberUpdatedState(vm.project)
    val captions = remember(vm.project.clips) { captionLanes(vm.project.timedCaptions()) }
    val lanes by rememberUpdatedState(captions)
    val edit by rememberUpdatedState(onEdit)

    Canvas(
        Modifier.fillMaxSize().pointerInput(Unit) {
            awaitEachGesture {
                val down = awaitFirstDown(requireUnconsumed = false)
                val width = size.width
                val height = size.height
                // What is under the finger: the last drawn one wins. A small one gets a finger-sized area.
                val reach = 24.dp.toPx()
                val shown = place(context, project, vm.positionMs, width, height) + placeCaptions(context, project.captionStyle, lanes, vm.positionMs, width, height)
                val hit = shown.lastOrNull {
                    val rx = max(it.w * it.scale / 2, reach)
                    val ry = max(it.h * it.scale / 2, reach)
                    hypot((down.position.x - it.cx) / rx, (down.position.y - it.cy) / ry) <= 1.2f
                }
                val again = hit != null && vm.selectedId == hit.id
                if (hit != null) {
                    vm.pause()
                    vm.selectedId = hit.id
                }
                val target = vm.selectedId?.let { project.layer(it) }
                val line = vm.selectedId?.let { id -> lanes.any { lane -> lane.any { it.id == id } } } == true
                // A drag, a pinch or a twist on the video itself moves, zooms and turns the picture.
                val under = project.clips.getOrNull(project.indexAt(vm.positionMs))
                val picture = if (target == null && !line && (vm.selectedId == null || vm.selectedId == under?.id)) under else null
                var turned = picture?.tilt ?: 0f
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
                            vm.live { p ->
                                p.update(picture.id) {
                                    it.copy(
                                        zoom = (it.zoom * zoom).coerceIn(0.2f, 6f),
                                        panX = (it.panX + pan.x / width).coerceIn(-1.5f, 1.5f),
                                        panY = (it.panY + pan.y / height).coerceIn(-1.5f, 1.5f),
                                        tilt = settledAngle(turned),
                                    )
                                }
                            }
                        }
                    }
                    event.changes.forEach { if (it.positionChange() != androidx.compose.ui.geometry.Offset.Zero) it.consume() }
                }
                if (changed) vm.commit()
                else if (moved < viewConfiguration.touchSlop) {
                    // A second tap on a title or a caption opens its text.
                    if (hit != null) {
                        if (again) edit(hit.id)
                    } else if (target != null || line) vm.selectedId = null
                    else vm.togglePlay()
                }
            }
        },
    ) {
        val ms = vm.positionMs
        val width = size.width.toInt()
        val height = size.height.toInt()
        if (width < 2 || height < 2) return@Canvas
        val current = vm.project
        val shown = place(context, current, ms, width, height) + placeCaptions(context, current.captionStyle, lanes, ms, width, height)
        shown.forEach { p ->
            stamp(paint, p)
            if (p.id == vm.selectedId) {
                drawIntoCanvas { canvas ->
                    val native = canvas.nativeCanvas
                    native.save()
                    native.translate(p.cx, p.cy)
                    native.rotate(p.rotation)
                    outline.strokeWidth = 1.5f * density
                    val halfW = p.w * p.scale / 2
                    val halfH = p.h * p.scale / 2
                    native.drawRect(-halfW, -halfH, halfW, halfH, outline)
                    native.restore()
                }
            }
        }
    }
}
