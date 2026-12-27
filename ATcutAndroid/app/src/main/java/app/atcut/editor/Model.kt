package app.atcut.editor

import java.util.concurrent.atomic.AtomicLong
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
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
/** [family]: 0 on the picture, 1 on the person in it, 2 a look. The order is the number the shaders know each one by. */
enum class Fx(val vi: String, val en: String, val family: Int = 0) {
    NONE("Không", "None"), BLUR("Làm mờ", "Blur"), GLOW("Toả sáng", "Glow"), GLITCH("Nhiễu sóng", "Glitch", 2),
    RGB("Lệch màu", "RGB split"), VHS("Băng VHS", "VHS", 2), FILM("Phim cũ", "Old film", 2), SOUL("Hồn lìa xác", "Soul"),
    ZOOM_BLUR("Mờ phóng", "Zoom blur"), MIRROR("Gương", "Mirror"), KALEIDO("Vạn hoa", "Kaleidoscope"),
    SPLIT2("Chia 2", "Split 2"), SPLIT3("Chia 3", "Split 3"), SPLIT4("Chia 4", "Split 4"), SPLIT9("Chia 9", "Split 9"),
    PIXEL("Ô vuông", "Pixelate", 2), FISHEYE("Mắt cá", "Fisheye"), WAVE("Gợn sóng", "Wave"), SKETCH("Phác thảo", "Sketch", 2),
    CARTOON("Hoạt hình", "Cartoon", 2), NEGATIVE("Âm bản", "Negative", 2), DUOTONE("Hai màu", "Duotone", 2), STROBE("Nháy sáng", "Strobe"),
    LEAK("Lọt sáng", "Light leak"), BOKEH("Đốm sáng", "Bokeh"), SNOW("Tuyết rơi", "Snow"), RAIN("Mưa", "Rain"),
    SPARKLE("Lấp lánh", "Sparkle"), HEARTS("Tim bay", "Hearts"), BARS("Khung điện ảnh", "Cinema bars"),
    FRAME("Viền trắng", "White frame"), SPOTLIGHT("Đèn rọi", "Spotlight"), SHAKE_RGB("Rung màu", "Color shake"),
    // These find the person in the picture first.
    OUTLINE("Viền trắng người", "Body outline", 1), NEON("Viền neon", "Neon outline", 1), AURA("Hào quang", "Aura", 1),
    ECHOES("Phân thân", "Clones", 1), TRAIL("Bóng ma", "Ghost trail", 1), COLOR_POP("Giữ màu người", "Colour pop", 1),
    DIM_BACK("Tối nền", "Dim background", 1), BLUR_BACK("Mờ nền", "Blur background", 1),
    ;

    val onBody: Boolean get() = family == 1
}

/** An effect on its own track: it works on whatever is on screen from [startMs] for [durationMs]. */
data class FxItem(val fx: Fx, val startMs: Long, val durationMs: Long, val strength: Float = 0.7f, val speed: Float = 1f, val id: Long = nextId()) {
    val endMs: Long get() = startMs + durationMs
}

/** The effects running at [ms], of the picture or of the person in it; the one added last is on top. */
fun List<FxItem>.running(ms: Long, onBody: Boolean): List<FxItem> = filter { it.fx.onBody == onBody && ms >= it.startMs && ms < it.endMs }

/** How many picture effects ever run at the same time, at most three. */
fun List<FxItem>.depth(): Int = maxOfOrNull { at -> running(at.startMs, onBody = false).size }?.coerceAtMost(3) ?: 0

/** How long a new effect lasts. */
const val FX_MS = 3000L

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

/** How a title, sticker or picture comes in; the same list, run backwards, is how it leaves. */
enum class Anim(val vi: String, val en: String) {
    NONE("Không", "None"), FADE("Mờ dần", "Fade"), POP("Bật ra", "Pop"), SLIDE_UP("Trượt lên", "Slide up"), SLIDE_DOWN("Trượt xuống", "Slide down"),
    SLIDE_LEFT("Từ bên trái", "From the left"), SLIDE_RIGHT("Từ bên phải", "From the right"), ZOOM("Phóng to", "Zoom in"), ZOOM_BIG("Thu nhỏ", "Zoom out"),
    DROP("Rơi xuống", "Drop"), SPIN("Xoay tròn", "Spin"), ROLL("Lăn", "Roll"), FLIP("Lật ngang", "Flip"), SQUASH("Ép dẹt", "Squash"),
    ELASTIC("Đàn hồi", "Elastic"), BOUNCE("Nảy", "Bounce"), TYPE("Đánh máy", "Typewriter"),
}

/** What a title, sticker or picture keeps doing while it is on screen. */
enum class Loop(val vi: String, val en: String) {
    NONE("Không", "None"), PULSE("Nhịp đập", "Pulse"), HEARTBEAT("Tim đập", "Heartbeat"), SWING("Lắc lư", "Swing"), SHAKE("Rung", "Shake"),
    FLOAT("Bồng bềnh", "Float"), SWAY("Trôi ngang", "Sway"), BOUNCE("Nhún nhảy", "Hop"), SPIN("Quay vòng", "Turn"), BLINK("Nhấp nháy", "Blink"), JELLY("Thạch rau câu", "Jelly"),
}

/** The ways a whole clip can come in or leave. The order is the shader's numbering. */
enum class ClipAnim(val vi: String, val en: String, val family: Int = 0) {
    NONE("Không có", "None"),
    FADE("Mờ dần", "Fade"), ZOOM_IN("Phóng to", "Zoom in"), ZOOM_OUT("Thu nhỏ", "Zoom out"),
    LEFT("Trượt trái", "Slide left"), RIGHT("Trượt phải", "Slide right"), UP("Trượt lên", "Slide up"), DOWN("Trượt xuống", "Slide down"),
    SPIN("Xoay tròn", "Spin"), ROLL("Lăn", "Roll"), FLIP("Lật ngang", "Flip"), SQUASH("Ép dẹt", "Squash"),
    SHAKE("Rung mạnh", "Shake"), BOUNCE("Nảy", "Bounce"), SWING("Đung đưa", "Swing"),
    CIRCLE("Mở tròn", "Circle", 1), DIAMOND("Hình thoi", "Diamond", 1), CLOCK("Kim đồng hồ", "Clock", 1), WIPE("Kéo màn", "Wipe", 1),
    DOOR("Mở cửa", "Door", 1), BLINDS("Rèm sọc", "Blinds", 1), STRIPES("Sọc so le", "Stripes", 1), GRAINS("Tan hạt", "Dissolve", 1),
    BLUR("Mờ nhoè", "Blur", 2), FLASH("Chớp sáng", "Flash", 2), LIGHT("Vệt sáng", "Light leak", 2), TV("Tắt tivi", "TV off", 2),
    GLITCH("Giật hình", "Glitch", 2), RGB("Tách màu", "Colour split", 2), SWIRL("Xoáy", "Swirl", 2), PIXEL("Vỡ ô", "Pixelate", 2),
}

