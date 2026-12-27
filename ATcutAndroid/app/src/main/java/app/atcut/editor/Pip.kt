package app.atcut.editor

import android.content.Context
import android.graphics.SurfaceTexture
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.opengl.GLES11Ext
import android.opengl.GLES20
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.util.Log
import android.view.Surface
import androidx.annotation.OptIn
import androidx.media3.common.VideoFrameProcessingException
import androidx.media3.common.util.GlProgram
import androidx.media3.common.util.GlUtil
import androidx.media3.common.util.Size
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.BaseGlShaderProgram
import androidx.media3.effect.GlEffect
import androidx.media3.effect.GlShaderProgram
import java.util.concurrent.Semaphore
import java.util.concurrent.TimeUnit

/*
 * Video laid over video. Media3 draws the first of its inputs on top, so the videos of the overlay
 * track are decoded here, inside the effect chain of the main track, and drawn onto its picture.
 */

/**
 * The main clip reaches the effects through a video texture of its own, taken in on whichever texture unit was
 * last in use. Ours live on a unit nobody else binds and leave it empty, so the two cannot be mistaken for one
 * another; on the Android emulator they were, and each video showed the other's pictures.
 */
private const val VIDEO_UNIT = 5

private fun <T> onVideoUnit(work: () -> T): T {
    GLES20.glUseProgram(0)
    GLES20.glActiveTexture(GLES20.GL_TEXTURE0 + VIDEO_UNIT)
    try {
        return work()
    } finally {
        leaveVideoUnit()
    }
}

private fun leaveVideoUnit() {
    GLES20.glActiveTexture(GLES20.GL_TEXTURE0 + VIDEO_UNIT)
    GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, 0)
    GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
}

/** The frames of one video, decoded on the thread that draws them into an external texture. */
private class VideoFrames(context: Context, uri: String) {
    private val extractor = MediaExtractor()
    private val codec: MediaCodec
    val texture: Int
    private val surfaceTexture: SurfaceTexture
    private val surface: Surface
    val matrix = FloatArray(16)

    /** How far the recording is turned, in quarter turns clockwise; undone when it is drawn. */
    val quarter: Int
    private val thread = HandlerThread("overlay-frames").apply { start() }
    private val arrived = Semaphore(0)
    private val info = MediaCodec.BufferInfo()
    private var shownUs = -1L
    private var inputDone = false
    private var outputDone = false

