package app.autostudio.editor

import android.content.Context
import android.net.Uri
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** Keeps the current project between launches. */
object Store {
    private fun file(context: Context) = File(context.filesDir, "project.json")

    fun save(context: Context, p: Project) {
        val clips = JSONArray()
        p.clips.forEach { c ->
            clips.put(
                JSONObject()
                    .put("id", c.id).put("uri", c.uri).put("source", c.sourceMs).put("start", c.startMs).put("end", c.endMs)
                    .put("speed", c.speed.toDouble()).put("volume", c.volume.toDouble())
                    .put("filter", c.filter.name).put("motion", c.motion.name).put("transition", c.transition.name)
                    .put("text", c.text).put("textPos", c.textPos.name).put("textColor", c.textColor).put("textSize", c.textSize.toDouble()),
            )
        }
        val root = JSONObject().put("clips", clips).put("ratio", p.ratio.name).put("crop", p.crop).put("hd", p.hd)
        p.music?.let {
            root.put("music", JSONObject().put("uri", it.uri).put("name", it.name).put("duration", it.durationMs).put("volume", it.volume.toDouble()))
        }
        runCatching { file(context).writeText(root.toString()) }
    }

    /** Loads the saved project, leaving out media that can no longer be opened. */
    fun load(context: Context): Project = runCatching {
        val root = JSONObject(file(context).readText())
        val array = root.getJSONArray("clips")
        val clips = (0 until array.length()).map { array.getJSONObject(it) }.filter { readable(context, it.getString("uri")) }.map { o ->
            Clip(
                uri = o.getString("uri"),
                sourceMs = o.getLong("source"),
                startMs = o.getLong("start"),
                endMs = o.getLong("end"),
                speed = o.getDouble("speed").toFloat(),
                volume = o.getDouble("volume").toFloat(),
                filter = Filter.valueOf(o.getString("filter")),
                motion = Motion.valueOf(o.getString("motion")),
                transition = Transition.valueOf(o.getString("transition")),
                text = o.getString("text"),
                textPos = TextPos.valueOf(o.getString("textPos")),
                textColor = o.getInt("textColor"),
                textSize = o.getDouble("textSize").toFloat(),
                id = o.getLong("id"),
            )
        }
        clips.forEach { reserveId(it.id) }
        val music = root.optJSONObject("music")?.takeIf { readable(context, it.getString("uri")) }?.let {
            Music(it.getString("uri"), it.getString("name"), it.getLong("duration"), it.getDouble("volume").toFloat())
        }
        Project(clips, music, Ratio.valueOf(root.getString("ratio")), root.getBoolean("crop"), root.getBoolean("hd"))
    }.getOrDefault(Project())

    private fun readable(context: Context, uri: String): Boolean = runCatching {
        context.contentResolver.openFileDescriptor(Uri.parse(uri), "r")?.use { true } ?: false
    }.getOrDefault(false)
}
