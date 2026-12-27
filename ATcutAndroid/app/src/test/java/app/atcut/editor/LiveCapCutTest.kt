package app.atcut.editor

import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File

/* Talks to CapCut's real servers, so it only runs when asked (ATCUT_LIVE=1). Results go to build/live.txt. */
class LiveCapCutTest {
    @Test
    fun speakThenTranscribe() {
        assumeTrue(System.getenv("ATCUT_LIVE") == "1")
        val log = File("build/live.txt").apply { parentFile.mkdirs(); writeText("") }
        fun note(line: String) = log.appendText(line.replace('\n', ' ') + "\n")
        val voice = Voice("Hương", "vi_female_huong", "7264854897953083905", "vi")
        val audio = try {
            CapCut().speak("Xin chào các bạn, hôm nay chúng ta cùng làm video bằng điện thoại.", voice)
        } catch (e: Exception) {
            note("VOICE FAILED $e")
            throw e
        }
        note("voice ok ${audio.size} bytes")
        val file = File.createTempFile("tts", ".mp3").apply { writeBytes(audio) }
        var vietnamese = emptyList<Cap>()
        for (language in listOf("vi-VN", "auto", "")) {
            try {
                val lines = CapCut().transcribe(file, language)
                note("captions[$language] ${lines.size} lines, ${lines.sumOf { it.words.size }} words: ${lines.joinToString(" | ") { it.text }}")
                if (language == "vi-VN") vietnamese = lines
            } catch (e: Exception) {
                note("captions[$language] FAILED $e")
            }
        }
        assertTrue(vietnamese.isNotEmpty())
    }

    /** Hoài My and Nam Minh are Microsoft's voices: read one long and one short line with each, then listen back. */
    @Test
    fun microsoftVoices() {
        assumeTrue(System.getenv("ATCUT_LIVE") == "1")
        val log = File("build/edge.txt").apply { parentFile.mkdirs(); writeText("") }
        for (name in listOf("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural", "en-US-JennyMultilingualNeural")) {
            val text = if (name.startsWith("vi")) "Xin chào các bạn, hôm nay chúng ta cùng làm video bằng điện thoại." else "Hello, this is how my voice sounds."
            val audio = try {
                CapCut().speak(text, Voice(name, name, "", name.take(2)), 1.1f)
            } catch (e: Exception) {
                log.appendText("$name FAILED $e\n")
                throw e
            }
            val heard = runCatching {
                CapCut().transcribe(File.createTempFile("edge", ".mp3").apply { writeBytes(audio) }, if (name.startsWith("vi")) "vi-VN" else "en-US").joinToString(" ") { it.text }
            }.getOrElse { "(not transcribed: ${it.message})" }
            log.appendText("$name ok ${audio.size} bytes, heard: ${heard.replace('\n', ' ')}\n")
            assertTrue(audio.size > 3000)
        }
    }

    @Test
    fun translateRealLines() {
        assumeTrue(System.getenv("ATCUT_LIVE") == "1")
        val log = File("build/translate.txt").apply { parentFile.mkdirs() }
        val lines = listOf("Xin chào các bạn.", "Hôm nay chúng ta cùng làm video.", "Bằng điện thoại")
        for (target in listOf("en", "zh-CN")) {
            val out = try {
                Translator.translate(lines, target)
            } catch (e: Exception) {
                log.appendText("$target FAILED $e\n")
                throw e
            }
            log.appendText("$target ${out.size}/${lines.size}: ${out.joinToString(" | ")}\n")
            assertTrue(out.size == lines.size && out.all { it.isNotBlank() } && out != lines)
        }
    }
}
