package app.atcut.editor

import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin

/* The shapes behind a title, built around its block of text (whose middle is at 0, 0). */
class BubbleShape(val bounds: RectF, val draw: (Canvas, Int, Float) -> Unit)

object BubbleArt {
    /** A repeatable unevenness in -1..1. */
    private fun jitter(i: Int): Float = sin(i * 12.9898f) * 0.6f + sin(i * 78.233f) * 0.4f

    private fun polygon(points: List<Pair<Float, Float>>) = Path().apply {
        points.forEachIndexed { i, (x, y) -> if (i == 0) moveTo(x, y) else lineTo(x, y) }
        close()
    }

    private fun rounded(r: RectF, radius: Float) = Path().apply { addRoundRect(r, radius, radius, Path.Direction.CW) }

    private fun Path.plus(other: Path) = apply { op(other, Path.Op.UNION) }

    private fun star(rx: Float, ry: Float, points: Int, inner: Float, uneven: Float) = polygon(
        (0 until points * 2).map { i ->
            val a = (i * PI / points - PI / 2).toFloat()
            val r = (if (i % 2 == 0) 1f else inner) * (1f + uneven * jitter(i))
            cos(a) * rx * r to sin(a) * ry * r
        },
    )

    /** A solid shape: filled, with a thin darker edge so that it shows on a picture of any colour. */
    private fun solid(path: Path): BubbleShape {
        val bounds = RectF().also { path.computeBounds(it, true) }
        return BubbleShape(bounds) { canvas, color, em ->
            val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }
            paint.setShadowLayer(em * 0.12f, 0f, em * 0.08f, 0x66000000)
            canvas.drawPath(path, paint)
            paint.clearShadowLayer()
            paint.style = Paint.Style.STROKE
            paint.strokeWidth = em * 0.05f
            paint.strokeJoin = Paint.Join.ROUND
            paint.color = 0x55000000
            canvas.drawPath(path, paint)
        }
    }

    private fun lines(path: Path, thick: (Float) -> Float, em: Float): BubbleShape {
        val bounds = RectF().also { path.computeBounds(it, true) }.apply { inset(-thick(em), -thick(em)) }
        return BubbleShape(bounds) { canvas, color, size ->
            val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                style = Paint.Style.STROKE
                strokeWidth = thick(size)
                strokeCap = Paint.Cap.ROUND
                strokeJoin = Paint.Join.ROUND
                this.color = color
            }
            canvas.drawPath(path, paint)
        }
    }

    /** The shape around a block of text [w] by [h] with letters [em] high; null when there is nothing behind it. */
    fun of(kind: Bubble, w: Float, h: Float, em: Float): BubbleShape? {
        val hw = w / 2
        val hh = h / 2
        fun body(px: Float, py: Float) = RectF(-hw - em * px, -hh - em * py, hw + em * px, hh + em * py)
        return when (kind) {
            Bubble.NONE, Bubble.MARKER -> null
            Bubble.ROUND -> solid(rounded(body(0.55f, 0.3f), em * 0.35f))
            Bubble.PILL -> body(0.8f, 0.3f).let { solid(rounded(it, it.height() / 2)) }
            Bubble.SPEECH, Bubble.SPEECH_SIDE -> {
                val r = body(0.6f, 0.35f)
                val at = if (kind == Bubble.SPEECH) -r.width() * 0.18f else r.width() * 0.28f
                val tip = if (kind == Bubble.SPEECH) -em * 0.35f else em * 0.5f
                solid(rounded(r, em * 0.55f).plus(polygon(listOf(at - em * 0.4f to r.bottom - em * 0.1f, at + em * 0.4f to r.bottom - em * 0.1f, at + tip to r.bottom + em * 0.75f))))
            }
            Bubble.CLOUD, Bubble.THOUGHT -> {
                val r = body(0.55f, 0.3f)
                val path = rounded(r, em * 0.4f)
                val bump = em * 0.55f
                val across = max(3, (r.width() / (bump * 1.3f)).toInt())
                for (i in 0 until across) {
                    val x = r.left + r.width() * (i + 0.5f) / across
                    path.plus(Path().apply { addCircle(x, r.top, bump * (1f + 0.15f * jitter(i)), Path.Direction.CW) })
                    path.plus(Path().apply { addCircle(x, r.bottom, bump * (1f + 0.15f * jitter(i + 31)), Path.Direction.CW) })
                }
                path.plus(Path().apply { addCircle(r.left, 0f, max(bump, r.height() * 0.36f), Path.Direction.CW) })
                path.plus(Path().apply { addCircle(r.right, 0f, max(bump, r.height() * 0.36f), Path.Direction.CW) })
                if (kind == Bubble.THOUGHT) {
                    path.addCircle(-hw * 0.5f, r.bottom + em * 0.85f, em * 0.24f, Path.Direction.CW)
                    path.addCircle(-hw * 0.5f - em * 0.45f, r.bottom + em * 1.3f, em * 0.14f, Path.Direction.CW)
                }
                solid(path)
            }
            Bubble.OVAL -> solid(Path().apply { addOval(RectF(-hw * 1.35f - em * 0.35f, -hh * 1.45f - em * 0.25f, hw * 1.35f + em * 0.35f, hh * 1.45f + em * 0.25f), Path.Direction.CW) })
            Bubble.BURST -> solid(star(hw * 1.55f + em, hh * 1.9f + em, 16, 0.82f, 0f))
            Bubble.SPIKES -> solid(star(hw * 1.6f + em * 1.1f, hh * 2f + em * 1.1f, 13, 0.72f, 0.16f))
            Bubble.RIBBON -> {
                val r = body(0.45f, 0.2f)
                val end = em * 1.1f
                solid(polygon(listOf(r.left - end to r.top, r.right + end to r.top, r.right + end * 0.45f to 0f, r.right + end to r.bottom, r.left - end to r.bottom, r.left - end * 0.45f to 0f)))
            }
            Bubble.TAG -> {
                val r = body(0.35f, 0.3f)
                val point = em * 1.1f
                val path = polygon(listOf(r.left - point to 0f, r.left to r.top, r.right to r.top, r.right to r.bottom, r.left to r.bottom))
                path.op(Path().apply { addCircle(r.left - point * 0.3f, 0f, em * 0.14f, Path.Direction.CW) }, Path.Op.DIFFERENCE)
                solid(path)
            }
            Bubble.ARROW -> {
                val r = body(0.45f, 0.25f)
                val head = em * 1.2f
                solid(polygon(listOf(r.left to r.top, r.right to r.top, r.right to r.top - em * 0.35f, r.right + head to 0f, r.right to r.bottom + em * 0.35f, r.right to r.bottom, r.left to r.bottom)))
            }
            Bubble.SLANT -> {
                val r = body(0.45f, 0.2f)
                val lean = r.height() * 0.28f
                solid(polygon(listOf(r.left - lean / 2 to r.bottom, r.left + lean / 2 to r.top, r.right + lean / 2 to r.top, r.right - lean / 2 to r.bottom)))
            }
            Bubble.HEXAGON -> {
                val r = body(0.3f, 0.25f)
                val point = r.height() * 0.42f
                solid(polygon(listOf(r.left - point to 0f, r.left to r.top, r.right to r.top, r.right + point to 0f, r.right to r.bottom, r.left to r.bottom)))
            }
            Bubble.BRUSH -> {
                val r = body(0.6f, 0.25f)
                val steps = max(8, (r.width() / (em * 0.5f)).toInt())
                val top = (0..steps).map { r.left + r.width() * it / steps to r.top + em * 0.16f * jitter(it) }
                val bottom = (steps downTo 0).map { r.left + r.width() * it / steps to r.bottom + em * 0.16f * jitter(it + 57) }
                val right = listOf(r.right + em * 0.45f to -r.height() * 0.2f, r.right to 0f, r.right + em * 0.3f to r.height() * 0.22f)
                val left = listOf(r.left - em * 0.4f to r.height() * 0.24f, r.left to 0f, r.left - em * 0.35f to -r.height() * 0.2f)
                solid(polygon(top + right + bottom + left))
            }
            Bubble.STICKY -> {
                val r = body(0.65f, 0.6f)
                val fold = em * 0.7f
                val sheet = polygon(listOf(r.left to r.top, r.right to r.top, r.right to r.bottom - fold, r.right - fold to r.bottom, r.left to r.bottom))
                val flap = polygon(listOf(r.right to r.bottom - fold, r.right - fold to r.bottom - fold, r.right - fold to r.bottom))
                val base = solid(sheet)
                BubbleShape(base.bounds) { canvas, color, size ->
                    base.draw(canvas, color, size)
                    canvas.drawPath(flap, Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = 0x33000000 })
                }
            }
            Bubble.FRAME -> lines(Path().apply { addRect(body(0.55f, 0.35f), Path.Direction.CW) }, { it * 0.1f }, em)
            Bubble.CORNERS -> {
                val r = body(0.55f, 0.35f)
                val arm = em * 0.7f
                lines(
                    Path().apply {
                        moveTo(r.left, r.top + arm); lineTo(r.left, r.top); lineTo(r.left + arm, r.top)
                        moveTo(r.right - arm, r.top); lineTo(r.right, r.top); lineTo(r.right, r.top + arm)
                        moveTo(r.right, r.bottom - arm); lineTo(r.right, r.bottom); lineTo(r.right - arm, r.bottom)
                        moveTo(r.left + arm, r.bottom); lineTo(r.left, r.bottom); lineTo(r.left, r.bottom - arm)
                    },
                    { it * 0.14f }, em,
                )
            }
            Bubble.HEART -> {
                // The text sits in the wide upper half.
                val sx = hw * 1.45f + em * 0.9f
                val sy = max(hh * 2.2f + em * 1.2f, sx * 0.72f)
                solid(
                    Path().apply {
                        moveTo(0f, -sy * 0.62f)
                        cubicTo(sx * 0.35f, -sy * 1.15f, sx * 1.25f, -sy * 0.8f, sx * 1.05f, -sy * 0.05f)
                        cubicTo(sx * 0.92f, sy * 0.45f, sx * 0.3f, sy * 0.75f, 0f, sy * 1.15f)
                        cubicTo(-sx * 0.3f, sy * 0.75f, -sx * 0.92f, sy * 0.45f, -sx * 1.05f, -sy * 0.05f)
                        cubicTo(-sx * 1.25f, -sy * 0.8f, -sx * 0.35f, -sy * 1.15f, 0f, -sy * 0.62f)
                        close()
                    },
                )
            }
        }
    }
}
