package app.atcut.editor

import kotlin.math.max
import kotlin.math.min

/*
 * Templates: a video with the pictures taken out. A recipe is an ordinary project whose clips have no file;
 * using it puts the user's photos and videos into those places. No Android here, so it is tested directly.
 */

data class Template(val id: String, val name: String, val icon: String, val from: Long, val to: Long, val recipe: Project)

/** Puts [media] (whole clips, in the order picked) into [recipe]. Fewer files than places are used again; more files make more places. */
fun fillTemplate(recipe: Project, media: List<Clip>, name: String): Project {
    require(media.isNotEmpty() && recipe.clips.isNotEmpty())
    val used = HashMap<Int, Long>()
    val clips = (0 until max(recipe.clips.size, media.size)).map { i ->
        val slot = recipe.clips[i % recipe.clips.size]
        val index = i % media.size
        val source = media[index]
        if (source.image) {
            slot.copy(
                uri = source.uri, sourceMs = IMAGE_MAX_MS, startMs = 0, endMs = slot.durationMs.coerceIn(500, IMAGE_MAX_MS),
                image = true, hasAudio = false, speed = 1f, captions = emptyList(), id = nextId(),
            )
        } else {
            // A video used twice goes on from where it stopped, and starts over when what is left is too short.
            val length = slot.endMs - slot.startMs
            var from = used[index] ?: 0L
            if (from + length > source.sourceMs) from = max(0L, source.sourceMs - length)
            val to = min(source.sourceMs, from + length)
            used[index] = to
            slot.copy(
                uri = source.uri, sourceMs = source.sourceMs, startMs = from, endMs = to,
                image = false, hasAudio = source.hasAudio, captions = emptyList(), id = nextId(),
            )
        }
    }
    val total = clips.sumOf { it.durationMs }
    val was = recipe.durationMs
    val layers = recipe.layers.mapNotNull { layer ->
        val whole = layer.startMs == 0L && layer.durationMs >= was - 100
        val atEnd = layer.endMs >= was - 100
        when {
            whole -> layer.copy(durationMs = total, id = nextId())
            // What closed the template closes the video too.
            atEnd -> min(layer.durationMs, total).let { layer.copy(startMs = total - it, durationMs = it, id = nextId()) }
            layer.startMs >= total - 200 -> null
            else -> layer.copy(durationMs = min(layer.durationMs, total - layer.startMs), id = nextId())
        }
    }
    val sounds = recipe.sounds.filter { it.startMs < total }.map { it.copy(id = nextId()) }
    val effects = recipe.effects.filter { it.startMs < total - 200 }.map {
        val whole = it.startMs == 0L && it.durationMs >= was - 100
        it.copy(durationMs = if (whole) total else min(it.durationMs, total - it.startMs), id = nextId())
    }
    return recipe.copy(clips = clips, layers = layers, sounds = sounds, effects = effects, id = "p" + nextId(), name = name).liftEffects()
}

/** [project] with everything personal taken out, to be used again with other photos and videos. */
fun asTemplate(project: Project, name: String): Project {
    fun builtIn(uri: String) = uri.startsWith("asset:///")
    return project.copy(
        clips = project.clips.map {
            val length = it.endMs - it.startMs
            it.copy(
                uri = "", sourceMs = length, startMs = 0, endMs = length, image = false, hasAudio = true, captions = emptyList(),
                rotation = 0, mirror = false, zoom = 1f, panX = 0f, panY = 0f, tilt = 0f, crop = Edges(), cutout = Cutout.NONE, backUri = "",
            )
        },
        layers = project.layers.filter { it.kind != LayerKind.VIDEO && (it.kind != LayerKind.IMAGE || builtIn(it.uri)) },
        sounds = project.sounds.filter { builtIn(it.uri) },
        id = "t" + nextId(),
        name = name,
    )
}

private fun slot(ms: Long) = Clip(uri = "", sourceMs = ms, endMs = ms)

private fun title(text: String, startMs: Long, ms: Long, style: TextStyle, y: Float = 0.2f, anim: Anim = Anim.FADE) =
    // Fades and slides also leave the way they came.
    Layer(LayerKind.TEXT, startMs, ms, text, y = y, style = style, anim = anim, animOut = if (anim == Anim.FADE || anim == Anim.SLIDE_UP) anim else Anim.NONE)

private fun sticker(emoji: String, startMs: Long, ms: Long, x: Float = 0.5f, y: Float = 0.3f) =
    Layer(LayerKind.STICKER, startMs, ms, emoji, x = x, y = y, anim = Anim.POP)

