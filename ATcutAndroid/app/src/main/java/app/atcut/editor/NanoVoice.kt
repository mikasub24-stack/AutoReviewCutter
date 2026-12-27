package app.atcut.editor

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.FloatBuffer
import java.nio.LongBuffer
import java.util.Random
import java.util.zip.ZipInputStream
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/** What makes one voice sound like itself: who speaks (192 numbers) and how (50 x 256). */
class VoicePrint(val speaker: FloatArray, val style: FloatArray) {
    init {
        require(speaker.size == 192 && style.size == 50 * 256) { "not a voice of this model" }
    }
}

/*
 * VieNeu-TTS v3 Nano (Pham Nguyen Ngoc Bao, Apache-2.0) run with ONNX Runtime: Vietnamese speech on the phone
 * itself, in a preset voice or in one copied from a few seconds of someone's speech. Ported from v3nano.py.
 */
class NanoVoice(private val dir: File, threads: Int) : AutoCloseable {
    private val env = OrtEnvironment.getEnvironment()
    private val options = OrtSession.SessionOptions().apply {
        setIntraOpNumThreads(threads)
        setInterOpNumThreads(1)
        setOptimizationLevel(OrtSession.SessionOptions.OptLevel.ALL_OPT)
        addConfigEntry("session.intra_op.allow_spinning", "0")
    }
    private val sessions = HashMap<String, OrtSession>()
    private val config = JSONObject(File(dir, "config.json").readText())
    private val constants = npz(File(dir, "constants.npz"))
    private val vocab: Map<Int, Long> = config.getJSONObject("vocab").let { v ->
        v.keys().asSequence().filter { it.codePointCount(0, it.length) == 1 }.associate { it.codePointAt(0) to v.getLong(it) }
    }
    private val bos = config.getLong("bos_id")
    private val eos = config.getLong("eos_id")
    private val pad = config.getLong("pad_id")
    private val fps = config.optDouble("flow_fps", 24000.0 / 256 / 6).toFloat()
    private val emotions: Map<String, String> = config.optJSONObject("emotion_tags")?.let { e -> e.keys().asSequence().associateWith { e.getString(it) } }.orEmpty()

    private val nullSpeaker = constants.getValue("null_spk")
    private val nullStyle = constants.getValue("null_style")
    private val styleShape = nullStyle.shape.let { longArrayOf(1, it[it.size - 2], it[it.size - 1]) }

    private fun session(name: String) = sessions.getOrPut(name) { env.createSession(File(dir, "$name.onnx").path, options) }

    private fun floats(data: FloatArray, vararg shape: Long) = OnnxTensor.createTensor(env, FloatBuffer.wrap(data), shape)

    private fun bools(values: BooleanArray) = OnnxTensor.createTensor(env, arrayOf(values))

    private class Out(val data: FloatArray, val shape: LongArray)

    /** Runs one graph; the inputs are released whatever happens. */
    private fun run(name: String, inputs: Map<String, OnnxTensor>): Out = try {
        session(name).run(inputs).use { result ->
            val tensor = result.get(0) as OnnxTensor
            val buffer = tensor.floatBuffer
            Out(FloatArray(buffer.remaining()).also { buffer.get(it) }, tensor.info.shape)
        }
    } finally {
        inputs.values.forEach { it.close() }
    }

    private fun ids(phonemes: String): LongArray {
        var s = phonemes
        for ((tag, ch) in emotions) s = s.replace(tag, ch)
        val out = ArrayList<Long>()
        out += bos
        var i = 0
        while (i < s.length) {
            val c = s.codePointAt(i)
            vocab[c]?.let { out += it }
            i += Character.charCount(c)
        }
        out += eos
        return out.toLongArray()
    }

    private fun context(ids: LongArray, style: FloatArray) = run(
        "text_encoder",
        mapOf("ids" to OnnxTensor.createTensor(env, LongBuffer.wrap(ids), longArrayOf(1, ids.size.toLong())), "style" to floats(style, *styleShape)),
    )

    /**
     * One piece of phonemes as sound at [RATE]. More [steps] sound cleaner and take longer; [speed] above 1 reads faster.
     */
    fun speak(phonemes: String, voice: VoicePrint, steps: Int = 16, speed: Float = 1f, seed: Long = 1234, cancelled: () -> Boolean = { false }): FloatArray {
        val ids = ids(phonemes)
        val mask = BooleanArray(ids.size) { ids[it] != pad }
        val context = context(ids, voice.style)
        val nullIds = longArrayOf(bos, eos)
        val nullMask = BooleanArray(2) { nullIds[it] != pad }
        val nothing = context(nullIds, nullStyle.data)

        val logSeconds = run("duration_predictor", mapOf("ctx" to floats(context.data, *context.shape), "ctx_mask" to bools(mask), "spk" to floats(voice.speaker, 1, 192))).data[0]
        val seconds = min(exp(logSeconds) / max(speed, 0.001f), 15f)
        val frames = max(2, (seconds * fps).roundToInt())
        val random = Random(seed)
        val x = FloatArray(144 * frames) { random.nextGaussian().toFloat() }
        val shape = longArrayOf(1, 144, frames.toLong())
        val guidance = 3f
        for (step in 0 until steps) {
            if (cancelled()) throw CapCutException("cancelled")
            val t = step.toFloat() / steps
            val v = run(
                "vector_estimator",
                mapOf(
                    "x" to floats(x, *shape), "t" to floats(floatArrayOf(t), 1), "ctx" to floats(context.data, *context.shape), "ctx_mask" to bools(mask),
                    "spk" to floats(voice.speaker, 1, 192), "style" to floats(voice.style, *styleShape),
                ),
            ).data
            val plain = run(
                "vector_estimator",
                mapOf(
                    "x" to floats(x, *shape), "t" to floats(floatArrayOf(t), 1), "ctx" to floats(nothing.data, *nothing.shape), "ctx_mask" to bools(nullMask),
                    "spk" to floats(nullSpeaker.data, 1, 192), "style" to floats(nullStyle.data, *styleShape),
                ),
            ).data
            for (i in x.indices) x[i] += (plain[i] + guidance * (v[i] - plain[i])) / steps
        }
        val wav = run("codec_decoder", mapOf("x" to floats(x, *shape))).data
        for (i in wav.indices) wav[i] = wav[i].coerceIn(-1f, 1f)
        return VoiceAudio.trimAndFade(wav, RATE)
    }

