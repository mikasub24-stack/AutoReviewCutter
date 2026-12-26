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

/** A small copy of each frame and, for it, how much of a person every point is. Lives on the GL thread. */
@OptIn(UnstableApi::class)
private class PersonLook {
    private val copy = quad(FLIPPED_VERTEX, COPY_FRAGMENT)
    private val segmenter = lazy { finder(stream = true) }
    var width = 32
        private set
    var height = 32
        private set
    var small = 0
        private set
    var mask = 0
        private set
    private var fbo = 0
    private var picture: Bitmap? = null
    private var pixels: ByteBuffer? = null

    fun configure(inputWidth: Int, inputHeight: Int) {
        forget()
        val size = lookSize(inputWidth, inputHeight)
        width = size.first
        height = size.second
        small = GlUtil.createTexture(width, height, false)
        fbo = GlUtil.createFboForTexture(small)
        mask = GlUtil.createTexture(width, height, false)
        picture = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        pixels = ByteBuffer.allocateDirect(width * height * 4).order(ByteOrder.nativeOrder())
    }

    /** Makes the small copy of the frame and, with [person], puts what was found into the mask texture. */
    fun update(inputTexId: Int, outputWidth: Int, outputHeight: Int, person: Boolean) {
        val output = IntArray(1)
        GLES20.glGetIntegerv(GLES20.GL_FRAMEBUFFER_BINDING, output, 0)

        GlUtil.focusFramebufferUsingCurrentContext(fbo, width, height)
        copy.use()
        copy.setSamplerTexIdUniform("uTex", inputTexId, 0)
        copy.bindAttributesAndUniforms()
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
        val small = picture
        val data = pixels
        if (!person || small == null || data == null) {
            GlUtil.focusFramebufferUsingCurrentContext(output[0], outputWidth, outputHeight)
            return
        }
        data.rewind()
        GLES20.glReadPixels(0, 0, width, height, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, data)
        GlUtil.checkGlError()
        data.rewind()
        small.copyPixelsFromBuffer(data)

        val found = segmenter.value.look(small)
        data.rewind()
        for (value in found) data.put(value).put(value).put(value).put(-1)
        data.rewind()
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, mask)
        GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, width, height, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, data)
        GlUtil.focusFramebufferUsingCurrentContext(output[0], outputWidth, outputHeight)
    }

    private fun forget() {
        if (fbo != 0) GlUtil.deleteFbo(fbo)
        for (id in intArrayOf(small, mask)) if (id != 0) GlUtil.deleteTexture(id)
        fbo = 0
        small = 0
        mask = 0
    }

    fun release() {
        forget()
        copy.delete()
        if (segmenter.isInitialized()) segmenter.value.close()
    }
}

@OptIn(UnstableApi::class)
private fun quad(vertex: String, fragment: String): GlProgram = try {
    GlProgram(vertex, fragment).apply {
        setBufferAttribute("aFramePosition", GlUtil.getNormalizedCoordinateBounds(), GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE)
    }
} catch (e: GlUtil.GlException) {
    throw VideoFrameProcessingException(e)
}

/** The effects of the effects track that follow the person in the picture. */
@OptIn(UnstableApi::class)
class BodyEffect(private val items: () -> List<FxItem>, private val startUs: Long) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = BodyProgram(useHdr, items, startUs)
}

@OptIn(UnstableApi::class)
private class BodyProgram(useHdr: Boolean, private val items: () -> List<FxItem>, private val startUs: Long) : BaseGlShaderProgram(useHdr, 1) {
    private val program = quad(VERTEX, BODY_FRAGMENT)
    private val person = PersonLook()
    private var width = 1
    private var height = 1

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        width = inputWidth
        height = inputHeight
        try {
            person.configure(width, height)
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }
        return Size(width, height)
    }

    override fun drawFrame(inputTexId: Int, presentationTimeUs: Long) {
        try {
            val ms = (startUs + localTime(presentationTimeUs, startUs).coerceAtLeast(0)) / 1000
            val item = items().running(ms, onBody = true).lastOrNull()
            // Looking for the person is the costly part, so it is only done while an effect needs it.
            if (item != null) person.update(inputTexId, width, height, person = true)
            program.use()
            program.setSamplerTexIdUniform("uTex", inputTexId, 0)
            program.setSamplerTexIdUniform("uMask", person.mask, 1)
            program.setSamplerTexIdUniform("uSmall", person.small, 2)
            program.setIntUniform("uKind", if (item == null) 0 else item.fx.ordinal - Fx.OUTLINE.ordinal + 1)
            program.setFloatUniform("uStrength", item?.strength ?: 0f)
            program.setFloatUniform("uTime", if (item == null) 0f else (ms - item.startMs) / 1000f * item.speed)
            program.setFloatUniform("uAspect", width.toFloat() / height)
            program.setFloatsUniform("uStep", floatArrayOf(1f / person.width, 1f / person.height))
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
        try {
            person.release()
            program.delete()
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }
    }
}