    init {
        val parsed = Uri.parse(uri)
        val retriever = MediaMetadataRetriever()
        quarter = try {
            retriever.setDataSource(context, parsed)
            ((retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION)?.toIntOrNull() ?: 0) / 90 % 4 + 4) % 4
        } finally {
            retriever.release()
        }
        extractor.setDataSource(context, parsed, null)
        val track = (0 until extractor.trackCount).first { extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME).orEmpty().startsWith("video/") }
        extractor.selectTrack(track)
        val format = extractor.getTrackFormat(track)
        // The turn is applied by the shader, the same way on every phone.
        format.setInteger(MediaFormat.KEY_ROTATION, 0)
        texture = onVideoUnit { GlUtil.createExternalTexture() }
        surfaceTexture = SurfaceTexture(texture)
        surfaceTexture.setOnFrameAvailableListener({ arrived.release() }, Handler(thread.looper))
        surface = Surface(surfaceTexture)
        codec = MediaCodec.createDecoderByType(format.getString(MediaFormat.KEY_MIME)!!)
        codec.configure(format, surface, null, 0)
        codec.start()
    }

    /** Brings the texture to the picture at [timeUs] of the file. False while there is no picture at all. */
    fun show(timeUs: Long): Boolean {
        // A little over half a frame at 30 frames a second.
        val slack = 18_000L
        if (shownUs >= 0 && timeUs >= shownUs - slack && timeUs <= shownUs + slack) return true
        if (shownUs < 0 || timeUs < shownUs - slack || timeUs > shownUs + 1_500_000) {
            extractor.seekTo(timeUs, MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
            codec.flush()
            inputDone = false
            outputDone = false
        } else if (outputDone) {
            return true
        }
        val deadline = SystemClock.uptimeMillis() + 2_000
        while (SystemClock.uptimeMillis() < deadline) {
            if (!inputDone) {
                val index = codec.dequeueInputBuffer(0)
                if (index >= 0) {
                    val size = extractor.readSampleData(codec.getInputBuffer(index)!!, 0)
                    if (size < 0) {
                        codec.queueInputBuffer(index, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                        inputDone = true
                    } else {
                        codec.queueInputBuffer(index, 0, size, extractor.sampleTime, 0)
                        extractor.advance()
                    }
                }
            }
            val output = codec.dequeueOutputBuffer(info, 5_000)
            if (output < 0) continue
            val last = info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0
            val wanted = info.size > 0 && (info.presentationTimeUs >= timeUs - slack || last)
            arrived.drainPermits()
            codec.releaseOutputBuffer(output, wanted)
            if (wanted && arrived.tryAcquire(500, TimeUnit.MILLISECONDS)) {
                onVideoUnit { surfaceTexture.updateTexImage() }
                surfaceTexture.getTransformMatrix(matrix)
                shownUs = info.presentationTimeUs
            }
            if (last) outputDone = true
            if (wanted || last) break
        }
        return shownUs >= 0
    }

    fun release() {
        runCatching { codec.stop() }
        runCatching { codec.release() }
        extractor.release()
        surface.release()
        surfaceTexture.release()
        runCatching { GlUtil.deleteTexture(texture) }
        thread.quitSafely()
    }
}

private const val PIP_VERTEX = """
attribute vec4 aFramePosition;
varying vec2 vUv;
void main() {
  gl_Position = aFramePosition;
  vUv = aFramePosition.xy * 0.5 + 0.5;
}
"""

/** Blend modes are numbered like [Blend]. Lengths are in pixels of the frame, y upwards like texture coordinates. */
private const val PIP_FRAGMENT = """#extension GL_OES_EGL_image_external : require
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex;
uniform samplerExternalOES uOver;
uniform mat4 uMatrix;
uniform vec2 uCenter;
uniform vec2 uHalf;
uniform vec2 uSize;
uniform float uTurn;
uniform int uQuarter;
uniform float uAlpha;
uniform int uBlend;
uniform int uKeyed;
uniform vec3 uKey;
uniform float uThreshold;
varying vec2 vUv;

vec2 chroma(vec3 c) { return vec2(dot(c, vec3(-0.169, -0.331, 0.5)), dot(c, vec3(0.5, -0.419, -0.081))); }

vec3 blend(vec3 b, vec3 s) {
  if (uBlend == 1) return 1.0 - (1.0 - b) * (1.0 - s);
  if (uBlend == 2) return b * s;
  if (uBlend == 3) return min(b + s, 1.0);
  if (uBlend == 4) return mix(2.0 * b * s, 1.0 - 2.0 * (1.0 - b) * (1.0 - s), step(0.5, b));
  if (uBlend == 5) return (1.0 - 2.0 * s) * b * b + 2.0 * s * b;
  if (uBlend == 6) return min(b, s);
  if (uBlend == 7) return max(b, s);
  return s;
}

void main() {
  vec3 base = texture2D(uTex, vUv).rgb;
  vec2 d = (vUv - uCenter) * uSize;
  float c = cos(uTurn);
  float n = sin(uTurn);
  vec2 local = vec2(c * d.x - n * d.y, n * d.x + c * d.y);
  // One pixel of softness at the edge.
  vec2 inside = clamp(uHalf - abs(local) + 0.5, 0.0, 1.0);
  float cover = inside.x * inside.y * uAlpha;
  if (cover <= 0.0) { gl_FragColor = vec4(base, 1.0); return; }
  vec2 q = clamp(local / (2.0 * uHalf), -0.5, 0.5);
  if (uQuarter == 1) q = vec2(-q.y, q.x);
  else if (uQuarter == 2) q = -q;
  else if (uQuarter == 3) q = vec2(q.y, -q.x);
  vec3 over = texture2D(uOver, (uMatrix * vec4(q + 0.5, 0.0, 1.0)).xy).rgb;
  if (uKeyed == 1) {
    float far = distance(chroma(over), chroma(uKey));
    cover *= smoothstep(uThreshold, uThreshold + $KEY_SOFT, far);
    // The screen also tints the edges of what stays.
    if (far < uThreshold + 0.25) {
      if (uKey.g > uKey.r && uKey.g > uKey.b) over.g = min(over.g, max(over.r, over.b) + 0.05);
      else if (uKey.b > uKey.r && uKey.b > uKey.g) over.b = min(over.b, max(over.r, over.g) + 0.05);
    }
  }
  gl_FragColor = vec4(mix(base, blend(base, over), cover), 1.0);
}
"""

private const val PIP_PLAIN_FRAGMENT = """
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex;
varying vec2 vUv;
void main() { gl_FragColor = vec4(texture2D(uTex, vUv).rgb, 1.0); }
"""

/**
 * Draws the overlay video that is on screen in row [row] of the overlay track; rows are those of
 * [videoRows], so a decoder stays with its video while others come and go.
 */
@OptIn(UnstableApi::class)
class PipEffect(private val layers: () -> List<Layer>, private val startUs: Long, private val row: Int) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : BaseGlShaderProgram(useHdr, 1) {
        private val program = try {
            GlProgram(PIP_VERTEX, PIP_FRAGMENT).apply {
                setBufferAttribute("aFramePosition", GlUtil.getNormalizedCoordinateBounds(), GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE)
            }
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }
        private var width = 1
        private var height = 1
        private var frames: VideoFrames? = null
        private var opened = ""

        /** Passes the picture on while no overlay is on screen: some drivers draw black with an empty video sampler. */
        private val plain = try {
            GlProgram(PIP_VERTEX, PIP_PLAIN_FRAGMENT).apply {
                setBufferAttribute("aFramePosition", GlUtil.getNormalizedCoordinateBounds(), GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE)
            }
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            width = inputWidth
            height = inputHeight
            return Size(inputWidth, inputHeight)
        }

        /** Null when the file cannot be read; it is not tried again until another one comes. */
        private fun framesOf(uri: String): VideoFrames? {
            if (uri != opened) {
                frames?.release()
                frames = null
                opened = uri
                frames = runCatching { VideoFrames(context, uri) }.onFailure { Log.w("ATCUT", "overlay cannot be opened", it) }.getOrNull()
            }
            return frames
        }

        override fun drawFrame(inputTexId: Int, presentationTimeUs: Long) {
            try {
                val timeUs = startUs + localTime(presentationTimeUs, startUs).coerceAtLeast(0)
                val ms = timeUs / 1000
                val all = layers()
                val rows = all.videoRows()
                val layer = all.firstOrNull { rows[it.id] == row && ms >= it.startMs && ms < it.endMs }
                val shown = layer?.let { l ->
                    val source = (l.inMs * 1000 + timeUs - l.startMs * 1000).coerceIn(0, maxOf(0, l.sourceMs - 80) * 1000)
                    framesOf(l.uri)?.takeIf { video -> runCatching { video.show(source) }.onFailure { Log.w("ATCUT", "overlay frame", it) }.getOrDefault(false) }
                }
                // Decoding used the texture units; the program is chosen and bound after it.
                if (shown == null || layer == null) {
                    plain.use()
                    plain.setSamplerTexIdUniform("uTex", inputTexId, 0)
                    plain.bindAttributesAndUniforms()
                } else {
                    program.use()
                    program.setSamplerTexIdUniform("uTex", inputTexId, 0)
                    program.setSamplerTexIdUniform("uOver", shown.texture, VIDEO_UNIT)
                    program.setFloatsUniform("uSize", floatArrayOf(width.toFloat(), height.toFloat()))
                    val now = layer.at(ms)
                    val pose = now.pose(ms)
                    val (w, h) = videoSize(now, width.toFloat(), height.toFloat())
                    program.setFloatsUniform("uMatrix", shown.matrix)
                    program.setFloatsUniform("uCenter", floatArrayOf(now.x + pose.dx, 1f - (now.y + pose.dy)))
                    program.setFloatsUniform("uHalf", floatArrayOf(maxOf(0.5f, w * pose.scale * pose.sx / 2), maxOf(0.5f, h * pose.scale * pose.sy / 2)))
                    program.setFloatUniform("uTurn", Math.toRadians((now.rotation + pose.rotation).toDouble()).toFloat())
                    program.setIntUniform("uQuarter", shown.quarter)
                    program.setFloatUniform("uAlpha", (pose.alpha * now.alpha).coerceIn(0f, 1f))
                    program.setIntUniform("uBlend", now.blend.ordinal)
                    program.setIntUniform("uKeyed", if (now.chroma != 0) 1 else 0)
                    program.setFloatsUniform("uKey", rgbOf(now.chroma))
                    program.setFloatUniform("uThreshold", keyThreshold(now.chroma, now.chromaLevel))
                    program.bindAttributesAndUniforms()
                }
                GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
                leaveVideoUnit()
                GLES20.glUseProgram(0)
                GlUtil.checkGlError()
            } catch (e: GlUtil.GlException) {
                throw VideoFrameProcessingException(e, presentationTimeUs)
            }
        }

        override fun release() {
            super.release()
            frames?.release()
            frames = null
            try {
                plain.delete()
                program.delete()
            } catch (e: GlUtil.GlException) {
                throw VideoFrameProcessingException(e)
            }
        }
    }
}

private fun rgbOf(color: Int) = floatArrayOf((color shr 16 and 255) / 255f, (color shr 8 and 255) / 255f, (color and 255) / 255f)

internal val PIP_PROGRAM: Triple<String, String, String> get() = Triple("overlay", PIP_VERTEX, PIP_FRAGMENT)
internal val PIP_PLAIN_PROGRAM: Triple<String, String, String> get() = Triple("overlay-off", PIP_VERTEX, PIP_PLAIN_FRAGMENT)
