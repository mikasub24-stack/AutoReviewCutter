package app.atcut.editor

import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.tanh

/*
 * Voice effects and noise reduction, sample by sample in plain Kotlin, so that they can be
 * tested without a phone. Pitch is changed elsewhere; [VoiceFx.semitones] says by how much.
 */

/** A second-order filter (the usual audio cookbook). */
private class Biquad(private val b0: Float, private val b1: Float, private val b2: Float, private val a1: Float, private val a2: Float) {
    private var x1 = 0f
    private var x2 = 0f
    private var y1 = 0f
    private var y2 = 0f

    fun run(x: Float): Float {
        var y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        // A silent tail must not turn into numbers so small that they slow the processor down.
        if (abs(y) < 1e-15f) y = 0f
        x2 = x1
        x1 = x
        y2 = y1
        y1 = y
        return y
    }

    companion object {
        private fun make(b0: Double, b1: Double, b2: Double, a0: Double, a1: Double, a2: Double) =
            Biquad((b0 / a0).toFloat(), (b1 / a0).toFloat(), (b2 / a0).toFloat(), (a1 / a0).toFloat(), (a2 / a0).toFloat())

        fun low(rate: Int, hz: Double, q: Double = 0.707): Biquad {
            val w = 2 * PI * min(hz, rate * 0.45) / rate
            val alpha = sin(w) / (2 * q)
            val c = cos(w)
            return make((1 - c) / 2, 1 - c, (1 - c) / 2, 1 + alpha, -2 * c, 1 - alpha)
        }

        fun high(rate: Int, hz: Double, q: Double = 0.707): Biquad {
            val w = 2 * PI * min(hz, rate * 0.45) / rate
            val alpha = sin(w) / (2 * q)
            val c = cos(w)
            return make((1 + c) / 2, -(1 + c), (1 + c) / 2, 1 + alpha, -2 * c, 1 - alpha)
        }

        /** Raises everything below [hz] by [db]. */
        fun lowShelf(rate: Int, hz: Double, db: Double): Biquad {
            val a = 10.0.pow(db / 40)
            val w = 2 * PI * hz / rate
            val c = cos(w)
            val k = 2 * kotlin.math.sqrt(a) * sin(w) / 2 * kotlin.math.sqrt(2.0)
            return make(
                a * ((a + 1) - (a - 1) * c + k), 2 * a * ((a - 1) - (a + 1) * c), a * ((a + 1) - (a - 1) * c - k),
                (a + 1) + (a - 1) * c + k, -2 * ((a - 1) + (a + 1) * c), (a + 1) + (a - 1) * c - k,
            )
        }
    }
}

/** A delay line with feedback. */
private class Echo(length: Int, private val feedback: Float) {
    private val line = FloatArray(max(1, length))
    private var at = 0

    /** What went in [line] samples ago, with its own echoes. */
    fun run(x: Float): Float {
        val y = line[at]
        var store = x + y * feedback
        if (abs(store) < 1e-15f) store = 0f
        line[at] = store
        at = (at + 1) % line.size
        return y
    }
}

/** An all-pass stage of a reverb: smears the echoes without colouring them. */
private class Smear(length: Int, private val gain: Float = 0.5f) {
    private val line = FloatArray(max(1, length))
    private var at = 0

    fun run(x: Float): Float {
        val held = line[at]
        val y = held - gain * x
        var store = x + gain * held
        if (abs(store) < 1e-15f) store = 0f
        line[at] = store
        at = (at + 1) % line.size
        return y
    }
}

/** One channel of one effect. */
private class Chain(private val fx: VoiceFx, private val rate: Int) {
    private var n = 0L
    private fun samples(ms: Double) = (rate * ms / 1000).toInt()
    private fun wave(hz: Double) = sin(2 * PI * ((n * hz) % rate) / rate).toFloat()