private const val BODY_FRAGMENT = """
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex;
uniform sampler2D uMask;
uniform sampler2D uSmall;
uniform int uKind;
uniform float uStrength;
uniform float uTime;
uniform float uAspect;
uniform vec2 uStep;
varying vec2 vUv;

vec3 tex(vec2 uv) { return texture2D(uTex, clamp(uv, 0.0, 1.0)).rgb; }

// The mask and the small copy keep the top row first. Nothing is found outside the picture.
float person(vec2 uv) {
  if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return 0.0;
  return clamp((texture2D(uMask, vec2(uv.x, 1.0 - uv.y)).r - 0.3) / 0.4, 0.0, 1.0);
}

// How much of a person there is within [r] of the frame's width around a point.
float near(vec2 uv, float r) {
  float most = 0.0;
  for (int i = 0; i < 16; i++) {
    float a = float(i) * 0.3926991;
    vec2 d = vec2(cos(a), sin(a) * uAspect) * r;
    most = max(most, max(person(uv + d), person(uv + d * 0.55)));
  }
  return most;
}

float around(vec2 uv, float r) {
  float sum = 0.0;
  for (int i = 0; i < 16; i++) {
    float a = float(i) * 0.3926991;
    vec2 d = vec2(cos(a), sin(a) * uAspect) * r;
    sum += person(uv + d) + person(uv + d * 0.6) + person(uv + d * 0.3);
  }
  return sum / 48.0;
}

void main() {
  vec3 c = tex(vUv);
  if (uKind == 0) { gl_FragColor = vec4(c, 1.0); return; }
  float s = uStrength;
  float keep = person(vUv);
  if (uKind == 1) {
    float ring = clamp(near(vUv, 0.006 + 0.022 * s) - keep, 0.0, 1.0);
    c = mix(c, vec3(1.0), ring);
  } else if (uKind == 2) {
    vec3 hue = 0.5 + 0.5 * cos(6.2831853 * (uTime * 0.6 + vUv.y + vec3(0.0, 0.33, 0.67)));
    float line = clamp(near(vUv, 0.008 + 0.01 * s) - keep, 0.0, 1.0);
    float glow = clamp(around(vUv, 0.03 + 0.05 * s) * 2.0 - keep * 2.0, 0.0, 1.0);
    c = mix(c, hue, line);
    c += hue * glow * s;
  } else if (uKind == 3) {
    float glow = clamp(around(vUv, 0.05 + 0.1 * s) * 2.2, 0.0, 1.0) * (1.0 - keep);
    float pulse = 0.8 + 0.2 * sin(uTime * 4.0);
    c += vec3(1.0, 0.72, 0.25) * glow * s * 1.3 * pulse;
  } else if (uKind == 4) {
    // A copy to each side; the person stays in front of them.
    float away = 0.18 + 0.2 * s;
    float left = person(vUv + vec2(away, 0.0));
    float right = person(vUv - vec2(away, 0.0));
    c = mix(c, tex(vUv + vec2(away, 0.0)), left * (1.0 - keep));
    c = mix(c, tex(vUv - vec2(away, 0.0)), right * (1.0 - keep));
  } else if (uKind == 5) {
    float way = sin(uTime * 2.2);
    for (int k = 3; k >= 1; k--) {
      vec2 off = vec2(float(k) * 0.06 * s * way, 0.0);
      float m = person(vUv + off);
      vec3 ghost = mix(tex(vUv + off), vec3(0.5, 0.7, 1.0), 0.35);
      c = mix(c, ghost, m * (0.62 - 0.14 * float(k)) * (1.0 - keep));
    }
  } else if (uKind == 6) {
    float grey = dot(c, vec3(0.299, 0.587, 0.114));
    c = mix(c, vec3(grey), s * (1.0 - keep));
  } else if (uKind == 7) {
    c *= 1.0 - 0.8 * s * (1.0 - keep);
  } else if (uKind == 8) {
    // Mostly the points that are not the person, so no halo of them is left in the blur.
    vec3 sum = vec3(0.0);
    float total = 0.0;
    float reach = 1.0 + 3.0 * s;
    for (int i = -2; i <= 2; i++) {
      for (int j = -2; j <= 2; j++) {
        vec2 uv = clamp(vUv + vec2(float(i), float(j)) * uStep * reach, 0.0, 1.0);
        float weight = 1.0 - person(uv) * 0.96;
        sum += texture2D(uSmall, vec2(uv.x, 1.0 - uv.y)).rgb * weight;
        total += weight;
      }
    }
    c = mix(sum / total, c, keep);
  }
  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""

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