/** The templates that come with the app, worded by [tr]. */
fun builtInTemplates(tr: (String, String) -> String): List<Template> {
    val black = 0xFF000000.toInt()
    fun template(id: String, name: String, icon: String, from: Long, to: Long, recipe: Project) = Template(id, name, icon, from, to, recipe.copy(name = name))

    val memories = Project(
        clips = List(6) { i ->
            slot(3000).copy(motion = if (i % 2 == 0) Motion.ZOOM_IN else Motion.ZOOM_OUT, transition = if (i > 0) Transition.DISSOLVE else Transition.NONE, filter = Filter.GOLD, filterStrength = 0.6f)
        },
        layers = TextStyle("lobster", -1, 0xFFFF6FB5.toInt(), 0.12f).let {
            listOf(title(tr("Kỷ niệm đẹp", "Good memories"), 0, 3000, it), title(tr("Nhớ mãi", "Never forget"), 15000, 3000, it))
        },
        canvas = Canvas.BLUR,
    )
    val fast = Project(
        clips = List(10) { i ->
            slot(800).copy(
                transition = if (i == 0) Transition.NONE else if (i % 2 == 1) Transition.FLASH_WHITE else Transition.ZOOM,
                motion = if (i % 3 == 0) Motion.SHAKE else Motion.ZOOM_IN, filter = Filter.VIVID,
            )
        },
        layers = listOf(title(tr("XEM NGAY", "WATCH THIS"), 0, 1600, TextStyle("anton", 0xFFFFE14D.toInt(), black, 0.14f), anim = Anim.POP)),
        sounds = (1..9).map { Sound(Library.soundUri("whoosh"), tr("Vút qua", "Whoosh"), 700, startMs = it * 800L - 150, volume = 0.6f) },
        canvas = Canvas.FILL,
    )
    val travel = Project(
        clips = List(5) { i ->
            slot(2500).copy(transition = if (i > 0) Transition.SLIDE else Transition.NONE, motion = if (i % 2 == 0) Motion.PAN_RIGHT else Motion.PAN_LEFT, filter = Filter.TEAL_ORANGE, filterStrength = 0.8f)
        },
        layers = listOf(
            title(tr("Chuyến đi của tôi", "My trip"), 0, 2500, TextStyle("paytone", -1, 0xFF1E5BFF.toInt(), 0.16f), y = 0.22f, anim = Anim.SLIDE_UP),
            sticker("📍", 0, 2500, y = 0.14f),
        ),
        canvas = Canvas.FILL,
    )
    val birthday = Project(
        clips = List(6) { i ->
            slot(2000).copy(transition = if (i > 0) Transition.CIRCLE else Transition.NONE, fx = if (i % 2 == 0) Fx.SPARKLE else Fx.HEARTS, fxStrength = 0.7f, filter = Filter.PINK, filterStrength = 0.6f)
        },
        layers = listOf(
            title(tr("Chúc mừng sinh nhật!", "Happy birthday!"), 0, 12000, TextStyle("pacifico", 0xFFFF6FB5.toInt(), -1, 0.12f), y = 0.14f, anim = Anim.BOUNCE),
            sticker("🎂", 0, 12000, y = 0.86f),
            sticker("🎉", 0, 2000, x = 0.85f, y = 0.26f),
        ),
        canvas = Canvas.BLUR,
    )
    val product = Project(
        clips = List(4) { i -> slot(2000).copy(transition = if (i > 0) Transition.ZOOM else Transition.NONE, motion = Motion.PULSE, filter = Filter.BRIGHT) },
        layers = TextStyle("montserrat", black, black, 0f, 0xFFFFE14D.toInt(), false).let {
            listOf(
                title(tr("HÀNG MỚI VỀ", "NEW ARRIVAL"), 0, 2000, it, anim = Anim.POP),
                title(tr("Đặt hàng ngay", "Order now"), 6000, 2000, it, y = 0.8f, anim = Anim.POP),
                sticker("🛒", 6000, 2000, y = 0.68f),
            )
        },
        sounds = listOf(Sound(Library.soundUri("ding"), tr("Ding", "Ding"), 1600, startMs = 6000)),
        canvas = Canvas.WHITE,
    )
    val cinema = Project(
        clips = List(4) { i -> slot(3500).copy(transition = if (i > 0) Transition.FADE_BLACK else Transition.NONE, motion = Motion.ZOOM_IN, fx = Fx.BARS, filter = Filter.CINEMA) },
        layers = listOf(title(tr("Chương một", "Chapter one"), 0, 3500, TextStyle("playfair", -1, black, 0f), y = 0.5f)),
        canvas = Canvas.FILL,
    )
    val beforeAfter = Project(
        clips = List(2) { i -> slot(3000).copy(transition = if (i > 0) Transition.PUSH else Transition.NONE) },
        layers = TextStyle("oswald", -1, black, 0f, 0xFFFF4D5E.toInt(), false).let {
            listOf(title(tr("TRƯỚC", "BEFORE"), 0, 3000, it, y = 0.14f, anim = Anim.POP), title(tr("SAU", "AFTER"), 3000, 3000, it, y = 0.14f, anim = Anim.POP))
        },
        canvas = Canvas.BLUR,
    )
    val retro = Project(
        clips = List(6) { i -> slot(2000).copy(transition = if (i > 0) Transition.GLITCH else Transition.NONE, fx = if (i % 2 == 0) Fx.VHS else Fx.FILM, filter = Filter.VINTAGE) },
        layers = listOf(title(tr("Ngày xưa", "Back then"), 0, 2000, TextStyle("bangers", 0xFFFF8A34.toInt(), -1, 0.14f), anim = Anim.TYPE)),
        ratio = Ratio.CLASSIC,
    )

    return listOf(
        template("memories", tr("Kỷ niệm", "Memories"), "🎞️", 0xFF7B4DFF, 0xFFFF6FB5, memories),
        template("fast", tr("Nhịp nhanh", "Fast cuts"), "⚡", 0xFFFF4D5E, 0xFFFFB020, fast),
        template("travel", tr("Du lịch", "Travel"), "🧳", 0xFF1E8BFF, 0xFF2FE0C8, travel),
        template("birthday", tr("Sinh nhật", "Birthday"), "🎂", 0xFFFF6FA5, 0xFFFFC371, birthday),
        template("product", tr("Bán hàng", "Product"), "🛍️", 0xFF12B886, 0xFFA9E34B, product),
        template("cinema", tr("Điện ảnh", "Cinematic"), "🎬", 0xFF30364F, 0xFF7A6FF0, cinema),
        template("before-after", tr("Trước và sau", "Before and after"), "✨", 0xFF0CA678, 0xFF228BE6, beforeAfter),
        template("retro", tr("Hoài niệm", "Retro"), "📼", 0xFF8D5524, 0xFFE8A33D, retro),
    )
}
