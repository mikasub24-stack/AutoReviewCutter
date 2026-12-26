package app.autostudio.editor

import java.util.concurrent.atomic.AtomicLong
import kotlin.math.roundToLong

/* Pure editing model: no Android types, so it can be tested on the JVM. */

enum class Filter { NONE, VIVID, WARM, COOL, MONO, SEPIA, VINTAGE, CINEMA, BRIGHT, FADE }

enum class Motion { NONE, ZOOM_IN, ZOOM_OUT, PAN, SHAKE, PULSE, SWING }

enum class Transition { NONE, FADE_BLACK, FLASH_WHITE, ZOOM, SLIDE }

enum class TextPos { TOP, CENTER, BOTTOM }

enum class Ratio(val w: Int, val h: Int, val label: String) {
    PORTRAIT(9, 16, "9:16"), LANDSCAPE(16, 9, "16:9"), SQUARE(1, 1, "1:1"), FEED(4, 5, "4:5")
}

const val MIN_CLIP_MS = 100L
const val TRANSITION_MS = 400L
val SPEEDS = listOf(0.3f, 0.5f, 1f, 1.5f, 2f, 3f)

private val ids = AtomicLong(1)
fun nextId(): Long = ids.getAndIncrement()
fun reserveId(used: Long) { ids.updateAndGet { maxOf(it, used + 1) } }

data class Clip(
    val uri: String,
    val sourceMs: Long,
    val startMs: Long = 0,
    val endMs: Long = sourceMs,
    val speed: Float = 1f,
    val volume: Float = 1f,
    val filter: Filter = Filter.NONE,
    val motion: Motion = Motion.NONE,
    val transition: Transition = Transition.NONE,
    val text: String = "",
    val textPos: TextPos = TextPos.BOTTOM,
    val textColor: Int = -1,
    val textSize: Float = 1f,
    val id: Long = nextId(),
) {
    /** Length on the timeline, after trimming and speed. */
    val durationMs: Long get() = ((endMs - startMs) / speed.toDouble()).roundToLong().coerceAtLeast(1)
}

data class Music(val uri: String, val name: String, val durationMs: Long, val volume: Float = 0.6f)

data class Project(
    val clips: List<Clip> = emptyList(),
    val music: Music? = null,
    val ratio: Ratio = Ratio.PORTRAIT,
    val crop: Boolean = false,
    val hd: Boolean = true,
) {
    val durationMs: Long get() = clips.sumOf { it.durationMs }

    fun startOf(index: Int): Long = clips.take(index).sumOf { it.durationMs }

    /** Index of the clip shown at [ms], or -1 when the timeline is empty. */
    fun indexAt(ms: Long): Int {
        var end = 0L
        clips.forEachIndexed { i, c ->
            end += c.durationMs
            if (ms < end) return i
        }
        return clips.lastIndex
    }

    fun clip(id: Long?): Clip? = clips.firstOrNull { it.id == id }

    fun update(id: Long, change: (Clip) -> Clip): Project =
        copy(clips = clips.map { if (it.id == id) change(it) else it })

    fun updateAll(change: (Clip) -> Clip): Project = copy(clips = clips.map(change))

    /** Cuts the clip under [ms] in two. Returns this project unchanged when a half would be too short. */
    fun split(ms: Long): Project {
        val i = indexAt(ms)
        if (i < 0) return this
        val c = clips[i]
        val at = c.startMs + ((ms - startOf(i)) * c.speed.toDouble()).roundToLong()
        if (at - c.startMs < MIN_CLIP_MS || c.endMs - at < MIN_CLIP_MS) return this
        val left = c.copy(endMs = at)
        val right = c.copy(startMs = at, transition = Transition.NONE, id = nextId())
        return copy(clips = clips.take(i) + left + right + clips.drop(i + 1))
    }

    fun trim(id: Long, startMs: Long, endMs: Long): Project = update(id) {
        val s = startMs.coerceIn(0, (it.sourceMs - MIN_CLIP_MS).coerceAtLeast(0))
        val e = endMs.coerceIn((s + MIN_CLIP_MS).coerceAtMost(it.sourceMs), it.sourceMs)
        it.copy(startMs = s, endMs = e)
    }

    fun move(id: Long, delta: Int): Project {
        val i = clips.indexOfFirst { it.id == id }
        val j = i + delta
        if (i < 0 || j !in clips.indices) return this
        val list = clips.toMutableList()
        list.add(j, list.removeAt(i))
        return copy(clips = list)
    }

    fun remove(id: Long): Project = copy(clips = clips.filterNot { it.id == id })

    fun duplicate(id: Long): Project {
        val i = clips.indexOfFirst { it.id == id }
        if (i < 0) return this
        return copy(clips = clips.take(i + 1) + clips[i].copy(id = nextId()) + clips.drop(i + 1))
    }

    /** Output frame size for a given short side; both values are even, as encoders require. */
    fun outputSize(shortSide: Int): Pair<Int, Int> {
        fun even(v: Int) = v - v % 2
        return if (ratio.w <= ratio.h) even(shortSide) to even(shortSide * ratio.h / ratio.w)
        else even(shortSide * ratio.w / ratio.h) to even(shortSide)
    }
}

/** Breaks long overlay text into lines so it stays inside the frame. */
fun wrapText(text: String, maxChars: Int): String {
    val limit = maxChars.coerceAtLeast(4)
    return text.split('\n').joinToString("\n") { paragraph ->
        val lines = mutableListOf<String>()
        var line = ""
        for (word in paragraph.split(' ').filter { it.isNotEmpty() }) {
            var w = word
            while (w.length > limit) {
                if (line.isNotEmpty()) { lines += line; line = "" }
                lines += w.take(limit)
                w = w.drop(limit)
            }
            line = when {
                line.isEmpty() -> w
                line.length + 1 + w.length <= limit -> "$line $w"
                else -> { lines += line; w }
            }
        }
        if (line.isNotEmpty()) lines += line
        lines.joinToString("\n")
    }
}

/** Pixels per millisecond on the timeline. Long projects are squeezed: layouts have a size limit. */
fun timelineScale(base: Float, zoom: Float, totalMs: Long): Float =
    minOf(base * zoom, MAX_TIMELINE_PX / totalMs.coerceAtLeast(1))

const val MAX_TIMELINE_PX = 100_000f

fun timeLabel(ms: Long): String {
    val s = ms / 1000
    return "%02d:%02d.%d".format(s / 60, s % 60, (ms % 1000) / 100)
}
