package app.atcut.editor

import android.content.Context
import android.opengl.GLES20
import androidx.annotation.OptIn
import androidx.media3.common.VideoFrameProcessingException
import androidx.media3.common.util.GlProgram
import androidx.media3.common.util.GlUtil
import androidx.media3.common.util.Size
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.BaseGlShaderProgram
import androidx.media3.effect.GlEffect
import androidx.media3.effect.GlShaderProgram
import kotlin.math.min

/* The GPU part: one program for every visual effect (a single pass per frame), and one for the background behind a fitted video. */

private const val VERTEX = """
attribute vec4 aFramePosition;
varying vec2 vUv;
void main() {
  gl_Position = aFramePosition;
  vUv = aFramePosition.xy * 0.5 + 0.5;
}
"""

private const val HEADER = """
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform sampler2D uTex;
varying vec2 vUv;
"""

internal const val FX_FRAGMENT = HEADER + """
uniform int uFx;
uniform int uTrans;
uniform float uStrength;
uniform float uTime;
uniform float uProgress;
uniform float uSharpen;
uniform float uVignette;
uniform float uGrain;
uniform vec2 uSize;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 tex(vec2 uv) { return texture2D(uTex, clamp(uv, 0.0, 1.0)).rgb; }
vec3 blur(vec2 uv, float radius) {
  vec2 r = radius / uSize;
  vec3 c = tex(uv) * 2.0;
  for (int i = 0; i < 8; i++) {
    float a = float(i) * 0.785398;
    vec2 d = vec2(cos(a), sin(a));
    c += tex(uv + d * r) + tex(uv + d.yx * r * 0.55);
  }
  return c / 18.0;
}
float heart(vec2 p) {
  p.y -= 0.25 * sqrt(abs(p.x));
  return 1.0 - smoothstep(0.22, 0.27, length(p));
}
float drops(vec2 uv, float cells, float speed, float radius, float seed) {
  float aspect = uSize.x / uSize.y;
  vec2 g = vec2(uv.x * aspect, uv.y + uTime * speed) * cells;
  vec2 id = floor(g);
  vec2 f = fract(g) - 0.5;
  float h = hash(id + seed);
  vec2 off = vec2(sin(uTime * 1.5 + h * 6.28) * 0.25, (hash(id + seed + 7.0) - 0.5) * 0.5);
  return (1.0 - smoothstep(radius * 0.4, radius, length(f - off))) * step(0.55, h);
}

void main() {
  vec2 uv = vUv;
  float s = uStrength;
  float aspect = uSize.x / uSize.y;
  float left = 1.0 - uProgress;
  float unit = uSize.x / 540.0;

  if (uTrans == 2) {
    float row = floor(uv.y * 24.0);
    uv.x += (hash(vec2(row, floor(uTime * 24.0))) - 0.5) * 0.35 * left;
  }
  if (uTrans == 3 && uProgress < 1.0) {
    vec2 block = vec2(max(1.0, 70.0 * left * unit)) / uSize;
    uv = (floor(uv / block) + 0.5) * block;
  }

  if (uFx == 3) {
    float t = floor(uTime * 10.0);
    float row = floor(uv.y * 18.0);
    if (hash(vec2(row, t)) > 1.0 - 0.35 * s) uv.x += (hash(vec2(t, row)) - 0.5) * 0.2 * s;
  } else if (uFx == 5) {
    uv.x += (hash(vec2(floor(uv.y * 240.0), floor(uTime * 30.0))) - 0.5) * 0.006 * s;
    uv.x += sin(uv.y * 8.0 + uTime * 3.0) * 0.003 * s;
  } else if (uFx == 9) {
    if (uv.x > 0.5) uv.x = 1.0 - uv.x;
  } else if (uFx == 10) {
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
    float a = atan(p.y, p.x) + uTime * 0.3 * s;
    float seg = 6.28318 / 6.0;
    a = abs(mod(a, seg) - seg * 0.5);
    uv = vec2(cos(a), sin(a)) * length(p) / vec2(aspect, 1.0) + 0.5;
  } else if (uFx == 11) {
    uv.y = uv.y < 0.5 ? uv.y + 0.25 : uv.y - 0.25;
  } else if (uFx == 12) {
    uv.y = fract(uv.y * 3.0) / 3.0 + 0.3333;
  } else if (uFx == 13) {
    uv = fract(uv * 2.0);
  } else if (uFx == 14) {
    uv = fract(uv * 3.0);
  } else if (uFx == 15) {
    vec2 block = vec2(mix(4.0, 36.0, s) * unit) / uSize;
    uv = (floor(uv / block) + 0.5) * block;
  } else if (uFx == 16) {
    vec2 d = uv - 0.5;
    float r = dot(d, d);
    uv = 0.5 + d * (1.0 + 1.4 * s * r) / (1.0 + 0.45 * s);
  } else if (uFx == 17) {
    uv.x += sin(uv.y * 28.0 + uTime * 6.0) * 0.02 * s;
  } else if (uFx == 32) {
    uv += vec2(sin(uTime * 41.0), cos(uTime * 37.0)) * 0.012 * s;
  }

  vec3 c = tex(uv);

  if (uFx == 1) {
    c = blur(uv, 22.0 * s * unit);
  } else if (uFx == 2) {
    vec3 b = blur(uv, 14.0 * unit);
    c = 1.0 - (1.0 - c) * (1.0 - b * b * 0.9 * s);
  } else if (uFx == 3 || uFx == 4 || uFx == 32) {
    float d = 0.016 * s * (uFx == 3 ? step(0.6, hash(vec2(floor(uTime * 8.0), 2.0))) + 0.25 : 1.0);
    c.r = tex(uv + vec2(d, 0.0)).r;
    c.b = tex(uv - vec2(d, 0.0)).b;
  } else if (uFx == 5) {
    c.r = tex(uv + vec2(0.006 * s, 0.0)).r;
    c.b = tex(uv - vec2(0.006 * s, 0.0)).b;
    c *= 1.0 - 0.18 * s * step(0.5, fract(vUv.y * uSize.y * 0.25));
    c += (hash(vUv * uSize + uTime) - 0.5) * 0.18 * s;
    c = mix(c, vec3(luma(c)), 0.2 * s);
  } else if (uFx == 6) {
    float l = luma(c);
    c = mix(c, vec3(l * 1.12, l * 0.98, l * 0.76), 0.85 * s);
    float x = hash(vec2(floor(uTime * 14.0), 1.0));
    c += step(abs(vUv.x - x), 1.2 / uSize.x) * 0.5 * s;
    c *= 1.0 - 0.14 * s * hash(vec2(floor(uTime * 18.0), 3.0));
    c += (hash(vUv * uSize * 0.5 + floor(uTime * 24.0)) - 0.5) * 0.22 * s;
    c *= 1.0 - s * 0.7 * smoothstep(0.35, 0.8, length(vUv - 0.5));
  } else if (uFx == 7) {
    float p = fract(uTime * 1.3);
    vec2 g = (uv - 0.5) / (1.0 + 0.5 * p * s) + 0.5;
    c = mix(c, tex(g), 0.45 * (1.0 - p));
  } else if (uFx == 8) {
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 10; i++) sum += tex(mix(uv, vec2(0.5), float(i) * 0.014 * s));
    c = sum / 10.0;
  } else if (uFx == 18 || uFx == 19) {
    vec2 px = vec2(1.5 * unit) / uSize;
    float gx = luma(tex(uv + vec2(px.x, 0.0))) - luma(tex(uv - vec2(px.x, 0.0)));
    float gy = luma(tex(uv + vec2(0.0, px.y))) - luma(tex(uv - vec2(0.0, px.y)));
    float edge = clamp(length(vec2(gx, gy)) * 4.0, 0.0, 1.0);
    if (uFx == 18) c = mix(c, vec3(1.0 - edge), s);
    else c = mix(c, floor(blur(uv, 3.0 * unit) * 5.0 + 0.5) / 5.0 * (1.0 - edge * 0.9), s);
  } else if (uFx == 20) {
    c = mix(c, 1.0 - c, s);
  } else if (uFx == 21) {
    c = mix(c, mix(vec3(0.16, 0.05, 0.42), vec3(1.0, 0.82, 0.35), luma(c)), s);
  } else if (uFx == 22) {
    c += step(0.55, fract(uTime * 5.0)) * 0.55 * s;
  } else if (uFx == 23) {
    vec2 a = vec2(0.15 + 0.25 * sin(uTime * 0.9), 0.8 + 0.1 * cos(uTime * 1.3));
    vec2 b = vec2(0.95, 0.25 + 0.3 * sin(uTime * 0.7));
    vec3 light = vec3(1.0, 0.45, 0.15) * (1.0 - smoothstep(0.0, 0.7, length(vUv - a)));
    light += vec3(1.0, 0.2, 0.45) * (1.0 - smoothstep(0.0, 0.6, length(vUv - b)));
    c = 1.0 - (1.0 - c) * (1.0 - clamp(light * s, 0.0, 1.0));
  } else if (uFx == 24) {
    float b = drops(vUv, 5.0, -0.05, 0.4, 1.0) * 0.35 + drops(vUv, 8.0, -0.03, 0.35, 9.0) * 0.25;
    c += b * s * vec3(1.0, 0.85, 0.6);
  } else if (uFx == 25) {
    float f = drops(vUv, 9.0, 0.12, 0.14, 2.0) + drops(vUv, 16.0, 0.08, 0.13, 5.0) + drops(vUv, 26.0, 0.05, 0.12, 8.0);
    c = mix(c, vec3(1.0), clamp(f * s * 1.4, 0.0, 1.0));
  } else if (uFx == 26) {
    vec2 g = vec2((vUv.x + vUv.y * 0.12) * 90.0, vUv.y * 4.0 + uTime * 9.0);
    float h = hash(vec2(floor(g.x), 3.0));
    float streak = step(0.72, hash(vec2(floor(g.x), floor(g.y + h * 7.0)))) * smoothstep(0.0, 0.5, fract(g.y + h * 7.0));
    c = mix(c, vec3(0.8, 0.86, 1.0), streak * 0.55 * s);
    c *= 1.0 - 0.12 * s;
  } else if (uFx == 27) {
    vec2 g = vec2(vUv.x * aspect, vUv.y) * 9.0;
    vec2 id = floor(g);
    vec2 f = fract(g) - 0.5;
    float h = hash(id);
    float blink = max(0.0, sin(uTime * 4.0 + h * 40.0));
    float star = max(0.0, 1.0 - (abs(f.x) * abs(f.y) * 260.0 + length(f) * 2.4));
    c += star * blink * step(0.68, h) * s * 2.0;
  } else if (uFx == 28) {
    vec2 g = vec2(vUv.x * aspect, vUv.y - uTime * 0.12) * 7.0;
    vec2 id = floor(g);
    vec2 f = fract(g) - 0.5;
    float h = hash(id + 4.0);
    f.x += sin(uTime * 2.0 + h * 6.28) * 0.15;
    float m = heart(f * 1.6) * step(0.7, h) * s;
    c = mix(c, vec3(1.0, 0.25, 0.45), m);
  } else if (uFx == 29) {
    float bar = 0.13 * s;
    if (vUv.y < bar || vUv.y > 1.0 - bar) c = vec3(0.0);
  } else if (uFx == 30) {
    float w = 0.05 * s + 0.01;
    if (vUv.x < w || vUv.x > 1.0 - w || vUv.y < w * aspect || vUv.y > 1.0 - w * aspect) c = vec3(1.0);
  } else if (uFx == 31) {
    vec2 p = vec2(0.5 + 0.18 * sin(uTime * 1.1), 0.55 + 0.12 * cos(uTime * 0.8));
    float d = length((vUv - p) * vec2(aspect, 1.0));
    c *= 1.0 - 0.82 * s * smoothstep(0.18, 0.45, d);
  }

  if (uTrans == 1 && uProgress < 1.0) c = blur(uv, 48.0 * left * unit);
  if (uTrans == 2 && uProgress < 1.0) c.r = tex(uv + vec2(0.05 * left, 0.0)).r;
  if (uSharpen > 0.0) c += (c - blur(uv, 2.0 * unit)) * uSharpen * 2.0;
  if (uVignette > 0.0) c *= 1.0 - uVignette * smoothstep(0.3, 0.8, length(vUv - 0.5));
  if (uGrain > 0.0) c += (hash(vUv * uSize + fract(uTime) * 91.0) - 0.5) * uGrain * 0.3;
  if (uTrans == 4 && uProgress < 1.0) {
    float d = length((vUv - 0.5) * vec2(aspect, 1.0));
    c *= 1.0 - smoothstep(-0.01, 0.01, d - uProgress * length(vec2(aspect, 1.0)) * 0.52);
  }
  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""

internal const val CANVAS_FRAGMENT = HEADER + """
uniform int uBack;
uniform vec2 uFit;
uniform vec2 uCover;
uniform vec2 uShift;
uniform float uTurn;
uniform float uAspect;
void main() {
  // Turned around the middle of the picture, in a space where a pixel is as wide as it is high.
  vec2 p = (vUv - 0.5 - uShift) * vec2(uAspect, 1.0);
  p = vec2(cos(uTurn) * p.x - sin(uTurn) * p.y, sin(uTurn) * p.x + cos(uTurn) * p.y);
  vec2 f = p / vec2(uAspect, 1.0) / uFit + 0.5;
  if (f.x >= 0.0 && f.x <= 1.0 && f.y >= 0.0 && f.y <= 1.0) {
    gl_FragColor = texture2D(uTex, f);
  } else if (uBack == 1) {
    gl_FragColor = vec4(1.0);
  } else if (uBack == 0) {
    gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0);
  } else {
    vec2 b = (vUv - 0.5) * uCover + 0.5;
    vec3 sum = texture2D(uTex, b).rgb;
    for (int i = 0; i < 12; i++) {
      float a = float(i) * 0.5236;
      vec2 d = vec2(cos(a), sin(a)) * uCover;
      sum += texture2D(uTex, clamp(b + d * 0.035, 0.0, 1.0)).rgb;
      sum += texture2D(uTex, clamp(b + d * 0.018, 0.0, 1.0)).rgb;
    }
    gl_FragColor = vec4(sum / 25.0 * 0.72, 1.0);
  }
}
"""

@OptIn(UnstableApi::class)
private abstract class QuadProgram(useHdr: Boolean, fragment: String) : BaseGlShaderProgram(useHdr, 1) {
    protected val program: GlProgram = try {
        GlProgram(VERTEX, fragment).apply {
            setBufferAttribute("aFramePosition", GlUtil.getNormalizedCoordinateBounds(), GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE)
        }
    } catch (e: GlUtil.GlException) {
        throw VideoFrameProcessingException(e)
    }

    abstract fun bind(presentationTimeUs: Long)

    override fun drawFrame(inputTexId: Int, presentationTimeUs: Long) {
        try {
            program.use()
            program.setSamplerTexIdUniform("uTex", inputTexId, 0)
            bind(presentationTimeUs)
            program.bindAttributesAndUniforms()
            GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
            GlUtil.checkGlError()
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e, presentationTimeUs)
        }
    }

    override fun release() {
        super.release()
        try {
            program.delete()
        } catch (e: GlUtil.GlException) {
            throw VideoFrameProcessingException(e)
        }
    }
}

internal const val RETOUCH_FRAGMENT = HEADER + """
uniform vec3 uBeauty;
uniform vec4 uEnhance;
uniform vec2 uStep;

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
vec3 tex(vec2 uv) { return texture2D(uTex, clamp(uv, 0.0, 1.0)).rgb; }
// The average of the neighbours that look like the middle: it smooths noise and pores and leaves edges alone.
vec3 alike(vec2 uv, vec3 mid, float radius, float picky) {
  vec3 sum = mid;
  float total = 1.0;
  for (int i = 0; i < 14; i++) {
    float a = float(i) * 2.39996;
    float r = radius * sqrt((float(i) + 0.5) / 14.0);
    vec3 s = tex(uv + vec2(cos(a), sin(a)) * r * uStep);
    vec3 d = s - mid;
    float w = exp(-dot(d, d) * picky);
    sum += s * w;
    total += w;
  }
  return sum / total;
}
vec3 around(vec2 uv, float radius) {
  vec3 sum = vec3(0.0);
  for (int i = 0; i < 8; i++) {
    float a = float(i) * 0.785398;
    sum += tex(uv + vec2(cos(a), sin(a)) * radius * uStep);
  }
  return sum / 8.0;
}
float skin(vec3 c) {
  float y = luma(c);
  float cb = (c.b - y) * 0.564;
  float cr = (c.r - y) * 0.713;
  return smoothstep(0.012, 0.045, cr) * (1.0 - smoothstep(0.16, 0.21, cr))
    * smoothstep(-0.22, -0.17, cb) * (1.0 - smoothstep(-0.012, 0.015, cb)) * smoothstep(0.12, 0.3, y);
}

