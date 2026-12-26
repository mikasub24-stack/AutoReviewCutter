package app.autostudio.editor

import android.graphics.Matrix
import android.graphics.Typeface
import android.net.Uri
import android.text.SpannableString
import android.text.Spanned
import android.text.style.AbsoluteSizeSpan
import android.text.style.BackgroundColorSpan
import android.text.style.ForegroundColorSpan
import android.text.style.StyleSpan
import androidx.annotation.OptIn
import androidx.media3.common.C
import androidx.media3.common.Effect
import androidx.media3.common.MediaItem
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.ChannelMixingAudioProcessor
import androidx.media3.common.audio.ChannelMixingMatrix
import androidx.media3.common.audio.SpeedProvider
import androidx.media3.common.util.Size
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.MatrixTransformation
import androidx.media3.effect.OverlayEffect
import androidx.media3.effect.Presentation
import androidx.media3.effect.RgbMatrix
import androidx.media3.effect.StaticOverlaySettings
import androidx.media3.effect.TextOverlay
import androidx.media3.effect.TextureOverlay
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.EditedMediaItemSequence
import androidx.media3.transformer.Effects
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin

/* Turns a Project into the Composition used both by the preview and by the export. */

/** Time inside the clip. Effects normally receive timeline time; fall back to the raw value if it is already local. */
private fun local(timeUs: Long, startUs: Long): Long = if (timeUs >= startUs - 100_000) timeUs - startUs else timeUs

@OptIn(UnstableApi::class)
private class ColorFilterEffect(filter: Filter) : RgbMatrix {
    private val matrix = ColorMath.columns(ColorMath.rows(filter))
    override fun getMatrix(presentationTimeUs: Long, useHdr: Boolean): FloatArray = matrix
}

/** Darkens or whitens the first / last moments of a clip. */
@OptIn(UnstableApi::class)
private class FadeEffect(
    private val startUs: Long,
    private val durationUs: Long,
    private val into: Transition,
    private val outOf: Transition,
) : RgbMatrix {
    private fun fades(t: Transition) = t == Transition.FADE_BLACK || t == Transition.FLASH_WHITE

    override fun getMatrix(presentationTimeUs: Long, useHdr: Boolean): FloatArray {
        val t = local(presentationTimeUs, startUs)
        val span = min(TRANSITION_MS * 1000, durationUs / 2).coerceAtLeast(1)
        var keep = 1f
        var white = false
        if (fades(into) && t < span) {
            keep = (t.toFloat() / span).coerceIn(0f, 1f)
            white = into == Transition.FLASH_WHITE
        } else if (fades(outOf) && t > durationUs - span) {
            keep = ((durationUs - t).toFloat() / span).coerceIn(0f, 1f)
            white = outOf == Transition.FLASH_WHITE
        }
        val add = if (white) 1f - keep else 0f
        return floatArrayOf(
            keep, 0f, 0f, 0f,
            0f, keep, 0f, 0f,
            0f, 0f, keep, 0f,
            add, add, add, 1f,
        )
    }
}