    private val first: Biquad? = when (fx) {
        VoiceFx.TELEPHONE -> Biquad.high(rate, 500.0)
        VoiceFx.LOUDSPEAKER -> Biquad.high(rate, 600.0)
        VoiceFx.RADIO -> Biquad.high(rate, 220.0)
        VoiceFx.UNDERWATER -> Biquad.low(rate, 520.0, 1.2)
        VoiceFx.BASS -> Biquad.lowShelf(rate, 180.0, 9.0)
        VoiceFx.BRIGHT -> Biquad.high(rate, 140.0)
        else -> null
    }
    private val second: Biquad? = when (fx) {
        VoiceFx.TELEPHONE -> Biquad.low(rate, 2900.0)
        VoiceFx.LOUDSPEAKER -> Biquad.low(rate, 3800.0, 1.4)
        VoiceFx.RADIO -> Biquad.low(rate, 4800.0)
        VoiceFx.UNDERWATER -> Biquad.low(rate, 900.0)
        VoiceFx.BRIGHT -> Biquad.high(rate, 2500.0)
        else -> null
    }
    private val echo: Echo? = when (fx) {
        VoiceFx.ECHO -> Echo(samples(260.0), 0.42f)
        VoiceFx.LOUDSPEAKER -> Echo(samples(120.0), 0.25f)
        VoiceFx.ROBOT -> Echo(samples(9.0), 0.55f)
        else -> null
    }
    private val room: List<Echo> = if (fx == VoiceFx.HALL) listOf(29.7, 37.1, 41.1, 43.7).map { Echo(samples(it), 0.8f) } else emptyList()
    private val smear: List<Smear> = if (fx == VoiceFx.HALL) listOf(Smear(samples(5.0)), Smear(samples(1.7))) else emptyList()

    fun run(x: Float): Float {
        n++
        return when (fx) {
            VoiceFx.NONE, VoiceFx.CHIPMUNK, VoiceFx.DEEP -> x
            VoiceFx.ROBOT -> {
                val ring = x * wave(55.0)
                x * 0.25f + ring * 0.7f + echo!!.run(ring) * 0.55f
            }
            VoiceFx.ALIEN -> x * 0.35f + x * wave(190.0) * 0.85f
            VoiceFx.TREMBLE -> x * (0.6f + 0.4f * wave(7.0))
            VoiceFx.ECHO -> x * 0.85f + echo!!.run(x) * 0.55f
            VoiceFx.HALL -> {
                var wet = 0f
                for (c in room) wet += c.run(x)
                wet /= room.size
                for (s in smear) wet = s.run(wet)
                x * 0.75f + wet * 0.6f
            }
            VoiceFx.TELEPHONE -> tanh(second!!.run(first!!.run(x)) * 2.2f) * 0.7f
            VoiceFx.LOUDSPEAKER -> {
                val horn = tanh(second!!.run(first!!.run(x)) * 4f) * 0.6f
                horn + echo!!.run(horn) * 0.35f
            }
            VoiceFx.RADIO -> tanh(second!!.run(first!!.run(x)) * 1.6f) * 0.75f
            VoiceFx.UNDERWATER -> second!!.run(first!!.run(x)) * (1.3f + 0.25f * wave(3.0))
            VoiceFx.BASS -> tanh(first!!.run(x) * 0.8f)
            VoiceFx.BRIGHT -> {
                val clean = first!!.run(x)
                tanh(clean + second!!.run(clean) * 0.9f)
            }
        }
    }
}

/** Size of the pieces the noise reduction looks at. */
private const val FRAME = 1024
private const val HOP = FRAME / 4

/**
 * Takes away steady noise (fans, hiss, road): it keeps the quietest level heard at each pitch
 * and turns down whatever does not rise clearly above it. Output comes [FRAME] samples late.
 */
private class Denoise {
    private val input = FloatArray(FRAME)
    private val sum = FloatArray(FRAME)
    private val ready = FloatArray(HOP)
    private var count = 0
    private var seen = 0
    private val re = FloatArray(FRAME)
    private val im = FloatArray(FRAME)
    private val power = FloatArray(FRAME / 2 + 1)
    private val noise = FloatArray(FRAME / 2 + 1) { -1f }
    private val held = FloatArray(FRAME / 2 + 1) { 1f }

    fun run(x: Float): Float {
        input[FRAME - HOP + count] = x
        val y = ready[count]
        if (++count == HOP) {
            frame()
            count = 0
        }
        return y
    }

