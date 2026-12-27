package app.atcut.editor

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/*
 * The voices that run on the phone: eleven that come with the model and any the person makes from a recording.
 * The model is fetched once. No Android here, so the same code is tried on a computer in the tests.
 */
class LocalVoices(private val dir: File, private val presets: () -> String) : AutoCloseable {
    private class Part(val name: String, val url: String)

    private val parts = listOf("config.json", "constants.npz", "text_encoder.onnx", "duration_predictor.onnx", "vector_estimator.onnx",
        "codec_decoder.onnx", "speaker_encoder.onnx", "codec_encoder.onnx", "reference_encoder.onnx").map { Part(it, "$MODEL/$it") } +
        Part(DICTIONARY, DICTIONARY_URL)

    private var engine: NanoVoice? = null
    private var dictionary = 0L

    /** Everything is here. */
    val installed: Boolean get() = parts.all { File(dir, it.name).exists() }

    /** Fetches what is missing; a file that stopped half way goes on from there. [progress] is 0..100. */
    fun install(progress: (Int) -> Unit = {}, cancelled: () -> Boolean = { false }) {
        dir.mkdirs()
        val missing = parts.filterNot { File(dir, it.name).exists() }
        missing.forEachIndexed { index, part ->
            fetch(part, cancelled) { share -> progress(((index + share) * 100 / missing.size).toInt()) }
        }
        progress(100)
    }

