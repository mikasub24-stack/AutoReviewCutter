package app.atcut.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs
import kotlin.math.sin

class VoiceWorkTest {
    @Test
    fun longTextIsCutIntoPiecesWithPauses() {
        val long = "Đây là một câu rất dài, có nhiều dấu phẩy, ".repeat(6) + "và đây là phần cuối.\nĐoạn mới bắt đầu từ đây nhé."
        val pieces = VoiceText.pieces(long, { it }, { it })
        assertTrue(pieces.all { it.text.length <= VoiceText.MAX })
        assertEquals(long.replace("\n", " "), pieces.joinToString(" ") { it.text })
        assertEquals(0f, pieces.first().pauseBefore)
        assertEquals(0.7f, pieces.last().pauseBefore)
    }

    @Test
    fun soundIsResampledAndSavedAsWav() {
        val tone = FloatArray(48000) { sin(2 * Math.PI * 440 * it / 48000).toFloat() }
        val down = VoiceAudio.resample(tone, 48000, 16000)
        assertEquals(16000, down.size)
        assertTrue((100 until 15900).all { abs(down[it] - sin(2 * Math.PI * 440 * it / 16000).toFloat()) < 0.01f })
        assertEquals(44 + 2 * down.size, VoiceAudio.wav(down, 16000).size)
        assertEquals(98, VoiceAudio.fbank(down).size)
        val quiet = FloatArray(24000) + tone.copyOf(12000) + FloatArray(24000)
        assertTrue(VoiceAudio.trimAndFade(quiet, 24000).size in 12000..15000)
        assertTrue(VoiceAudio.trimSilence(quiet).size < 20000)
    }
}