/** What a clip is doing [t] milliseconds after it starts: which animation, how far from its place, and whether it is leaving. */
data class AnimState(val anim: ClipAnim, val away: Float, val leaving: Boolean)

fun Clip.animAt(t: Long): AnimState {
    val total = durationMs
    if (animIn != ClipAnim.NONE) {
        val span = minOf(animInMs, total / 2).coerceAtLeast(1)
        if (t < span) return AnimState(animIn, (1f - t.toFloat() / span).coerceIn(0f, 1f), false)
    }
    if (animOut != ClipAnim.NONE) {
        val span = minOf(animOutMs, total / 2).coerceAtLeast(1)
        if (t > total - span) return AnimState(animOut, (1f - (total - t).toFloat() / span).coerceIn(0f, 1f), true)
    }
    return AnimState(ClipAnim.NONE, 0f, false)
}

/** What can be done to a voice. [semitones] is how far the effect moves the pitch by itself. */
enum class VoiceFx(val vi: String, val en: String, val semitones: Int = 0) {
    NONE("Giọng gốc", "Original"), CHIPMUNK("Giọng chuột", "Chipmunk", 7), DEEP("Giọng trầm", "Deep", -6),
    ROBOT("Người máy", "Robot"), ALIEN("Ngoài hành tinh", "Alien", 3), TREMBLE("Run rẩy", "Tremble"),
    ECHO("Tiếng vang", "Echo"), HALL("Hội trường", "Hall"), TELEPHONE("Điện thoại", "Telephone"),
    LOUDSPEAKER("Loa phường", "Loudspeaker"), RADIO("Đài radio", "Radio"), UNDERWATER("Dưới nước", "Underwater"),
    BASS("Tăng bass", "Bass boost"), BRIGHT("Trong, rõ", "Clear"),
}

/** How fast the sound is read again to move it [semitones] up or down. */
fun pitchRatio(pitch: Float, fx: VoiceFx): Float = 2f.pow((pitch + fx.semitones) / 12f)

enum class Canvas(val vi: String, val en: String) {
    FIT("Nền đen", "Black bars"), BLUR("Nền mờ", "Blurred"), WHITE("Nền trắng", "White"), FILL("Lấp đầy", "Fill"),
}

/** The shapes of the frame, in the order they are offered. ORIGINAL takes the shape of the first video. */
enum class Ratio(val w: Int, val h: Int, val label: String) {
    ORIGINAL(0, 0, ""), PORTRAIT(9, 16, "9:16"), LANDSCAPE(16, 9, "16:9"), SQUARE(1, 1, "1:1"), TV(4, 3, "4:3"), CLASSIC(3, 4, "3:4"),
    FEED(4, 5, "4:5"), PHONE(375, 812, "5.8\""), DOUBLE(2, 1, "2:1"), SCOPE(47, 20, "2.35:1"), FLAT(37, 20, "1.85:1"), WIDE(21, 9, "21:9"), CINERAMA(128, 27, "128:27"),
}

/** No side of an exported picture is longer than this: phone encoders stop around here. */
const val MAX_SIDE = 3840

const val MIN_CLIP_MS = 100L
const val TRANSITION_MS = 500L
const val ANIM_MS = 450L
/** The shortest a title, caption or sound can be dragged to. */
const val MIN_ITEM_MS = 200L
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

/** Skin made smoother, lighter and rosier; 0 leaves it alone. */
data class Beauty(val smooth: Float = 0f, val white: Float = 0f, val rosy: Float = 0f)

/** The picture itself made better: less noise, crisper, clearer, livelier. */
data class Enhance(val denoise: Float = 0f, val crisp: Float = 0f, val clarity: Float = 0f, val vivid: Float = 0f)

/** What one press of "auto" gives a picture. */
val AUTO_ENHANCE = Enhance(denoise = 0.3f, crisp = 0.35f, clarity = 0.3f, vivid = 0.35f)

data class Word(val startMs: Long, val endMs: Long, val text: String)

/**
 * A caption line, in the time of the source file, so it follows its clip through trims, splits and moves.
 * A [free] one was stretched or moved by hand: it keeps its length even past the end of its clip.
 */
/** One caption. [second] is its line in another language, shown under it, when the captions are bilingual. */
data class Cap(val startMs: Long, val endMs: Long, val text: String, val words: List<Word> = emptyList(), val free: Boolean = false, val id: Long = nextId(), val second: String = "")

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
    /** A free turn of the picture in degrees, clockwise. */
    val tilt: Float = 0f,
    val crop: Edges = Edges(),
    val cutout: Cutout = Cutout.NONE,
    val behind: Behind = Behind.BLUR,
    val backColor: Int = 0xFF000000.toInt(),
    val backUri: String = "",
    /** The colour of the screen being removed, and how freely colours close to it go too. */
    val keyColor: Int = 0xFF00FF00.toInt(),
    val keyLevel: Float = 0.5f,
    /** How fast the effect moves, how strong and how fast the animation is, and how long the way in takes. */
    val fxSpeed: Float = 1f,
    val motionStrength: Float = 1f,
    val motionSpeed: Float = 1f,
    val transitionMs: Long = TRANSITION_MS,
    /** Its own sound: higher or lower in semitones, through a voice effect, with steady noise taken away. */
    val pitch: Float = 0f,
    val voiceFx: VoiceFx = VoiceFx.NONE,
    val animIn: ClipAnim = ClipAnim.NONE,
    val animInMs: Long = ANIM_MS,
    val animOut: ClipAnim = ClipAnim.NONE,
    val animOutMs: Long = ANIM_MS,
    val denoise: Boolean = false,
    val beauty: Beauty = Beauty(),
    val enhance: Enhance = Enhance(),
    val id: Long = nextId(),
) {
    val placed: Boolean get() = zoom != 1f || panX != 0f || panY != 0f || tilt != 0f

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
    /** 0 left, 1 centre, 2 right. */
    val align: Int = 1,
    /** Room between letters, in ems, and between lines, as a factor. */
    val spacing: Float = 0f,
    val leading: Float = 1f,
    val bold: Boolean = false,
    val italic: Boolean = false,
    val underline: Boolean = false,
    /** A ready-made look; when one is picked it replaces the colour, outline and shadow above. */
    val effect: TextFx = TextFx.NONE,
    val bubble: Bubble = Bubble.NONE,
    val bubbleColor: Int = -1,
)

