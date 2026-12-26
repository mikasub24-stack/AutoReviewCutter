package app.atcut.editor

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import androidx.annotation.OptIn
import androidx.media3.common.MimeTypes
import androidx.media3.common.util.UnstableApi
import androidx.media3.transformer.Composition
import androidx.media3.transformer.DefaultEncoderFactory
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.ProgressHolder
import androidx.media3.transformer.Transformer
import androidx.media3.transformer.VideoEncoderSettings
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/** Runs a Media3 Transformer and reports progress. Suspends; cancelling the coroutine stops the work. */
@OptIn(UnstableApi::class)
object Exporter {
    private suspend fun run(context: Context, composition: Composition, out: File, bitrate: Int, onProgress: (Int) -> Unit): File =
        withContext(Dispatchers.Main) {
            suspendCancellableCoroutine { continuation ->
                val builder = Transformer.Builder(context).setAudioMimeType(MimeTypes.AUDIO_AAC)
                // Heavy effects on a slow phone can leave long gaps between frames; the default gives up after ten seconds.
                builder.setMaxDelayBetweenMuxerSamplesMs(90_000)
                if (bitrate > 0) {
                    builder.setVideoMimeType(MimeTypes.VIDEO_H264)
                    builder.setEncoderFactory(
                        DefaultEncoderFactory.Builder(context)
                            .setRequestedVideoEncoderSettings(VideoEncoderSettings.Builder().setBitrate(bitrate).build())
                            .build(),
                    )
                }
                val handler = Handler(Looper.getMainLooper())
                var running = true
                val transformer = builder.addListener(object : Transformer.Listener {
                    override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                        running = false
                        continuation.resume(out)
                    }

                    override fun onError(composition: Composition, exportResult: ExportResult, exportException: ExportException) {
                        running = false
                        out.delete()
                        continuation.resumeWithException(
                            IllegalStateException("${exportException.errorCodeName}: ${exportException.cause?.message ?: exportException.message}"),
                        )
                    }
                }).build()
                continuation.invokeOnCancellation {
                    handler.post {
                        if (running) transformer.cancel()
                        running = false
                        out.delete()
                    }
                }
                try {
                    transformer.start(composition, out.absolutePath)
                } catch (e: Exception) {
                    running = false
                    continuation.resumeWithException(e)
                }
                val holder = ProgressHolder()
                handler.post(object : Runnable {
                    override fun run() {
                        if (!running) return
                        if (transformer.getProgress(holder) == Transformer.PROGRESS_STATE_AVAILABLE) onProgress(holder.progress)
                        handler.postDelayed(this, 300)
                    }
                })
            }
        }

    /** [quality] 0 small file, 1 normal, 2 best. */
    suspend fun video(context: Context, project: Project, quality: Int, fps: Int = 0, onProgress: (Int) -> Unit): File {
        val composition = withContext(Dispatchers.Default) { buildComposition(context, project, project.resolution, burnText = true, fps = fps) }
        val (w, h) = project.outputSize(project.resolution)
        val bitrate = (w * h * (if (fps > 0) fps else 30) * floatArrayOf(0.07f, 0.12f, 0.2f)[quality.coerceIn(0, 2)]).toInt()
        return run(context, composition, File(context.cacheDir, "export-${System.currentTimeMillis()}.mp4"), bitrate, onProgress)
    }

    /** The speech of the timeline as an audio file, or null when nothing has sound. */
    suspend fun speech(context: Context, project: Project, onProgress: (Int) -> Unit): File? {
        val composition = speechComposition(project) ?: return null
        return run(context, composition, File(context.cacheDir, "speech-${System.currentTimeMillis()}.m4a"), 0, onProgress)
    }
}

/** Copies a finished export into Movies/ATCut. Blocking: run off the main thread. */
fun saveToGallery(context: Context, file: File): Uri {
    val values = ContentValues().apply {
        put(MediaStore.Video.Media.DISPLAY_NAME, "ATCut_${System.currentTimeMillis()}.mp4")
        put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
        put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/ATCut")
        put(MediaStore.Video.Media.IS_PENDING, 1)
    }
    val uri = publish(context, MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), values) { out ->
        file.inputStream().use { it.copyTo(out) }
    }
    file.delete()
    return uri
}

/** Writes a photo to Pictures/ATCut. */
fun saveImage(context: Context, bitmap: android.graphics.Bitmap): Uri {
    val values = ContentValues().apply {
        put(MediaStore.Images.Media.DISPLAY_NAME, "ATCut_${System.currentTimeMillis()}.jpg")
        put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
        put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/ATCut")
        put(MediaStore.Images.Media.IS_PENDING, 1)
    }
    return publish(context, MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), values) {
        bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 95, it)
    }
}

/** Writes subtitles to Download/ATCut, as timed .srt or as plain .txt. */
fun saveSubtitles(context: Context, text: String, plain: Boolean): Uri {
    val values = ContentValues().apply {
        put(MediaStore.Downloads.DISPLAY_NAME, "ATCut_${System.currentTimeMillis()}." + if (plain) "txt" else "srt")
        put(MediaStore.Downloads.MIME_TYPE, if (plain) "text/plain" else "application/x-subrip")
        put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/ATCut")
        put(MediaStore.Downloads.IS_PENDING, 1)
    }
    return publish(context, MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), values) { it.write(text.toByteArray()) }
}

private fun publish(context: Context, collection: Uri, values: ContentValues, write: (java.io.OutputStream) -> Unit): Uri {
    val resolver = context.contentResolver
    val uri = checkNotNull(resolver.insert(collection, values))
    try {
        checkNotNull(resolver.openOutputStream(uri)).use(write)
        values.clear()
        values.put(MediaStore.MediaColumns.IS_PENDING, 0)
        resolver.update(uri, values, null, null)
    } catch (e: Exception) {
        resolver.delete(uri, null, null)
        throw e
    }
    return uri
}
