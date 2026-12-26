package app.atcut.editor

import android.content.Context
import android.graphics.Bitmap
import android.graphics.RectF
import android.opengl.GLES20
import android.util.Log
import androidx.annotation.OptIn
import androidx.media3.common.VideoFrameProcessingException
import androidx.media3.common.util.GlProgram
import androidx.media3.common.util.GlUtil
import androidx.media3.common.util.Size
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.BaseGlShaderProgram
import androidx.media3.effect.GlEffect
import androidx.media3.effect.GlShaderProgram
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.segmentation.Segmentation
import com.google.mlkit.vision.segmentation.Segmenter
import com.google.mlkit.vision.segmentation.selfie.SelfieSegmenterOptions
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread
import kotlin.math.max
import kotlin.math.min

/*
 * Removing what is behind the subject: a person found by a model that runs on the phone, or a plain screen colour.
 * The video goes through a shader; still pictures (transitions, saved frames) go through the same rules on the CPU.
 */

/** The long side of the picture the person finder looks at. */
private const val LOOK = 256

private fun finder(stream: Boolean): Segmenter = Segmentation.getClient(
    SelfieSegmenterOptions.Builder()
        .setDetectorMode(if (stream) SelfieSegmenterOptions.STREAM_MODE else SelfieSegmenterOptions.SINGLE_IMAGE_MODE)
        .build(),
)

/** Tests put their own finder here, to see that the mask lands where it was found. */
internal var finderForTest: ((Bitmap) -> ByteArray)? = null

/** How much of a person each pixel of [picture] is, 0..255, row by row from the top. Blocking, never on the main thread. */
private fun Segmenter.look(picture: Bitmap): ByteArray {
    finderForTest?.let { return it(picture) }
    val mask = Tasks.await(process(InputImage.fromBitmap(picture, 0)), 5, TimeUnit.SECONDS)
    val buffer = mask.buffer
    buffer.rewind()
    val found = ByteArray(mask.width * mask.height) { (buffer.float.coerceIn(0f, 1f) * 255).toInt().toByte() }
    if (mask.width == picture.width && mask.height == picture.height) return found
    return ByteArray(picture.width * picture.height) { i ->
        val x = (i % picture.width) * mask.width / picture.width
        val y = (i / picture.width) * mask.height / picture.height
        found[y * mask.width + x]
    }
}

private fun lookSize(width: Int, height: Int): Pair<Int, Int> =
    if (width >= height) LOOK to max(32, LOOK * height / width) else max(32, LOOK * width / height) to LOOK

/** The person finder for still pictures, kept for the next one. */
private val still by lazy { finder(stream = false) }

/** Runs the person finder once and says in the log whether it works; the build check asks for this. */
fun checkPersonFinder() {
    thread {
        val outcome = runCatching { still.look(Bitmap.createBitmap(LOOK, LOOK, Bitmap.Config.ARGB_8888)) }
        // Asked for by the build's own start-up check only, so it is written even though the app otherwise keeps no log.
        Log.println(Log.INFO, "ATCUT", "person finder " + outcome.fold({ "works ${it.size}" }, { "FAILS $it" }))
    }
}

/** [source] with what is behind the subject replaced, as [clip] asks. Blocking. */
fun cutStill(context: Context, source: Bitmap, clip: Clip): Bitmap {
    if (clip.cutout == Cutout.NONE) return source
    val w = source.width
    val h = source.height
    val pixels = IntArray(w * h)
    source.getPixels(pixels, 0, w, 0, 0, w, h)

    val (lw, lh) = lookSize(w, h)
    val person = if (clip.cutout == Cutout.PERSON) {
        val small = Bitmap.createScaledBitmap(source, lw, lh, true).copy(Bitmap.Config.ARGB_8888, false)
        synchronized(Cutout.PERSON) { still.look(small) }
    } else {
        null
    }

    val behind: IntArray? = when (clip.behind) {
        Behind.COLOR -> null
        Behind.BLUR -> {
            val tiny = Bitmap.createScaledBitmap(source, max(2, w / 24), max(2, h / 24), true)
            val soft = Bitmap.createScaledBitmap(tiny, w, h, true)
            IntArray(w * h).also { soft.getPixels(it, 0, w, 0, 0, w, h) }
        }
        Behind.PICTURE -> Media.loadBitmap(context, clip.backUri, max(w, h))?.let { picture ->
            val out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
            val cover = max(w.toFloat() / picture.width, h.toFloat() / picture.height)
            val pw = picture.width * cover
            val ph = picture.height * cover
            android.graphics.Canvas(out).drawBitmap(picture, null, RectF((w - pw) / 2, (h - ph) / 2, (w + pw) / 2, (h + ph) / 2), null)
            IntArray(w * h).also { out.getPixels(it, 0, w, 0, 0, w, h) }
        }
    }

    for (y in 0 until h) for (x in 0 until w) {
        val i = y * w + x
        val front = pixels[i]
        val keep = if (person != null) {
            (((person[y * lh / h * lw + x * lw / w].toInt() and 255) / 255f - 0.3f) / 0.4f).coerceIn(0f, 1f)
        } else {
            keyKeep(front, clip.keyColor, clip.keyLevel)
        }
        if (keep >= 1f) continue
        val back = behind?.get(i) ?: clip.backColor
        fun mix(shift: Int) = ((back shr shift and 255) + ((front shr shift and 255) - (back shr shift and 255)) * keep).toInt() shl shift
        pixels[i] = (0xFF shl 24) or mix(16) or mix(8) or mix(0)
    }
    return Bitmap.createBitmap(pixels, w, h, Bitmap.Config.ARGB_8888)
}