void main() {
  vec3 plain = tex(vUv);
  vec3 c = plain;
  float face = skin(plain);
  if (uEnhance.x > 0.0) c = mix(c, alike(vUv, plain, 3.0, 110.0), uEnhance.x);
  if (uBeauty.x > 0.0 && face > 0.0) c = mix(c, alike(vUv, plain, 9.0, 45.0), uBeauty.x * face);
  if (uEnhance.y > 0.0) c += (plain - around(vUv, 1.5)) * uEnhance.y * 1.6;
  if (uEnhance.z > 0.0) c += (luma(plain) - luma(around(vUv, 16.0))) * uEnhance.z * 0.6;
  if (uEnhance.w > 0.0) {
    float most = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    c = mix(vec3(luma(c)), c, 1.0 + uEnhance.w * 0.9 * (1.0 - clamp(most, 0.0, 1.0)));
  }
  if (uBeauty.y > 0.0) c = mix(c, log(1.0 + 3.0 * clamp(c, 0.0, 1.0)) / log(4.0), uBeauty.y * (0.25 + 0.45 * face));
  c += vec3(0.08, -0.012, 0.012) * uBeauty.z * face;
  gl_FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""

/** Skin smoothing and picture enhancing of one clip, before its colours are changed. */
@OptIn(UnstableApi::class)
class RetouchEffect(private val clip: () -> Clip) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : QuadProgram(useHdr, RETOUCH_FRAGMENT) {
        private var width = 1
        private var height = 1

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            width = inputWidth
            height = inputHeight
            return Size(inputWidth, inputHeight)
        }

        override fun bind(presentationTimeUs: Long) {
            val c = clip()
            // Sizes are counted in the pixels of a picture 540 across, so that the preview and the export look alike.
            val unit = minOf(width, height) / 540f
            program.setFloatsUniform("uBeauty", floatArrayOf(c.beauty.smooth, c.beauty.white, c.beauty.rosy))
            program.setFloatsUniform("uEnhance", floatArrayOf(c.enhance.denoise, c.enhance.crisp, c.enhance.clarity, c.enhance.vivid))
            program.setFloatsUniform("uStep", floatArrayOf(unit / width, unit / height))
        }
    }
}

