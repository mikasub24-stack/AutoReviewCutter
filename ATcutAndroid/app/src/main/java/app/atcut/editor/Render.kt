package app.atcut.editor

import android.content.Context
import android.graphics.Bitmap
import android.graphics.ColorMatrixColorFilter
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.RectF
import android.net.Uri
import android.util.LruCache
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.Effect
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.BaseAudioProcessor
import androidx.media3.common.audio.SonicAudioProcessor
import androidx.media3.common.audio.ChannelMixingAudioProcessor
import androidx.media3.common.audio.ChannelMixingMatrix
import androidx.media3.common.audio.GainProcessor
import androidx.media3.common.audio.SpeedProvider
import androidx.media3.common.util.Size
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.BitmapOverlay
import androidx.media3.effect.Crop
import androidx.media3.effect.FrameDropEffect
import androidx.media3.effect.MatrixTransformation
import androidx.media3.effect.OverlayEffect
import androidx.media3.effect.Presentation
import androidx.media3.effect.RgbMatrix
import androidx.media3.effect.ScaleAndRotateTransformation
import androidx.media3.effect.StaticOverlaySettings
import androidx.media3.effect.TextureOverlay
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.EditedMediaItemSequence
import androidx.media3.transformer.Effects
import java.nio.ByteBuffer
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/* Turns a Project into the Composition used both by the preview and by the export. */

/**
 * What the preview's effects read while they draw. A slider only has to change [project] and ask for the
 * picture again, without building the player anew. The export passes none and reads its own fixed project.
 */
class Live(@Volatile var project: Project)

/** Time inside the clip. Effects normally receive timeline time; fall back to the raw value if it is already local. */
internal fun localTime(timeUs: Long, startUs: Long): Long = if (timeUs >= startUs - 100_000) timeUs - startUs else timeUs

@OptIn(UnstableApi::class)
private class ColorEffect(private val clip: () -> Clip) : RgbMatrix {
    private var seen: Clip? = null
    private var matrix = ColorMath.columns(ColorMath.IDENTITY)

    override fun getMatrix(presentationTimeUs: Long, useHdr: Boolean): FloatArray {
        val c = clip()
        if (c !== seen) {
            seen = c
            matrix = ColorMath.columns(ColorMath.matrix(c.filter, c.filterStrength, c.adjust))
        }
        return matrix
    }
}

/** Darkens or whitens the first / last moments of a clip. */
@OptIn(UnstableApi::class)
private class FadeEffect(
    private val startUs: Long,
    private val durationUs: Long,
    private val clip: () -> Clip,
    private val next: () -> Clip?,
) : RgbMatrix {
    private fun fades(t: Transition) = t == Transition.FADE_BLACK || t == Transition.FLASH_WHITE

    override fun getMatrix(presentationTimeUs: Long, useHdr: Boolean): FloatArray {
        val t = localTime(presentationTimeUs, startUs)
        val here = clip()
        val after = next()
        val into = here.transition
        val outOf = after?.transition ?: Transition.NONE
        fun span(ms: Long) = min(ms * 1000, durationUs / 2).coerceAtLeast(1)
        val come = span(here.transitionMs)
        val leave = span(after?.transitionMs ?: TRANSITION_MS)
        var keep = 1f
        var white = false
        if (fades(into) && t < come) {
            keep = (t.toFloat() / come).coerceIn(0f, 1f)
            white = into == Transition.FLASH_WHITE
        } else if (fades(outOf) && t > durationUs - leave) {
            keep = ((durationUs - t).toFloat() / leave).coerceIn(0f, 1f)
            white = outOf == Transition.FLASH_WHITE
        }
        val add = if (white) 1f - keep else 0f
        return floatArrayOf(keep, 0f, 0f, 0f, 0f, keep, 0f, 0f, 0f, 0f, keep, 0f, add, add, add, 1f)
    }
}