private const val VERTEX = """
attribute vec4 aFramePosition;
varying vec2 vUv;
void main() {
  gl_Position = aFramePosition;
  vUv = aFramePosition.xy * 0.5 + 0.5;
}
"""

/** Draws the frame upside down, so that reading it back gives the top row first. */
private const val FLIPPED_VERTEX = """
attribute vec4 aFramePosition;
varying vec2 vUv;
void main() {
  gl_Position = aFramePosition;
  vUv = vec2(aFramePosition.x * 0.5 + 0.5, 0.5 - aFramePosition.y * 0.5);
}
"""

private const val COPY_FRAGMENT = """
precision mediump float;
uniform sampler2D uTex;
varying vec2 vUv;
void main() { gl_FragColor = texture2D(uTex, vUv); }
"""

private const val CUT_FRAGMENT = """
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex;
uniform sampler2D uMask;
uniform sampler2D uBack;
uniform sampler2D uSmall;
uniform int uMode;
uniform int uBehind;
uniform vec3 uColor;
uniform vec3 uKey;
uniform float uThreshold;
uniform vec2 uStep;
uniform vec2 uCover;
varying vec2 vUv;

vec2 chroma(vec3 c) { return vec2(dot(c, vec3(-0.169, -0.331, 0.5)), dot(c, vec3(0.5, -0.419, -0.081))); }

// The mask and the small copy of the frame keep the top row first.
float keepFor(vec2 uv, vec3 c) {
  if (uMode == 0) return clamp((texture2D(uMask, vec2(uv.x, 1.0 - uv.y)).r - 0.3) / 0.4, 0.0, 1.0);
  return smoothstep(uThreshold, uThreshold + $KEY_SOFT, distance(chroma(c), chroma(uKey)));
}

void main() {
  vec3 c = texture2D(uTex, vUv).rgb;
  float keep = keepFor(vUv, c);
  // A green or blue screen also tints the edges of the subject: take that tint out again.
  if (uMode == 1 && distance(chroma(c), chroma(uKey)) < uThreshold + 0.25) {
    if (uKey.g > uKey.r && uKey.g > uKey.b) c.g = min(c.g, max(c.r, c.b) + 0.05);
    else if (uKey.b > uKey.r && uKey.b > uKey.g) c.b = min(c.b, max(c.r, c.g) + 0.05);
  }
  vec3 back = uColor;
  if (uBehind == 0) {
    // Mostly the pixels that are not the subject, so it leaves no halo in the blur.
    vec3 sum = vec3(0.0);
    float total = 0.0;
    for (int i = -2; i <= 2; i++) {
      for (int j = -2; j <= 2; j++) {
        vec2 uv = clamp(vUv + vec2(float(i), float(j)) * uStep, 0.0, 1.0);
        vec3 near = texture2D(uSmall, vec2(uv.x, 1.0 - uv.y)).rgb;
        float weight = 1.0 - keepFor(uv, near) * 0.96;
        sum += near * weight;
        total += weight;
      }
    }
    back = sum / total;
  } else if (uBehind == 2) {
    back = texture2D(uBack, (vec2(vUv.x, 1.0 - vUv.y) - 0.5) * uCover + 0.5).rgb;
  }
  gl_FragColor = vec4(mix(back, c, keep), 1.0);
}
"""

/** The screen colour seen in the frame of [clip] that is under [atMs] of the clip. Blocking. */
fun findScreenColor(context: Context, clip: Clip, atMs: Long): Int? {
    val picture = (if (clip.image) Media.loadBitmap(context, clip.uri, 320) else Media.frame(context, clip.uri, atMs, 320)) ?: return null
    val pixels = IntArray(picture.width * picture.height)
    picture.getPixels(pixels, 0, picture.width, 0, 0, picture.width, picture.height)
    return screenColorOf(pixels, picture.width, picture.height)
}

private fun rgb(color: Int) = floatArrayOf((color shr 16 and 255) / 255f, (color shr 8 and 255) / 255f, (color and 255) / 255f)

/** Cuts the subject out of one clip's picture. */
@OptIn(UnstableApi::class)
class CutoutEffect(private val clip: Clip) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = CutoutProgram(context, useHdr, clip)
}

@OptIn(UnstableApi::class)
private class CutoutProgram(private val context: Context, useHdr: Boolean, private val clip: Clip) : BaseGlShaderProgram(useHdr, 1) {
    private val program = load(VERTEX, CUT_FRAGMENT)
    private val copy = load(FLIPPED_VERTEX, COPY_FRAGMENT)
    private val person = if (clip.cutout == Cutout.PERSON) finder(stream = true) else null

