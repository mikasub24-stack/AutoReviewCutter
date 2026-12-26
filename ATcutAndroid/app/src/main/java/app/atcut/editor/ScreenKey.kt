package app.atcut.editor

import kotlin.math.atan2
import kotlin.math.hypot

/* The colour rules of green screen removal; no Android here, so they are tested directly. */

/** How wide the soft edge between screen and subject is. */
const val KEY_SOFT = 0.08f

/** A colour without its brightness, as the two colour channels of video. */
fun chroma(color: Int): Pair<Float, Float> {
    val r = (color shr 16 and 255) / 255f
    val g = (color shr 8 and 255) / 255f
    val b = (color and 255) / 255f
    return (-0.169f * r - 0.331f * g + 0.5f * b) to (0.5f * r - 0.419f * g - 0.081f * b)
}

/**
 * How far from the screen colour still counts as screen; [level] is what the person chose, 0..1.
 * It stays short of the distance to grey, so white, black and grey clothes are never removed.
 */
fun keyThreshold(key: Int, level: Float): Float {
    val (u, v) = chroma(key)
    return hypot(u, v) * (0.25f + 0.5f * level.coerceIn(0f, 1f))
}

/** 0 where the pixel is the screen colour and goes away, 1 where it stays. */
fun keyKeep(color: Int, key: Int, level: Float): Float {
    val a = chroma(color)
    val b = chroma(key)
    val t = ((hypot(a.first - b.first, a.second - b.second) - keyThreshold(key, level)) / KEY_SOFT).coerceIn(0f, 1f)
    return t * t * (3 - 2 * t)
}

/** The screen colour of a picture: the strongest colour along its top and sides. Null when there is none. */
fun screenColorOf(pixels: IntArray, width: Int, height: Int): Int? {
    val bins = 24
    val count = IntArray(bins)
    val red = LongArray(bins)
    val green = LongArray(bins)
    val blue = LongArray(bins)
    var looked = 0
    val top = height / 6
    val side = width / 8
    for (y in 0 until height) for (x in 0 until width) {
        if (y >= top && x >= side && x < width - side) continue
        looked++
        val color = pixels[y * width + x]
        val (u, v) = chroma(color)
        if (hypot(u, v) < 0.12f) continue
        val bin = (((atan2(v, u) / (2 * Math.PI) + 1.0) % 1.0) * bins).toInt().coerceIn(0, bins - 1)
        count[bin]++
        red[bin] += (color shr 16 and 255).toLong()
        green[bin] += (color shr 8 and 255).toLong()
        blue[bin] += (color and 255).toLong()
    }
    // A shaded screen spreads over neighbouring hues, so a hue counts together with the two beside it.
    fun near(i: Int) = count[(i + bins - 1) % bins] + count[i] + count[(i + 1) % bins]
    val best = (0 until bins).maxByOrNull { near(it) * 2 + count[it] } ?: return null
    if (looked == 0 || near(best) < looked / 4) return null
    var n = 0L
    var r = 0L
    var g = 0L
    var b = 0L
    for (i in listOf((best + bins - 1) % bins, best, (best + 1) % bins)) {
        n += count[i]
        r += red[i]
        g += green[i]
        b += blue[i]
    }
    return (0xFF000000L or (r / n shl 16) or (g / n shl 8) or (b / n)).toInt()
}