/** Zoom, pan, shake… and the moving transitions. Coordinates run from -1 to 1. */
@OptIn(UnstableApi::class)
private class MotionEffect(
    private val clip: () -> Clip,
    private val startUs: Long,
    private val durationUs: Long,
) : MatrixTransformation {
    private var aspect = 1f

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        aspect = inputWidth.toFloat() / inputHeight
        return Size(inputWidth, inputHeight)
    }

    override fun getMatrix(presentationTimeUs: Long): Matrix {
        val t = localTime(presentationTimeUs, startUs).coerceIn(0, durationUs)
        val c = clip()
        val p = (t.toFloat() / durationUs.coerceAtLeast(1) * c.motionSpeed).coerceIn(0f, 1f)
        val s = t / 1_000_000f * c.motionSpeed
        var scale = 1f
        var dx = 0f
        var dy = 0f
        var degrees = 0f
        when (c.motion) {
            Motion.NONE -> {}
            Motion.ZOOM_IN -> scale = 1f + 0.25f * p
            Motion.ZOOM_OUT -> scale = 1.25f - 0.25f * p
            Motion.PAN_RIGHT -> { scale = 1.2f; dx = 0.2f - 0.4f * p }
            Motion.PAN_LEFT -> { scale = 1.2f; dx = -0.2f + 0.4f * p }
            Motion.PAN_UP -> { scale = 1.2f; dy = 0.2f - 0.4f * p }
            Motion.PAN_DOWN -> { scale = 1.2f; dy = -0.2f + 0.4f * p }
            Motion.SHAKE -> { scale = 1.08f; dx = 0.04f * sin(s * 31f); dy = 0.04f * cos(s * 27f) }
            Motion.PULSE -> scale = 1f + 0.1f * abs(sin(s * 5f))
            Motion.HEARTBEAT -> { val beat = s % 1f; scale = 1f + if (beat < 0.3f) 0.14f * abs(sin(beat * 20.9f)) else 0f }
            Motion.SWING -> { scale = 1.18f; degrees = 4f * sin(s * 3f) }
            Motion.BOUNCE -> { scale = 1.12f; dy = 0.09f * abs(sin(s * 6f)) - 0.045f }
        }
        // Stronger or weaker than it comes.
        val k = c.motionStrength
        scale = 1f + (scale - 1f) * k
        dx *= k
        dy *= k
        degrees *= k
        val span = min(c.transitionMs * 1000, durationUs / 2).coerceAtLeast(1)
        if (t < span) {
            val left = 1f - t.toFloat() / span
            when (c.transition) {
                Transition.ZOOM -> scale *= 1f + 0.6f * left * left
                Transition.SLIDE -> dx += 2f * left * left
                Transition.SLIDE_UP -> dy -= 2f * left * left
                Transition.SPIN -> { degrees += 200f * left * left; scale *= 1f - 0.6f * left * left }
                else -> {}
            }
        }
        return Matrix().apply {
            postScale(scale, scale)
            if (degrees != 0f) {
                postScale(aspect, 1f)
                postRotate(degrees)
                postScale(1f / aspect, 1f)
            }
            postTranslate(dx, dy)
        }
    }
}

private val EMPTY: Bitmap by lazy { Bitmap.createBitmap(2, 2, Bitmap.Config.ARGB_8888) }

@OptIn(UnstableApi::class)
private fun settings(x: Float, y: Float, scale: Float = 1f, rotation: Float = 0f, alpha: Float = 1f, ox: Float = 0f, oy: Float = 0f): StaticOverlaySettings =
    StaticOverlaySettings.Builder()
        .setBackgroundFrameAnchor(x.coerceIn(-1f, 1f), y.coerceIn(-1f, 1f))
        .setOverlayFrameAnchor(ox.coerceIn(-1f, 1f), oy.coerceIn(-1f, 1f))
        .setScale(scale, scale)
        .setRotationDegrees(rotation)
        .setAlphaScale(alpha.coerceIn(0f, 1f))
        .build()

/** The last picture of the clip before, leaving. */
@OptIn(UnstableApi::class)
private class PreviousFrame(private val frame: Bitmap, private val into: Transition, private val startUs: Long, private val clip: () -> Clip) : BitmapOverlay() {
    private fun progress(timeUs: Long) = (localTime(timeUs, startUs) / (clip().transitionMs.coerceAtLeast(1) * 1000f)).coerceIn(0f, 1f)

    override fun getBitmap(presentationTimeUs: Long): Bitmap = if (progress(presentationTimeUs) < 1f) frame else EMPTY

    override fun getOverlaySettings(presentationTimeUs: Long): StaticOverlaySettings {
        val p = progress(presentationTimeUs)
        return when (into) {
            Transition.PUSH -> settings(-p, 0f, ox = p)
            Transition.DROP -> settings(0f, -p * p, rotation = -20f * p, oy = p * p)
            Transition.ZOOM_FADE -> settings(0f, 0f, scale = 1f + p, alpha = 1f - p)
            else -> settings(0f, 0f, alpha = 1f - p)
        }
    }
}