    private fun frame() {
        for (i in 0 until FRAME) {
            re[i] = input[i] * WINDOW[i]
            im[i] = 0f
        }
        fft(re, im, false)
        // Until a whole piece has been heard, its level says nothing about the noise.
        val whole = ++seen >= FRAME / HOP
        for (k in 0..FRAME / 2) {
            val p = re[k] * re[k] + im[k] * im[k]
            power[k] = if (noise[k] < 0) p else power[k] * 0.7f + p * 0.3f
            // Down at once, up only slowly: speech passes over it, a steady noise becomes it.
            // Pure digital silence is not the room's noise and is not learnt from.
            if (whole && p > 1e-9f) noise[k] = if (noise[k] < 0 || power[k] < noise[k]) power[k] else min(power[k], noise[k] * 1.006f)
            // The quietest level of a hiss is well below its average, hence the large share taken off.
            val wanted = if (noise[k] < 0 || power[k] <= 0f) 1f else max(0.08f, 1f - 4f * noise[k] / power[k])
            held[k] = held[k] * 0.5f + wanted * 0.5f
            re[k] *= held[k]
            im[k] *= held[k]
            if (k > 0 && k < FRAME / 2) {
                re[FRAME - k] = re[k]
                im[FRAME - k] = -im[k]
            }
        }
        fft(re, im, true)
        // Hann twice, four times over, adds up to one and a half.
        for (i in 0 until FRAME) sum[i] += re[i] * WINDOW[i] / 1.5f
        sum.copyInto(ready, 0, 0, HOP)
        sum.copyInto(sum, 0, HOP, FRAME)
        sum.fill(0f, FRAME - HOP, FRAME)
        input.copyInto(input, 0, HOP, FRAME)
    }

    private companion object {
        val WINDOW = FloatArray(FRAME) { (0.5 - 0.5 * cos(2 * PI * it / FRAME)).toFloat() }
        val COS = FloatArray(FRAME / 2) { cos(2 * PI * it / FRAME).toFloat() }
        val SIN = FloatArray(FRAME / 2) { sin(2 * PI * it / FRAME).toFloat() }

        fun fft(re: FloatArray, im: FloatArray, back: Boolean) {
            var j = 0
            for (i in 1 until FRAME) {
                var bit = FRAME shr 1
                while (j and bit != 0) {
                    j = j xor bit
                    bit = bit shr 1
                }
                j = j xor bit
                if (i < j) {
                    re[i] = re[j].also { re[j] = re[i] }
                    im[i] = im[j].also { im[j] = im[i] }
                }
            }
            var size = 2
            while (size <= FRAME) {
                val half = size / 2
                val step = FRAME / size
                for (start in 0 until FRAME step size) {
                    for (k in 0 until half) {
                        val c = COS[k * step]
                        val s = if (back) SIN[k * step] else -SIN[k * step]
                        val a = start + k
                        val b = a + half
                        val tr = re[b] * c - im[b] * s
                        val ti = re[b] * s + im[b] * c
                        re[b] = re[a] - tr
                        im[b] = im[a] - ti
                        re[a] += tr
                        im[a] += ti
                    }
                }
                size *= 2
            }
            if (back) for (i in 0 until FRAME) {
                re[i] /= FRAME
                im[i] /= FRAME
            }
        }
    }
}

/** An effect and noise reduction over interleaved sound. Keeps its echoes from one call to the next. */
class VoiceDsp(private val fx: VoiceFx, denoise: Boolean, rate: Int, private val channels: Int) {
    private val cleaners = if (denoise) List(channels) { Denoise() } else emptyList()
    private val chains = List(channels) { Chain(fx, rate) }

    /** Changes [samples] in place; [count] of them are used. */
    fun process(samples: FloatArray, count: Int = samples.size) {
        for (i in 0 until count) {
            val c = i % channels
            var x = samples[i]
            if (cleaners.isNotEmpty()) x = cleaners[c].run(x)
            samples[i] = chains[c].run(x).coerceIn(-1f, 1f)
        }
    }
}
