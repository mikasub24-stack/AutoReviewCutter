package app.atcut.editor

import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/*
 * How a clip comes in and leaves. These sums draw the small previews in the panel; the shader in Shaders.kt
 * does the same ones for the video, so change both together.
 * [u] runs right and [v] up, both 0..1. [away] is 0 when the picture is in place and 1 when it is gone.
 */

class AnimSample {
    var u = 0f
    var v = 0f
    var dim = 1f
    var white = 0f
    var warm = 0f
    var blur = 0f
    var split = 0f
    var hidden = false
}

private fun hash(x: Float, y: Float): Float {
    val s = sin(x * 12.9898f + y * 78.233f) * 43758.547f
    return s - floor(s)
}

private fun smooth(from: Float, to: Float, x: Float): Float {
    val t = ((x - from) / (to - from)).coerceIn(0f, 1f)
    return t * t * (3f - 2f * t)
}

fun animSample(anim: ClipAnim, away: Float, leaving: Boolean, time: Float, aspect: Float, u: Float, v: Float, s: AnimSample) {
    s.u = u
    s.v = v
    s.dim = 1f
    s.white = 0f
    s.warm = 0f
    s.blur = 0f
    s.split = 0f
    s.hidden = false
    val a = away.coerceIn(0f, 1f)
    if (anim == ClipAnim.NONE || a <= 0f) return
    val e = a * a
    val way = if (leaving) 1f else -1f
    var px = (u - 0.5f) * aspect
    var py = v - 0.5f
    var moveX = 0f
    var moveY = 0f
    var turn = 0f
    var sx = 1f
    var sy = 1f
    val tail = 1f - smooth(0.7f, 1f, a)
    val reach = sqrt(aspect * aspect + 1f) / 2f
    when (anim) {
        ClipAnim.NONE -> {}
        ClipAnim.FADE -> s.dim = 1f - a
        ClipAnim.ZOOM_IN -> { sx = if (leaving) 1f + 1.5f * e else 1f - 0.8f * e; sy = sx; s.dim = tail }
        ClipAnim.ZOOM_OUT -> { sx = if (leaving) 1f - 0.8f * e else 1f + 1.2f * e; sy = sx; s.dim = tail }
        ClipAnim.LEFT -> moveX = -way * e
        ClipAnim.RIGHT -> moveX = way * e
        ClipAnim.UP -> moveY = way * e
        ClipAnim.DOWN -> moveY = -way * e
        ClipAnim.SPIN -> { turn = way * e * 6.2831855f; sx = 1f - 0.7f * e; sy = sx; s.dim = tail }
        ClipAnim.ROLL -> { moveX = way * e; turn = -way * e * 4.712389f; s.dim = tail }
        ClipAnim.FLIP -> { sx = max(cos(a * 1.5707964f), 0.001f); sy = 1f + 0.25f * a * (u - 0.5f) * 2f; s.dim = 1f - smooth(0.85f, 1f, a) }
        ClipAnim.SQUASH -> { sy = max(1f - e, 0.001f); sx = 1f + 0.35f * e; s.dim = tail }
        ClipAnim.SHAKE -> {
            moveX = 0.07f * a * sin(time * 55f)
            moveY = 0.05f * a * cos(time * 47f)
            sx = 1f + 0.12f * a
            sy = sx
            s.dim = tail
        }
        ClipAnim.BOUNCE -> { moveY = a * (0.3f + 0.7f * abs(cos(a * 9.424778f))); s.dim = tail }
        ClipAnim.SWING -> { turn = 0.8f * a * sin(a * 10f); s.dim = tail }
        ClipAnim.CIRCLE -> s.hidden = sqrt(px * px + py * py) > (1f - a) * reach
        ClipAnim.DIAMOND -> s.hidden = abs(px) + abs(py) > (1f - a) * (aspect + 1f) / 2f
        ClipAnim.CLOCK -> {
            var angle = atan2(px, py) / 6.2831855f
            if (angle < 0f) angle += 1f
            s.hidden = angle > 1f - a
        }
        ClipAnim.WIPE -> s.hidden = u > 1f - a
        ClipAnim.DOOR -> s.hidden = abs(u - 0.5f) > (1f - a) * 0.5f
        ClipAnim.BLINDS -> s.hidden = v * 10f - floor(v * 10f) < a
        ClipAnim.STRIPES -> moveY = if (floor(u * 8f).toInt() % 2 == 0) e else -e
        ClipAnim.GRAINS -> s.hidden = hash(floor(u * aspect * 90f), floor(v * 90f)) < a
        ClipAnim.BLUR -> { s.blur = a; s.dim = tail }
        ClipAnim.FLASH -> s.white = e
        ClipAnim.LIGHT -> {
            s.warm = a * max(0f, 1f - abs(u + v * 0.4f - (a * 1.9f - 0.25f)) * 2.2f)
            s.white = smooth(0.6f, 1f, a)
        }
        ClipAnim.TV -> {
            sy = max(1f - smooth(0f, 0.7f, a), 0.004f)
            sx = max(1f - smooth(0.65f, 1f, a), 0.001f)
            s.white = smooth(0.3f, 0.8f, a) * 0.8f
            s.dim = 1f - smooth(0.92f, 1f, a)
        }
        ClipAnim.GLITCH -> {
            val band = floor(v * 24f)
            val tick = floor(time * 18f)
            if (hash(band, tick + 3f) < a) moveX = (hash(band, tick) - 0.5f) * a * 0.5f
            s.split = a * 0.04f
            s.dim = tail
        }
        ClipAnim.RGB -> { s.split = a * 0.09f; s.dim = 1f - e }
        ClipAnim.SWIRL -> {
            val twist = way * a * 7f * max(0f, 1f - sqrt(px * px + py * py) / (reach * 2f))
            val c = cos(twist)
            val n = sin(twist)
            val x = c * px - n * py
            py = n * px + c * py
            px = x
            s.dim = 1f - e
        }
        ClipAnim.PIXEL -> {
            val cell = 0.002f + 0.1f * e
            px = (floor(px / cell) + 0.5f) * cell
            py = (floor(py / cell) + 0.5f) * cell
            s.dim = tail
        }
    }
    if (s.hidden) return
    px -= moveX * aspect
    py -= moveY
    if (turn != 0f) {
        // Swinging hangs from the middle of the top edge; everything else turns around the middle.
        val pivot = if (anim == ClipAnim.SWING) 0.5f else 0f
        val c = cos(-turn)
        val n = sin(-turn)
        val y = py - pivot
        val x = c * px - n * y
        py = n * px + c * y + pivot
        px = x
    }
    px /= sx
    py /= sy
    s.u = px / aspect + 0.5f
    s.v = py + 0.5f
    s.hidden = s.u < 0f || s.u > 1f || s.v < 0f || s.v > 1f
}