@OptIn(UnstableApi::class)
private class LayerOverlay(
    private val context: Context,
    private val layer: Layer,
    private val width: Int,
    private val height: Int,
    private val startUs: Long,
) : BitmapOverlay() {
    /** Milliseconds since the layer appeared, or null while it is not on screen. */
    private fun age(timeUs: Long): Long? {
        val ms = (localTime(timeUs, startUs) + startUs) / 1000
        return if (ms >= layer.startMs && ms < layer.endMs) ms - layer.startMs else null
    }

    /** Keyframed layers are drawn once at their largest size and shrunk from there. */
    private val drawn = if (layer.keys.isEmpty()) layer else layer.copy(scale = layer.keys.maxOf { it.scale })

    override fun getBitmap(presentationTimeUs: Long): Bitmap {
        val age = age(presentationTimeUs) ?: return EMPTY
        return TextArt.layer(context, drawn, width, height, poseAt(layer.anim, age, layer.durationMs, layer.animMs).reveal, age)
    }

    override fun getOverlaySettings(presentationTimeUs: Long): StaticOverlaySettings {
        val age = age(presentationTimeUs) ?: return settings(0f, 0f, alpha = 0f)
        val pose = poseAt(layer.anim, age, layer.durationMs, layer.animMs)
        val now = layer.at(layer.startMs + age)
        return settings((now.x + pose.dx) * 2 - 1, 1 - (now.y + pose.dy) * 2, pose.scale * now.scale / drawn.scale, -(now.rotation + pose.rotation), pose.alpha * layer.alpha)
    }
}

@OptIn(UnstableApi::class)
private class CaptionOverlay(
    private val context: Context,
    private val captions: List<TimedCap>,
    private val style: CaptionStyle,
    private val width: Int,
    private val height: Int,
    private val startUs: Long,
    private val lane: Int,
) : BitmapOverlay() {
    private fun ms(timeUs: Long) = (localTime(timeUs, startUs) + startUs) / 1000
    private fun at(ms: Long) = captions.firstOrNull { ms >= it.startMs && ms < it.endMs }

    override fun getBitmap(presentationTimeUs: Long): Bitmap {
        val ms = ms(presentationTimeUs)
        val cap = at(ms) ?: return EMPTY
        return TextArt.caption(context, cap, style, width, height, ms, poseAt(style.anim, ms - cap.startMs, cap.endMs - cap.startMs).reveal)
    }

    override fun getOverlaySettings(presentationTimeUs: Long): StaticOverlaySettings {
        val ms = ms(presentationTimeUs)
        val cap = at(ms) ?: return settings(0f, 0f, alpha = 0f)
        val pose = poseAt(style.anim, ms - cap.startMs, cap.endMs - cap.startMs)
        return settings((style.x + pose.dx) * 2 - 1, 1 - (style.laneY(lane) + pose.dy) * 2, pose.scale, -pose.rotation, pose.alpha)
    }
}

/** The cover picture, filling the frame. */
@OptIn(UnstableApi::class)
private fun coverOverlay(context: Context, uri: String, width: Int, height: Int): BitmapOverlay? {
    val source = Media.loadBitmap(context, uri, max(width, height)) ?: return null
    val filled = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
    val scale = max(width.toFloat() / source.width, height.toFloat() / source.height)
    val w = source.width * scale
    val h = source.height * scale
    android.graphics.Canvas(filled).drawBitmap(source, null, android.graphics.RectF((width - w) / 2, (height - h) / 2, (width + w) / 2, (height + h) / 2), Paint(Paint.FILTER_BITMAP_FLAG))
    return object : BitmapOverlay() {
        override fun getBitmap(presentationTimeUs: Long): Bitmap = filled
        override fun getOverlaySettings(presentationTimeUs: Long): StaticOverlaySettings =
            settings(0f, 0f, alpha = if (localTime(presentationTimeUs, 0) < 66_000) 1f else 0f)
    }
}

@OptIn(UnstableApi::class)
private class ConstantSpeed(private val speed: Float) : SpeedProvider {
    override fun getSpeed(timeUs: Long): Float = speed
    override fun getNextSpeedChangeTimeUs(timeUs: Long): Long = C.TIME_UNSET
}

/** Scales the loudness and always outputs stereo, so every clip and sound can be mixed. */
@OptIn(UnstableApi::class)
private fun volumeProcessor(volume: Float): AudioProcessor = ChannelMixingAudioProcessor().apply {
    for (channels in intArrayOf(1, 2, 6)) {
        runCatching { putChannelMixingMatrix(ChannelMixingMatrix.createForConstantGain(channels, 2).scaleBy(volume)) }
    }
}