/** Visual effect, sharpen / vignette / grain and the shader transitions of one clip, all read as they are now. */
@OptIn(UnstableApi::class)
class FxEffect(private val clip: () -> Clip, private val startUs: Long) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : QuadProgram(useHdr, FX_FRAGMENT) {
        private var width = 1
        private var height = 1

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            width = inputWidth
            height = inputHeight
            return Size(inputWidth, inputHeight)
        }

        override fun bind(presentationTimeUs: Long) {
            val c = clip()
            val t = localTime(presentationTimeUs, startUs).coerceAtLeast(0)
            val trans = when (c.transition) {
                Transition.BLUR -> 1
                Transition.GLITCH -> 2
                Transition.PIXEL -> 3
                Transition.CIRCLE -> 4
                else -> 0
            }
            program.setIntUniform("uFx", c.fx.ordinal)
            program.setIntUniform("uTrans", trans)
            program.setFloatUniform("uStrength", c.fxStrength)
            program.setFloatUniform("uTime", t / 1_000_000f * c.fxSpeed)
            program.setFloatUniform("uProgress", (t / (c.transitionMs.coerceAtLeast(1) * 1000f)).coerceIn(0f, 1f))
            program.setFloatUniform("uSharpen", c.adjust.sharpen)
            program.setFloatUniform("uVignette", c.adjust.vignette)
            program.setFloatUniform("uGrain", c.adjust.grain)
            program.setFloatsUniform("uSize", floatArrayOf(width.toFloat(), height.toFloat()))
        }
    }
}

