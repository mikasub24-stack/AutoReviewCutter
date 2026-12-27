package app.atcut.editor

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class EdgeVoiceTest {
    /** The values the edge-tts library gives for the same moments. */
    @Test
    fun tokenMatchesEdgeTts() {
        assertEquals("2CD23A2CA0B2595A-F3C846C370E05F9CC83ACC5F995C5F5D87A4D0F14CE8936A0F902E64099E38A2", EdgeVoice.secMsGec(1700000000))
        assertEquals("37697AD7B71ED467-C4CB72797E4075793E21D8BFEDC0A326A7E1633087A0D25F08CB17B39A728AF7", EdgeVoice.secMsGec(1798370123))
        assertEquals("B84BB9723EDE320A-AC5CED4D94BFDD28B4DDDBA21B9CF57EEB44044CD14B7D1A1F1CEB4CB04E43F4", EdgeVoice.secMsGec(4102444799))
    }

    @Test
    fun speechMarkupNamesTheVoiceAndEscapesTheText() {
        val ssml = EdgeVoice.ssml("a < b & c", "vi-VN-HoaiMyNeural", 1.25f)
        assertTrue(ssml.contains("name='Microsoft Server Speech Text to Speech Voice (vi-VN, HoaiMyNeural)'"))
        assertTrue(ssml.contains("rate='+25%'"))
        assertTrue(ssml.contains(">a &lt; b &amp; c<"))
        assertTrue(EdgeVoice.reads("vi-VN-NamMinhNeural") && !EdgeVoice.reads("BV074_streaming"))
    }

    @Test
    fun longTextIsReadInPieces() {
        val pieces = EdgeVoice.pieces("Một câu. Hai câu. ".repeat(20).trim(), 50)
        assertTrue(pieces.all { it.length <= 50 })
        assertEquals("Một câu. Hai câu. ".repeat(20).trim(), pieces.joinToString(" "))
    }
}
