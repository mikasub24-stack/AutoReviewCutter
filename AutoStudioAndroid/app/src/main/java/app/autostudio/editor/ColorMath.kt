package app.autostudio.editor

/* 4x4 colour matrices (rows r, g, b, constant) used by filters and by the on-screen swatches. */
object ColorMath {
    private val IDENTITY = floatArrayOf(
        1f, 0f, 0f, 0f,
        0f, 1f, 0f, 0f,
        0f, 0f, 1f, 0f,
        0f, 0f, 0f, 1f,
    )

    /** a applied after b. */
    private fun times(a: FloatArray, b: FloatArray) = FloatArray(16) { i ->
        val row = i / 4
        val col = i % 4
        (0 until 4).map { a[row * 4 + it] * b[it * 4 + col] }.sum()
    }

    private fun saturation(s: Float): FloatArray {
        val r = 0.2126f * (1 - s)
        val g = 0.7152f * (1 - s)
        val b = 0.0722f * (1 - s)
        return floatArrayOf(
            r + s, g, b, 0f,
            r, g + s, b, 0f,
            r, g, b + s, 0f,
            0f, 0f, 0f, 1f,
        )
    }

    private fun levels(rGain: Float, gGain: Float, bGain: Float, rAdd: Float, gAdd: Float, bAdd: Float) = floatArrayOf(
        rGain, 0f, 0f, rAdd,
        0f, gGain, 0f, gAdd,
        0f, 0f, bGain, bAdd,
        0f, 0f, 0f, 1f,
    )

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
        Filter.WARM -> levels(1.1f, 1.02f, 0.88f, 0.02f, 0f, 0f)
        Filter.COOL -> levels(0.9f, 1f, 1.14f, 0f, 0f, 0.02f)
        Filter.MONO -> times(contrast(1.08f), saturation(0f))
        Filter.SEPIA -> sepia
        Filter.VINTAGE -> times(levels(1.05f, 0.98f, 0.82f, 0.08f, 0.05f, 0.04f), saturation(0.65f))
        Filter.CINEMA -> times(contrast(1.15f), levels(1.06f, 0.99f, 1.02f, -0.01f, 0.01f, 0.04f))
        Filter.BRIGHT -> levels(1.08f, 1.08f, 1.08f, 0.05f, 0.05f, 0.05f)
        Filter.FADE -> times(levels(0.82f, 0.82f, 0.82f, 0.12f, 0.12f, 0.12f), saturation(0.8f))
    }

    /** Column-major copy, the layout the video pipeline expects. */
    fun columns(rows: FloatArray) = FloatArray(16) { rows[(it % 4) * 4 + it / 4] }

    fun apply(rows: FloatArray, r: Float, g: Float, b: Float): FloatArray = FloatArray(3) { i ->
        (rows[i * 4] * r + rows[i * 4 + 1] * g + rows[i * 4 + 2] * b + rows[i * 4 + 3]).coerceIn(0f, 1f)
    }
}