    /** Learns a voice from [wav] (mono, at [rate]): three to thirty seconds of one person speaking, without music. */
    fun enroll(wav: FloatArray, rate: Int): VoicePrint {
        val clean = VoiceAudio.trimSilence(wav.copyOf(min(wav.size, rate * 30)))
        require(clean.size >= rate * 2) { "too short" }
        val features = VoiceAudio.fbank(VoiceAudio.resample(clean, rate, 16000))
        val flat = FloatArray(features.size * VoiceAudio.MELS)
        features.forEachIndexed { i, f -> f.copyInto(flat, i * VoiceAudio.MELS) }
        val speakerSession = session("speaker_encoder")
        val speaker = run("speaker_encoder", mapOf(speakerSession.inputNames.first() to floats(flat, 1, features.size.toLong(), VoiceAudio.MELS.toLong()))).data

        val at24 = VoiceAudio.resample(clean, rate, RATE)
        val first = at24.copyOf(min(at24.size, RATE * 5))
        val codec = session("codec_encoder")
        val latents = run("codec_encoder", mapOf(codec.inputNames.first() to floats(first, 1, 1, first.size.toLong())))
        val channels = latents.shape[1].toInt()
        val length = latents.shape[2].toInt()
        val mean = constants.getValue("latent_mean").data
        val spread = constants.getValue("latent_std").data
        val scale = constants["latent_scale"]?.data?.get(0) ?: config.optDouble("latent_scale", 1.0).toFloat()
        val group = config.optInt("group", 6)
        val grouped = (length + group - 1) / group
        val kept = minOf(grouped, (5 * fps).toInt(), config.optInt("ref_max_frames", 140))
        val z = FloatArray(channels * group * kept)
        for (c in 0 until channels) for (j in 0 until kept) for (k in 0 until group) {
            val t = j * group + k
            val value = if (t < length) (latents.data[c * length + t] - mean[c]) / spread[c] * scale else 0f
            z[(c * group + k) * kept + j] = value
        }
        val style = run("reference_encoder", mapOf("ref" to floats(z, 1, (channels * group).toLong(), kept.toLong()), "ref_mask" to bools(BooleanArray(kept) { true }))).data
        return VoicePrint(speaker, style)
    }

    override fun close() {
        sessions.values.forEach { it.close() }
        sessions.clear()
        options.close()
    }

    class Array32(val data: FloatArray, val shape: LongArray)

    companion object {
        const val RATE = 24_000

        /** The arrays of a numpy .npz file (little-endian floats). */
        fun npz(file: File): Map<String, Array32> {
            val out = HashMap<String, Array32>()
            ZipInputStream(file.inputStream().buffered()).use { zip ->
                while (true) {
                    val entry = zip.nextEntry ?: break
                    val bytes = zip.readBytes()
                    if (bytes.size < 10 || bytes[0] != 0x93.toByte() || String(bytes, 1, 5) != "NUMPY") continue
                    val head = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
                    val old = bytes[6] == 1.toByte()
                    val length = if (old) head.getShort(8).toInt() and 0xffff else head.getInt(8)
                    val start = if (old) 10 else 12
                    val header = String(bytes, start, length)
                    val type = Regex("'descr':\\s*'([^']+)'").find(header)?.groupValues?.get(1)
                    val shape = Regex("'shape':\\s*\\(([^)]*)\\)").find(header)?.groupValues?.get(1).orEmpty()
                        .split(',').mapNotNull { it.trim().toLongOrNull() }.toLongArray()
                    val data = ByteBuffer.wrap(bytes, start + length, bytes.size - start - length).order(ByteOrder.LITTLE_ENDIAN)
                    val values = when (type) {
                        "<f4" -> FloatArray(data.remaining() / 4) { data.float }
                        "<f8" -> FloatArray(data.remaining() / 8) { data.double.toFloat() }
                        else -> throw IOException("unexpected numbers in ${entry.name}: $type")
                    }
                    out[entry.name.removeSuffix(".npy")] = Array32(values, shape)
                }
            }
            return out
        }
    }
}
