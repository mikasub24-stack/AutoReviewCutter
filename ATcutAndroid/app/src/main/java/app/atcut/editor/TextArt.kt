package app.atcut.editor

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.util.LruCache
import kotlin.math.ceil
import kotlin.math.max
import kotlin.math.min

/* Draws titles, stickers and captions to bitmaps. The preview and the export use the same bitmaps, so they look the same. */

val FONTS = listOf(
    "bevietnam" to "Be Vietnam", "montserrat" to "Montserrat", "oswald" to "Oswald", "anton" to "Anton", "baloo" to "Baloo",
    "paytone" to "Paytone", "sigmar" to "Sigmar", "bangers" to "Bangers", "playfair" to "Playfair", "lobster" to "Lobster",
    "pacifico" to "Pacifico", "dancing" to "Dancing", "patrick" to "Patrick",
)

object TextArt {
    private val faces = HashMap<String, Typeface>()
    private val cache = object : LruCache<String, Bitmap>(48 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap) = value.allocationByteCount
    }

    @Synchronized
    fun face(context: Context, id: String): Typeface = faces.getOrPut(id) {
        runCatching { Typeface.createFromAsset(context.assets, "fonts/$id.ttf") }.getOrDefault(Typeface.DEFAULT_BOLD)
    }

    /**
     * [highlightWord] colours one word (karaoke captions); [reveal] below 1 shows only the first part (typewriter).
     * The layout is always that of the whole text, so nothing jumps while it appears.
     */
    fun render(context: Context, text: String, style: TextStyle, size: Float, maxWidth: Int, highlightWord: Int = -1, highlight: Int = 0, reveal: Float = 1f): Bitmap {
        val total = text.length
        val shown = ceil(total * reveal.coerceIn(0f, 1f)).toInt()
        val key = "$text|$style|${size.toInt()}|$maxWidth|$highlightWord|$highlight|$shown"
        synchronized(cache) { cache.get(key) }?.let { return it }

        val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = face(context, style.font)
            textSize = size.coerceAtLeast(6f)
        }
        val strokeWidth = fill.textSize * style.strokeWidth.coerceIn(0f, 0.4f)
        val lines = wrap(text, fill, maxWidth.toFloat())
        val metrics = fill.fontMetrics
        val lineHeight = (metrics.descent - metrics.ascent) * 1.02f
        val pad = fill.textSize * 0.3f + strokeWidth
        val width = ceil((lines.maxOfOrNull { fill.measureText(it) } ?: 0f) + pad * 2).toInt().coerceIn(2, 4096)
        val height = ceil(lineHeight * lines.size + pad * 2).toInt().coerceIn(2, 4096)
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        val canvas = android.graphics.Canvas(bitmap)

        if (style.box != 0) {
            val box = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = style.box }
            val radius = fill.textSize * 0.25f
            lines.forEachIndexed { i, line ->
                val w = fill.measureText(line) + fill.textSize * 0.5f
                val top = pad + i * lineHeight - fill.textSize * 0.04f
                canvas.drawRoundRect(RectF((width - w) / 2, top, (width + w) / 2, top + lineHeight + fill.textSize * 0.08f), radius, radius, box)
            }
        }

        val outline = Paint(fill).apply {
            this.style = Paint.Style.STROKE
            this.strokeWidth = strokeWidth * 2
            strokeJoin = Paint.Join.ROUND
            color = style.stroke
        }
        if (style.shadow) {
            val target = if (strokeWidth > 0) outline else fill
            target.setShadowLayer(fill.textSize * 0.09f, 0f, fill.textSize * 0.07f, 0xAA000000.toInt())
        }

        var drawn = 0
        var wordIndex = 0
        lines.forEachIndexed { i, line ->
            val left = (width - fill.measureText(line)) / 2
            val base = pad + i * lineHeight - metrics.ascent
            val visible = line.take(max(0, min(line.length, shown - drawn)))
            drawn += line.length + 1
            if (visible.isEmpty()) return@forEachIndexed
            if (strokeWidth > 0) canvas.drawText(visible, left, base, outline)
            if (highlightWord < 0) {
                fill.color = style.color
                canvas.drawText(visible, left, base, fill)
            } else {
                var at = 0
                for (word in visible.split(' ')) {
                    if (word.isNotEmpty()) {
                        fill.color = if (wordIndex == highlightWord) highlight else style.color
                        canvas.drawText(word, left + fill.measureText(visible.substring(0, at)), base, fill)
                        wordIndex++
                    }
                    at = min(visible.length, at + word.length + 1)
                }
            }
        }
        synchronized(cache) { cache.put(key, bitmap) }
        return bitmap
    }

    private fun wrap(text: String, paint: Paint, maxWidth: Float): List<String> {
        val lines = mutableListOf<String>()
        for (paragraph in text.split('\n')) {
            var line = ""
            for (word in paragraph.split(' ').filter { it.isNotEmpty() }) {
                var rest = word
                while (rest.length > 1 && paint.measureText(rest) > maxWidth) {
                    val n = paint.breakText(rest, true, maxWidth, null).coerceAtLeast(1)
                    if (line.isNotEmpty()) {
                        lines += line
                        line = ""
                    }
                    lines += rest.take(n)
                    rest = rest.drop(n)
                }
                val joined = if (line.isEmpty()) rest else "$line $rest"
                line = if (paint.measureText(joined) <= maxWidth || line.isEmpty()) joined else {
                    lines += line
                    rest
                }
            }
            lines += line
        }
        return lines.ifEmpty { listOf("") }
    }

    private fun image(context: Context, path: String, width: Int): Bitmap {
        val key = "img|$path|$width"
        synchronized(cache) { cache.get(key) }?.let { return it }
        val source = Media.loadBitmap(context, path, max(width, 2)) ?: return Bitmap.createBitmap(2, 2, Bitmap.Config.ARGB_8888)
        val scaled = Bitmap.createScaledBitmap(source, max(width, 2), max(2, source.height * max(width, 2) / source.width), true)
        synchronized(cache) { cache.put(key, scaled) }
        return scaled
    }

    /**
     * The picture of a layer for a frame of the given size (before the animation's move, zoom and fade).
     * [age] is how long the layer has been on screen, for moving stickers. Cover boxes have no picture.
     */
    fun layer(context: Context, layer: Layer, frameWidth: Int, frameHeight: Int, reveal: Float = 1f, age: Long = 0): Bitmap {
        val short = min(frameWidth, frameHeight)
        return when (layer.kind) {
            LayerKind.IMAGE -> image(context, Library.frameUri(context, layer.uri, age), (short * 0.5f * layer.scale).toInt().coerceIn(2, 4096))
            LayerKind.BLUR -> Bitmap.createBitmap(max(2, (frameWidth * layer.w * layer.scale).toInt()), max(2, (frameHeight * layer.h * layer.scale).toInt()), Bitmap.Config.ALPHA_8)
            LayerKind.VIDEO -> videoSize(layer, frameWidth.toFloat(), frameHeight.toFloat()).let { (w, h) -> Bitmap.createBitmap(max(2, w.toInt()), max(2, h.toInt()), Bitmap.Config.ALPHA_8) }
            LayerKind.STICKER -> render(context, layer.text, layer.style.copy(strokeWidth = 0f, box = 0, shadow = false), short * 0.16f * layer.scale, frameWidth * 3)
            LayerKind.TEXT -> render(context, layer.text, layer.style, short * 0.075f * layer.scale, (frameWidth * 0.9f * max(1f, layer.scale)).toInt(), reveal = reveal)
        }
    }

    fun caption(context: Context, cap: TimedCap, style: CaptionStyle, frameWidth: Int, frameHeight: Int, ms: Long, reveal: Float = 1f): Bitmap = render(
        context, cap.text, style.style, min(frameWidth, frameHeight) * 0.062f * style.size, (frameWidth * 0.86f).toInt(),
        if (style.karaoke) activeWord(cap, ms) else -1, style.highlight, reveal,
    )
}