/** The [slot]th of the picture effects running at this moment of the video, over the whole frame. */
@OptIn(UnstableApi::class)
class TrackFxEffect(private val items: () -> List<FxItem>, private val startUs: Long, private val slot: Int) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : QuadProgram(useHdr, FX_FRAGMENT) {
        private var width = 1
        private var height = 1

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            width = inputWidth
            height = inputHeight
            return Size(inputWidth, inputHeight)
        }

        override fun bind(presentationTimeUs: Long) {
            val ms = (startUs + localTime(presentationTimeUs, startUs).coerceAtLeast(0)) / 1000
            val item = items().running(ms, onBody = false).getOrNull(slot)
            program.setIntUniform("uFx", item?.fx?.ordinal ?: 0)
            program.setIntUniform("uTrans", 0)
            program.setFloatUniform("uStrength", item?.strength ?: 0f)
            program.setFloatUniform("uTime", if (item == null) 0f else (ms - item.startMs) / 1000f * item.speed)
            program.setFloatUniform("uProgress", 1f)
            program.setFloatUniform("uSharpen", 0f)
            program.setFloatUniform("uVignette", 0f)
            program.setFloatUniform("uGrain", 0f)
            program.setFloatsUniform("uSize", floatArrayOf(width.toFloat(), height.toFloat()))
        }
    }
}