enum class TextFx(val vi: String, val en: String) {
    NONE("Không", "None"), NEON_PINK("Neon hồng", "Pink neon"), NEON_BLUE("Neon xanh", "Blue neon"), NEON_GREEN("Neon lá", "Green neon"), NEON_GOLD("Neon vàng", "Gold neon"),
    SUNSET("Hoàng hôn", "Sunset"), OCEAN("Biển xanh", "Ocean"), CANDY("Kẹo ngọt", "Candy"), GOLD("Vàng kim", "Gold"), SILVER("Bạc", "Silver"),
    RAINBOW("Cầu vồng", "Rainbow"), FIRE("Lửa", "Fire"), ICE("Băng giá", "Ice"), LIME("Chanh", "Lime"), GRAPE("Nho tím", "Grape"),
    DOUBLE("Hai viền", "Double outline"), STICKER("Viền dán", "Die cut"), COMIC("Truyện tranh", "Comic"), DEEP_RED("Khối đỏ", "Red 3D"), DEEP_BLUE("Khối xanh", "Blue 3D"),
    RETRO("Cổ điển", "Retro"), HOLLOW("Chữ rỗng", "Hollow"), HOLLOW_NEON("Rỗng phát sáng", "Hollow neon"), GLITCH("Lệch màu", "Glitch"), SOFT("Toả sáng", "Soft glow"),
}

/** A shape drawn behind a title. */
enum class Bubble(val vi: String, val en: String) {
    NONE("Không", "None"), ROUND("Bo góc", "Rounded"), PILL("Viên thuốc", "Pill"), SPEECH("Lời thoại", "Speech"), SPEECH_SIDE("Thoại lệch", "Side speech"),
    CLOUD("Đám mây", "Cloud"), THOUGHT("Suy nghĩ", "Thought"), OVAL("Bầu dục", "Oval"), BURST("Ngôi sao nổ", "Burst"), SPIKES("Bùng nổ", "Explosion"),
    RIBBON("Dải ruy băng", "Ribbon"), TAG("Thẻ giá", "Price tag"), ARROW("Mũi tên", "Arrow"), SLANT("Nghiêng", "Slanted"), HEXAGON("Lục giác", "Hexagon"),
    BRUSH("Nét cọ", "Brush"), STICKY("Giấy ghi chú", "Sticky note"), FRAME("Khung viền", "Frame"), CORNERS("Bốn góc", "Corners"), MARKER("Bút dạ quang", "Marker"),
    HEART("Trái tim", "Heart"),
}

enum class LayerKind { TEXT, STICKER, IMAGE, BLUR, VIDEO }

