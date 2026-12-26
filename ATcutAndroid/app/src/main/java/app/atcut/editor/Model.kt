package app.atcut.editor

import java.util.concurrent.atomic.AtomicLong
import kotlin.math.abs
import kotlin.math.min
import kotlin.math.roundToLong
import kotlin.math.sin

/* Pure editing model: no Android types, so it can be tested on the JVM. */

private val ids = AtomicLong(System.currentTimeMillis())
fun nextId(): Long = ids.incrementAndGet()
fun reserveId(used: Long) {
    ids.updateAndGet { maxOf(it, used) }
}

enum class Filter(val vi: String, val en: String) {
    NONE("Gốc", "None"), VIVID("Rực rỡ", "Vivid"), BRIGHT("Sáng da", "Bright"), CRISP("Trong", "Crisp"),
    WARM("Ấm", "Warm"), COOL("Lạnh", "Cool"), SUNSET("Hoàng hôn", "Sunset"), GOLD("Nắng vàng", "Golden"),
    TEAL_ORANGE("Cam xanh", "Teal & orange"), CINEMA("Điện ảnh", "Cinema"), KODAK("Kodak", "Kodak"), FUJI("Fuji", "Fuji"),
    FOOD("Đồ ăn", "Food"), FOREST("Rừng xanh", "Forest"), SKY("Trời xanh", "Sky"), PINK("Hồng phấn", "Pink"),
    DREAM("Mộng mơ", "Dream"), MATTE("Lì màu", "Matte"), VINTAGE("Hoài niệm", "Vintage"), FADE("Phai màu", "Faded"),
    SEPIA("Nâu cổ", "Sepia"), MONO("Đen trắng", "Mono"), NOIR("Đen đậm", "Noir"), NIGHT("Đêm", "Night"),
}

/** The order matters: the number of each entry is what the shader reads. */
enum class Fx(val vi: String, val en: String) {
    NONE("Không", "None"), BLUR("Làm mờ", "Blur"), GLOW("Toả sáng", "Glow"), GLITCH("Nhiễu sóng", "Glitch"),
    RGB("Lệch màu", "RGB split"), VHS("Băng VHS", "VHS"), FILM("Phim cũ", "Old film"), SOUL("Hồn lìa xác", "Soul"),
    ZOOM_BLUR("Mờ phóng", "Zoom blur"), MIRROR("Gương", "Mirror"), KALEIDO("Vạn hoa", "Kaleidoscope"),
    SPLIT2("Chia 2", "Split 2"), SPLIT3("Chia 3", "Split 3"), SPLIT4("Chia 4", "Split 4"), SPLIT9("Chia 9", "Split 9"),
    PIXEL("Ô vuông", "Pixelate"), FISHEYE("Mắt cá", "Fisheye"), WAVE("Gợn sóng", "Wave"), SKETCH("Phác thảo", "Sketch"),
    CARTOON("Hoạt hình", "Cartoon"), NEGATIVE("Âm bản", "Negative"), DUOTONE("Hai màu", "Duotone"), STROBE("Nháy sáng", "Strobe"),
    LEAK("Lọt sáng", "Light leak"), BOKEH("Đốm sáng", "Bokeh"), SNOW("Tuyết rơi", "Snow"), RAIN("Mưa", "Rain"),
    SPARKLE("Lấp lánh", "Sparkle"), HEARTS("Tim bay", "Hearts"), BARS("Khung điện ảnh", "Cinema bars"),
    FRAME("Viền trắng", "White frame"), SPOTLIGHT("Đèn rọi", "Spotlight"), SHAKE_RGB("Rung màu", "Color shake"),
}

enum class Motion(val vi: String, val en: String) {
    NONE("Không", "None"), ZOOM_IN("Phóng to dần", "Zoom in"), ZOOM_OUT("Thu nhỏ dần", "Zoom out"),
    PAN_RIGHT("Lia sang phải", "Pan right"), PAN_LEFT("Lia sang trái", "Pan left"), PAN_UP("Lia lên", "Pan up"), PAN_DOWN("Lia xuống", "Pan down"),
    SHAKE("Rung", "Shake"), PULSE("Nhịp đập", "Pulse"), HEARTBEAT("Tim đập", "Heartbeat"), SWING("Lắc nghiêng", "Swing"), BOUNCE("Nảy", "Bounce"),
}

