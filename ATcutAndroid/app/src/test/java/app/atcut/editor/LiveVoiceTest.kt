package app.atcut.editor

import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.sqrt

/* The reading voices against the real services and the real model. Only when asked (ATCUT_VOICES=1). */
class LiveVoiceTest {
    private fun log(name: String) = File("build/$name").apply { parentFile.mkdirs(); writeText("") }

    private fun File.note(line: String) = appendText(line.replace('\n', ' ') + "\n")

    private fun heard(audio: ByteArray, extension: String, language: String) = runCatching {
        CapCut().transcribe(File.createTempFile("voice", extension).apply { writeBytes(audio) }, language).joinToString(" ") { it.text }
    }.getOrElse { "(not transcribed: ${it.message})" }

    /** Hoài My and Nam Minh are Microsoft's voices: read a line with each, then listen back. */
    @Test
    fun microsoftVoices() {
        assumeTrue(System.getenv("ATCUT_VOICES") == "1")
        val log = log("edge.txt")
        val failed = mutableListOf<String>()
        // Hoài My comes twice and after another voice, to tell a voice the service stumbles on from a first call that fails.
        for (name in listOf("vi-VN-NamMinhNeural", "vi-VN-HoaiMyNeural", "en-US-AvaMultilingualNeural", "vi-VN-HoaiMyNeural")) {
            val vietnamese = name.startsWith("vi")
            val text = if (vietnamese) "Xin chào các bạn, hôm nay chúng ta cùng làm video bằng điện thoại." else "Hello, this is how my voice sounds."
            try {
                val audio = CapCut().speak(text, Voice(name, name, "", name.take(2)), 1.1f)
                log.note("$name ok ${audio.size} bytes, heard: ${heard(audio, ".mp3", if (vietnamese) "vi-VN" else "en-US")}")
                if (audio.size < 3000) failed += name
            } catch (e: Exception) {
                log.note("$name FAILED $e")
                failed += name
            }
        }
        // The service refuses some requests at random: a run of lines, one after another, must all come back.
        val lines = listOf("Xin chào các bạn.", "Xin chào các bạn. Hôm nay mình làm video nhé.", "Cảm ơn các bạn đã xem.", "Đừng quên bấm theo dõi.", "Mẹo này rất hay.", "Hẹn gặp lại các bạn.")
        var good = 0
        val from = System.currentTimeMillis()
        for (voice in listOf("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural")) for (line in lines) {
            try {
                if (EdgeVoice().speak(line, voice, 1f).size > 3000) good++
            } catch (e: Exception) {
                log.note("$voice line FAILED $e")
                failed += voice
            }
        }
        log.note("$good of ${lines.size * 2} lines read in ${(System.currentTimeMillis() - from) / 1000} s")
        assertTrue("$failed", failed.isEmpty())
    }

    private fun samples(wav: ByteArray): FloatArray {
        val data = ByteBuffer.wrap(wav, 44, wav.size - 44).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer()
        return FloatArray(data.remaining()) { data.get(it) / 32768f }
    }

    private fun alike(a: FloatArray, b: FloatArray): Float {
        var dot = 0f
        var x = 0f
        var y = 0f
        for (i in a.indices) {
            dot += a[i] * b[i]
            x += a[i] * a[i]
            y += b[i] * b[i]
        }
        return dot / sqrt(x * y)
    }

    /** The on-device voice: fetched, reads with a preset, then copies that reading and reads with the copy. */
    @Test
    fun onDeviceVoiceReadsAndCopies() {
        assumeTrue(System.getenv("ATCUT_VOICES") == "1")
        val log = log("clone.txt")
        val dir = File("build/localvoice")
        val presets = File("src/main/assets/nano_voices.json").readText()
        try {
            LocalVoices(dir) { presets }.use { voices ->
                var at = System.currentTimeMillis()
                voices.install()
                log.note("downloaded in ${(System.currentTimeMillis() - at) / 1000} s: " + dir.listFiles()!!.sortedBy { it.name }.joinToString { "${it.name}=${it.length()}" })
                at = System.currentTimeMillis()
                val line = "Xin chào các bạn, hôm nay là ngày 27 tháng 12, chúng ta cùng làm video bằng điện thoại."
                val first = voices.speak(line, "nano:Mai Anh")
                log.note("preset Mai Anh ok ${samples(first).size / 24000f} s of sound in ${(System.currentTimeMillis() - at) / 1000f} s, heard: ${heard(first, ".wav", "vi-VN")}")
                val mine = voices.clone("giọng thử", samples(first), 24000)
                at = System.currentTimeMillis()
                val second = voices.speak("Đây là giọng đọc được sao chép từ một đoạn ghi âm ngắn.", mine.type)
                log.note("copied voice ok ${samples(second).size / 24000f} s of sound in ${(System.currentTimeMillis() - at) / 1000f} s, heard: ${heard(second, ".wav", "vi-VN")}")
                // The copy must be closer to the voice it came from than to a man's voice.
                NanoVoice(dir, 2).use { engine ->
                    val heardPrint = engine.enroll(samples(second), 24000).speaker
                    val own = engine.enroll(samples(first), 24000).speaker
                    val man = engine.enroll(samples(voices.speak(line, "nano:Mạnh Dũng")), 24000).speaker
                    val same = alike(heardPrint, own)
                    val other = alike(heardPrint, man)
                    log.note("likeness to the copied voice $same, to another voice $other")
                    assertTrue("$same $other", same > other + 0.15f)
                }
                voices.remove(mine.type)
                assertTrue(voices.voices().none { it.type == mine.type } && voices.voices().size == 11)
            }
        } catch (e: Throwable) {
            log.note("FAILED $e ${e.stackTrace.take(4).joinToString(" < ")}")
            throw e
        }
    }
}
