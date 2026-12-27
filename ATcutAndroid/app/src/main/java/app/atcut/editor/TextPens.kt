package app.atcut.editor

import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader

/* The layers of ink a line of text is drawn with: outlines, glows, depth and colour blends. */

/** One layer, shifted by ([dx], [dy]). [face] marks the layer that carries the letters' own colour. */
class Pen(private val paint: Paint, private val dx: Float = 0f, private val dy: Float = 0f, val face: Boolean = false) {
    fun draw(canvas: Canvas, text: String, x: Float, y: Float) {
        canvas.save()
        // Colour blends are measured from the start of the line, so that is where the origin goes.
        canvas.translate(x, y)
        canvas.drawText(text, dx, dy, paint)
        canvas.restore()
    }

    /** The same layer in another colour, for the word being said. */
    fun tinted(color: Int) = Pen(Paint(paint).apply { shader = null; this.color = color }, dx, dy, face)
}

object TextPens {
    private class Blend(val outline: Int, val colors: IntArray)

    private fun rgb(value: Long) = (value or 0xFF000000L).toInt()

    private fun colors(vararg values: Long) = IntArray(values.size) { rgb(values[it]) }

    private val blends = mapOf(
        TextFx.SUNSET to Blend(-1, colors(0xFFE14D, 0xFF7A3D, 0xFF3D7F)),
        TextFx.OCEAN to Blend(-1, colors(0x7DF9FF, 0x2E8BFF, 0x3B3BD6)),
        TextFx.CANDY to Blend(-1, colors(0xFF9AD5, 0xFF5FA2, 0xB45CFF)),
        TextFx.GOLD to Blend(rgb(0x5A3B00), colors(0xFFF4B0, 0xF5C542, 0xB8860B)),
        TextFx.SILVER to Blend(rgb(0x2A2E35), colors(0xFFFFFF, 0xC7CDD6, 0x7D8592)),
        TextFx.RAINBOW to Blend(-1, colors(0xFF3B4E, 0xFF9F1C, 0xFFE14D, 0x3DDC6D, 0x2EC5FF, 0x6B5BFF, 0xD24DFF)),
        TextFx.FIRE to Blend(rgb(0x3A0000), colors(0xFFF27A, 0xFF9A1F, 0xE0211B)),
        TextFx.ICE to Blend(rgb(0x0B3D66), colors(0xFFFFFF, 0xBDEBFF, 0x4FB4FF)),
        TextFx.LIME to Blend(rgb(0x083D1B), colors(0xF4FF6B, 0x7BE33B, 0x129E48)),
        TextFx.GRAPE to Blend(-1, colors(0xE7B8FF, 0x9B4DFF, 0x4B1FA6)),
    )

    /** Back to front. [fill] carries the font and size, [outlineWidth] the outline the person chose, [width] the line's length. */
    fun of(style: TextStyle, fill: Paint, outlineWidth: Float, width: Float): List<Pen> {
        val em = fill.textSize
        fun ink(color: Int, glow: Float = 0f, glowColor: Int = color) = Paint(fill).apply {
            this.color = color
            if (glow > 0f) setShadowLayer(glow, 0f, 0f, glowColor)
        }
        fun line(color: Int, thick: Float, glow: Float = 0f) = ink(color, glow).apply {
            this.style = Paint.Style.STROKE
            strokeWidth = thick
            strokeJoin = Paint.Join.ROUND
        }
        fun drop(paint: Paint) = paint.apply { setShadowLayer(em * 0.09f, 0f, em * 0.07f, 0xAA000000.toInt()) }

        fun neon(color: Int) = listOf(
            Pen(line(color, em * 0.08f, em * 0.4f)), Pen(line(color, em * 0.08f, em * 0.18f)), Pen(ink(-1), face = true),
        )

        fun deep(top: Int, side: Int) = (6 downTo 1).map { i ->
            Pen(ink(side).apply { this.style = Paint.Style.FILL_AND_STROKE; strokeWidth = em * 0.04f }, i * em * 0.018f, i * em * 0.018f)
        } + Pen(line(-1, em * 0.07f)) + Pen(ink(top), face = true)

        blends[style.effect]?.let { blend ->
            val across = style.effect == TextFx.RAINBOW
            val paint = ink(-1).apply {
                shader = if (across) LinearGradient(0f, 0f, width.coerceAtLeast(1f), 0f, blend.colors, null, Shader.TileMode.CLAMP)
                else LinearGradient(0f, -em * 0.82f, 0f, em * 0.12f, blend.colors, null, Shader.TileMode.CLAMP)
            }
            return listOf(Pen(drop(line(blend.outline, em * 0.17f))), Pen(paint, face = true))
        }
        return when (style.effect) {
            TextFx.NEON_PINK -> neon(rgb(0xFF2D9B))
            TextFx.NEON_BLUE -> neon(rgb(0x1EA7FF))
            TextFx.NEON_GREEN -> neon(rgb(0x2BF06B))
            TextFx.NEON_GOLD -> neon(rgb(0xFFB800))
            TextFx.DOUBLE -> listOf(Pen(drop(line(rgb(0x111111), em * 0.34f))), Pen(line(-1, em * 0.18f)), Pen(ink(rgb(0xFF4D5E)), face = true))
            TextFx.STICKER -> listOf(Pen(drop(line(-1, em * 0.4f))), Pen(ink(rgb(0x1E1E1E)), face = true))
            TextFx.COMIC -> listOf(
                Pen(line(rgb(0x000000), em * 0.2f), em * 0.09f, em * 0.11f), Pen(line(rgb(0x000000), em * 0.2f)), Pen(ink(rgb(0xFFE14D)), face = true),
            )
            TextFx.DEEP_RED -> deep(rgb(0xFF4D5E), rgb(0x7A0C17))
            TextFx.DEEP_BLUE -> deep(rgb(0x3EA0FF), rgb(0x0B2F6B))
            TextFx.RETRO -> listOf(
                Pen(ink(rgb(0xE4572E)), em * 0.11f, em * 0.11f), Pen(ink(rgb(0x17BEBB)), em * 0.055f, em * 0.055f), Pen(ink(rgb(0xFFF1D0)), face = true),
            )
            TextFx.HOLLOW -> listOf(Pen(drop(line(style.color, em * 0.055f)), face = true))
            TextFx.HOLLOW_NEON -> listOf(Pen(line(rgb(0x7DF9FF), em * 0.07f, em * 0.3f)), Pen(line(rgb(0x7DF9FF), em * 0.05f, em * 0.12f), face = true))
            TextFx.GLITCH -> listOf(
                Pen(ink(rgb(0x00F0FF)), -em * 0.06f, -em * 0.02f), Pen(ink(rgb(0xFF2B6A)), em * 0.06f, em * 0.02f), Pen(ink(-1), face = true),
            )
            TextFx.SOFT -> listOf(Pen(ink(-1, em * 0.45f)), Pen(ink(-1, em * 0.2f)), Pen(ink(-1), face = true))
            else -> {
                val pens = mutableListOf<Pen>()
                if (outlineWidth > 0) pens += Pen(line(style.stroke, outlineWidth * 2).also { if (style.shadow) drop(it) })
                pens += Pen(ink(style.color).also { if (style.shadow && outlineWidth <= 0f) drop(it) }, face = true)
                pens
            }
        }
    }
}
