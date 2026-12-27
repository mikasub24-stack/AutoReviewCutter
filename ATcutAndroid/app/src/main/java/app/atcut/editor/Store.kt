package app.atcut.editor

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

data class ProjectInfo(val id: String, val name: String, val durationMs: Long, val modified: Long, val cover: String, val coverImage: Boolean)

/** One folder per project, one JSON file in it. */
object Store {
    private fun root(context: Context) = File(context.filesDir, "projects").apply { mkdirs() }
    private fun file(context: Context, id: String) = File(File(root(context), id).apply { mkdirs() }, "project.json")

    @Synchronized
    fun save(context: Context, p: Project) {
        runCatching {
            val target = file(context, p.id)
            val temp = File(target.parentFile, "project.tmp")
            temp.writeText(toJson(p).toString())
            temp.renameTo(target)
        }
    }

    fun load(context: Context, id: String): Project? = runCatching {
        val p = fromJson(JSONObject(file(context, id).readText()))
        // Media the app can no longer open is left out.
        p.copy(
            clips = p.clips.filter { Media.readable(context, it.uri) },
            layers = p.layers.filter { (it.kind != LayerKind.IMAGE && it.kind != LayerKind.VIDEO) || Media.readable(context, it.uri) },
            sounds = p.sounds.filter { Media.readable(context, it.uri) },
            cover = p.cover.takeIf { it.isNotEmpty() && Media.readable(context, it) }.orEmpty(),
        )
    }.getOrNull()

    fun list(context: Context): List<ProjectInfo> = (root(context).listFiles() ?: emptyArray()).mapNotNull { dir ->
        runCatching {
            val f = File(dir, "project.json")
            val p = fromJson(JSONObject(f.readText()))
            val first = p.clips.firstOrNull()
            val picture = p.cover.takeIf { it.isNotEmpty() && Media.readable(context, it) }
            ProjectInfo(p.id, p.name, p.durationMs, f.lastModified(), picture ?: first?.uri.orEmpty(), picture != null || first?.image == true)
        }.getOrNull()
    }.sortedByDescending { it.modified }

    fun delete(context: Context, id: String) {
        if (id.isNotBlank()) File(root(context), id).deleteRecursively()
    }

    fun rename(context: Context, id: String, name: String) {
        load(context, id)?.let { save(context, it.copy(name = name)) }
    }

    fun duplicate(context: Context, id: String) {
        load(context, id)?.let { save(context, it.copy(id = "p" + nextId(), name = it.name + " (2)")) }
    }

    // ----- templates the user saved

    private fun templateFolder(context: Context) = File(context.filesDir, "templates").apply { mkdirs() }

    fun saveTemplate(context: Context, recipe: Project) {
        File(templateFolder(context), recipe.id + ".json").writeText(toJson(recipe).toString())
    }

    fun templates(context: Context): List<Project> = (templateFolder(context).listFiles() ?: emptyArray())
        .sortedByDescending { it.lastModified() }
        .mapNotNull { runCatching { fromJson(JSONObject(it.readText())) }.getOrNull() }

    fun deleteTemplate(context: Context, id: String) {
        if (id.isNotBlank()) File(templateFolder(context), "$id.json").delete()
    }

    // ----- JSON

    private fun style(s: TextStyle) = JSONObject().put("font", s.font).put("color", s.color).put("stroke", s.stroke)
        .put("strokeWidth", s.strokeWidth.toDouble()).put("box", s.box).put("shadow", s.shadow)
        .put("align", s.align).put("spacing", s.spacing.toDouble()).put("leading", s.leading.toDouble())
        .put("bold", s.bold).put("italic", s.italic).put("underline", s.underline)
        .put("effect", s.effect.name).put("bubble", s.bubble.name).put("bubbleColor", s.bubbleColor)

    private fun style(o: JSONObject) = TextStyle(
        o.getString("font"), o.getInt("color"), o.getInt("stroke"), o.getDouble("strokeWidth").toFloat(), o.getInt("box"), o.getBoolean("shadow"),
        o.optInt("align", 1), o.float("spacing"), o.float("leading", 1f), o.optBoolean("bold"), o.optBoolean("italic"), o.optBoolean("underline"),
        enum(o, "effect", TextFx.NONE), enum(o, "bubble", Bubble.NONE), o.optInt("bubbleColor", -1),
    )