/** Voice effects and noise reduction on the way through. */
@OptIn(UnstableApi::class)
private class VoiceProcessor(private val fx: VoiceFx, private val denoise: Boolean) : BaseAudioProcessor() {
    private var dsp: VoiceDsp? = null
    private var samples = FloatArray(0)

    override fun onConfigure(inputAudioFormat: AudioProcessor.AudioFormat): AudioProcessor.AudioFormat {
        if (inputAudioFormat.encoding != C.ENCODING_PCM_16BIT && inputAudioFormat.encoding != C.ENCODING_PCM_FLOAT) {
            throw AudioProcessor.UnhandledAudioFormatException(inputAudioFormat)
        }
        return inputAudioFormat
    }

    override fun onFlush(streamMetadata: AudioProcessor.StreamMetadata) {
        dsp = VoiceDsp(fx, denoise, inputAudioFormat.sampleRate, inputAudioFormat.channelCount)
    }

    override fun queueInput(inputBuffer: ByteBuffer) {
        val floats = inputAudioFormat.encoding == C.ENCODING_PCM_FLOAT
        val count = inputBuffer.remaining() / if (floats) 4 else 2
        if (count == 0) return
        if (samples.size < count) samples = FloatArray(count)
        for (i in 0 until count) samples[i] = if (floats) inputBuffer.float else inputBuffer.short / 32768f
        dsp?.process(samples, count)
        val out = replaceOutputBuffer(count * if (floats) 4 else 2)
        for (i in 0 until count) {
            if (floats) out.putFloat(samples[i]) else out.putShort((samples[i] * 32767f).toInt().toShort())
        }
        out.flip()
    }
}

/** Loudness, then pitch, then the voice effect. */
@OptIn(UnstableApi::class)
private fun voiceProcessors(volume: Float, pitch: Float, fx: VoiceFx, denoise: Boolean): List<AudioProcessor> = buildList {
    add(volumeProcessor(volume))
    val ratio = pitchRatio(pitch, fx)
    if (ratio != 1f) add(SonicAudioProcessor().apply { setPitch(ratio) })
    if (denoise || fx != VoiceFx.NONE && fx != VoiceFx.CHIPMUNK && fx != VoiceFx.DEEP) add(VoiceProcessor(fx, denoise))
}

/** Loudness rising over the first [fadeInUs] and falling over the last [fadeOutUs]. */
@OptIn(UnstableApi::class)
internal class Fade(durationUs: Long, fadeInUs: Long, fadeOutUs: Long, private val headUs: Long = 0, tailUs: Long = 0) : GainProcessor.GainProvider {
    // The fades belong to the whole run; this piece of it starts [headUs] in.
    private val whole = (headUs + durationUs + tailUs).coerceAtLeast(0)
    private val rise = fadeInUs.coerceIn(0, whole)
    private val fall = fadeOutUs.coerceIn(0, whole - rise)

    override fun getGainFactorAtSamplePosition(samplePosition: Long, sampleRate: Int): Float {
        val t = headUs + samplePosition * 1_000_000 / sampleRate
        var gain = 1f
        if (rise > 0 && t < rise) gain = t.toFloat() / rise
        if (fall > 0 && t > whole - fall) gain = min(gain, (whole - t).toFloat() / fall)
        return gain.coerceIn(0f, 1f)
    }

    override fun isUnityUntil(samplePosition: Long, sampleRate: Int): Long {
        if (getGainFactorAtSamplePosition(samplePosition, sampleRate) != 1f) return C.TIME_UNSET
        if (fall == 0L) return C.TIME_END_OF_SOURCE
        val end = (whole - fall - headUs) * sampleRate / 1_000_000
        // Gain is 1 here, so the answer must lie after this sample, also on the very last full-volume one.
        return max(end, samplePosition + 1)
    }
}

private val frames = object : LruCache<String, Bitmap>(24 * 1024 * 1024) {
    override fun sizeOf(key: String, value: Bitmap) = value.allocationByteCount
}