/**
 * Puts the picture into the output frame: fitted (or filling it), then zoomed and moved by hand, over black,
 * white or a blurred copy. The pan of a clip is a fraction of the frame, right and down positive.
 */
@OptIn(UnstableApi::class)
class CanvasEffect(
    private val width: Int,
    private val height: Int,
    private val clip: () -> Clip,
    private val canvas: () -> Canvas,
) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : QuadProgram(useHdr, CANVAS_FRAGMENT) {
        private var source = 1f

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            source = inputWidth.toFloat() / inputHeight
            return Size(width, height)
        }

        override fun bind(presentationTimeUs: Long) {
            val c = clip()
            val background = canvas()
            val target = width.toFloat() / height
            val wide = source > target
            val fit = if (wide) floatArrayOf(1f, target / source) else floatArrayOf(source / target, 1f)
            val cover = if (wide) floatArrayOf(target / source, 1f) else floatArrayOf(1f, source / target)
            var grow = c.zoom
            if (background == Canvas.FILL) grow /= min(fit[0], fit[1])
            fit[0] *= grow
            fit[1] *= grow
            program.setIntUniform("uBack", when (background) { Canvas.WHITE -> 1; Canvas.BLUR -> 2; else -> 0 })
            program.setFloatsUniform("uFit", fit)
            program.setFloatsUniform("uCover", cover)
            // Texture coordinates grow upwards.
            program.setFloatsUniform("uShift", floatArrayOf(c.panX, -c.panY))
            program.setFloatUniform("uTurn", Math.toRadians(c.tilt.toDouble()).toFloat())
            program.setFloatUniform("uAspect", target)
        }
    }
}

