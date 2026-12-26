package app.atcut.editor

import kotlin.math.pow

/* 4x4 colour matrices (rows r, g, b, constant) used by filters, adjustments and the on-screen swatches. */
object ColorMath {
    val IDENTITY = floatArrayOf(
        1f, 0f, 0f, 0f,
        0f, 1f, 0f, 0f,
        0f, 0f, 1f, 0f,
        0f, 0f, 0f, 1f,
    )

    /** a applied after b. */
    fun times(a: FloatArray, b: FloatArray) = FloatArray(16) { i ->
        val row = i / 4
        val col = i % 4
        (0 until 4).map { a[row * 4 + it] * b[it * 4 + col] }.sum()
    }

    private fun saturation(s: Float): FloatArray {
        val r = 0.2126f * (1 - s)
        val g = 0.7152f * (1 - s)
        val b = 0.0722f * (1 - s)
        return floatArrayOf(r + s, g, b, 0f, r, g + s, b, 0f, r, g, b + s, 0f, 0f, 0f, 0f, 1f)
    }

    private fun levels(rGain: Float, gGain: Float, bGain: Float, rAdd: Float = 0f, gAdd: Float = 0f, bAdd: Float = 0f) =
        floatArrayOf(rGain, 0f, 0f, rAdd, 0f, gGain, 0f, gAdd, 0f, 0f, bGain, bAdd, 0f, 0f, 0f, 1f)

    private fun contrast(c: Float) = levels(c, c, c, (1 - c) / 2, (1 - c) / 2, (1 - c) / 2)

    private val sepia = floatArrayOf(
        0.393f, 0.769f, 0.189f, 0f,
        0.349f, 0.686f, 0.168f, 0f,
        0.272f, 0.534f, 0.131f, 0f,
        0f, 0f, 0f, 1f,
    )

    fun rows(filter: Filter): FloatArray = when (filter) {
        Filter.NONE -> IDENTITY
        Filter.VIVID -> times(contrast(1.1f), saturation(1.45f))
        Filter.BRIGHT -> levels(1.08f, 1.06f, 1.05f, 0.05f, 0.045f, 0.045f)
        Filter.CRISP -> times(contrast(1.18f), saturation(1.12f))
        Filter.WARM -> levels(1.1f, 1.02f, 0.88f, 0.02f)
        Filter.COOL -> levels(0.9f, 1f, 1.14f, 0f, 0f, 0.02f)
        Filter.SUNSET -> times(levels(1.18f, 0.96f, 0.82f, 0.03f, 0f, 0.02f), saturation(1.15f))
        Filter.GOLD -> times(levels(1.14f, 1.07f, 0.8f, 0.03f, 0.02f), contrast(1.05f))
        Filter.TEAL_ORANGE -> floatArrayOf(1.22f, -0.04f, -0.14f, 0f, -0.04f, 1.04f, 0.02f, 0f, -0.1f, 0.08f, 1.04f, 0.04f, 0f, 0f, 0f, 1f)
        Filter.CINEMA -> times(contrast(1.15f), levels(1.06f, 0.99f, 1.02f, -0.01f, 0.01f, 0.04f))
        Filter.KODAK -> times(levels(1.1f, 1.03f, 0.92f, 0.015f, 0.01f, 0.02f), times(contrast(1.1f), saturation(1.1f)))
        Filter.FUJI -> times(levels(0.96f, 1.05f, 1.02f, 0.01f, 0.02f, 0.03f), saturation(1.08f))
        Filter.FOOD -> times(levels(1.09f, 1.03f, 0.93f, 0.02f, 0.015f), times(contrast(1.06f), saturation(1.3f)))
        Filter.FOREST -> times(levels(0.93f, 1.08f, 0.93f, 0f, 0.01f), saturation(1.2f))
        Filter.SKY -> times(levels(0.93f, 1.02f, 1.18f, 0.01f, 0.01f, 0.02f), saturation(1.15f))
        Filter.PINK -> levels(1.1f, 0.96f, 1.04f, 0.05f, 0.02f, 0.05f)
        Filter.DREAM -> times(levels(1f, 0.98f, 1.08f, 0.09f, 0.07f, 0.11f), contrast(0.9f))
        Filter.MATTE -> times(levels(0.88f, 0.88f, 0.88f, 0.08f, 0.08f, 0.08f), saturation(0.85f))
        Filter.VINTAGE -> times(levels(1.05f, 0.98f, 0.82f, 0.08f, 0.05f, 0.04f), saturation(0.65f))
        Filter.FADE -> times(levels(0.82f, 0.82f, 0.82f, 0.12f, 0.12f, 0.12f), saturation(0.8f))
        Filter.SEPIA -> sepia
        Filter.MONO -> times(contrast(1.08f), saturation(0f))
        Filter.NOIR -> times(contrast(1.45f), saturation(0f))
        Filter.NIGHT -> times(levels(0.7f, 0.78f, 1.02f, 0f, 0f, 0.04f), saturation(0.75f))
    }

    fun adjust(a: Adjust): FloatArray {
        var m = IDENTITY
        if (a.exposure != 0f) {
            val g = 2f.pow(a.exposure * 0.8f)
            m = times(levels(g, g, g), m)
        }
        if (a.contrast != 0f) m = times(contrast(1f + a.contrast * 0.5f), m)
        if (a.saturation != 0f) m = times(saturation(1f + a.saturation), m)
        if (a.warmth != 0f) m = times(levels(1f + 0.14f * a.warmth, 1f + 0.02f * a.warmth, 1f - 0.14f * a.warmth), m)
        if (a.tint != 0f) m = times(levels(1f + 0.06f * a.tint, 1f - 0.12f * a.tint, 1f + 0.06f * a.tint), m)
        if (a.brightness != 0f) m = times(levels(1f, 1f, 1f, a.brightness * 0.25f, a.brightness * 0.25f, a.brightness * 0.25f), m)
        if (a.fade != 0f) {
            val k = 1f - 0.25f * a.fade
            m = times(levels(k, k, k, 0.18f * a.fade, 0.18f * a.fade, 0.18f * a.fade), m)
        }
        return m
    }

    /** Filter at [strength], then the manual adjustments. */
    fun matrix(filter: Filter, strength: Float, adjust: Adjust): FloatArray {
        val f = rows(filter)
        val mixed = FloatArray(16) { IDENTITY[it] + (f[it] - IDENTITY[it]) * strength.coerceIn(0f, 1f) }
        return times(adjust(adjust), mixed)
    }

    /** Column-major copy, the layout the video pipeline expects. */
    fun columns(rows: FloatArray) = FloatArray(16) { rows[(it % 4) * 4 + it / 4] }

    fun apply(rows: FloatArray, r: Float, g: Float, b: Float): FloatArray = FloatArray(3) { i ->
        (rows[i * 4] * r + rows[i * 4 + 1] * g + rows[i * 4 + 2] * b + rows[i * 4 + 3]).coerceIn(0f, 1f)
    }
}