/** [picture] as [clip] shows it in a frame of the output size: turned, cropped, coloured, placed. */
private fun framed(context: Context, picture: Bitmap, clip: Clip, canvasMode: Canvas, width: Int, height: Int): Bitmap {
    var source = picture
    if (clip.rotation != 0 || clip.mirror) {
        val m = Matrix().apply {
            if (clip.mirror) postScale(-1f, 1f)
            postRotate(clip.rotation.toFloat())
        }
        source = Bitmap.createBitmap(source, 0, 0, source.width, source.height, m, true)
    }
    if (!clip.crop.none) {
        val x = (source.width * clip.crop.left).toInt().coerceIn(0, source.width - 2)
        val y = (source.height * clip.crop.top).toInt().coerceIn(0, source.height - 2)
        val w = (source.width * (1f - clip.crop.left - clip.crop.right)).toInt().coerceIn(2, source.width - x)
        val h = (source.height * (1f - clip.crop.top - clip.crop.bottom)).toInt().coerceIn(2, source.height - y)
        source = Bitmap.createBitmap(source, x, y, w, h)
    }
    source = cutStill(context, source, clip)
    val out = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
    val canvas = android.graphics.Canvas(out)
    val rows = ColorMath.matrix(clip.filter, clip.filterStrength, clip.adjust)
    val paint = Paint(Paint.FILTER_BITMAP_FLAG).apply {
        colorFilter = ColorMatrixColorFilter(
            floatArrayOf(
                rows[0], rows[1], rows[2], 0f, rows[3] * 255,
                rows[4], rows[5], rows[6], 0f, rows[7] * 255,
                rows[8], rows[9], rows[10], 0f, rows[11] * 255,
                0f, 0f, 0f, 1f, 0f,
            ),
        )
    }
    fun place(scale: Float, dx: Float = 0f, dy: Float = 0f) = RectF(
        (width - source.width * scale) / 2 + dx, (height - source.height * scale) / 2 + dy,
        (width + source.width * scale) / 2 + dx, (height + source.height * scale) / 2 + dy,
    )
    val fit = min(width.toFloat() / source.width, height.toFloat() / source.height)
    val cover = max(width.toFloat() / source.width, height.toFloat() / source.height)
    canvas.drawColor(if (canvasMode == Canvas.WHITE) android.graphics.Color.WHITE else android.graphics.Color.BLACK)
    if (canvasMode == Canvas.BLUR) {
        val tiny = Bitmap.createScaledBitmap(source, max(2, source.width / 32), max(2, source.height / 32), true)
        canvas.drawBitmap(tiny, null, place(cover), paint)
        canvas.drawColor(0x48000000)
    }
    val size = (if (canvasMode == Canvas.FILL) cover else fit) * clip.zoom
    canvas.rotate(clip.tilt, width * (0.5f + clip.panX), height * (0.5f + clip.panY))
    canvas.drawBitmap(source, null, place(size, clip.panX * width, clip.panY * height), paint)
    return out
}

/** The last picture of [clip] as it looks in the output frame. Blocking. */
private fun lastFrame(context: Context, clip: Clip, canvasMode: Canvas, width: Int, height: Int): Bitmap? {
    val key = "${clip.uri}|${clip.endMs}|$canvasMode|$width|$height|${clip.filter}|${clip.filterStrength}|${clip.adjust}|${clip.rotation}|${clip.mirror}|${clip.zoom}|${clip.panX}|${clip.panY}|${clip.tilt}|${clip.crop}|${clip.cutout}|${clip.behind}|${clip.backColor}|${clip.backUri}|${clip.keyColor}|${clip.keyLevel}"
    frames.get(key)?.let { return it }
    val source = (if (clip.image) Media.loadBitmap(context, clip.uri, max(width, height)) else Media.frame(context, clip.uri, clip.endMs - 40, max(width, height))) ?: return null
    return framed(context, source, clip, canvasMode, width, height).also { frames.put(key, it) }
}