    private var width = 1
    private var height = 1
    private var lookW = 32
    private var lookH = 32
    private var smallTexture = 0
    private var smallFbo = 0
    private var maskTexture = 0
    private var backTexture = 0
    private var cover = floatArrayOf(1f, 1f)
    private var picture: Bitmap? = null
    private var pixels: ByteBuffer? = null

    private fun load(vertex: String, fragment: String): GlProgram = try {
        GlProgram(vertex, fragment).apply {
            setBufferAttribute("aFramePosition", GlUtil.getNormalizedCoordinateBounds(), GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE)
        }
    } catch (e: GlUtil.GlException) {
        throw VideoFrameProcessingException(e)
    }

    private fun texture(w: Int, h: Int, data: ByteBuffer?): Int {
        val id = GlUtil.createTexture(w, h, false)
        if (data != null) {
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, id)
            GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, w, h, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, data)
        }
        return id
    }

    private fun forget() {
        if (smallFbo != 0) GlUtil.deleteFbo(smallFbo)
        for (id in intArrayOf(smallTexture, maskTexture, backTexture)) if (id != 0) GlUtil.deleteTexture(id)
        smallFbo = 0
        smallTexture = 0
        maskTexture = 0
        backTexture = 0
    }

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        width = inputWidth
        height = inputHeight
        try {
            forget()
            val size = lookSize(width, height)
            lookW = size.first
            lookH = size.second
            smallTexture = GlUtil.createTexture(lookW, lookH, false)
            smallFbo = GlUtil.createFboForTexture(smallTexture)
            maskTexture = texture(lookW, lookH, null)
            picture = Bitmap.createBitmap(lookW, lookH, Bitmap.Config.ARGB_8888)
            pixels = ByteBuffer.allocateDirect(lookW * lookH * 4).order(ByteOrder.nativeOrder())
            val back = if (clip.behind == Behind.PICTURE) Media.loadBitmap(context, clip.backUri, min(1920, max(width, height))) else null
            backTexture = if (back != null) {
                val frame = width.toFloat() / height
                val own = back.width.toFloat() / back.height
                cover = floatArrayOf(min(1f, frame / own), min(1f, own / frame))
                GlUtil.createTexture(back)
            } else {
                GlUtil.createTexture(1, 1, false)
            }
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }
        return Size(width, height)
    }

    /** Makes the small copy of the frame and, when a person is wanted, puts what was found into the mask texture. */
    private fun look(inputTexId: Int) {
        val output = IntArray(1)
        GLES20.glGetIntegerv(GLES20.GL_FRAMEBUFFER_BINDING, output, 0)

        GlUtil.focusFramebufferUsingCurrentContext(smallFbo, lookW, lookH)
        copy.use()
        copy.setSamplerTexIdUniform("uTex", inputTexId, 0)
        copy.bindAttributesAndUniforms()
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
        val finder = person
        val small = picture
        val data = pixels
        if (finder == null || small == null || data == null) {
            GlUtil.focusFramebufferUsingCurrentContext(output[0], width, height)
            return
        }
        data.rewind()
        GLES20.glReadPixels(0, 0, lookW, lookH, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, data)
        GlUtil.checkGlError()
        data.rewind()
        small.copyPixelsFromBuffer(data)

        val found = finder.look(small)
        data.rewind()
        for (value in found) data.put(value).put(value).put(value).put(-1)
        data.rewind()
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, maskTexture)
        GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, lookW, lookH, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, data)
        GlUtil.focusFramebufferUsingCurrentContext(output[0], width, height)
    }

    override fun drawFrame(inputTexId: Int, presentationTimeUs: Long) {
        try {
            look(inputTexId)
            program.use()
            program.setSamplerTexIdUniform("uTex", inputTexId, 0)
            program.setSamplerTexIdUniform("uMask", maskTexture, 1)
            program.setSamplerTexIdUniform("uBack", backTexture, 2)
            program.setSamplerTexIdUniform("uSmall", smallTexture, 3)
            program.setIntUniform("uMode", if (clip.cutout == Cutout.PERSON) 0 else 1)
            program.setIntUniform("uBehind", clip.behind.ordinal)
            program.setFloatsUniform("uColor", rgb(clip.backColor))
            program.setFloatsUniform("uKey", rgb(clip.keyColor))
            program.setFloatUniform("uThreshold", keyThreshold(clip.keyColor, clip.keyLevel))
            program.setFloatsUniform("uStep", floatArrayOf(2.5f / lookW, 2.5f / lookH))
            program.setFloatsUniform("uCover", cover)
            program.bindAttributesAndUniforms()
            GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
            GlUtil.checkGlError()
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e, presentationTimeUs)
        } catch (e: Exception) {
            throw VideoFrameProcessingException(e, presentationTimeUs)
        }
    }

    override fun release() {
        super.release()
        person?.close()
        try {
            forget()
            program.delete()
            copy.delete()
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }
    }
}
