package app.atcut.editor

import androidx.compose.ui.geometry.Offset
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin

/** A box on the preview, turned [rotation] degrees clockwise around its middle; in the pixels of the frame. */
class Frame(val cx: Float, val cy: Float, val halfW: Float, val halfH: Float, val rotation: Float) {
    /**
     * Where the button of a corner goes: [sx] and [sy] are -1 or 1. It stays [inset] inside a frame of
     * [width] by [height], so that a big or far off box can still be worked.
     */
    fun corner(sx: Int, sy: Int, width: Float, height: Float, inset: Float): Offset {
        val a = Math.toRadians(rotation.toDouble())
        val x = sx * halfW
        val y = sy * halfH
        val atX = cx + (x * cos(a) - y * sin(a)).toFloat()
        val atY = cy + (x * sin(a) + y * cos(a)).toFloat()
        return Offset(atX.coerceIn(inset, (width - inset).coerceAtLeast(inset)), atY.coerceIn(inset, (height - inset).coerceAtLeast(inset)))
    }
}

/** The buttons on the corners of a picked title or picture, as in CapCut. */
enum class Corner(val sx: Int, val sy: Int, val mark: String) {
    DELETE(-1, -1, "✕"),
    EDIT(1, -1, "✎"),
    COPY(-1, 1, "⧉"),
    SCALE(1, 1, "⤢"),
}

/**
 * Where the picture of [clip] lies in a frame of [width] by [height], the same sums as [CanvasEffect].
 * [shape] is the width over the height of the file's picture as it is stored.
 */
fun pictureFrame(clip: Clip, shape: Float, canvas: Canvas, width: Float, height: Float): Frame {
    var source = if (clip.rotation % 180 == 0) shape else 1f / shape
    val crop = clip.crop
    source *= (1f - crop.left - crop.right).coerceAtLeast(0.05f) / (1f - crop.top - crop.bottom).coerceAtLeast(0.05f)
    val target = width / height
    val fitW = if (source > target) 1f else source / target
    val fitH = if (source > target) target / source else 1f
    val grow = if (canvas == Canvas.FILL) clip.zoom / min(fitW, fitH) else clip.zoom
    return Frame((0.5f + clip.panX) * width, (0.5f + clip.panY) * height, fitW * grow * width / 2, fitH * grow * height / 2, clip.tilt)
}