/** The picture at [ms] with covers, titles and captions, for saving as a photo. Blocking. */
fun stillFrame(context: Context, project: Project, ms: Long): Bitmap? {
    val index = project.indexAt(ms)
    val clip = project.clips.getOrNull(index) ?: return null
    val (width, height) = project.outputSize(project.resolution)
    val at = clip.startMs + ((ms - project.startOf(index)) * clip.speed.toDouble()).toLong()
    val source = (if (clip.image) Media.loadBitmap(context, clip.uri, max(width, height)) else Media.frame(context, clip.uri, at.coerceAtMost(clip.endMs - 1), max(width, height))) ?: return null
    val out = framed(context, source, clip, project.canvas, width, height)
    val canvas = android.graphics.Canvas(out)
    val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
    val visible = project.layers.filter { ms >= it.startMs && ms < it.endMs }
    fun stamp(bitmap: Bitmap, cx: Float, cy: Float, scale: Float, rotation: Float, alpha: Float) {
        canvas.save()
        canvas.translate(cx, cy)
        canvas.rotate(rotation)
        canvas.scale(scale, scale)
        paint.alpha = (alpha.coerceIn(0f, 1f) * 255).toInt()
        canvas.drawBitmap(bitmap, -bitmap.width / 2f, -bitmap.height / 2f, paint)
        canvas.restore()
    }
    visible.filter { it.kind == LayerKind.BLUR }.forEach { layer ->
        val p = layer.at(ms)
        val w = (layer.w * p.scale * width).toInt()
        val h = (layer.h * p.scale * height).toInt()
        val x = (p.x * width - w / 2).toInt().coerceIn(0, width - 2)
        val y = (p.y * height - h / 2).toInt().coerceIn(0, height - 2)
        val bw = w.coerceIn(2, width - x)
        val bh = h.coerceIn(2, height - y)
        if (layer.cover == Cover.SOLID) {
            canvas.drawRect(x.toFloat(), y.toFloat(), (x + bw).toFloat(), (y + bh).toFloat(), Paint().apply { color = android.graphics.Color.BLACK })
        } else {
            val part = Bitmap.createBitmap(out, x, y, bw, bh)
            val small = Bitmap.createScaledBitmap(part, max(2, bw / 24), max(2, bh / 24), true)
            canvas.drawBitmap(small, null, RectF(x.toFloat(), y.toFloat(), (x + bw).toFloat(), (y + bh).toFloat()), Paint().apply { isFilterBitmap = layer.cover == Cover.BLUR })
        }
    }
    visible.filter { it.kind == LayerKind.VIDEO }.sortedBy { it.startMs }.forEach { layer ->
        val now = layer.at(ms)
        val source = Media.frame(context, layer.uri, layer.inMs + (ms - layer.startMs), max(width, height)) ?: return@forEach
        val (w, h) = videoSize(now, width.toFloat(), height.toFloat())
        stamp(source, now.x * width, now.y * height, w / source.width, now.rotation, now.alpha)
    }
    visible.filter { it.kind != LayerKind.BLUR && it.kind != LayerKind.VIDEO }.forEach { layer ->
        val now = layer.at(ms)
        val pose = poseAt(layer.anim, ms - layer.startMs, layer.durationMs, layer.animMs)
        stamp(TextArt.layer(context, now, width, height, pose.reveal, ms - layer.startMs), (now.x + pose.dx) * width, (now.y + pose.dy) * height, pose.scale, now.rotation + pose.rotation, pose.alpha * layer.alpha)
    }
    captionLanes(project.timedCaptions()).forEachIndexed { lane, lines ->
        lines.firstOrNull { ms >= it.startMs && ms < it.endMs }?.let { cap ->
            val style = project.captionStyle
            stamp(TextArt.caption(context, cap, style, width, height, ms), style.x * width, style.laneY(lane) * height, 1f, 0f, 1f)
        }
    }
    return out
}

@OptIn(UnstableApi::class)
private fun mediaItem(clip: Clip): MediaItem {
    val builder = MediaItem.Builder().setUri(Uri.parse(clip.uri))
    if (clip.image) {
        builder.setMimeType(MimeTypes.IMAGE_JPEG).setImageDurationMs(clip.endMs - clip.startMs)
    } else {
        builder.setClippingConfiguration(
            MediaItem.ClippingConfiguration.Builder().setStartPositionMs(clip.startMs).setEndPositionMs(clip.endMs).build(),
        )
    }
    return builder.build()
}