    /** The way in, the way out and the repeat of a title or of the captions, also as older versions saved them. */
    private fun motion(o: JSONObject): Triple<Anim, Anim, Loop> {
        val saved = o.optString("anim")
        val way = enum(o, "anim", Anim.NONE)
        // Older versions had one choice: these three also faded out, and shaking and swinging were among the ways in.
        val old = !o.has("animOut")
        val out = if (old && (way == Anim.FADE || way == Anim.SLIDE_UP || way == Anim.ZOOM)) way else enum(o, "animOut", Anim.NONE)
        val loop = if (old && saved == "SHAKE") Loop.SHAKE else if (old && saved == "SWING") Loop.SWING else enum(o, "loop", Loop.NONE)
        return Triple(way, out, loop)
    }

    private fun <T> array(list: List<T>, one: (T) -> JSONObject) = JSONArray().also { a -> list.forEach { a.put(one(it)) } }
    private fun <T> list(a: JSONArray?, one: (JSONObject) -> T): List<T> = if (a == null) emptyList() else (0 until a.length()).map { one(a.getJSONObject(it)) }
    private inline fun <reified T : Enum<T>> enum(o: JSONObject, key: String, fallback: T): T =
        runCatching { enumValueOf<T>(o.getString(key)) }.getOrDefault(fallback)

    private fun JSONObject.float(key: String, fallback: Float = 0f) = optDouble(key, fallback.toDouble()).toFloat()

    private fun cap(c: Cap) = JSONObject().put("s", c.startMs).put("e", c.endMs).put("t", c.text).put("f", c.free).put("id", c.id).put("t2", c.second)
        .put("w", array(c.words) { JSONObject().put("s", it.startMs).put("e", it.endMs).put("t", it.text) })

    private fun cap(o: JSONObject) = Cap(
        o.getLong("s"), o.getLong("e"), o.getString("t"), list(o.optJSONArray("w")) { Word(it.getLong("s"), it.getLong("e"), it.getString("t")) },
        o.optBoolean("f"), o.optLong("id").takeIf { it > 0 }?.also { reserveId(it) } ?: nextId(), o.optString("t2"),
    )