/** How a clip comes in. The "previous frame" ones keep the last picture of the clip before on top while it leaves. */
enum class Transition(val vi: String, val en: String) {
    NONE("Không", "None"), DISSOLVE("Hoà tan", "Dissolve"), PUSH("Đẩy ngang", "Push"), ZOOM_FADE("Phóng tan", "Zoom away"), DROP("Rơi xuống", "Drop"),
    FADE_BLACK("Mờ đen", "Fade"), FLASH_WHITE("Chớp trắng", "Flash"), ZOOM("Phóng vào", "Zoom in"), SLIDE("Trượt ngang", "Slide"),
    SLIDE_UP("Trượt lên", "Slide up"), SPIN("Xoay", "Spin"), BLUR("Mờ nhoè", "Blur"), GLITCH("Nhiễu", "Glitch"),
    PIXEL("Vỡ ô", "Pixel"), CIRCLE("Mở tròn", "Circle");

    val usesPrevious get() = this == DISSOLVE || this == PUSH || this == ZOOM_FADE || this == DROP
    val usesShader get() = this == BLUR || this == GLITCH || this == PIXEL || this == CIRCLE
}

enum class Anim(val vi: String, val en: String) {
    NONE("Không", "None"), FADE("Mờ dần", "Fade"), POP("Bật ra", "Pop"), SLIDE_UP("Trượt lên", "Slide up"), SLIDE_LEFT("Trượt ngang", "Slide in"),
    ZOOM("Phóng to", "Zoom"), BOUNCE("Nảy", "Bounce"), TYPE("Đánh máy", "Typewriter"), SHAKE("Rung", "Shake"), SWING("Lắc lư", "Swing"),
}

enum class Canvas(val vi: String, val en: String) {
    FIT("Nền đen", "Black bars"), BLUR("Nền mờ", "Blurred"), WHITE("Nền trắng", "White"), FILL("Lấp đầy", "Fill"),
}

enum class Ratio(val w: Int, val h: Int, val label: String) {
    PORTRAIT(9, 16, "9:16"), LANDSCAPE(16, 9, "16:9"), SQUARE(1, 1, "1:1"), FEED(4, 5, "4:5"), CLASSIC(3, 4, "3:4"), WIDE(21, 9, "21:9"),
}

const val MIN_CLIP_MS = 100L
const val TRANSITION_MS = 500L
const val IMAGE_DEFAULT_MS = 3000L
const val IMAGE_MAX_MS = 60_000L

data class Adjust(
    val brightness: Float = 0f,
    val contrast: Float = 0f,
    val saturation: Float = 0f,
    val exposure: Float = 0f,
    val warmth: Float = 0f,
    val tint: Float = 0f,
    val fade: Float = 0f,
    val sharpen: Float = 0f,
    val vignette: Float = 0f,
    val grain: Float = 0f,
)

data class Word(val startMs: Long, val endMs: Long, val text: String)

/** A caption line, in the time of the source file, so it follows its clip through trims, splits and moves. */
data class Cap(val startMs: Long, val endMs: Long, val text: String, val words: List<Word> = emptyList())

/** How much of each side of the source picture is cut away, as fractions. */
data class Edges(val left: Float = 0f, val top: Float = 0f, val right: Float = 0f, val bottom: Float = 0f) {
    val none: Boolean get() = left == 0f && top == 0f && right == 0f && bottom == 0f
}

/** What is taken away from behind the subject of a clip. */
enum class Cutout(val vi: String, val en: String) { NONE("Giữ nền", "Keep"), PERSON("Tách người", "Person"), SCREEN("Phông xanh", "Green screen") }

/** What is put there instead. */
enum class Behind { BLUR, COLOR, PICTURE }

