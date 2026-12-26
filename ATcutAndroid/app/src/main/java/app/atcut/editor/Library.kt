package app.atcut.editor

import android.content.Context
import android.media.MediaPlayer
import org.json.JSONArray
import org.json.JSONObject

/* The stickers and sound effects that come with the app (drawn and synthesized by the ATCut desktop code). */

data class StickerGroup(val vi: String, val en: String, val ids: List<String>)
data class Sfx(val id: String, val vi: String, val en: String, val ms: Long)

object Library {
    private var groups: List<StickerGroup>? = null
    private var motion: Map<String, Int> = emptyMap()
    private var frameMs = 100L
    private var effects: List<Sfx>? = null
    private var player: MediaPlayer? = null

    private fun read(context: Context, name: String) = context.assets.open(name).use { it.readBytes().decodeToString() }

    @Synchronized
    fun stickers(context: Context): List<StickerGroup> = groups ?: run {
        val root = JSONObject(read(context, "stickers.json"))
        frameMs = root.getLong("frameMs")
        val moving = root.getJSONObject("motion")
        motion = moving.keys().asSequence().associateWith { moving.getInt(it) }
        val a = root.getJSONArray("groups")
        (0 until a.length()).map { i ->
            val g = a.getJSONObject(i)
            val ids = g.getJSONArray("ids")
            StickerGroup(g.getString("vi"), g.getString("en"), (0 until ids.length()).map { ids.getString(it) })
        }.also { groups = it }
    }

    fun stickerUri(id: String) = "asset:///stickers/$id.webp"

    fun isSticker(uri: String) = uri.startsWith("asset:///stickers/")

    /** The picture to show [ageMs] after a sticker appeared: the moving ones have numbered frames. */
    fun frameUri(context: Context, uri: String, ageMs: Long): String {
        if (!uri.startsWith("asset:///stickers/motion_")) return uri
        stickers(context)
        val id = uri.substringAfterLast('/').removeSuffix(".webp")
        val frames = motion[id] ?: return uri
        return "asset:///stickers/$id/${(ageMs.coerceAtLeast(0) / frameMs) % frames}.webp"
    }

    @Synchronized
    fun sounds(context: Context): List<Sfx> = effects ?: run {
        val a = JSONArray(read(context, "sfx.json"))
        (0 until a.length()).map { a.getJSONObject(it) }.map { Sfx(it.getString("id"), it.getString("vi"), it.getString("en"), it.getLong("ms")) }.also { effects = it }
    }

    fun soundUri(id: String) = "asset:///sfx/$id.m4a"

    /** Plays a sound effect once, to hear it before adding it. */
    fun play(context: Context, id: String) {
        stop()
        runCatching {
            player = MediaPlayer().apply {
                context.assets.openFd("sfx/$id.m4a").use { setDataSource(it.fileDescriptor, it.startOffset, it.length) }
                setOnCompletionListener { stop() }
                prepare()
                start()
            }
        }
    }

    fun stop() {
        player?.release()
        player = null
    }
}