@OptIn(UnstableApi::class)
private fun clipItem(
    context: Context, project: Project, index: Int, width: Int, height: Int, burnText: Boolean, captions: List<List<TimedCap>>, fps: Int, live: Live?,
): EditedMediaItem {
    val clip = project.clips[index]
    // What the effects draw with: the clip as it is now in the editor, or as it is in the project being exported.
    val clipId = clip.id
    val followingId = project.clips.getOrNull(index + 1)?.id
    val now: () -> Clip = if (live == null) ({ clip }) else ({ live.project.clip(clipId) ?: clip })
    val after: () -> Clip? = if (live == null) ({ project.clips.getOrNull(index + 1) }) else ({ live.project.clip(followingId) })
    val canvas: () -> Canvas = if (live == null) ({ project.canvas }) else ({ live.project.canvas })
    val startMs = project.startOf(index)
    val startUs = startMs * 1000
    val durationUs = clip.durationMs * 1000
    val next = project.clips.getOrNull(index + 1)?.transition ?: Transition.NONE
    val video = mutableListOf<Effect>()
    if (fps > 0 && !clip.image) video += FrameDropEffect.createDefaultFrameDropEffect(fps.toFloat())

    if (clip.rotation != 0 || clip.mirror) {
        video += ScaleAndRotateTransformation.Builder()
            .setScale(if (clip.mirror) -1f else 1f, 1f)
            .setRotationDegrees(-clip.rotation.toFloat())
            .build()
    }
    if (!clip.crop.none) {
        val c = clip.crop
        video += Crop(-1f + 2 * c.left, 1f - 2 * c.right, -1f + 2 * c.bottom, 1f - 2 * c.top)
    }
    // The subject is cut out before the colours change, so that the screen colour is the one that was picked.
    if (clip.cutout != Cutout.NONE) video += CutoutEffect(clip)
    // Skin is found by its colour, so it is retouched before any filter changes the colours.
    if (live != null || clip.beauty != Beauty() || clip.enhance != Enhance()) video += RetouchEffect(now)
    // The preview always has the effects in place, doing nothing until a slider moves.
    if (live != null || clip.filter != Filter.NONE || clip.adjust != Adjust()) video += ColorEffect(now)
    val moving = clip.transition == Transition.ZOOM || clip.transition == Transition.SLIDE || clip.transition == Transition.SLIDE_UP || clip.transition == Transition.SPIN
    if (live != null || clip.motion != Motion.NONE || moving) video += MotionEffect(now, startUs, durationUs)
    video += when {
        live != null || clip.placed || project.canvas == Canvas.BLUR || project.canvas == Canvas.WHITE -> CanvasEffect(width, height, now, canvas)
        project.canvas == Canvas.FIT -> Presentation.createForWidthAndHeight(width, height, Presentation.LAYOUT_SCALE_TO_FIT)
        else -> Presentation.createForWidthAndHeight(width, height, Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP)
    }
    if (live != null || clip.fx != Fx.NONE || clip.adjust.sharpen > 0f || clip.adjust.vignette > 0f || clip.adjust.grain > 0f || clip.transition.usesShader) {
        video += FxEffect(now, startUs)
    }
    val clipEnd = startMs + clip.durationMs
    project.layers.filter { it.kind == LayerKind.BLUR && (live != null || (it.startMs < clipEnd && it.endMs > startMs)) }.take(8).forEach { box ->
        val boxId = box.id
        val boxNow: () -> Layer = if (live == null) ({ box }) else ({ live.project.layer(boxId) ?: box.copy(durationMs = 0) })
        video += BoxEffect(boxNow, startUs)
    }
    if (listOf(clip.transition, next).any { it == Transition.FADE_BLACK || it == Transition.FLASH_WHITE }) {
        video += FadeEffect(startUs, durationUs, now, after)
    }

    if (live != null || clip.animIn != ClipAnim.NONE || clip.animOut != ClipAnim.NONE) video += AnimEffect(now, startUs)

    // Overlay videos lie over the clip and under effects, titles and captions.
    val layers: () -> List<Layer> = if (live == null) ({ project.layers }) else ({ live.project.layers })
    repeat(project.layers.videoRows().values.maxOfOrNull { it + 1 } ?: 0) { video += PipEffect(layers, startUs, it) }

    // Effects of the effects track work on the finished picture, under titles and captions.
    val effects: () -> List<FxItem> = if (live == null) ({ project.effects }) else ({ live.project.effects })
    if (project.effects.any { it.fx.onBody }) video += BodyEffect(effects, startUs)
    repeat(project.effects.depth()) { video += TrackFxEffect(effects, startUs, it) }

    val overlays = mutableListOf<TextureOverlay>()
    if (index > 0 && clip.transition.usesPrevious) {
        lastFrame(context, project.clips[index - 1], project.canvas, width, height)?.let { overlays += PreviousFrame(it, clip.transition, startUs, now) }
    }
    if (burnText) {
        val endMs = startMs + clip.durationMs
        project.layers.filter { it.kind != LayerKind.BLUR && it.kind != LayerKind.VIDEO && it.startMs < endMs && it.endMs > startMs }.take(12).forEach { overlays += LayerOverlay(context, it, width, height, startUs) }
        captions.take(2).forEachIndexed { lane, lines ->
            val mine = lines.filter { it.startMs < endMs && it.endMs > startMs }
            if (mine.isNotEmpty()) overlays += CaptionOverlay(context, mine, project.captionStyle, width, height, startUs, lane)
        }
    }
    // Above everything else, and only for the first two frames of the file.
    if (burnText && index == 0 && project.cover.isNotEmpty()) coverOverlay(context, project.cover, width, height)?.let { overlays += it }
    if (overlays.isNotEmpty()) video += OverlayEffect(overlays)

    val builder = EditedMediaItem.Builder(mediaItem(clip))
        .setDurationUs((if (clip.image) clip.endMs - clip.startMs else clip.sourceMs) * 1000)
        .setEffects(Effects(voiceProcessors(if (project.muted) 0f else clip.volume, clip.pitch, clip.voiceFx, clip.denoise), video))
    if (clip.image) builder.setFrameRate(if (fps > 0) fps else 30) else if (clip.speed != 1f) builder.setSpeed(ConstantSpeed(clip.speed))
    return builder.build()
}