/** One picture of the preview: [source] (ARGB, top row first) as it looks with the clip [away] from its place. */
fun animFrame(source: IntArray, width: Int, height: Int, anim: ClipAnim, away: Float, leaving: Boolean, time: Float, out: IntArray = IntArray(width * height)): IntArray {
    val s = AnimSample()
    val aspect = width.toFloat() / height
    fun at(u: Float, v: Float): Int {
        val x = (u * width).toInt().coerceIn(0, width - 1)
        val y = ((1f - v) * height).toInt().coerceIn(0, height - 1)
        return source[y * width + x]
    }
    for (y in 0 until height) {
        for (x in 0 until width) {
            val u = (x + 0.5f) / width
            val v = 1f - (y + 0.5f) / height
            animSample(anim, away, leaving, time, aspect, u, v, s)
            if (s.hidden) {
                out[y * width + x] = 0xFF000000.toInt()
                continue
            }
            val middle = at(s.u, s.v)
            var r = (middle shr 16 and 255).toFloat()
            var g = (middle shr 8 and 255).toFloat()
            var b = (middle and 255).toFloat()
            if (s.blur > 0f) {
                val reach = s.blur * 0.08f
                for ((du, dv) in listOf(reach to 0f, -reach to 0f, 0f to reach, 0f to -reach)) {
                    val c = at(s.u + du, s.v + dv)
                    r += c shr 16 and 255
                    g += c shr 8 and 255
                    b += c and 255
                }
                r /= 5f
                g /= 5f
                b /= 5f
            }
            if (s.split > 0f) {
                r = (at(s.u + s.split, s.v) shr 16 and 255).toFloat()
                b = (at(s.u - s.split, s.v) and 255).toFloat()
            }
            r += 255f * s.warm
            g += 190f * s.warm
            b += 100f * s.warm
            r += (255f - r) * s.white
            g += (255f - g) * s.white
            b += (255f - b) * s.white
            val cr = min(255, (r * s.dim).toInt())
            val cg = min(255, (g * s.dim).toInt())
            val cb = min(255, (b * s.dim).toInt())
            out[y * width + x] = (0xFF shl 24) or (cr shl 16) or (cg shl 8) or cb
        }
    }
    return out
}