data class Clip(
    val uri: String,
    val sourceMs: Long,
    val startMs: Long = 0,
    val endMs: Long = sourceMs,
    val image: Boolean = false,
    val hasAudio: Boolean = true,
    val speed: Float = 1f,
    val volume: Float = 1f,
    val filter: Filter = Filter.NONE,
    val filterStrength: Float = 1f,
    val adjust: Adjust = Adjust(),
    val fx: Fx = Fx.NONE,
    val fxStrength: Float = 0.6f,
    val motion: Motion = Motion.NONE,
    val transition: Transition = Transition.NONE,
    val rotation: Int = 0,
    val mirror: Boolean = false,
    val captions: List<Cap> = emptyList(),
    /** Free zoom and position of the picture in the frame; pan is a fraction of the frame, down and right positive. */
    val zoom: Float = 1f,
    val panX: Float = 0f,
    val panY: Float = 0f,
    val crop: Edges = Edges(),
    val cutout: Cutout = Cutout.NONE,
    val behind: Behind = Behind.BLUR,
    val backColor: Int = 0xFF000000.toInt(),
    val backUri: String = "",
    /** The colour of the screen being removed, and how freely colours close to it go too. */
    val keyColor: Int = 0xFF00FF00.toInt(),
    val keyLevel: Float = 0.5f,
    val id: Long = nextId(),
) {
    val placed: Boolean get() = zoom != 1f || panX != 0f || panY != 0f

    /** Length on the timeline, after trimming and speed. */
    val durationMs: Long get() = ((endMs - startMs) / speed.toDouble()).roundToLong().coerceAtLeast(1)
}

data class TextStyle(
    val font: String = "bevietnam",
    val color: Int = -1,
    val stroke: Int = 0xFF000000.toInt(),
    val strokeWidth: Float = 0.12f,
    val box: Int = 0,
    val shadow: Boolean = true,
)

enum class LayerKind { TEXT, STICKER, IMAGE, BLUR }

/** What a cover box does to the video under it. */
enum class Cover(val vi: String, val en: String) { BLUR("Làm mờ", "Blur"), MOSAIC("Ô vuông", "Mosaic"), SOLID("Che đen", "Black") }

/** The pose of a layer [t] ms after it appears. */
data class Key(val t: Long, val x: Float, val y: Float, val scale: Float, val rotation: Float)

/** Keyframes closer than this are the same one. */
const val KEY_SNAP_MS = 120L

/** Something drawn on top of the video. [x]/[y] is the centre as a fraction of the frame. */
data class Layer(
    val kind: LayerKind,
    val startMs: Long,
    val durationMs: Long,
    val text: String = "",
    val uri: String = "",
    val x: Float = 0.5f,
    val y: Float = 0.5f,
    val scale: Float = 1f,
    val rotation: Float = 0f,
    val style: TextStyle = TextStyle(),
    val anim: Anim = Anim.NONE,
    val id: Long = nextId(),
    /** Size of a cover box, as fractions of the frame (before [scale]). */
    val w: Float = 0.8f,
    val h: Float = 0.1f,
    val cover: Cover = Cover.BLUR,
    val keys: List<Key> = emptyList(),
) {
    val endMs: Long get() = startMs + durationMs

    fun keyNear(ms: Long): Key? = keys.firstOrNull { abs(it.t - (ms - startMs)) <= KEY_SNAP_MS }

    /** This layer as it stands at [ms] on the timeline: position, size and turn follow the keyframes. */
    fun at(ms: Long): Layer {
        if (keys.isEmpty()) return this
        val t = ms - startMs
        val after = keys.indexOfFirst { it.t >= t }
        val a = when (after) { -1 -> keys.last(); 0 -> keys[0]; else -> keys[after - 1] }
        val b = if (after == -1) keys.last() else keys[after]
        val p = if (b.t == a.t) 0f else (t - a.t).toFloat() / (b.t - a.t)
        fun mix(u: Float, v: Float) = u + (v - u) * p.coerceIn(0f, 1f)
        return copy(x = mix(a.x, b.x), y = mix(a.y, b.y), scale = mix(a.scale, b.scale), rotation = mix(a.rotation, b.rotation))
    }

    /** Changes the pose at [ms]. Without keyframes the layer itself changes, with them the keyframe at [ms] does. */
    fun posed(ms: Long, change: (Layer) -> Layer): Layer {
        val next = change(at(ms))
        if (keys.isEmpty()) return next
        return next.copy(x = x, y = y, scale = scale, rotation = rotation).withKey(ms, next)
    }

    fun withKey(ms: Long, pose: Layer = at(ms)): Layer {
        val t = (ms - startMs).coerceIn(0, durationMs)
        val key = Key(t, pose.x, pose.y, pose.scale, pose.rotation)
        return copy(keys = (keys.filterNot { abs(it.t - t) <= KEY_SNAP_MS } + key).sortedBy { it.t })
    }

    /** Removes the keyframe at [ms]; when it was the last one the layer keeps its pose. */
    fun withoutKey(ms: Long): Layer {
        val found = keyNear(ms) ?: return this
        val rest = keys - found
        return if (rest.isEmpty()) copy(x = found.x, y = found.y, scale = found.scale, rotation = found.rotation, keys = rest) else copy(keys = rest)
    }
}