@OptIn(UnstableApi::class)
private fun soundItem(sound: Sound, outMs: Long): EditedMediaItem {
    val media = MediaItem.Builder()
        .setUri(Uri.parse(sound.uri))
        .setClippingConfiguration(MediaItem.ClippingConfiguration.Builder().setStartPositionMs(sound.inMs).setEndPositionMs(outMs).build())
        .build()
    val processors = voiceProcessors(sound.volume, sound.pitch, sound.voiceFx, sound.denoise).toMutableList()
    if (sound.fadeInMs > sound.headMs || sound.fadeOutMs > sound.tailMs) {
        val length = ((outMs - sound.inMs) / sound.speed.toDouble() * 1000).toLong()
        processors += GainProcessor(Fade(length, sound.fadeInMs * 1000, sound.fadeOutMs * 1000, sound.headMs * 1000, sound.tailMs * 1000))
    }
    val builder = EditedMediaItem.Builder(media)
        .setDurationUs(sound.sourceMs * 1000)
        .setRemoveVideo(true)
        .setEffects(Effects(processors, emptyList()))
    if (sound.speed != 1f) builder.setSpeed(ConstantSpeed(sound.speed))
    return builder.build()
}

@OptIn(UnstableApi::class)
private fun soundSequences(project: Project): List<EditedMediaItemSequence> {
    val total = project.durationMs
    val result = mutableListOf<EditedMediaItemSequence>()
    val overlaid = project.layers.filter { it.kind == LayerKind.VIDEO && it.hasAudio && it.volume > 0f && it.startMs < total }.map {
        Sound(it.uri, "", it.sourceMs, startMs = it.startMs, inMs = it.inMs, outMs = min(it.sourceMs, it.inMs + min(it.durationMs, total - it.startMs)), volume = it.volume, id = it.id)
    }
    soundRows((project.sounds.flatMap { it.pieces(total) } + overlaid).filter { it.outMs - it.inMs >= 20 }).forEach { row ->
        val builder = EditedMediaItemSequence.Builder(setOf(C.TRACK_TYPE_AUDIO))
        var at = 0L
        for (s in row) {
            if (s.startMs > at) builder.addGap((s.startMs - at) * 1000)
            builder.addItem(soundItem(s, s.outMs))
            at = s.startMs + s.durationMs
        }
        result += builder.build()
    }
    return result
}

/**
 * [shortSide] is the output resolution. [burnText] draws titles and captions into the video (export);
 * the preview draws them itself, on top, so typing and dragging are instant. Blocking when a transition needs a frame.
 */
@OptIn(UnstableApi::class)
fun buildComposition(context: Context, project: Project, shortSide: Int, burnText: Boolean, fps: Int = 0, live: Live? = null): Composition {
    require(project.clips.isNotEmpty())
    val (width, height) = project.outputSize(shortSide)
    val captions = captionLanes(project.timedCaptions())
    val sequences = mutableListOf(
        EditedMediaItemSequence.withAudioAndVideoFrom(project.clips.indices.map { clipItem(context, project, it, width, height, burnText, captions, fps, live) }),
    )
    sequences += soundSequences(project)
    return Composition.Builder(sequences).build()
}

/** Only the speech of the clips, on the timeline's clock, for recognition. Null when no clip has sound. */
@OptIn(UnstableApi::class)
fun speechComposition(project: Project): Composition? {
    fun audible(c: Clip) = !c.image && c.hasAudio && c.volume > 0f
    if (project.clips.none(::audible)) return null
    val builder = EditedMediaItemSequence.Builder(setOf(C.TRACK_TYPE_AUDIO))
    for (clip in project.clips) {
        if (audible(clip)) {
            val item = EditedMediaItem.Builder(mediaItem(clip))
                .setDurationUs(clip.sourceMs * 1000)
                .setRemoveVideo(true)
                .setEffects(Effects(listOf(volumeProcessor(1f)), emptyList()))
            if (clip.speed != 1f) item.setSpeed(ConstantSpeed(clip.speed))
            builder.addItem(item.build())
        } else {
            builder.addGap(clip.durationMs * 1000)
        }
    }
    return Composition.Builder(builder.build()).build()
}