/** A clip coming in or leaving: the same sums as animSample in AnimMath.kt, numbered like ClipAnim. */
internal const val ANIM_FRAGMENT = HEADER + """
uniform int uKind;
uniform float uAway;
uniform float uLeaving;
uniform float uTime;
uniform float uAspect;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.547); }
vec3 pick(vec2 uv) { return texture2D(uTex, clamp(uv, 0.0, 1.0)).rgb; }

void main() {
  float a = uAway;
  if (uKind == 0 || a <= 0.0) { gl_FragColor = texture2D(uTex, vUv); return; }
  float e = a * a;
  float way = uLeaving > 0.5 ? 1.0 : -1.0;
  vec2 p = (vUv - 0.5) * vec2(uAspect, 1.0);
  vec2 move = vec2(0.0);
  vec2 zoom = vec2(1.0);
  float turn = 0.0;
  float dim = 1.0;
  float white = 0.0;
  float warm = 0.0;
  float blur = 0.0;
  float split = 0.0;
  bool gone = false;
  float tail = 1.0 - smoothstep(0.7, 1.0, a);
  float reach = sqrt(uAspect * uAspect + 1.0) / 2.0;
  if (uKind == 1) { dim = 1.0 - a; }
  if (uKind == 2) { zoom = vec2(uLeaving > 0.5 ? 1.0 + 1.5 * e : 1.0 - 0.8 * e); dim = tail; }
  if (uKind == 3) { zoom = vec2(uLeaving > 0.5 ? 1.0 - 0.8 * e : 1.0 + 1.2 * e); dim = tail; }
  if (uKind == 4) { move.x = -way * e; }
  if (uKind == 5) { move.x = way * e; }
  if (uKind == 6) { move.y = way * e; }
  if (uKind == 7) { move.y = -way * e; }
  if (uKind == 8) { turn = way * e * 6.2831855; zoom = vec2(1.0 - 0.7 * e); dim = tail; }
  if (uKind == 9) { move.x = way * e; turn = -way * e * 4.712389; dim = tail; }
  if (uKind == 10) { zoom = vec2(max(cos(a * 1.5707964), 0.001), 1.0 + 0.25 * a * (vUv.x - 0.5) * 2.0); dim = 1.0 - smoothstep(0.85, 1.0, a); }
  if (uKind == 11) { zoom = vec2(1.0 + 0.35 * e, max(1.0 - e, 0.001)); dim = tail; }
  if (uKind == 12) { move = vec2(0.07 * a * sin(uTime * 55.0), 0.05 * a * cos(uTime * 47.0)); zoom = vec2(1.0 + 0.12 * a); dim = tail; }
  if (uKind == 13) { move.y = a * (0.3 + 0.7 * abs(cos(a * 9.424778))); dim = tail; }
  if (uKind == 14) { turn = 0.8 * a * sin(a * 10.0); dim = tail; }
  if (uKind == 15) { gone = length(p) > (1.0 - a) * reach; }
  if (uKind == 16) { gone = abs(p.x) + abs(p.y) > (1.0 - a) * (uAspect + 1.0) / 2.0; }
  if (uKind == 17) { float angle = atan(p.x, p.y) / 6.2831855; if (angle < 0.0) angle += 1.0; gone = angle > 1.0 - a; }
  if (uKind == 18) { gone = vUv.x > 1.0 - a; }
  if (uKind == 19) { gone = abs(vUv.x - 0.5) > (1.0 - a) * 0.5; }
  if (uKind == 20) { gone = fract(vUv.y * 10.0) < a; }
  if (uKind == 21) { move.y = mod(floor(vUv.x * 8.0), 2.0) < 0.5 ? e : -e; }
  if (uKind == 22) { gone = hash(floor(vUv * vec2(uAspect * 90.0, 90.0))) < a; }
  if (uKind == 23) { blur = a; dim = tail; }
  if (uKind == 24) { white = e; }
  if (uKind == 25) { warm = a * max(0.0, 1.0 - abs(vUv.x + vUv.y * 0.4 - (a * 1.9 - 0.25)) * 2.2); white = smoothstep(0.6, 1.0, a); }
  if (uKind == 26) {
    zoom = vec2(max(1.0 - smoothstep(0.65, 1.0, a), 0.001), max(1.0 - smoothstep(0.0, 0.7, a), 0.004));
    white = smoothstep(0.3, 0.8, a) * 0.8;
    dim = 1.0 - smoothstep(0.92, 1.0, a);
  }
  if (uKind == 27) {
    float band = floor(vUv.y * 24.0);
    float tick = floor(uTime * 18.0);
    if (hash(vec2(band, tick + 3.0)) < a) move.x = (hash(vec2(band, tick)) - 0.5) * a * 0.5;
    split = a * 0.04;
    dim = tail;
  }
  if (uKind == 28) { split = a * 0.09; dim = 1.0 - e; }
  if (uKind == 29) {
    float twist = way * a * 7.0 * max(0.0, 1.0 - length(p) / (reach * 2.0));
    p = vec2(cos(twist) * p.x - sin(twist) * p.y, sin(twist) * p.x + cos(twist) * p.y);
    dim = 1.0 - e;
  }
  if (uKind == 30) { float cell = 0.002 + 0.1 * e; p = (floor(p / cell) + 0.5) * cell; dim = tail; }
  p -= move * vec2(uAspect, 1.0);
  if (turn != 0.0) {
    float pivot = uKind == 14 ? 0.5 : 0.0;
    float c = cos(-turn);
    float n = sin(-turn);
    float y = p.y - pivot;
    p = vec2(c * p.x - n * y, n * p.x + c * y + pivot);
  }
  p /= zoom;
  vec2 uv = p / vec2(uAspect, 1.0) + 0.5;
  if (gone || uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec3 c = pick(uv);
  if (blur > 0.0) {
    float spread = blur * 0.08;
    for (int i = 0; i < 12; i++) {
      float turnBy = float(i) * 0.5235988;
      vec2 d = vec2(cos(turnBy) / uAspect, sin(turnBy));
      c += pick(uv + d * spread) + pick(uv + d * spread * 0.5);
    }
    c /= 25.0;
  }
  if (split > 0.0) { c.r = pick(uv + vec2(split, 0.0)).r; c.b = pick(uv - vec2(split, 0.0)).b; }
  c += vec3(1.0, 0.745, 0.392) * warm;
  c = mix(c, vec3(1.0), white);
  gl_FragColor = vec4(c * dim, 1.0);
}
"""