    fun toJson(p: Project): JSONObject {
        val clips = array(p.clips) { c ->
            val a = c.adjust
            JSONObject().put("id", c.id).put("uri", c.uri).put("source", c.sourceMs).put("start", c.startMs).put("end", c.endMs)
                .put("image", c.image).put("hasAudio", c.hasAudio).put("speed", c.speed.toDouble()).put("volume", c.volume.toDouble())
                .put("filter", c.filter.name).put("filterStrength", c.filterStrength.toDouble()).put("fx", c.fx.name).put("fxStrength", c.fxStrength.toDouble())
                .put("motion", c.motion.name).put("animIn", c.animIn.name).put("animInMs", c.animInMs).put("animOut", c.animOut.name).put("animOutMs", c.animOutMs).put("transition", c.transition.name).put("rotation", c.rotation).put("mirror", c.mirror)
                .put(
                    "adjust",
                    JSONArray(listOf(a.brightness, a.contrast, a.saturation, a.exposure, a.warmth, a.tint, a.fade, a.sharpen, a.vignette, a.grain).map { it.toDouble() }),
                )
                .put("captions", array(c.captions) { cap(it) })
                .put("zoom", c.zoom.toDouble()).put("panX", c.panX.toDouble()).put("panY", c.panY.toDouble()).put("tilt", c.tilt.toDouble())
                .put("cutout", c.cutout.name).put("behind", c.behind.name).put("backColor", c.backColor).put("backUri", c.backUri)
                .put("keyColor", c.keyColor).put("keyLevel", c.keyLevel.toDouble())
                .put("pitch", c.pitch.toDouble()).put("voiceFx", c.voiceFx.name).put("denoise", c.denoise)
                .put("beauty", JSONArray(listOf(c.beauty.smooth, c.beauty.white, c.beauty.rosy).map { it.toDouble() }))
                .put("enhance", JSONArray(listOf(c.enhance.denoise, c.enhance.crisp, c.enhance.clarity, c.enhance.vivid).map { it.toDouble() }))
                .put("fxSpeed", c.fxSpeed.toDouble()).put("motionStrength", c.motionStrength.toDouble()).put("motionSpeed", c.motionSpeed.toDouble()).put("transitionMs", c.transitionMs)
                .put("crop", JSONArray(listOf(c.crop.left, c.crop.top, c.crop.right, c.crop.bottom).map { it.toDouble() }))
        }
        val layers = array(p.layers) { l ->
            JSONObject().put("id", l.id).put("kind", l.kind.name).put("start", l.startMs).put("duration", l.durationMs).put("text", l.text).put("uri", l.uri)
                .put("x", l.x.toDouble()).put("y", l.y.toDouble()).put("scale", l.scale.toDouble()).put("rotation", l.rotation.toDouble())
                .put("style", style(l.style)).put("anim", l.anim.name).put("animOut", l.animOut.name).put("animOutMs", l.animOutMs).put("loop", l.loop.name)
                .put("w", l.w.toDouble()).put("h", l.h.toDouble()).put("cover", l.cover.name).put("alpha", l.alpha.toDouble()).put("animMs", l.animMs)
                .put("in", l.inMs).put("source", l.sourceMs).put("volume", l.volume.toDouble()).put("hasAudio", l.hasAudio).put("aspect", l.aspect.toDouble())
                .put("blend", l.blend.name).put("chroma", l.chroma).put("chromaLevel", l.chromaLevel.toDouble())
                .put("keys", array(l.keys) { k -> JSONObject().put("t", k.t).put("x", k.x.toDouble()).put("y", k.y.toDouble()).put("scale", k.scale.toDouble()).put("rotation", k.rotation.toDouble()) })
        }
        val sounds = array(p.sounds) { s ->
            JSONObject().put("id", s.id).put("uri", s.uri).put("name", s.name).put("source", s.sourceMs).put("start", s.startMs).put("in", s.inMs).put("out", s.outMs)
                .put("speed", s.speed.toDouble()).put("volume", s.volume.toDouble()).put("fadeInMs", s.fadeInMs).put("fadeOutMs", s.fadeOutMs).put("loop", s.loop).put("until", s.untilMs)
                .put("pitch", s.pitch.toDouble()).put("voiceFx", s.voiceFx.name).put("denoise", s.denoise)
        }
        val cs = p.captionStyle
        val captionStyle = JSONObject().put("style", style(cs.style)).put("y", cs.y.toDouble()).put("size", cs.size.toDouble())
            .put("karaoke", cs.karaoke).put("highlight", cs.highlight).put("anim", cs.anim.name).put("animOut", cs.animOut.name).put("loop", cs.loop.name).put("x", cs.x.toDouble())
        return JSONObject().put("id", p.id).put("name", p.name).put("clips", clips).put("layers", layers).put("sounds", sounds)
            .put("captionStyle", captionStyle).put("ratio", p.ratio.name).put("originalShape", p.originalShape.toDouble()).put("canvas", p.canvas.name).put("resolution", p.resolution)
            .put("muted", p.muted).put("cover", p.cover)
            .put("effects", JSONArray(p.effects.map { JSONObject().put("id", it.id).put("fx", it.fx.name).put("start", it.startMs).put("duration", it.durationMs).put("strength", it.strength.toDouble()).put("speed", it.speed.toDouble()) }))
    }

