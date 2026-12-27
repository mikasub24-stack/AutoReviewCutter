package app.atcut.editor

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.ln
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/* Plain signal work for the on-device voices: sample rates, silence, the speaker features, WAV files. */
object VoiceAudio {
    /** [wav] at [from] samples a second, rewritten at [to] (windowed sinc, so high sounds do not fold back). */
    fun resample(wav: FloatArray, from: Int, to: Int): FloatArray {
        if (from == to || wav.isEmpty()) return wav.copyOf()
        val size = (wav.size.toLong() * to / from).toInt()
        val cutoff = min(1.0, to.toDouble() / from) * 0.97
        val half = 24 / cutoff
        val out = FloatArray(size)
        val step = from.toDouble() / to
        for (i in 0 until size) {
            val at = i * step
            var sum = 0.0
            var j = max(0, kotlin.math.ceil(at - half).toInt())
            val last = min(wav.size - 1, kotlin.math.floor(at + half).toInt())
            while (j <= last) {
                val x = at - j
                val s = if (x == 0.0) 1.0 else sin(PI * x * cutoff) / (PI * x * cutoff)
                val w = 0.42 + 0.5 * cos(PI * x / half) + 0.08 * cos(2 * PI * x / half)
                sum += wav[j] * s * cutoff * w
                j++
            }
            out[i] = sum.toFloat()
        }
        return out
    }

    /** The part of a recording between the first and last moment louder than [topDb] below its loudest. */
    fun trimSilence(wav: FloatArray, topDb: Float = 30f): FloatArray {
        val frame = 2048
        val hop = 512
        if (wav.size <= frame) return wav
        val levels = DoubleArray((wav.size - frame) / hop + 1) { f ->
            var sum = 0.0
            for (i in f * hop until f * hop + frame) sum += wav[i].toDouble() * wav[i]
            sqrt(sum / frame)
        }
        val floor = (levels.maxOrNull() ?: 0.0) * 10.0.pow(-topDb / 20.0)
        val first = levels.indexOfFirst { it > floor }
        if (first < 0) return wav
        val last = levels.indexOfLast { it > floor }
        return wav.copyOfRange(first * hop, min(wav.size, last * hop + frame))
    }

    /** How many samples at the start and at the end stay under -45 dB (10 ms windows). */
    fun edgeSilence(wav: FloatArray, rate: Int): Pair<Int, Int> {
        val window = max(1, rate / 100)
        val threshold = 10.0.pow(-45.0 / 20).toFloat()
        fun loud(from: Int): Boolean {
            var sum = 0f
            val end = min(wav.size, from + window)
            for (i in from until end) sum += abs(wav[i])
            return sum / max(1, end - from) > threshold
        }
        var lead = 0
        while (lead < wav.size && !loud(lead)) lead += window
        if (lead >= wav.size) return wav.size to 0
        var tail = 0
        while (wav.size - tail - window > 0 && !loud(wav.size - tail - window)) tail += window
        return lead to tail
    }

    /** Cuts the silent ends down to 40 ms and fades them, so pieces join without clicks. */
    fun trimAndFade(wav: FloatArray, rate: Int): FloatArray {
        if (wav.isEmpty()) return wav
        val (lead, tail) = edgeSilence(wav, rate)
        val keep = rate * 4 / 100
        val a = max(0, lead - keep).coerceAtMost(wav.size)
        val b = (wav.size - max(0, tail - keep)).coerceAtLeast(a)
        val out = wav.copyOfRange(a, b)
        val n = min(rate * 15 / 1000, out.size / 2)
        for (i in 0 until n) {
            val ramp = (0.5 - 0.5 * cos(PI * i / max(1, n - 1))).toFloat()
            out[i] *= ramp
            out[out.size - 1 - i] *= ramp
        }
        return out
    }

    /** The pieces one after another, each pause counted together with the silence already at the edges. */
    fun join(pieces: List<FloatArray>, pausesBefore: List<Float>, rate: Int): FloatArray {
        val gaps = IntArray(pieces.size) { i ->
            if (i == 0) 0 else max(0, (pausesBefore[i] * rate).toInt() - edgeSilence(pieces[i - 1], rate).second - edgeSilence(pieces[i], rate).first)
        }
        val out = FloatArray(pieces.indices.sumOf { gaps[it] + pieces[it].size })
        var at = 0
        for (i in pieces.indices) {
            at += gaps[i]
            pieces[i].copyInto(out, at)
            at += pieces[i].size
        }
        return out
    }

