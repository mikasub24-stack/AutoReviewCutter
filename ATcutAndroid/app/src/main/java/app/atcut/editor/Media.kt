package app.atcut.editor

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.provider.OpenableColumns
import android.util.LruCache
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.math.max

/* Reading the user's files. Everything here blocks unless it says suspend. */
object Media {
    data class Info(val durationMs: Long, val hasAudio: Boolean)

    fun probe(context: Context, uri: Uri): Info? {
        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(context, uri)
            val duration = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            if (duration < MIN_CLIP_MS) null
            else Info(duration, retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO) == "yes")
        } catch (e: Exception) {
            null
        } finally {
            retriever.release()
        }
    }

    /** Width over height of a clip as it is shown: turned and cropped. 0 when it cannot be read. */
    fun shapeOf(context: Context, clip: Clip): Float {
        var shape = if (clip.image) {
            loadBitmap(context, clip.uri, 256)?.let { it.width.toFloat() / it.height } ?: 0f
        } else {
            val retriever = MediaMetadataRetriever()
            try {
                retriever.setDataSource(context, Uri.parse(clip.uri))
                val w = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)?.toFloat() ?: 0f
                val h = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)?.toFloat() ?: 0f
                val turned = (retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION)?.toIntOrNull() ?: 0) % 180 != 0
                if (w <= 0f || h <= 0f) 0f else if (turned) h / w else w / h
            } catch (e: Exception) {
                0f
            } finally {
                retriever.release()
            }
        }
        if (shape <= 0f) return 0f
        if (clip.rotation % 180 != 0) shape = 1f / shape
        return shape * (1f - clip.crop.left - clip.crop.right) / (1f - clip.crop.top - clip.crop.bottom)
    }

    fun isImage(context: Context, uri: Uri): Boolean =
        context.contentResolver.getType(uri)?.startsWith("image/") ?: (uri.path?.lowercase()?.let { p -> listOf(".jpg", ".jpeg", ".png", ".webp", ".heic").any { p.endsWith(it) } } == true)

    /** A picture no larger than [limit], upright (camera rotation applied). */
    fun loadBitmap(context: Context, uri: String, limit: Int): Bitmap? = runCatching {
        val parsed = Uri.parse(uri)
        val source = when (parsed.scheme) {
            "asset" -> ImageDecoder.createSource(context.assets, assetPath(parsed))
            "file" -> ImageDecoder.createSource(File(parsed.path!!))
            else -> ImageDecoder.createSource(context.contentResolver, parsed)
        }
        ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            decoder.isMutableRequired = false
            val longest = max(info.size.width, info.size.height)
            if (longest > limit) decoder.setTargetSize(max(1, info.size.width * limit / longest), max(1, info.size.height * limit / longest))
        }
    }.getOrNull()

    /** Keeps an upright JPEG copy of a photo: any format works afterwards and the original may move. */
    fun importImage(context: Context, uri: Uri, keepAlpha: Boolean = false): String? {
        val bitmap = loadBitmap(context, uri.toString(), 2160) ?: return null
        val dir = File(context.filesDir, "media").apply { mkdirs() }
        val png = keepAlpha && bitmap.hasAlpha()
        val file = File(dir, "img-${nextId()}.${if (png) "png" else "jpg"}")
        file.outputStream().use { bitmap.compress(if (png) Bitmap.CompressFormat.PNG else Bitmap.CompressFormat.JPEG, 92, it) }
        return Uri.fromFile(file).toString()
    }

    fun frame(context: Context, uri: String, ms: Long, limit: Int): Bitmap? {
        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(context, Uri.parse(uri))
            retriever.getScaledFrameAtTime(ms.coerceAtLeast(0) * 1000, MediaMetadataRetriever.OPTION_CLOSEST, limit, limit)
        } catch (e: Exception) {
            null
        } finally {
            retriever.release()
        }
    }

    fun keepAccess(context: Context, uri: Uri) {
        runCatching { context.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
    }

    /** "asset:///sfx/ding.m4a" -> "sfx/ding.m4a". */
    fun assetPath(uri: Uri): String = uri.path.orEmpty().trimStart('/')

    fun readable(context: Context, uri: String): Boolean = runCatching {
        val parsed = Uri.parse(uri)
        if (parsed.scheme == "asset") context.assets.open(assetPath(parsed)).use { true }
        else context.contentResolver.openFileDescriptor(parsed, "r")?.use { true } ?: false
    }.getOrDefault(false)

    fun displayName(context: Context, uri: Uri): String = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        }
    }.getOrNull() ?: uri.lastPathSegment ?: "audio"
}

/** Small pictures for the timeline: cached, and only two decodes at a time so scrolling stays smooth. */
object Thumbs {
    private val cache = object : LruCache<String, ImageBitmap>(16 * 1024 * 1024) {
        override fun sizeOf(key: String, value: ImageBitmap) = value.width * value.height * 4
    }
    private val gate = Semaphore(2)

    fun cached(uri: String, ms: Long): ImageBitmap? = cache.get("$uri@$ms")

    suspend fun load(context: Context, uri: String, ms: Long, image: Boolean): ImageBitmap? = cached(uri, ms) ?: gate.withPermit {
        withContext(Dispatchers.IO) {
            val bitmap = if (image) Media.loadBitmap(context, uri, 160) else {
                val retriever = MediaMetadataRetriever()
                try {
                    retriever.setDataSource(context, Uri.parse(uri))
                    retriever.getScaledFrameAtTime(ms * 1000, MediaMetadataRetriever.OPTION_CLOSEST_SYNC, 160, 160)
                } catch (e: Exception) {
                    null
                } finally {
                    retriever.release()
                }
            }
            bitmap?.asImageBitmap()?.also { cache.put("$uri@$ms", it) }
        }
    }
}