/** A sound on the timeline. A looping one is background music: it starts at zero and repeats to the end. */
data class Sound(
    val uri: String,
    val name: String,
    val sourceMs: Long,
    val startMs: Long = 0,
    val inMs: Long = 0,
    val outMs: Long = sourceMs,
    val speed: Float = 1f,
    val volume: Float = 1f,
    val fadeIn: Boolean = false,
    val fadeOut: Boolean = false,
    val loop: Boolean = false,
    val id: Long = nextId(),
) {
    val durationMs: Long get() = ((outMs - inMs) / speed.toDouble()).roundToLong().coerceAtLeast(1)
    val endMs: Long get() = startMs + durationMs
}

data class CaptionStyle(
    val style: TextStyle = TextStyle(),
    val y: Float = 0.76f,
    val size: Float = 1f,
    val karaoke: Boolean = true,
    val highlight: Int = 0xFFFFE14D.toInt(),
    val anim: Anim = Anim.NONE,
)

/** A caption placed on the timeline. */
data class TimedCap(val clipId: Long, val index: Int, val startMs: Long, val endMs: Long, val text: String, val words: List<Word>)

data class Project(
    val clips: List<Clip> = emptyList(),
    val layers: List<Layer> = emptyList(),
    val sounds: List<Sound> = emptyList(),
    val captionStyle: CaptionStyle = CaptionStyle(),
    val ratio: Ratio = Ratio.PORTRAIT,
    val canvas: Canvas = Canvas.FIT,
    val resolution: Int = 1080,
    val id: String = "p" + nextId(),
    val name: String = "",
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
    fun layer(id: Long?): Layer? = layers.firstOrNull { it.id == id }
    fun sound(id: Long?): Sound? = sounds.firstOrNull { it.id == id }

    fun update(id: Long, change: (Clip) -> Clip): Project = copy(clips = clips.map { if (it.id == id) change(it) else it })
    fun updateAll(change: (Clip) -> Clip): Project = copy(clips = clips.map(change))
    fun updateLayer(id: Long, change: (Layer) -> Layer): Project = copy(layers = layers.map { if (it.id == id) change(it) else it })
    fun updateSound(id: Long, change: (Sound) -> Sound): Project = copy(sounds = sounds.map { if (it.id == id) change(it) else it })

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

    /** Replaces one clip by several; the first keeps its id and way in. */
    private fun pieces(i: Int, parts: List<Clip>): Project {
        val c = clips[i]
        val list = parts.mapIndexed { n, part -> if (n == 0) part.copy(id = c.id, transition = c.transition) else part.copy(id = nextId(), transition = Transition.NONE) }
        return copy(clips = clips.take(i) + list + clips.drop(i + 1))
    }

    /** Gives a video clip a changing speed by cutting it into equal parts, each with its own speed. */
    fun curve(id: Long, curve: Curve): Project {
        val i = clips.indexOfFirst { it.id == id }
        val c = clips.getOrNull(i) ?: return this
        val n = curve.speeds.size
        val part = (c.endMs - c.startMs) / n
        if (c.image || part < MIN_CLIP_MS) return this
        return pieces(i, curve.speeds.mapIndexed { k, speed ->
            c.copy(startMs = c.startMs + part * k, endMs = if (k == n - 1) c.endMs else c.startMs + part * (k + 1), speed = speed, motion = Motion.NONE)
        })
    }

    /** Keeps only the given source ranges of a clip (what is left after cutting out silences). */
    fun keep(id: Long, ranges: List<LongRange>): Project {
        val i = clips.indexOfFirst { it.id == id }
        val c = clips.getOrNull(i) ?: return this
        val parts = ranges.map { maxOf(it.first, c.startMs) to minOf(it.last, c.endMs) }
            .filter { it.second - it.first >= MIN_CLIP_MS }
            .map { c.copy(startMs = it.first, endMs = it.second) }
        return if (parts.isEmpty()) this else pieces(i, parts)
    }

    /** Keeps only what is after ([keepRight]) or before the playhead inside the clip under it. */
    fun cutSide(ms: Long, keepRight: Boolean): Project {
        val i = indexAt(ms)
        val cut = split(ms)
        if (cut === this) return this
        val list = cut.clips.toMutableList()
        if (keepRight) list[i + 1] = list[i + 1].copy(transition = clips[i].transition)
        list.removeAt(if (keepRight) i else i + 1)
        return cut.copy(clips = list)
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

    fun remove(id: Long): Project = copy(
        clips = clips.filterNot { it.id == id },
        layers = layers.filterNot { it.id == id },
        sounds = sounds.filterNot { it.id == id },
    )

    fun duplicate(id: Long): Project {
        val i = clips.indexOfFirst { it.id == id }
        if (i >= 0) return copy(clips = clips.take(i + 1) + clips[i].copy(id = nextId()) + clips.drop(i + 1))
        layer(id)?.let { return copy(layers = layers + it.copy(id = nextId(), startMs = it.startMs + 200, y = (it.y + 0.06f).coerceAtMost(0.95f))) }
        sound(id)?.let { return copy(sounds = sounds + it.copy(id = nextId(), startMs = it.endMs, loop = false)) }
        return this
    }

    /** Output frame size for a given short side; both values are even, as encoders require. */
    fun outputSize(shortSide: Int): Pair<Int, Int> {
        fun even(v: Int) = v - v % 2
        return if (ratio.w <= ratio.h) even(shortSide) to even(shortSide * ratio.h / ratio.w)
        else even(shortSide * ratio.w / ratio.h) to even(shortSide)
    }

    fun timedCaptions(): List<TimedCap> {
        val out = mutableListOf<TimedCap>()
        var at = 0L
        for (c in clips) {
            fun place(src: Long) = at + ((src.coerceIn(c.startMs, c.endMs) - c.startMs) / c.speed.toDouble()).roundToLong()
            c.captions.forEachIndexed { n, cap ->
                if (cap.endMs > c.startMs && cap.startMs < c.endMs) {
                    val from = place(cap.startMs)
                    val to = place(cap.endMs)
                    if (to - from >= 50) {
                        val words = cap.words.filter { it.endMs > c.startMs && it.startMs < c.endMs }.map { Word(place(it.startMs), place(it.endMs), it.text) }
                        out += TimedCap(c.id, n, from, to, cap.text, words)
                    }
                }
            }
            at += c.durationMs
        }
        return out
    }

    /** Replaces all captions by [lines], whose times are timeline times (what speech recognition returns). */
    fun withCaptions(lines: List<Cap>): Project {
        var at = 0L
        val next = clips.map { c ->
            val from = at
            val to = at + c.durationMs
            at = to
            fun source(t: Long) = c.startMs + ((t.coerceIn(from, to) - from) * c.speed.toDouble()).roundToLong()
            c.copy(
                captions = lines.filter { (it.startMs + it.endMs) / 2 in from until to }
                    .map { l -> Cap(source(l.startMs), source(l.endMs), l.text, l.words.map { Word(source(it.startMs), source(it.endMs), it.text) }) },
            )
        }
        return copy(clips = next)
    }

    fun editCaption(clipId: Long, index: Int, text: String): Project = update(clipId) { c ->
        c.copy(captions = c.captions.mapIndexed { n, cap -> if (n == index) cap.copy(text = text, words = emptyList()) else cap })
    }

    fun removeCaption(clipId: Long, index: Int): Project = update(clipId) { c ->
        c.copy(captions = c.captions.filterIndexed { n, _ -> n != index })
    }

    /** Adds a caption at [ms], two seconds long or to the end of the clip. */
    fun addCaption(ms: Long, text: String): Project {
        val i = indexAt(ms)
        if (i < 0) return this
        val c = clips[i]
        val src = c.startMs + ((ms - startOf(i)) * c.speed.toDouble()).roundToLong()
        val end = (src + 2000).coerceAtMost(c.endMs)
        if (end - src < 100) return this
        return update(c.id) { it.copy(captions = (it.captions + Cap(src, end, text)).sortedBy { cap -> cap.startMs }) }
    }
}

/** Ready-made speed changes. */
enum class Curve(val vi: String, val en: String, val speeds: FloatArray) {
    MONTAGE("Dựng phim", "Montage", floatArrayOf(0.8f, 1.6f, 3f, 1f, 0.5f, 1f, 2.4f, 1f)),
    HERO("Anh hùng", "Hero", floatArrayOf(2.5f, 2f, 0.6f, 0.35f, 0.35f, 0.6f, 2f, 2.5f)),
    BULLET("Đạn bay", "Bullet time", floatArrayOf(3f, 2f, 1f, 0.25f, 0.25f, 1f, 2f, 3f)),
    JUMP("Nhảy cóc", "Jumps", floatArrayOf(1f, 4f, 1f, 4f, 1f, 4f, 1f, 4f)),
    RUSH_IN("Lướt vào", "Rush in", floatArrayOf(5f, 3.5f, 2.2f, 1.5f, 1.1f, 1f, 1f, 1f)),
    RUSH_OUT("Lướt ra", "Rush out", floatArrayOf(1f, 1f, 1f, 1.1f, 1.5f, 2.2f, 3.5f, 5f)),
}

/**
 * The parts of a recording that have sound, from one loudness value (0..1) per [windowMs].
 * Quiet stretches shorter than [minSilenceMs] stay; [padMs] is kept around speech so words are not clipped.
 */
fun voicedRanges(levels: FloatArray, windowMs: Int, minSilenceMs: Int = 600, padMs: Int = 150): List<LongRange> {
    if (levels.isEmpty()) return emptyList()
    val sorted = levels.sortedArray()
    val loud = sorted[(sorted.size * 0.95f).toInt().coerceAtMost(sorted.size - 1)]
    val threshold = maxOf(0.008f, loud * 0.1f)
    val total = levels.size.toLong() * windowMs
    val out = mutableListOf<LongRange>()
    var from = -1L
    var last = -1L
    fun flush() {
        if (from < 0) return
        val range = (from - padMs).coerceAtLeast(0)..(last + padMs).coerceAtMost(total)
        if (range.last - range.first >= 200) {
            val before = out.lastOrNull()
            if (before != null && range.first <= before.last) out[out.lastIndex] = before.first..range.last else out += range
        }
    }
    levels.forEachIndexed { i, level ->
        if (level >= threshold) {
            val start = i.toLong() * windowMs
            if (from >= 0 && start - last >= minSilenceMs) {
                flush()
                from = start
            }
            if (from < 0) from = start
            last = start + windowMs
        }
    }
    flush()
    return out
}

/** The word being spoken at [ms]. Without word times, words share the line in proportion to their length. */
fun activeWord(cap: TimedCap, ms: Long): Int {
    val words = cap.text.split(' ', '\n').filter { it.isNotEmpty() }
    if (words.isEmpty()) return -1
    if (cap.words.size == words.size) return cap.words.indexOfLast { ms >= it.startMs }.coerceAtLeast(0)
    val total = words.sumOf { it.length + 1 }
    val spot = (ms - cap.startMs).coerceAtLeast(0) * total / (cap.endMs - cap.startMs).coerceAtLeast(1)
    var seen = 0L
    words.forEachIndexed { i, w ->
        seen += w.length + 1
        if (spot < seen) return i
    }
    return words.lastIndex
}

/** How an animated layer looks [t] ms after it appears. Offsets are fractions of the frame. */
data class Pose(val alpha: Float = 1f, val scale: Float = 1f, val dx: Float = 0f, val dy: Float = 0f, val rotation: Float = 0f, val reveal: Float = 1f)

fun poseAt(anim: Anim, t: Long, duration: Long): Pose {
    val span = min(450L, duration / 2).coerceAtLeast(1)
    val inP = (t.toFloat() / span).coerceIn(0f, 1f)
    val outP = ((duration - t).toFloat() / span).coerceIn(0f, 1f)
    val eased = 1f - (1f - inP) * (1f - inP)
    val s = t / 1000f
    return when (anim) {
        Anim.NONE -> Pose()
        Anim.FADE -> Pose(alpha = min(inP, outP))
        Anim.POP -> Pose(alpha = min(inP * 2, 1f), scale = if (inP < 0.7f) 0.3f + inP / 0.7f * 0.85f else 1.15f - (inP - 0.7f) / 0.3f * 0.15f)
        Anim.SLIDE_UP -> Pose(alpha = min(inP, outP), dy = 0.12f * (1 - eased))
        Anim.SLIDE_LEFT -> Pose(alpha = min(inP * 2, 1f), dx = -0.9f * (1 - eased))
        Anim.ZOOM -> Pose(alpha = min(inP, outP), scale = 0.2f + 0.8f * eased)
        Anim.BOUNCE -> Pose(dy = -0.18f * (1 - inP) - 0.025f * abs(sin(s * 6f)))
        Anim.TYPE -> Pose(reveal = (t.toFloat() / min(1500L, duration * 2 / 3).coerceAtLeast(1)).coerceIn(0f, 1f))
        Anim.SHAKE -> Pose(dx = 0.008f * sin(s * 47f), dy = 0.006f * sin(s * 39f))
        Anim.SWING -> Pose(rotation = 8f * sin(s * 4f))
    }
}

/** Sorts sounds into rows where none overlap; each row becomes one audio sequence. */
fun soundRows(sounds: List<Sound>): List<List<Sound>> {
    val rows = mutableListOf<MutableList<Sound>>()
    for (s in sounds.sortedBy { it.startMs }) {
        val row = rows.firstOrNull { it.last().endMs <= s.startMs }
        if (row != null) row += s else rows += mutableListOf(s)
    }
    return rows
}

fun toSrt(lines: List<TimedCap>): String {
    fun stamp(ms: Long) = "%02d:%02d:%02d,%03d".format(java.util.Locale.ROOT, ms / 3_600_000, ms / 60_000 % 60, ms / 1000 % 60, ms % 1000)
    return lines.sortedBy { it.startMs }.mapIndexed { i, l -> "${i + 1}\n${stamp(l.startMs)} --> ${stamp(l.endMs)}\n${l.text}\n" }.joinToString("\n")
}

/** Pixels per millisecond on the timeline. Long projects are squeezed: layouts have a size limit. */
fun timelineScale(base: Float, zoom: Float, totalMs: Long): Float = minOf(base * zoom, MAX_TIMELINE_PX / totalMs.coerceAtLeast(1))

const val MAX_TIMELINE_PX = 100_000f

fun timeLabel(ms: Long): String {
    val s = ms / 1000
    return "%02d:%02d.%d".format(java.util.Locale.ROOT, s / 60, s % 60, (ms % 1000) / 100)
}