@OptIn(UnstableApi::class)
class AnimEffect(private val clip: () -> Clip, private val startUs: Long) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : QuadProgram(useHdr, ANIM_FRAGMENT) {
        private var aspect = 1f

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            aspect = inputWidth.toFloat() / inputHeight
            return Size(inputWidth, inputHeight)
        }

        override fun bind(presentationTimeUs: Long) {
            val t = localTime(presentationTimeUs, startUs).coerceAtLeast(0)
            val state = clip().animAt(t / 1000)
            program.setIntUniform("uKind", state.anim.ordinal)
            program.setFloatUniform("uAway", state.away)
            program.setFloatUniform("uLeaving", if (state.leaving) 1f else 0f)
            program.setFloatUniform("uTime", t / 1_000_000f)
            program.setFloatUniform("uAspect", aspect)
        }
    }
}

internal const val BOX_FRAGMENT = HEADER + """
uniform vec4 uRect;
uniform int uMode;
uniform float uOn;
uniform vec2 uSize;
void main() {
  vec3 c = texture2D(uTex, vUv).rgb;
  vec2 d = abs(vUv - uRect.xy);
  if (uOn > 0.5 && d.x <= uRect.z && d.y <= uRect.w) {
    if (uMode == 2) {
      c = vec3(0.0);
    } else if (uMode == 1) {
      vec2 block = vec2(max(6.0, min(uSize.x, uSize.y) * 0.035)) / uSize;
      c = texture2D(uTex, clamp((floor(vUv / block) + 0.5) * block, 0.0, 1.0)).rgb;
    } else {
      float radius = max(min(uRect.w * 2.0 * uSize.y, uRect.z * 2.0 * uSize.x) * 0.35, 16.0);
      vec2 gap = vec2(radius / 4.0) / uSize;
      vec3 sum = vec3(0.0);
      for (int i = -4; i <= 4; i++) {
        for (int j = -4; j <= 4; j++) {
          sum += texture2D(uTex, clamp(vUv + vec2(float(i), float(j)) * gap, 0.0, 1.0)).rgb;
        }
      }
      c = sum / 81.0;
    }
  }
  gl_FragColor = vec4(c, 1.0);
}
"""