    fun fromJson(root: JSONObject): Project {
        val clips = list(root.getJSONArray("clips")) { o ->
            val a = o.getJSONArray("adjust")
            fun v(i: Int) = a.getDouble(i).toFloat()
            Clip(
                uri = o.getString("uri"), sourceMs = o.getLong("source"), startMs = o.getLong("start"), endMs = o.getLong("end"),
                image = o.getBoolean("image"), hasAudio = o.getBoolean("hasAudio"), speed = o.float("speed", 1f), volume = o.float("volume", 1f),
                filter = enum(o, "filter", Filter.NONE), filterStrength = o.float("filterStrength", 1f),
                adjust = Adjust(v(0), v(1), v(2), v(3), v(4), v(5), v(6), v(7), v(8), v(9)),
                fx = enum(o, "fx", Fx.NONE), fxStrength = o.float("fxStrength", 0.6f),
                motion = enum(o, "motion", Motion.NONE), animIn = enum(o, "animIn", ClipAnim.NONE), animInMs = o.optLong("animInMs", ANIM_MS), animOut = enum(o, "animOut", ClipAnim.NONE), animOutMs = o.optLong("animOutMs", ANIM_MS), transition = enum(o, "transition", Transition.NONE),
                rotation = o.optInt("rotation"), mirror = o.optBoolean("mirror"),
                captions = list(o.optJSONArray("captions")) { cap(it) },
                zoom = o.float("zoom", 1f), panX = o.float("panX"), panY = o.float("panY"), tilt = o.float("tilt"),
                cutout = enum(o, "cutout", Cutout.NONE), behind = enum(o, "behind", Behind.BLUR),
                backColor = o.optInt("backColor", 0xFF000000.toInt()), backUri = o.optString("backUri"),
                keyColor = o.optInt("keyColor", 0xFF00FF00.toInt()), keyLevel = o.float("keyLevel", 0.5f),
                crop = o.optJSONArray("crop")?.let { Edges(it.getDouble(0).toFloat(), it.getDouble(1).toFloat(), it.getDouble(2).toFloat(), it.getDouble(3).toFloat()) } ?: Edges(),
                fxSpeed = o.float("fxSpeed", 1f), motionStrength = o.float("motionStrength", 1f), motionSpeed = o.float("motionSpeed", 1f),
                transitionMs = o.optLong("transitionMs", TRANSITION_MS),
                pitch = o.float("pitch"), voiceFx = enum(o, "voiceFx", VoiceFx.NONE), denoise = o.optBoolean("denoise"),
                beauty = o.optJSONArray("beauty")?.let { Beauty(it.getDouble(0).toFloat(), it.getDouble(1).toFloat(), it.getDouble(2).toFloat()) } ?: Beauty(),
                enhance = o.optJSONArray("enhance")?.let { Enhance(it.getDouble(0).toFloat(), it.getDouble(1).toFloat(), it.getDouble(2).toFloat(), it.getDouble(3).toFloat()) } ?: Enhance(),
                id = o.getLong("id"),
            )
        }
        val layers = list(root.optJSONArray("layers")) { o ->
            Layer(
                enum(o, "kind", LayerKind.TEXT), o.getLong("start"), o.getLong("duration"), o.getString("text"), o.getString("uri"),
                o.float("x", 0.5f), o.float("y", 0.5f), o.float("scale", 1f), o.float("rotation"), style(o.getJSONObject("style")),
                enum(o, "anim", Anim.NONE), o.getLong("id"),
                o.float("w", 0.8f), o.float("h", 0.1f), enum(o, "cover", Cover.BLUR),
                list(o.optJSONArray("keys")) { Key(it.getLong("t"), it.float("x"), it.float("y"), it.float("scale", 1f), it.float("rotation")) },
                o.float("alpha", 1f), o.optLong("animMs", ANIM_MS),
                o.optLong("in"), o.optLong("source"), o.float("volume", 1f), o.optBoolean("hasAudio"), o.float("aspect", 1f),
                enum(o, "blend", Blend.NORMAL), o.optInt("chroma"), o.float("chromaLevel", 0.5f),
            ).let { layer ->
                val (way, out, loop) = motion(o)
                layer.copy(anim = way, animOut = out, animOutMs = o.optLong("animOutMs", layer.animMs), loop = loop)
            }
        }
        val sounds = list(root.optJSONArray("sounds")) { o ->
            Sound(
                o.getString("uri"), o.getString("name"), o.getLong("source"), o.getLong("start"), o.getLong("in"), o.getLong("out"),
                o.float("speed", 1f), o.float("volume", 1f),
                // Saved before fades had a length of their own: they were one second.
                o.optLong("fadeInMs", if (o.optBoolean("fadeIn")) 1000 else 0), o.optLong("fadeOutMs", if (o.optBoolean("fadeOut")) 1000 else 0),
                o.getBoolean("loop"), o.getLong("id"), o.optLong("until"),
                pitch = o.float("pitch"), voiceFx = enum(o, "voiceFx", VoiceFx.NONE), denoise = o.optBoolean("denoise"),
            )
        }
        val effects = list(root.optJSONArray("effects")) {
            FxItem(enum(it, "fx", Fx.NONE), it.getLong("start"), it.getLong("duration"), it.float("strength", 0.7f), it.float("speed", 1f), it.getLong("id"))
        }.filter { it.fx != Fx.NONE }
        clips.forEach { reserveId(it.id) }
        layers.forEach { reserveId(it.id) }
        sounds.forEach { reserveId(it.id) }
        effects.forEach { reserveId(it.id) }
        val cs = root.getJSONObject("captionStyle")
        return Project(
            clips, layers, sounds,
            motion(cs).let { (way, out, loop) ->
                CaptionStyle(style(cs.getJSONObject("style")), cs.float("y", 0.76f), cs.float("size", 1f), cs.getBoolean("karaoke"), cs.getInt("highlight"), way, cs.float("x", 0.5f), out, loop)
            },
            enum(root, "ratio", Ratio.PORTRAIT), enum(root, "canvas", Canvas.FIT), root.optInt("resolution", 1080), root.getString("id"), root.optString("name"),
            muted = root.optBoolean("muted"), cover = root.optString("cover"), originalShape = root.optDouble("originalShape", 0.0).toFloat(),
            effects = effects,
        ).liftEffects()
    }
}
