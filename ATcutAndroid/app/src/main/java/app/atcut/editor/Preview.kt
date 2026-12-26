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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min

/* The video with titles, stickers and captions on top. Layers can be dragged, pinched and turned with two fingers. */

private class Placed(val id: Long, val bitmap: Bitmap, val cx: Float, val cy: Float, val scale: Float, val rotation: Float, val alpha: Float)

/** Where every visible layer goes, in the pixels of a [width] x [height] box. */
private fun place(context: android.content.Context, project: Project, ms: Long, width: Int, height: Int): List<Placed> =
    project.layers.filter { ms >= it.startMs && ms < it.endMs }.map { layer ->
        val pose = poseAt(layer.anim, ms - layer.startMs, layer.durationMs)
        val bitmap = TextArt.layer(context, layer, width, height, pose.reveal)
        Placed(layer.id, bitmap, (layer.x + pose.dx) * width, (layer.y + pose.dy) * height, pose.scale, layer.rotation + pose.rotation, pose.alpha)
    }

private fun DrawScope.stamp(paint: Paint, p: Placed) {
    drawIntoCanvas { canvas ->
        val native = canvas.nativeCanvas
        native.save()
        native.translate(p.cx, p.cy)
        native.rotate(p.rotation)
        native.scale(p.scale, p.scale)
        paint.alpha = (p.alpha.coerceIn(0f, 1f) * 255).toInt()
        native.drawBitmap(p.bitmap, -p.bitmap.width / 2f, -p.bitmap.height / 2f, paint)
        native.restore()
    }
}

@Composable
fun Preview(vm: EditorViewModel, modifier: Modifier = Modifier, onEmpty: () -> Unit) {
    val project = vm.project
    BoxWithConstraints(modifier.background(Color.Black), contentAlignment = Alignment.Center) {
        val ratio = project.ratio.w.toFloat() / project.ratio.h
        val maxW = constraints.maxWidth.toFloat()
        val maxH = constraints.maxHeight.toFloat()
        val w = min(maxW, maxH * ratio)
        val h = w / ratio
        val density = LocalDensity.current
        val size = with(density) { Modifier.size(w.toDp(), h.toDp()) }
        Box(size.clipToBounds()) {
            if (project.clips.isNotEmpty()) {
                AndroidView(factory = { SurfaceView(it).also(vm::attach) }, modifier = Modifier.fillMaxSize())
                Overlay(vm)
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
private fun Overlay(vm: EditorViewModel) {
    val context = LocalContext.current
    val paint = remember { Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG) }
    val outline = remember { Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; color = android.graphics.Color.WHITE } }
    val project by rememberUpdatedState(vm.project)
    val captions = remember(vm.project.clips) { vm.project.timedCaptions() }
    val lines by rememberUpdatedState(captions)

    Canvas(
        Modifier.fillMaxSize().pointerInput(Unit) {
            awaitEachGesture {
                val down = awaitFirstDown(requireUnconsumed = false)
                val width = size.width
                val height = size.height
                // The layer under the finger: the last drawn one wins. A small one gets a finger-sized area.
                val reach = 24.dp.toPx()
                val hit = place(context, project, vm.positionMs, width, height).lastOrNull {
                    val rx = max(it.bitmap.width * it.scale / 2, reach)
                    val ry = max(it.bitmap.height * it.scale / 2, reach)
                    hypot((down.position.x - it.cx) / rx, (down.position.y - it.cy) / ry) <= 1.2f
                }
                if (hit != null) {
                    vm.pause()
                    vm.selectedId = hit.id
                }
                val target = vm.selectedId?.let { project.layer(it) }
                var moved = 0f
                var changed = false
                while (true) {
                    val event = awaitPointerEvent()
                    if (event.changes.none { it.pressed }) break
                    if (target == null) continue
                    val pan = event.calculatePan()
                    val zoom = event.calculateZoom()
                    val turn = event.calculateRotation()
                    moved += pan.getDistance()
                    val two = event.changes.count { it.pressed } > 1
                    if (hit == null && !two) continue
                    if (moved > viewConfiguration.touchSlop || two) {
                        changed = true
                        vm.live { p ->
                            p.updateLayer(target.id) {
                                it.copy(
                                    x = (it.x + pan.x / width).coerceIn(0f, 1f),
                                    y = (it.y + pan.y / height).coerceIn(0f, 1f),
                                    scale = (it.scale * zoom).coerceIn(0.2f, 6f),
                                    rotation = it.rotation + turn,
                                )
                            }
                        }
                    }
                    event.changes.forEach { if (it.positionChange() != androidx.compose.ui.geometry.Offset.Zero) it.consume() }
                }
                if (changed) vm.commit()
                else if (hit == null && moved < viewConfiguration.touchSlop) {
                    if (vm.selectedId != null && project.layer(vm.selectedId) != null) vm.selectedId = null else vm.togglePlay()
                }
            }
        },
    ) {
        val ms = vm.positionMs
        val width = size.width.toInt()
        val height = size.height.toInt()
        if (width < 2 || height < 2) return@Canvas
        val current = vm.project
        place(context, current, ms, width, height).forEach { p ->
            stamp(paint, p)
            if (p.id == vm.selectedId) {
                drawIntoCanvas { canvas ->
                    val native = canvas.nativeCanvas
                    native.save()
                    native.translate(p.cx, p.cy)
                    native.rotate(p.rotation)
                    outline.strokeWidth = 1.5f * density
                    val halfW = p.bitmap.width * p.scale / 2
                    val halfH = p.bitmap.height * p.scale / 2
                    native.drawRect(-halfW, -halfH, halfW, halfH, outline)
                    native.restore()
                }
            }
        }
        val cap = lines.firstOrNull { ms >= it.startMs && ms < it.endMs }
        if (cap != null) {
            val style = current.captionStyle
            val pose = poseAt(style.anim, ms - cap.startMs, cap.endMs - cap.startMs)
            val bitmap = TextArt.caption(context, cap, style, width, height, ms, pose.reveal)
            stamp(paint, Placed(-1, bitmap, (0.5f + pose.dx) * width, (style.y + pose.dy) * height, pose.scale, pose.rotation, pose.alpha))
        }
    }
}