    private fun fetch(part: Part, cancelled: () -> Boolean, progress: (Float) -> Unit) {
        val half = File(dir, part.name + ".part")
        val have = half.length()
        val c = URL(part.url).openConnection() as HttpURLConnection
        try {
            c.connectTimeout = 20_000
            c.readTimeout = 60_000
            c.setRequestProperty("User-Agent", "ATCut")
            if (have > 0) c.setRequestProperty("Range", "bytes=$have-")
            val code = c.responseCode
            if (code == 416) {
                half.delete()
                throw IOException("download started again, try once more")
            }
            if (code != 200 && code != 206) throw IOException("download of ${part.name} refused: HTTP $code")
            val resumed = code == 206
            val before = if (resumed) have else 0L
            val total = c.contentLengthLong.takeIf { it > 0 }?.plus(before) ?: -1L
            var done = before
            c.inputStream.use { input ->
                java.io.FileOutputStream(half, resumed).use { output ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        if (cancelled()) throw CapCutException("cancelled")
                        val n = input.read(buffer)
                        if (n < 0) break
                        output.write(buffer, 0, n)
                        done += n
                        if (total > 0) progress(done.toFloat() / total)
                    }
                }
            }
            if (total > 0 && done != total) throw IOException("download of ${part.name} stopped early")
            if (!half.renameTo(File(dir, part.name))) throw IOException("cannot save ${part.name}")
        } finally {
            c.disconnect()
        }
    }

    // ----- voices

    private fun presetVoices(): JSONObject = JSONObject(presets()).getJSONObject("presets")

    private val mineFile get() = File(dir, "my_voices.json")

    private fun mine(): JSONArray = if (mineFile.exists()) JSONArray(mineFile.readText()) else JSONArray()

    /** The person's own voices first. */
    fun voices(): List<Voice> {
        val own = mine().let { list -> (0 until list.length()).map { list.getJSONObject(it) } }.map { Voice(it.getString("name"), PREFIX + it.getString("id"), "", "vi") }
        val ready = presetVoices().keys().asSequence().toList().sorted().map { Voice(it, PREFIX + it, "", "vi") }
        return own + ready
    }

    private fun floats(a: JSONArray) = FloatArray(a.length()) { a.getDouble(it).toFloat() }

    private fun voicePrint(type: String): VoicePrint {
        val id = type.removePrefix(PREFIX)
        val list = mine()
        val v = (0 until list.length()).map { list.getJSONObject(it) }.firstOrNull { it.getString("id") == id }
            ?: presetVoices().optJSONObject(id) ?: throw IOException("this voice is no longer on the phone")
        val rows = v.getJSONArray("style")
        val style = if (rows.opt(0) is JSONArray) {
            FloatArray(50 * 256).also { out -> for (r in 0 until 50) floats(rows.getJSONArray(r)).copyInto(out, r * 256) }
        } else floats(rows)
        return VoicePrint(floats(v.getJSONArray("speaker_emb")), style)
    }

    /** Makes a voice from [wav] (mono at [rate]) and keeps it under [name]. */
    @Synchronized
    fun clone(name: String, wav: FloatArray, rate: Int): Voice {
        val made = engine().enroll(wav, rate)
        val id = "mine-" + System.currentTimeMillis()
        val list = mine()
        list.put(JSONObject().put("id", id).put("name", name).put("speaker_emb", JSONArray(made.speaker.map { it.toDouble() })).put("style", JSONArray(made.style.map { it.toDouble() })))
        dir.mkdirs()
        mineFile.writeText(list.toString())
        return Voice(name, PREFIX + id, "", "vi")
    }

    @Synchronized
    fun remove(type: String) {
        val id = type.removePrefix(PREFIX)
        val list = mine()
        val kept = JSONArray()
        for (i in 0 until list.length()) if (list.getJSONObject(i).getString("id") != id) kept.put(list.getJSONObject(i))
        mineFile.writeText(kept.toString())
    }

    // ----- speech

    private fun engine() = engine ?: NanoVoice(dir, (Runtime.getRuntime().availableProcessors() / 2).coerceIn(2, 4)).also { engine = it }

    private fun dictionary(): Long {
        if (dictionary == 0L) {
            if (!SeaG2p.available) throw IOException("this build has no pronunciation library")
            dictionary = SeaG2p.open(File(dir, DICTIONARY).path)
            if (dictionary == 0L) {
                File(dir, DICTIONARY).delete()
                throw IOException("the pronunciation file is broken, download it again")
            }
        }
        return dictionary
    }

    /** A WAV of [text] read by the voice [type] (a voice made here, or a preset). */
    @Synchronized
    fun speak(text: String, type: String, speed: Float = 1f, cancelled: () -> Boolean = { false }, progress: (Int) -> Unit = {}): ByteArray {
        val voice = voicePrint(type)
        val words = dictionary()
        val pieces = VoiceText.pieces(text, { SeaG2p.normalize(words, it, false) }, { SeaG2p.puncNorm(it) })
        if (pieces.isEmpty()) throw IOException("there is nothing to read")
        val sounds = pieces.mapIndexed { i, piece ->
            val phonemes = SeaG2p.phonemize(words, SeaG2p.normalize(words, piece.text, true))
            engine().speak(phonemes, voice, speed = speed, cancelled = cancelled).also { progress((i + 1) * 100 / pieces.size) }
        }
        val whole = VoiceAudio.join(sounds, pieces.map { it.pauseBefore }, NanoVoice.RATE)
        if (whole.size < NanoVoice.RATE / 5) throw IOException("no sound came out")
        return VoiceAudio.wav(whole, NanoVoice.RATE)
    }

    /** Also gives back the memory the models take; the next reading loads them again. */
    @Synchronized
    override fun close() {
        engine?.close()
        engine = null
        if (dictionary != 0L) SeaG2p.close(dictionary)
        dictionary = 0L
    }

    companion object {
        const val PREFIX = "nano:"
        private const val MODEL = "https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Nano/resolve/58743fbdfbc6675cfdbe7b6f6d75489660cb16d9"
        private const val DICTIONARY = "sea_g2p.bin"
        private const val DICTIONARY_URL = "https://raw.githubusercontent.com/pnnbao97/sea-g2p/5d805f484a5c4ec1c91b72a3ebcb65f76f64777b/python/sea_g2p/sea_g2p.bin"

        /** About how much is fetched the first time. */
        const val DOWNLOAD_MB = 440

        fun isLocal(type: String) = type.startsWith(PREFIX)
    }
}