/** Hides a rectangle of the video (burnt-in subtitles, a logo) while the cover layer is on screen. */
@OptIn(UnstableApi::class)
class BoxEffect(private val box: () -> Layer, private val startUs: Long) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram = object : QuadProgram(useHdr, BOX_FRAGMENT) {
        private var width = 1
        private var height = 1

        override fun configure(inputWidth: Int, inputHeight: Int): Size {
            width = inputWidth
            height = inputHeight
            return Size(inputWidth, inputHeight)
        }

        override fun bind(presentationTimeUs: Long) {
            val ms = (localTime(presentationTimeUs, startUs) + startUs) / 1000
            val layer = box()
            val pose = layer.at(ms)
            program.setFloatsUniform("uRect", floatArrayOf(pose.x, 1f - pose.y, layer.w * pose.scale / 2, layer.h * pose.scale / 2))
            program.setIntUniform("uMode", when (layer.cover) { Cover.BLUR -> 0; Cover.MOSAIC -> 1; Cover.SOLID -> 2 })
            program.setFloatUniform("uOn", if (ms >= layer.startMs && ms < layer.endMs) 1f else 0f)
            program.setFloatsUniform("uSize", floatArrayOf(width.toFloat(), height.toFloat()))
        }
    }
}

/** Every picture program of the app (name, vertex, fragment), so a device test can compile each one on its own GPU. */
internal val SHADER_PROGRAMS: List<Triple<String, String, String>>
    get() = listOf(
        Triple("effects", VERTEX, FX_FRAGMENT), Triple("canvas", VERTEX, CANVAS_FRAGMENT), Triple("retouch", VERTEX, RETOUCH_FRAGMENT),
        Triple("animation", VERTEX, ANIM_FRAGMENT), Triple("box", VERTEX, BOX_FRAGMENT), PIP_PROGRAM, PIP_PLAIN_PROGRAM,
    )