/** Zoom, pan, shake… and the moving transitions. Coordinates run from -1 to 1. */
@OptIn(UnstableApi::class)
private class MotionEffect(
    private val motion: Motion,
    private val into: Transition,
    private val startUs: Long,
    private val durationUs: Long,
) : MatrixTransformation {
    private var aspect = 1f

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        aspect = inputWidth.toFloat() / inputHeight
        return Size(inputWidth, inputHeight)
    }

    override fun getMatrix(presentationTimeUs: Long): Matrix {
        val t = local(presentationTimeUs, startUs).coerceIn(0, durationUs)
        val p = t.toFloat() / durationUs.coerceAtLeast(1)
        val s = t / 1_000_000f
        var scale = 1f
        var dx = 0f
        var dy = 0f
        var degrees = 0f
        when (motion) {
            Motion.NONE -> {}
            Motion.ZOOM_IN -> scale = 1f + 0.25f * p
            Motion.ZOOM_OUT -> scale = 1.25f - 0.25f * p
            Motion.PAN -> { scale = 1.2f; dx = -0.2f + 0.4f * p }
            Motion.SHAKE -> { scale = 1.08f; dx = 0.04f * sin(s * 31f); dy = 0.04f * cos(s * 27f) }
            Motion.PULSE -> scale = 1f + 0.1f * abs(sin(s * 5f))
            Motion.SWING -> { scale = 1.18f; degrees = 4f * sin(s * 3f) }
        }
        val span = min(TRANSITION_MS * 1000, durationUs / 2).coerceAtLeast(1)
        if (t < span) {
            val left = 1f - t.toFloat() / span
            if (into == Transition.ZOOM) scale *= 1f + 0.6f * left * left
            if (into == Transition.SLIDE) dx += 2f * left * left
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

@OptIn(UnstableApi::class)
private class ConstantSpeed(private val speed: Float) : SpeedProvider {
    override fun getSpeed(timeUs: Long): Float = speed
    override fun getNextSpeedChangeTimeUs(timeUs: Long): Long = C.TIME_UNSET
}

/** Scales the loudness and always outputs stereo, so every clip and the music can be mixed. */
@OptIn(UnstableApi::class)
private fun volumeProcessor(volume: Float): AudioProcessor = ChannelMixingAudioProcessor().apply {
    for (channels in intArrayOf(1, 2, 6)) {
        runCatching { putChannelMixingMatrix(ChannelMixingMatrix.createForConstantGain(channels, 2).scaleBy(volume)) }
    }
}

@OptIn(UnstableApi::class)
private fun textOverlay(clip: Clip, width: Int, height: Int): TextureOverlay {
    val px = (min(width, height) * 0.07f * clip.textSize).toInt().coerceAtLeast(8)
    val text = SpannableString(wrapText(clip.text.trim(), (width * 0.9f / (px * 0.56f)).toInt()))
    val all = Spanned.SPAN_INCLUSIVE_EXCLUSIVE
    text.setSpan(AbsoluteSizeSpan(px), 0, text.length, all)
    text.setSpan(ForegroundColorSpan(clip.textColor), 0, text.length, all)
    text.setSpan(StyleSpan(Typeface.BOLD), 0, text.length, all)
    val dark = clip.textColor == android.graphics.Color.BLACK
    text.setSpan(BackgroundColorSpan(if (dark) 0x99FFFFFF.toInt() else 0x66000000), 0, text.length, all)
    val y = when (clip.textPos) {
        TextPos.TOP -> 0.68f
        TextPos.CENTER -> 0f
        TextPos.BOTTOM -> -0.68f
    }
    val settings = StaticOverlaySettings.Builder().setBackgroundFrameAnchor(0f, y).build()
    return TextOverlay.createStaticTextOverlay(text, settings)
}

@OptIn(UnstableApi::class)
private fun clipItem(project: Project, index: Int, width: Int, height: Int): EditedMediaItem {
    val clip = project.clips[index]
    val startUs = project.startOf(index) * 1000
    val durationUs = clip.durationMs * 1000
    val next = project.clips.getOrNull(index + 1)?.transition ?: Transition.NONE
    val video = mutableListOf<Effect>()
    if (clip.filter != Filter.NONE) video += ColorFilterEffect(clip.filter)
    if (clip.motion != Motion.NONE || clip.transition == Transition.ZOOM || clip.transition == Transition.SLIDE) {
        video += MotionEffect(clip.motion, clip.transition, startUs, durationUs)
    }
    video += Presentation.createForWidthAndHeight(
        width, height,
        if (project.crop) Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP else Presentation.LAYOUT_SCALE_TO_FIT,
    )
    if (listOf(clip.transition, next).any { it == Transition.FADE_BLACK || it == Transition.FLASH_WHITE }) {
        video += FadeEffect(startUs, durationUs, clip.transition, next)
    }
    if (clip.text.isNotBlank()) video += OverlayEffect(listOf(textOverlay(clip, width, height)))

    val media = MediaItem.Builder()
        .setUri(Uri.parse(clip.uri))
        .setClippingConfiguration(
            MediaItem.ClippingConfiguration.Builder()
                .setStartPositionMs(clip.startMs)
                .setEndPositionMs(clip.endMs)
                .build(),
        )
        .build()
    val builder = EditedMediaItem.Builder(media)
        .setDurationUs(clip.sourceMs * 1000)
        .setEffects(Effects(listOf(volumeProcessor(clip.volume)), video))
    if (clip.speed != 1f) builder.setSpeed(ConstantSpeed(clip.speed))
    return builder.build()
}

/** [shortSide] is the output resolution: 1080 or 720 for export, smaller for the preview. */
@OptIn(UnstableApi::class)
fun buildComposition(project: Project, shortSide: Int): Composition {
    require(project.clips.isNotEmpty())
    val (width, height) = project.outputSize(shortSide)
    val sequences = mutableListOf(
        EditedMediaItemSequence.withAudioAndVideoFrom(project.clips.indices.map { clipItem(project, it, width, height) }),
    )
    project.music?.let { music ->
        val item = EditedMediaItem.Builder(MediaItem.fromUri(Uri.parse(music.uri)))
            .setDurationUs(music.durationMs * 1000)
            .setRemoveVideo(true)
            .setEffects(Effects(listOf(volumeProcessor(music.volume)), emptyList()))
            .build()
        sequences += EditedMediaItemSequence.Builder(setOf(C.TRACK_TYPE_AUDIO))
            .addItem(item)
            .setIsLooping(true)
            .build()
    }
    return Composition.Builder(sequences).build()
}