    /** A 16-bit mono WAV file. */
    fun wav(samples: FloatArray, rate: Int): ByteArray {
        val data = ByteBuffer.allocate(44 + samples.size * 2).order(ByteOrder.LITTLE_ENDIAN)
        data.put("RIFF".toByteArray()).putInt(36 + samples.size * 2).put("WAVEfmt ".toByteArray()).putInt(16)
        data.putShort(1).putShort(1).putInt(rate).putInt(rate * 2).putShort(2).putShort(16)
        data.put("data".toByteArray()).putInt(samples.size * 2)
        for (s in samples) data.putShort((s.coerceIn(-1f, 1f) * 32767f).toInt().toShort())
        return data.array()
    }

    // ----- speaker features, as Kaldi computes them (the voice model was trained on those)

    private const val FRAME = 400
    private const val HOP = 160
    private const val FFT = 512
    const val MELS = 80

    private fun mel(hz: Double) = 1127.0 * ln(1.0 + hz / 700.0)

    private val banks: Array<Pair<Int, FloatArray>> by lazy {
        val low = mel(20.0)
        val high = mel(8000.0)
        val step = (high - low) / (MELS + 1)
        Array(MELS) { m ->
            val left = low + m * step
            val centre = left + step
            val right = centre + step
            var first = -1
            val weights = ArrayList<Float>()
            for (i in 0 until FFT / 2) {
                val at = mel(i * 16000.0 / FFT)
                if (at > left && at < right) {
                    if (first < 0) first = i
                    weights += (if (at <= centre) (at - left) / (centre - left) else (right - at) / (right - centre)).toFloat()
                }
            }
            max(0, first) to weights.toFloatArray()
        }
    }

    private val window: FloatArray by lazy { FloatArray(FRAME) { (0.5 - 0.5 * cos(2 * PI * it / (FRAME - 1))).pow(0.85).toFloat() } }

    /** Log mel energies of 16 kHz sound, frame by frame, each band with its mean taken out. */
    fun fbank(wav: FloatArray): Array<FloatArray> {
        if (wav.size < FRAME) return emptyArray()
        val frames = (wav.size - FRAME) / HOP + 1
        val re = DoubleArray(FFT)
        val im = DoubleArray(FFT)
        val x = DoubleArray(FRAME)
        val out = Array(frames) { f ->
            var mean = 0.0
            for (i in 0 until FRAME) {
                x[i] = wav[f * HOP + i].toDouble()
                mean += x[i]
            }
            mean /= FRAME
            for (i in 0 until FRAME) x[i] -= mean
            for (i in FRAME - 1 downTo 1) x[i] -= 0.97 * x[i - 1]
            x[0] -= 0.97 * x[0]
            for (i in 0 until FFT) {
                re[i] = if (i < FRAME) x[i] * window[i] else 0.0
                im[i] = 0.0
            }
            fft(re, im)
            FloatArray(MELS) { m ->
                val (first, weights) = banks[m]
                var energy = 0.0
                for (k in weights.indices) energy += weights[k] * (re[first + k] * re[first + k] + im[first + k] * im[first + k])
                ln(max(energy, 1.1920928955078125e-7)).toFloat()
            }
        }
        for (m in 0 until MELS) {
            var mean = 0.0
            for (f in out) mean += f[m]
            mean /= frames
            for (f in out) f[m] = (f[m] - mean).toFloat()
        }
        return out
    }

    private fun fft(re: DoubleArray, im: DoubleArray) {
        val n = re.size
        var j = 0
        for (i in 1 until n) {
            var bit = n shr 1
            while (j and bit != 0) {
                j = j xor bit
                bit = bit shr 1
            }
            j = j or bit
            if (i < j) {
                re[i] = re[j].also { re[j] = re[i] }
                im[i] = im[j].also { im[j] = im[i] }
            }
        }
        var len = 2
        while (len <= n) {
            val angle = -2 * PI / len
            val wr = cos(angle)
            val wi = sin(angle)
            for (start in 0 until n step len) {
                var cr = 1.0
                var ci = 0.0
                for (k in 0 until len / 2) {
                    val a = start + k
                    val b = a + len / 2
                    val tr = re[b] * cr - im[b] * ci
                    val ti = re[b] * ci + im[b] * cr
                    re[b] = re[a] - tr
                    im[b] = im[a] - ti
                    re[a] += tr
                    im[a] += ti
                    val next = cr * wr - ci * wi
                    ci = cr * wi + ci * wr
                    cr = next
                }
            }
            len *= 2
        }
    }
}
