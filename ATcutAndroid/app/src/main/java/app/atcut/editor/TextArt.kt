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
    "alata" to "Alata", "alegreya" to "Alegreya", "alexbrush" to "Alex Brush", "allura" to "Allura", "amaticsc" to "Amatic",
    "baijamjuree" to "Bai Jamjuree", "ballet" to "Ballet", "barlowcondensed" to "Barlow", "bungee" to "Bungee", "bungeeshade" to "Bungee bóng",
    "calistoga" to "Calistoga", "carattere" to "Carattere", "chakrapetch" to "Chakra", "charm" to "Charm", "charmonman" to "Charmonman",
    "coiny" to "Coiny", "comfortaa" to "Comfortaa", "corinthia" to "Corinthia", "ephesis" to "Ephesis", "fuzzybubbles" to "Fuzzy",
    "greatvibes" to "Great Vibes", "italianno" to "Italianno", "itim" to "Itim", "lemonada" to "Lemonada", "lovelight" to "Love Light", "mali" to "Mali",
    "meaculpa" to "Mea Culpa", "mitr" to "Mitr", "moondance" to "Moon Dance", "pattaya" to "Pattaya", "playball" to "Playball",
    "protestriot" to "Protest Riot", "puppiesplay" to "Puppies Play", "quicksand" to "Quicksand", "rowdies" to "Rowdies", "sairastencilone" to "Stencil",
    "sedgwickave" to "Graffiti", "sriracha" to "Sriracha", "stylescript" to "Style Script", "tiltneon" to "Neon", "twinklestar" to "Twinkle",
    "vt323" to "Pixel", "waterbrush" to "Water Brush", "windsong" to "WindSong", "yesevaone" to "Yeseva",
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
            letterSpacing = style.spacing.coerceIn(-0.05f, 0.6f)
            isFakeBoldText = style.bold
            textSkewX = if (style.italic) -0.22f else 0f
            isUnderlineText = style.underline
        }
        val em = fill.textSize
        val strokeWidth = em * style.strokeWidth.coerceIn(0f, 0.4f)
        val lines = wrap(text, fill, maxWidth.toFloat())
        val metrics = fill.fontMetrics
        val single = (metrics.descent - metrics.ascent) * 1.02f
        val lineHeight = single * style.leading.coerceIn(0.7f, 2f)
        val widths = lines.map { fill.measureText(it) }
        val textWidth = widths.maxOrNull() ?: 0f
        val textHeight = single + lineHeight * (lines.size - 1)
        // Room for the outline, a glow or a shadow, and leaning letters.
        val pad = em * (if (style.effect == TextFx.NONE) 0.3f else 0.55f) + strokeWidth + if (style.italic) em * 0.2f else 0f
        val bubble = BubbleArt.of(style.bubble, textWidth, textHeight, em)
        // Around the middle of the block of text, which is at (0, 0).
        val area = bubble?.bounds ?: RectF(-textWidth / 2, -textHeight / 2, textWidth / 2, textHeight / 2)
        val width = ceil(area.width() + pad * 2).toInt().coerceIn(2, 4096)
        val height = ceil(area.height() + pad * 2).toInt().coerceIn(2, 4096)
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        val canvas = android.graphics.Canvas(bitmap)
        val middleX = pad - area.left
        val middleY = pad - area.top
        val top = middleY - textHeight / 2
        val lefts = widths.map {
            when (style.align) {
                0 -> middleX - textWidth / 2
                2 -> middleX + textWidth / 2 - it
                else -> middleX - it / 2
            }
        }

        if (bubble != null) {
            canvas.save()
            canvas.translate(middleX, middleY)
            bubble.draw(canvas, style.bubbleColor, em)
            canvas.restore()
        }
        val marker = style.bubble == Bubble.MARKER
        if (style.box != 0 || marker) {
            val box = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = if (marker) (style.bubbleColor and 0xFFFFFF) or 0xC8000000.toInt() else style.box }
            val radius = em * if (marker) 0.06f else 0.25f
            lines.forEachIndexed { i, _ ->
                val left = lefts[i] - em * 0.25f
                val right = lefts[i] + widths[i] + em * 0.25f
                val lineTop = top + i * lineHeight - em * 0.04f
                if (marker) {
                    canvas.save()
                    canvas.rotate(-1.2f, middleX, lineTop + single / 2)
                    canvas.drawRect(left, lineTop + single * 0.28f, right, lineTop + single * 0.92f, box)
                    canvas.restore()
                } else canvas.drawRoundRect(RectF(left, lineTop, right, lineTop + single + em * 0.08f), radius, radius, box)
            }
        }

        var drawn = 0
        var wordIndex = 0
        lines.forEachIndexed { i, line ->
            val left = lefts[i]
            val base = top + i * lineHeight - metrics.ascent
            val visible = line.take(max(0, min(line.length, shown - drawn)))
            drawn += line.length + 1
            if (visible.isEmpty()) return@forEachIndexed
            val pens = TextPens.of(style, fill, strokeWidth, widths[i])
            if (highlightWord < 0) {
                pens.forEach { it.draw(canvas, visible, left, base) }
            } else {
                var at = 0
                for (word in visible.split(' ')) {
                    if (word.isNotEmpty()) {
                        val x = left + fill.measureText(visible.substring(0, at))
                        if (wordIndex == highlightWord) {
                            pens.forEach { pen -> if (pen.face) pen.tinted(highlight).draw(canvas, word, x, base) else pen.draw(canvas, word, x, base) }
                        } else {
                            pens.forEach { it.draw(canvas, word, x, base) }
                        }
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
            LayerKind.STICKER -> render(context, layer.text, layer.style.copy(strokeWidth = 0f, box = 0, shadow = false, effect = TextFx.NONE, bubble = Bubble.NONE, underline = false), short * 0.16f * layer.scale, frameWidth * 3)
            LayerKind.TEXT -> render(context, layer.text, layer.style, short * 0.075f * layer.scale, (frameWidth * 0.9f * max(1f, layer.scale)).toInt(), reveal = reveal)
        }
    }

    fun caption(context: Context, cap: TimedCap, style: CaptionStyle, frameWidth: Int, frameHeight: Int, ms: Long, reveal: Float = 1f): Bitmap = render(
        context, cap.shown, style.style, min(frameWidth, frameHeight) * 0.062f * style.size, (frameWidth * 0.86f).toInt(),
        if (style.karaoke) activeWord(cap, ms) else -1, style.highlight, reveal,
    )
}