/** How an overlay video mixes with what is under it; the shader numbers them the same way. */
enum class Blend(val vi: String, val en: String) {
    NORMAL("Thường", "Normal"), SCREEN("Màn hình", "Screen"), MULTIPLY("Nhân màu", "Multiply"), ADD("Cộng sáng", "Add"),
    OVERLAY("Phủ", "Overlay"), SOFT("Ánh sáng dịu", "Soft light"), DARKEN("Tối hơn", "Darken"), LIGHTEN("Sáng hơn", "Lighten"),
}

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
    val alpha: Float = 1f,
    /** How long the way in (and out) of the animation takes. */
    val animMs: Long = ANIM_MS,
    // For an overlay video: where in its file it starts, how long the file is, its sound and its width over height.
    val inMs: Long = 0,
    val sourceMs: Long = 0,
    val volume: Float = 1f,
    val hasAudio: Boolean = false,
    val aspect: Float = 1f,
    val blend: Blend = Blend.NORMAL,
    /** The screen colour removed from an overlay video; 0 removes nothing. */
    val chroma: Int = 0,
    val chromaLevel: Float = 0.5f,
    /** The way out, how long it takes, and what repeats in between. */
    val animOut: Anim = Anim.NONE,
    val animOutMs: Long = ANIM_MS,
    val loop: Loop = Loop.NONE,
) {
    /** How it looks at [ms] on the timeline, from its animations. */
    fun pose(ms: Long): Pose = poseAt(anim, ms - startMs, durationMs, animMs, animOut, loop, animOutMs)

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

/**
 * A sound on the timeline. A looping one is background music: from [startMs] it repeats up to [untilMs],
 * or to the end of the video when that is 0.
 */
data class Sound(
    val uri: String,
    val name: String,
    val sourceMs: Long,
    val startMs: Long = 0,
    val inMs: Long = 0,
    val outMs: Long = sourceMs,
    val speed: Float = 1f,
    val volume: Float = 1f,
    val fadeInMs: Long = 0,
    val fadeOutMs: Long = 0,
    val loop: Boolean = false,
    val id: Long = nextId(),
    val untilMs: Long = 0,
    /** For one piece of a repeated sound: how much of the whole run comes before and after it, so fades span the run. */
    val headMs: Long = 0,
    val tailMs: Long = 0,
    val pitch: Float = 0f,
    val voiceFx: VoiceFx = VoiceFx.NONE,
    val denoise: Boolean = false,
) {
    val durationMs: Long get() = ((outMs - inMs) / speed.toDouble()).roundToLong().coerceAtLeast(1)
    val endMs: Long get() = startMs + durationMs

    /** Where it stops on a video [total] ms long. */
    fun endOn(total: Long): Long = if (!loop) endMs else if (untilMs > 0) min(untilMs, total) else total

    /** The plain pieces that are played: a looping sound is repeated, and nothing goes past the end of the video. */
    fun pieces(total: Long): List<Sound> {
        val end = min(endOn(total), total)
        val out = mutableListOf<Sound>()
        var at = startMs
        while (at < end && out.size < 500) {
            val length = min(end - at, durationMs)
            val stop = if (length == durationMs) outMs else inMs + (length * speed.toDouble()).toLong()
            if (stop - inMs < 20) break
            out += copy(startMs = at, outMs = stop, loop = false, untilMs = 0, headMs = at - startMs, tailMs = (end - at - length).coerceAtLeast(0))
            at += length
            if (!loop) break
        }
        return out
    }
}

data class CaptionStyle(
    val style: TextStyle = TextStyle(),
    val y: Float = 0.76f,
    val size: Float = 1f,
    val karaoke: Boolean = true,
    val highlight: Int = 0xFFFFE14D.toInt(),
    val anim: Anim = Anim.NONE,
    val x: Float = 0.5f,
    val animOut: Anim = Anim.NONE,
    val loop: Loop = Loop.NONE,
) {
    /** How the line [cap] looks at [ms] on the timeline, from the captions' animations. */
    fun pose(cap: TimedCap, ms: Long): Pose = poseAt(anim, ms - cap.startMs, cap.endMs - cap.startMs, ANIM_MS, animOut, loop)

    /** Lines on screen at the same time are stacked upwards. */
    fun laneY(lane: Int): Float = y - lane * 0.085f * size
}

/** A caption placed on the timeline. */
data class TimedCap(val clipId: Long, val index: Int, val startMs: Long, val endMs: Long, val text: String, val words: List<Word>, val id: Long = 0, val second: String = "") {
    /** Everything this caption writes on the video. The spoken words come first, so highlighting them still counts right. */
    val shown: String get() = if (second.isEmpty()) text else "$text\n$second"
}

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
    /** All the video's own sound switched off, keeping each clip's volume for later. */
    val muted: Boolean = false,
    /** A picture shown as the very first frame of the exported video, so that it is the one seen in galleries. */
    val cover: String = "",
    /** Width over height of the first video when [ratio] is ORIGINAL. */
    val originalShape: Float = 0f,
    val effects: List<FxItem> = emptyList(),
) {
    /** Width over height of the frame. */
    val shape: Float get() = if (ratio != Ratio.ORIGINAL) ratio.w.toFloat() / ratio.h else if (originalShape > 0f) originalShape.coerceIn(0.2f, 5f) else 9f / 16f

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
    fun effect(id: Long?): FxItem? = effects.firstOrNull { it.id == id }
    fun updateEffect(id: Long, change: (FxItem) -> FxItem): Project = copy(effects = effects.map { if (it.id == id) change(it) else it })

    /** A new effect from [ms], cut short where the video ends. Null when there is no video to put it on. */
    fun newEffect(fx: Fx, ms: Long): FxItem? {
        if (clips.isEmpty()) return null
        val start = ms.coerceIn(0, (durationMs - MIN_ITEM_MS).coerceAtLeast(0))
        return FxItem(fx, start, minOf(FX_MS, durationMs - start).coerceAtLeast(MIN_ITEM_MS))
    }

    /** Effects that were set on a clip itself (older projects, templates) move to the effects track, where they can be edited. */
    fun liftEffects(): Project {
        if (clips.none { it.fx != Fx.NONE }) return this
        var at = 0L
        val lifted = mutableListOf<FxItem>()
        for (c in clips) {
            if (c.fx != Fx.NONE) lifted += FxItem(c.fx, at, c.durationMs, c.fxStrength, c.fxSpeed)
            at += c.durationMs
        }
        return copy(clips = clips.map { if (it.fx == Fx.NONE) it else it.copy(fx = Fx.NONE) }, effects = effects + lifted)
    }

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
        val first = c.lines(c.startMs, at)
        val taken = first.mapTo(HashSet()) { it.id }
        val left = c.copy(endMs = at, captions = first, animOut = ClipAnim.NONE)
        val right = c.copy(
            startMs = at, transition = Transition.NONE, id = nextId(), animIn = ClipAnim.NONE,
            captions = c.lines(at, c.endMs).map { if (it.id in taken) it.copy(id = nextId()) else it },
        )
        return copy(clips = clips.take(i) + left + right + clips.drop(i + 1))
    }

    /** Replaces one clip by several; the first keeps its id and way in. */
    private fun pieces(i: Int, parts: List<Clip>): Project {
        val c = clips[i]
        val taken = HashSet<Long>()
        val list = parts.mapIndexed { n, part ->
            val lines = c.lines(part.startMs, part.endMs).map { if (taken.add(it.id)) it else it.copy(id = nextId()) }
            val part = part.copy(animIn = if (n == 0) part.animIn else ClipAnim.NONE, animOut = if (n == parts.lastIndex) part.animOut else ClipAnim.NONE)
            if (n == 0) part.copy(id = c.id, transition = c.transition, captions = lines) else part.copy(id = nextId(), transition = Transition.NONE, captions = lines)
        }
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
        effects = effects.filterNot { it.id == id },
    ).removeCaption(id)

    fun duplicate(id: Long): Project {
        val i = clips.indexOfFirst { it.id == id }
        if (i >= 0) return copy(clips = clips.take(i + 1) + clips[i].copy(id = nextId(), captions = clips[i].captions.map { it.copy(id = nextId()) }) + clips.drop(i + 1))
        layer(id)?.let { return copy(layers = layers + it.copy(id = nextId(), startMs = it.startMs + 200, y = (it.y + 0.06f).coerceAtMost(0.95f))) }
        sound(id)?.let { return copy(sounds = sounds + it.copy(id = nextId(), startMs = if (it.loop) 0 else it.endMs, loop = false, untilMs = 0)) }
        effect(id)?.let { return copy(effects = effects + it.copy(id = nextId(), startMs = it.endMs.coerceAtMost((durationMs - MIN_ITEM_MS).coerceAtLeast(0)))) }
        timedCaption(id)?.let { line ->
            val copyId = nextId()
            val both = copy(clips = clips.map { c ->
                val n = c.captions.indexOfFirst { it.id == id }
                if (n < 0) c else c.copy(captions = c.captions.toMutableList().apply { add(n + 1, c.captions[n].copy(id = copyId)) })
            })
            return both.placeCaption(copyId, line.endMs, line.endMs + (line.endMs - line.startMs))
        }
        return this
    }

    /** Output frame size for a given short side; both values are even, as encoders require. */
    fun outputSize(shortSide: Int): Pair<Int, Int> {
        fun even(v: Int) = v - v % 2
        val (rw, rh) = if (ratio == Ratio.ORIGINAL) (shape * 10_000).toInt() to 10_000 else ratio.w to ratio.h
        var short = shortSide
        var long = (shortSide.toLong() * maxOf(rw, rh) / minOf(rw, rh)).toInt()
        if (long > MAX_SIDE) {
            short = (short.toLong() * MAX_SIDE / long).toInt()
            long = MAX_SIDE
        }
        return if (rw <= rh) even(short) to even(long) else even(long) to even(short)
    }

    fun timedCaptions(): List<TimedCap> {
        val out = mutableListOf<TimedCap>()
        val total = durationMs
        var at = 0L
        for (c in clips) {
            fun place(src: Long) = at + ((src.coerceIn(c.startMs, c.endMs) - c.startMs) / c.speed.toDouble()).roundToLong()
            c.captions.forEachIndexed { n, cap ->
                if (cap.endMs > c.startMs && cap.startMs < c.endMs) {
                    val from = place(cap.startMs)
                    val to = if (cap.free) min(total, at + ((cap.endMs - c.startMs) / c.speed.toDouble()).roundToLong()) else place(cap.endMs)
                    if (to - from >= 50) {
                        val words = cap.words.filter { it.endMs > c.startMs && it.startMs < c.endMs }.map { Word(place(it.startMs), place(it.endMs), it.text) }
                        out += TimedCap(c.id, n, from, to, cap.text, words, cap.id, cap.second)
                    }
                }
            }
            at += c.durationMs
        }
        return out.sortedBy { it.startMs }
    }

    fun timedCaption(id: Long?): TimedCap? = if (id == null) null else timedCaptions().firstOrNull { it.id == id }

    fun updateCaption(id: Long, change: (Cap) -> Cap): Project =
        copy(clips = clips.map { c -> if (c.captions.none { it.id == id }) c else c.copy(captions = c.captions.map { if (it.id == id) change(it) else it }) })

    fun removeCaption(id: Long): Project =
        copy(clips = clips.map { c -> if (c.captions.none { it.id == id }) c else c.copy(captions = c.captions.filterNot { it.id == id }) })

    /** Takes one of the two languages off every bilingual caption: the added one, or with [first] the original. */
    fun dropCaptionLanguage(first: Boolean): Project = copy(clips = clips.map { c ->
        c.copy(captions = c.captions.map { cap ->
            when {
                cap.second.isEmpty() -> cap
                first -> cap.copy(text = cap.second, second = "", words = emptyList())
                else -> cap.copy(second = "")
            }
        })
    })

    /** Puts a caption where the finger left it, at timeline times [from] to [to]; from then on it keeps that length. */
    fun placeCaption(id: Long, from: Long, to: Long): Project {
        val line = timedCaption(id) ?: return this
        val cap = clips.firstNotNullOfOrNull { c -> c.captions.firstOrNull { it.id == id } } ?: return this
        val start = from.coerceIn(0, (durationMs - MIN_CLIP_MS).coerceAtLeast(0))
        val end = to.coerceIn(start + MIN_CLIP_MS, max(durationMs, start + MIN_CLIP_MS))
        val i = indexAt(start)
        if (i < 0) return this
        val c = clips[i]
        val at = startOf(i)
        fun source(t: Long) = c.startMs + ((t - at) * c.speed.toDouble()).roundToLong()
        // Word times only survive a move; a new length spreads the words evenly again.
        val moved = abs((end - start) - (line.endMs - line.startMs)) <= 2
        val words = if (moved) line.words.map { Word(source(it.startMs - line.startMs + start), source(it.endMs - line.startMs + start), it.text) } else emptyList()
        val next = cap.copy(startMs = source(start), endMs = source(end), words = words, free = true)
        return removeCaption(id).update(c.id) { it.copy(captions = (it.captions + next).sortedBy { l -> l.startMs }) }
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
                    .map { l -> Cap(source(l.startMs), source(l.endMs), l.text, l.words.map { Word(source(it.startMs), source(it.endMs), it.text) }, second = l.second) },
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

/** The caption lines that belong to the part [from, to) of this clip's source; a hand-placed one goes where it starts. */
private fun Clip.lines(from: Long, to: Long): List<Cap> =
    captions.filter { if (it.free) maxOf(it.startMs, startMs) in from until to else it.endMs > from && it.startMs < to }

// ----- touching the timeline: the same three moves for every kind of item

/** Where an item stands on the timeline. */
data class Span(val from: Long, val to: Long)

fun Project.span(id: Long): Span? {
    val i = clips.indexOfFirst { it.id == id }
    if (i >= 0) return Span(startOf(i), startOf(i) + clips[i].durationMs)
    layer(id)?.let { return Span(it.startMs, it.endMs) }
    sound(id)?.let { return Span(it.startMs, maxOf(it.endOn(durationMs), it.startMs + 1)) }
    effect(id)?.let { return Span(it.startMs, it.endMs) }
    return timedCaption(id)?.let { Span(it.startMs, it.endMs) }
}

/**
 * The project with one item changed by a finger that travelled [delta] ms: [edge] -1 pulls its start,
 * 1 its end, 0 moves the whole item. Always worked out from where the item stood when the finger went down.
 */
fun Project.dragged(id: Long, edge: Int, delta: Long): Project {
    val total = durationMs
    val i = clips.indexOfFirst { it.id == id }
    if (i >= 0) {
        val c = clips[i]
        val source = (delta * c.speed.toDouble()).roundToLong()
        return when {
            edge == 0 -> reordered(id, delta)
            // A photo has no time of its own: either end only changes how long it stays.
            c.image -> {
                val length = c.endMs - if (edge < 0) delta else -delta
                update(id) { it.copy(startMs = 0, endMs = length.coerceIn(300, IMAGE_MAX_MS)) }
            }
            edge < 0 -> trim(id, (c.startMs + source).coerceAtMost(c.endMs - MIN_CLIP_MS), c.endMs)
            else -> trim(id, c.startMs, c.endMs + source)
        }
    }
    layer(id)?.let { l ->
        return updateLayer(id) {
            when {
                edge < 0 -> {
                    // A video cannot be pulled out before the start of its file.
                    val lowest = if (l.kind == LayerKind.VIDEO) maxOf(-l.startMs, -l.inMs) else -l.startMs
                    val shift = delta.coerceIn(lowest, maxOf(lowest, l.durationMs - MIN_ITEM_MS))
                    // Keyframes stay at their moment of the video.
                    l.copy(
                        startMs = l.startMs + shift, durationMs = l.durationMs - shift, inMs = if (l.kind == LayerKind.VIDEO) l.inMs + shift else 0,
                        keys = l.keys.map { k -> k.copy(t = (k.t - shift).coerceAtLeast(0)) },
                    )
                }
                edge > 0 -> {
                    val longest = if (l.kind == LayerKind.VIDEO) maxOf(MIN_ITEM_MS, l.sourceMs - l.inMs) else Long.MAX_VALUE
                    l.copy(durationMs = (l.durationMs + delta).coerceIn(MIN_ITEM_MS, longest))
                }
                else -> l.copy(startMs = (l.startMs + delta).coerceIn(0, maxOf(0, total - MIN_ITEM_MS)))
            }
        }
    }
    sound(id)?.let { s ->
        return updateSound(id) {
            if (s.loop) {
                val end = s.endOn(total)
                when {
                    edge < 0 -> s.copy(startMs = (s.startMs + delta).coerceIn(0, maxOf(0, end - MIN_ITEM_MS)))
                    edge > 0 -> {
                        val until = (end + delta).coerceIn(minOf(total, s.startMs + MIN_ITEM_MS), total)
                        s.copy(untilMs = if (until >= total) 0 else until)
                    }
                    else -> {
                        val start = (s.startMs + delta).coerceIn(0, maxOf(0, total - MIN_ITEM_MS))
                        s.copy(startMs = start, untilMs = if (s.untilMs == 0L) 0 else s.untilMs + (start - s.startMs))
                    }
                }
            } else {
                val speed = s.speed.toDouble()
                when {
                    edge < 0 -> {
                        // Cannot go before the start of its file or of the video, nor eat the whole sound.
                        val lowest = maxOf(-s.inMs, -(s.startMs * speed).roundToLong())
                        val src = (delta * speed).roundToLong().coerceIn(lowest, maxOf(lowest, s.outMs - s.inMs - MIN_ITEM_MS))
                        s.copy(inMs = s.inMs + src, startMs = (s.startMs + (src / speed).roundToLong()).coerceAtLeast(0))
                    }
                    edge > 0 -> s.copy(outMs = (s.outMs + (delta * speed).roundToLong()).coerceIn(minOf(s.sourceMs, s.inMs + MIN_ITEM_MS), s.sourceMs))
                    else -> s.copy(startMs = (s.startMs + delta).coerceIn(0, maxOf(0, total - MIN_ITEM_MS)))
                }
            }
        }
    }
    effect(id)?.let { e ->
        return updateEffect(id) {
            when {
                edge < 0 -> {
                    val shift = delta.coerceIn(-e.startMs, maxOf(-e.startMs, e.durationMs - MIN_ITEM_MS))
                    e.copy(startMs = e.startMs + shift, durationMs = e.durationMs - shift)
                }
                edge > 0 -> e.copy(durationMs = (e.durationMs + delta).coerceAtLeast(MIN_ITEM_MS))
                else -> e.copy(startMs = (e.startMs + delta).coerceIn(0, maxOf(0, total - MIN_ITEM_MS)))
            }
        }
    }
    val line = timedCaption(id) ?: return this
    return when {
        delta == 0L -> this
        edge < 0 -> placeCaption(id, (line.startMs + delta).coerceIn(0, maxOf(0, line.endMs - MIN_ITEM_MS)), line.endMs)
        edge > 0 -> placeCaption(id, line.startMs, (line.endMs + delta).coerceAtLeast(line.startMs + MIN_ITEM_MS))
        else -> {
            val start = (line.startMs + delta).coerceIn(0, maxOf(0, total - MIN_ITEM_MS))
            placeCaption(id, start, start + (line.endMs - line.startMs))
        }
    }
}

/** Moves a clip to the place where its middle now is, [delta] ms from where it was. */
private fun Project.reordered(id: Long, delta: Long): Project {
    val i = clips.indexOfFirst { it.id == id }
    val c = clips[i]
    val middle = startOf(i) + c.durationMs / 2 + delta
    var at = 0L
    var place = 0
    for (other in clips) {
        if (other.id == id) continue
        if (at + other.durationMs / 2 < middle) place++
        at += other.durationMs
    }
    if (place == i) return this
    val list = clips.filterNot { it.id == id }.toMutableList()
    list.add(place, c)
    return copy(clips = list)
}

/** Every time an edge can stick to: the ends of the video and of all other items. */
fun Project.snapPoints(except: Long): List<Long> {
    val out = mutableListOf(0L, durationMs)
    var at = 0L
    clips.forEach { if (it.id != except) { out += at; out += at + it.durationMs }; at += it.durationMs }
    layers.filter { it.id != except }.forEach { out += it.startMs; out += it.endMs }
    sounds.filter { it.id != except }.forEach { out += it.startMs; out += it.endOn(durationMs) }
    effects.filter { it.id != except }.forEach { out += it.startMs; out += it.endMs }
    timedCaptions().filter { it.id != except }.forEach { out += it.startMs; out += it.endMs }
    return out
}

/** [delta] adjusted so that one of the [edges] lands exactly on a point, when it comes within [reach]. */
fun stick(delta: Long, edges: List<Long>, points: List<Long>, reach: Long): Long {
    var best: Long? = null
    for (edge in edges) {
        for (point in points) {
            val gap = point - (edge + delta)
            if (abs(gap) <= reach && (best == null || abs(gap) < abs(best))) best = gap
        }
    }
    return delta + (best ?: 0L)
}

/** Cuts a title, sticker, sound or caption in two at [ms]. Unchanged when [ms] is not well inside it. */
fun Project.splitItem(id: Long, ms: Long): Project {
    fun inside(from: Long, to: Long) = ms - from >= MIN_CLIP_MS && to - ms >= MIN_CLIP_MS
    effect(id)?.let { e ->
        if (!inside(e.startMs, e.endMs)) return this
        val left = e.copy(durationMs = ms - e.startMs)
        val right = e.copy(id = nextId(), startMs = ms, durationMs = e.endMs - ms)
        return copy(effects = effects.flatMap { if (it.id == id) listOf(left, right) else listOf(it) })
    }
    layer(id)?.let { l ->
        if (!inside(l.startMs, l.endMs)) return this
        val cut = ms - l.startMs
        val whole = if (l.keys.isEmpty()) l else l.withKey(ms)
        val pose = l.at(ms)
        val left = whole.copy(durationMs = cut, keys = whole.keys.filter { it.t <= cut })
        val right = whole.copy(
            id = nextId(), startMs = ms, durationMs = l.durationMs - cut, inMs = if (l.kind == LayerKind.VIDEO) l.inMs + cut else 0,
            x = pose.x, y = pose.y, scale = pose.scale, rotation = pose.rotation,
            keys = whole.keys.filter { it.t >= cut }.map { it.copy(t = it.t - cut) },
        )
        return copy(layers = layers.flatMap { if (it.id == id) listOf(left, right) else listOf(it) })
    }
    sound(id)?.let { s ->
        val end = s.endOn(durationMs)
        if (!inside(s.startMs, end)) return this
        // A repeated sound is first written out as the pieces it is made of.
        val parts = if (!s.loop) listOf(s) else s.pieces(durationMs).let { made ->
            made.mapIndexed { n, p ->
                p.copy(
                    id = if (n == 0) p.id else nextId(), headMs = 0, tailMs = 0,
                    fadeInMs = if (n == 0) s.fadeInMs else 0, fadeOutMs = if (n == made.lastIndex) s.fadeOutMs else 0,
                )
            }
        }
        val cut = parts.flatMap { p ->
            if (!inside(p.startMs, p.endMs)) listOf(p) else {
                val src = p.inMs + ((ms - p.startMs) * p.speed.toDouble()).roundToLong()
                listOf(p.copy(outMs = src, fadeOutMs = 0), p.copy(id = nextId(), inMs = src, startMs = ms, fadeInMs = 0))
            }
        }
        return copy(sounds = sounds.flatMap { if (it.id == id) cut else listOf(it) })
    }
    val line = timedCaption(id) ?: return this
    if (!inside(line.startMs, line.endMs)) return this
    val copyId = nextId()
    val both = copy(clips = clips.map { c ->
        val n = c.captions.indexOfFirst { it.id == id }
        if (n < 0) c else c.copy(captions = c.captions.toMutableList().apply { add(n + 1, c.captions[n].copy(id = copyId)) })
    })
    return both.placeCaption(id, line.startMs, ms).placeCaption(copyId, ms, line.endMs)
}

/** An angle within half a turn either way, drawn to the upright ones when it is close. */
fun settledAngle(degrees: Float): Float {
    var d = degrees % 360f
    if (d > 180f) d -= 360f
    if (d < -180f) d += 360f
    val square = (d / 90f).roundToInt() * 90f
    return if (abs(d - square) < 4f) square else d
}

/**
 * The row of each item among things that can cover each other: one that comes later in the list
 * is on top in the picture and sits lower on the timeline.
 */
fun <T> stacked(items: List<T>, from: (T) -> Long, to: (T) -> Long): List<Int> {
    val rows = IntArray(items.size)
    for (i in items.indices) {
        for (j in 0 until i) if (from(items[i]) < to(items[j]) && from(items[j]) < to(items[i])) rows[i] = max(rows[i], rows[j] + 1)
    }
    return rows.toList()
}

/** Takes a title or sticker [steps] places towards the front, or back when negative, among those it overlaps. */
fun Project.restacked(id: Long, steps: Int): Project {
    var list = layers
    repeat(abs(steps)) {
        val i = list.indexOfFirst { it.id == id }
        if (i < 0) return this
        val me = list[i]
        fun meets(o: Layer) = me.startMs < o.endMs && o.startMs < me.endMs
        val j = if (steps > 0) (i + 1 until list.size).firstOrNull { meets(list[it]) } else (i - 1 downTo 0).firstOrNull { meets(list[it]) }
        if (j != null) list = list.toMutableList().apply { add(j, removeAt(i)) }
    }
    return if (list == layers) this else copy(layers = list)
}

/** Items that overlap in time go one above the other. */
fun <T> lanes(items: List<T>, from: (T) -> Long, to: (T) -> Long): List<List<T>> {
    val lanes = mutableListOf<MutableList<T>>()
    for (item in items.sortedBy(from)) {
        val lane = lanes.firstOrNull { to(it.last()) <= from(item) }
        if (lane != null) lane += item else lanes += mutableListOf(item)
    }
    return lanes
}

fun captionLanes(captions: List<TimedCap>): List<List<TimedCap>> = lanes(captions, { it.startMs }, { it.endMs })

/** How many overlay videos can be on screen together: each one needs a decoder of its own. */
const val VIDEO_ROWS = 3

/** The row of the overlay track each video plays in. Videos that overlap get different rows. */
fun List<Layer>.videoRows(): Map<Long, Int> {
    val ends = LongArray(VIDEO_ROWS)
    val out = HashMap<Long, Int>()
    for (l in filter { it.kind == LayerKind.VIDEO }.sortedBy { it.startMs }) {
        val row = ends.indices.firstOrNull { ends[it] <= l.startMs } ?: continue
        ends[row] = l.endMs
        out[l.id] = row
    }
    return out
}

/** The size of an overlay video on a frame: most of its width at scale 1, without leaving it in height. */
fun videoSize(layer: Layer, frameWidth: Float, frameHeight: Float): Pair<Float, Float> {
    val aspect = layer.aspect.coerceIn(0.05f, 20f)
    var w = frameWidth * 0.6f
    var h = w / aspect
    if (h > frameHeight * 0.6f) {
        h = frameHeight * 0.6f
        w = h * aspect
    }
    return w * layer.scale to h * layer.scale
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

/**
 * How an animated layer looks. Offsets are fractions of the frame, [sx] and [sy] stretch it on top of [scale],
 * [reveal] below 1 shows only the first part of its text.
 */
data class Pose(
    val alpha: Float = 1f, val scale: Float = 1f, val dx: Float = 0f, val dy: Float = 0f, val rotation: Float = 0f, val reveal: Float = 1f,
    val sx: Float = 1f, val sy: Float = 1f,
)

/** The pose of something coming in by [anim], [p] running from 0 (not there yet) to 1 (in place). */
private fun entering(anim: Anim, p: Float): Pose {
    val e = 1f - (1f - p) * (1f - p)
    val soon = min(p * 2, 1f)
    return when (anim) {
        Anim.NONE, Anim.TYPE -> Pose()
        Anim.FADE -> Pose(alpha = p)
        Anim.POP -> Pose(alpha = soon, scale = if (p < 0.7f) 0.3f + p / 0.7f * 0.85f else 1.15f - (p - 0.7f) / 0.3f * 0.15f)
        Anim.SLIDE_UP -> Pose(alpha = p, dy = 0.12f * (1 - e))
        Anim.SLIDE_DOWN -> Pose(alpha = p, dy = -0.12f * (1 - e))
        Anim.SLIDE_LEFT -> Pose(alpha = soon, dx = -0.9f * (1 - e))
        Anim.SLIDE_RIGHT -> Pose(alpha = soon, dx = 0.9f * (1 - e))
        Anim.ZOOM -> Pose(alpha = p, scale = 0.2f + 0.8f * e)
        Anim.ZOOM_BIG -> Pose(alpha = p, scale = 2.5f - 1.5f * e)
        Anim.DROP -> Pose(alpha = min(p * 3, 1f), dy = -0.6f * (1 - e))
        Anim.SPIN -> Pose(alpha = p, rotation = -360f * (1 - e), scale = 0.3f + 0.7f * e)
        Anim.ROLL -> Pose(alpha = p, dx = -0.6f * (1 - e), rotation = -360f * (1 - e))
        Anim.FLIP -> Pose(alpha = min(p * 3, 1f), sx = max(0.02f, sin(e * PI.toFloat() / 2)))
        Anim.SQUASH -> Pose(alpha = min(p * 3, 1f), sx = 2f - e, sy = max(0.02f, e))
        Anim.ELASTIC -> Pose(alpha = min(p * 4, 1f), scale = if (p >= 1f) 1f else max(0.02f, 1f - exp(-6f * p) * cos(12f * p)))
        Anim.BOUNCE -> {
            // Falls, and hops twice before it settles.
            val h = when {
                p < 0.55f -> 1 - (p / 0.55f) * (p / 0.55f)
                p < 0.8f -> ((p - 0.55f) / 0.25f).let { 0.3f * 4 * it * (1 - it) }
                else -> ((p - 0.8f) / 0.2f).let { 0.1f * 4 * it * (1 - it) }
            }
            Pose(alpha = soon, dy = -0.2f * h)
        }
    }
}

/** What [loop] adds [s] seconds after the layer appeared. */
private fun looping(loop: Loop, s: Float): Pose {
    val turn = 2 * PI.toFloat()
    return when (loop) {
        Loop.NONE -> Pose()
        Loop.PULSE -> Pose(scale = 1f + 0.07f * sin(s * turn * 1.2f))
        Loop.HEARTBEAT -> {
            val beat = (s * 1.1f) % 1f
            fun thump(at: Float) = max(0f, 1f - abs(beat - at) / 0.09f)
            Pose(scale = 1f + 0.14f * thump(0.1f) + 0.09f * thump(0.32f))
        }
        Loop.SWING -> Pose(rotation = 8f * sin(s * 4f))
        Loop.SHAKE -> Pose(dx = 0.008f * sin(s * 47f), dy = 0.006f * sin(s * 39f))
        Loop.FLOAT -> Pose(dy = 0.015f * sin(s * 2.4f))
        Loop.SWAY -> Pose(dx = 0.03f * sin(s * 1.8f))
        Loop.BOUNCE -> Pose(dy = -0.035f * abs(sin(s * 5f)))
        Loop.SPIN -> Pose(rotation = (s * 180f) % 360f)
        Loop.BLINK -> Pose(alpha = if ((s * 2f) % 1f < 0.6f) 1f else 0.1f)
        Loop.JELLY -> Pose(sx = 1f + 0.09f * sin(s * 8f), sy = 1f - 0.09f * sin(s * 8f))
    }
}

/**
 * The pose [t] ms after a layer of [duration] ms appears: its way in [anim] over [way] ms, its way out [out]
 * over [outWay] ms, and [loop] all along.
 */
fun poseAt(anim: Anim, t: Long, duration: Long, way: Long = ANIM_MS, out: Anim = Anim.NONE, loop: Loop = Loop.NONE, outWay: Long = way): Pose {
    // The two ways never take more than the whole time between them.
    val half = (duration / 2).coerceAtLeast(1)
    val inSpan = if (out == Anim.NONE) min(way, duration).coerceAtLeast(1) else min(way, half).coerceAtLeast(1)
    val outSpan = if (anim == Anim.NONE) min(outWay, duration).coerceAtLeast(1) else min(outWay, half).coerceAtLeast(1)
    val arriving = entering(anim, (t.toFloat() / inSpan).coerceIn(0f, 1f))
    val leaving = entering(out, ((duration - t).toFloat() / outSpan).coerceIn(0f, 1f))
    val going = looping(loop, t / 1000f)
    var reveal = 1f
    if (anim == Anim.TYPE) reveal = (t.toFloat() / min(way * 10 / 3, duration * 2 / 3).coerceAtLeast(1)).coerceIn(0f, 1f)
    if (out == Anim.TYPE) reveal = min(reveal, ((duration - t).toFloat() / min(outWay * 10 / 3, duration * 2 / 3).coerceAtLeast(1)).coerceIn(0f, 1f))
    // Leaving moves on the way it would have come from the other side.
    return Pose(
        alpha = arriving.alpha * leaving.alpha * going.alpha,
        scale = arriving.scale * leaving.scale * going.scale,
        dx = arriving.dx - leaving.dx + going.dx,
        dy = arriving.dy - leaving.dy + going.dy,
        rotation = arriving.rotation - leaving.rotation + going.rotation,
        reveal = reveal,
        sx = arriving.sx * leaving.sx * going.sx,
        sy = arriving.sy * leaving.sy * going.sy,
    )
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
    return lines.sortedBy { it.startMs }.mapIndexed { i, l -> "${i + 1}\n${stamp(l.startMs)} --> ${stamp(l.endMs)}\n${l.shown}\n" }.joinToString("\n")
}

/** The words alone, one caption to a line, in the order they are spoken. */
fun toTxt(lines: List<TimedCap>): String = lines.sortedBy { it.startMs }.joinToString("") { cap ->
    listOf(cap.text, cap.second).filter { it.isNotEmpty() }.joinToString("") { it.replace('\n', ' ').trim() + "\n" }
}

/** Pixels per millisecond on the timeline. Long projects are squeezed: layouts have a size limit. */
fun timelineScale(base: Float, zoom: Float, totalMs: Long): Float = minOf(base * zoom, MAX_TIMELINE_PX / totalMs.coerceAtLeast(1))

const val MAX_TIMELINE_PX = 100_000f

fun timeLabel(ms: Long): String {
    val s = ms / 1000
    return "%02d:%02d.%d".format(java.util.Locale.ROOT, s / 60, s % 60, (ms % 1000) / 100)
}
