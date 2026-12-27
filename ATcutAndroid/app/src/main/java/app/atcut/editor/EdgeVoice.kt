package app.atcut.editor

import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.DataInputStream
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.security.SecureRandom
import java.text.SimpleDateFormat
import java.util.Base64
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.UUID
import javax.net.ssl.SNIHostName
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory

/*
 * The Microsoft voices (names ending in "Neural", such as Hoài My and Nam Minh): CapCut's servers refuse them,
 * so they are read by the "read aloud" service of Microsoft Edge. Ported from the edge-tts library (7.4.3).
 * This is not an official API either: it can change or be blocked at any time, and the text leaves the phone.
 */

class EdgeVoice(private val cancelled: () -> Boolean = { false }, private val connect: (() -> Socket)? = null) {

    /** MP3 bytes of [text] read by [voice], such as "vi-VN-HoaiMyNeural". */
    fun speak(text: String, voice: String, rate: Float = 1f): ByteArray {
        val out = ByteArrayOutputStream()
        for (piece in pieces(text.trim(), 1500)) out.write(one(piece, voice, rate))
        if (out.size() < 300) throw CapCutException("Microsoft: no sound came back")
        return out.toByteArray()
    }

    /**
     * The service refuses some requests at random, so a piece is asked for several times before giving up, each
     * time a hair differently (a space at the end, one per cent faster), which tends to get it through.
     */
    private fun one(text: String, voice: String, rate: Float): ByteArray {
        var last: IOException? = null
        repeat(ATTEMPTS) { attempt ->
            if (cancelled()) throw CapCutException("cancelled")
            try {
                val sound = talk(if (attempt % 2 == 1) "$text " else text, voice, rate + 0.01f * (attempt / 2 % 3))
                if (sound.size >= 300) return sound
                last = IOException("no sound came back")
            } catch (e: ClockWrong) {
                // The token depends on the time: take the server's and ask again.
                skew = e.serverSeconds - System.currentTimeMillis() / 1000
                last = e
            } catch (e: IOException) {
                last = e
            }
            if (attempt < ATTEMPTS - 1) runCatching { Thread.sleep(minOf(300L * (attempt + 1), 1500L)) }.onFailure { throw CapCutException("cancelled") }
        }
        throw CapCutException("Microsoft did not answer: ${last?.message}")
    }

    private class ClockWrong(val serverSeconds: Long, message: String) : IOException(message)

    private fun talk(text: String, voice: String, rate: Float): ByteArray {
        var stage = "connecting"
        val audio = ByteArrayOutputStream()
        val seen = StringBuilder()
        val socket = connect?.invoke() ?: open()
        try {
            val input = DataInputStream(BufferedInputStream(socket.getInputStream()))
            val output = socket.getOutputStream()
            stage = "asking to talk"
            upgrade(input, output)
            stage = "sending the text"
            val time = now()
            send(
                output, 1,
                ("X-Timestamp:$time\r\nContent-Type:application/json; charset=utf-8\r\nPath:speech.config\r\n\r\n" +
                    "{\"context\":{\"synthesis\":{\"audio\":{\"metadataoptions\":{\"sentenceBoundaryEnabled\":\"true\",\"wordBoundaryEnabled\":\"false\"}," +
                    "\"outputFormat\":\"audio-24khz-48kbitrate-mono-mp3\"}}}}\r\n").toByteArray(),
            )
            send(output, 1, "X-RequestId:${id()}\r\nContent-Type:application/ssml+xml\r\nX-Timestamp:${time}Z\r\nPath:ssml\r\n\r\n${ssml(text, voice, rate)}".toByteArray())
            val message = ByteArrayOutputStream()
            var kind = 0
            stage = "receiving the sound"
            while (true) {
                if (cancelled()) throw CapCutException("cancelled")
                val first = input.readUnsignedByte()
                val second = input.readUnsignedByte()
                var length = (second and 127).toLong()
                if (length == 126L) length = input.readUnsignedShort().toLong() else if (length == 127L) length = input.readLong()
                if (length < 0 || length > 8_000_000) throw CapCutException("Microsoft: unexpected answer")
                val mask = if (second and 128 != 0) ByteArray(4).also { input.readFully(it) } else null
                val data = ByteArray(length.toInt()).also { input.readFully(it) }
                if (mask != null) for (i in data.indices) data[i] = (data[i].toInt() xor mask[i % 4].toInt()).toByte()
                val opcode = first and 15
                if (opcode == 8) throw IOException("Microsoft closed the connection: ${data.drop(2).toByteArray().decodeToString().take(160)}")
                if (opcode == 9) send(output, 10, data)
                if (opcode > 2) continue
                if (opcode != 0) {
                    kind = opcode
                    message.reset()
                }
                message.write(data)
                if (first and 128 == 0) continue
                val whole = message.toByteArray()
                if (kind == 1) {
                    val words = whole.decodeToString()
                    seen.append(words.substringAfter("Path:", "?").substringBefore('\r')).append(' ')
                    if (words.contains("Path:turn.end")) return audio.toByteArray()
                } else if (whole.size > 2) {
                    // Two bytes give the length of the text header in front of the sound.
                    val header = ((whole[0].toInt() and 255) shl 8) or (whole[1].toInt() and 255)
                    if (header + 2 <= whole.size && whole.copyOfRange(2, header + 2).decodeToString().contains("Path:audio")) {
                        audio.write(whole, header + 2, whole.size - header - 2)
                    }
                }
            }
        } catch (e: CapCutException) {
            throw e
        } catch (e: ClockWrong) {
            throw e
        } catch (e: IOException) {
            throw IOException("${e.message ?: e.javaClass.simpleName} while $stage (got ${audio.size()} bytes, $seen)", e)
        } finally {
            runCatching { socket.close() }
        }
    }

    private fun open(): SSLSocket {
        val plain = Socket()
        try {
            plain.connect(InetSocketAddress(HOST, 443), 15_000)
            plain.soTimeout = 30_000
            val socket = (SSLSocketFactory.getDefault() as SSLSocketFactory).createSocket(plain, HOST, 443, true) as SSLSocket
            // Check that the certificate is this server's, as a browser does.
            socket.sslParameters = socket.sslParameters.apply {
                endpointIdentificationAlgorithm = "HTTPS"
                serverNames = listOf(SNIHostName(HOST))
            }
            socket.startHandshake()
            return socket
        } catch (e: IOException) {
            runCatching { plain.close() }
            throw IOException("cannot reach Microsoft: ${e.message}", e)
        }
    }

    private fun upgrade(input: InputStream, output: OutputStream) {
        val key = Base64.getEncoder().encodeToString(ByteArray(16).also { random.nextBytes(it) })
        val path = "/consumer/speech/synthesize/readaloud/edge/v1?TrustedClientToken=$TOKEN&ConnectionId=${id()}" +
            "&Sec-MS-GEC=${secMsGec(System.currentTimeMillis() / 1000 + skew)}&Sec-MS-GEC-Version=2-$CHROMIUM"
        val major = CHROMIUM.substringBefore('.')
        val request = "GET $path HTTP/1.1\r\nHost: $HOST\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: $key\r\nSec-WebSocket-Version: 13\r\n" +
            "Origin: chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold\r\nPragma: no-cache\r\nCache-Control: no-cache\r\nAccept-Encoding: gzip, deflate, br, zstd\r\nAccept-Language: en-US,en;q=0.9\r\n" +
            "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/$major.0.0.0 Safari/537.36 Edg/$major.0.0.0\r\n" +
            "Cookie: muid=${id().uppercase(Locale.ROOT)};\r\n\r\n"
        output.write(request.toByteArray())
        output.flush()
        val head = StringBuilder()
        while (!head.endsWith("\r\n\r\n")) {
            val c = input.read()
            if (c < 0 || head.length > 16_000) throw CapCutException("Microsoft: no answer")
            head.append(c.toChar())
        }
        val answer = head.toString()
        val status = answer.substringBefore("\r\n")
        if (status.split(' ').getOrNull(1) == "101") return
        val date = answer.lines().firstOrNull { it.startsWith("Date:", ignoreCase = true) }?.substringAfter(':')?.trim()
        val server = date?.let { runCatching { SimpleDateFormat("EEE, dd MMM yyyy HH:mm:ss zzz", Locale.US).parse(it)!!.time / 1000 }.getOrNull() }
        if (" 403" in status && server != null && kotlin.math.abs(server - System.currentTimeMillis() / 1000 - skew) > 60) throw ClockWrong(server, status)
        throw CapCutException("Microsoft refused: $status")
    }

    /** One masked frame, as a client has to send them. */
    private fun send(output: OutputStream, opcode: Int, data: ByteArray) {
        val frame = ByteArrayOutputStream()
        frame.write(128 or opcode)
        when {
            data.size < 126 -> frame.write(128 or data.size)
            data.size < 65536 -> {
                frame.write(128 or 126)
                frame.write(data.size shr 8)
                frame.write(data.size and 255)
            }
            else -> {
                frame.write(128 or 127)
                for (shift in 56 downTo 0 step 8) frame.write((data.size.toLong() shr shift).toInt() and 255)
            }
        }
        val mask = ByteArray(4).also { random.nextBytes(it) }
        frame.write(mask)
        for (i in data.indices) frame.write((data[i].toInt() xor mask[i % 4].toInt()) and 255)
        output.write(frame.toByteArray())
        output.flush()
    }

    private fun id() = UUID.randomUUID().toString().replace("-", "")

    private fun now(): String = SimpleDateFormat("EEE MMM dd yyyy HH:mm:ss 'GMT+0000 (Coordinated Universal Time)'", Locale.US)
        .apply { timeZone = TimeZone.getTimeZone("UTC") }.format(Date())

    companion object {
        private const val HOST = "speech.platform.bing.com"
        private const val TOKEN = "6A5AA1D4EAFF4E9FB37E23D68491D6F4"
        private const val CHROMIUM = "143.0.3650.75"
        private const val ATTEMPTS = 8
        private val random = SecureRandom()

        /** How far this device's clock is from Microsoft's, in seconds. */
        @Volatile
        private var skew = 0L

        /** True for the voices this class reads. */
        fun reads(voiceType: String) = voiceType.endsWith("Neural")

        fun ssml(text: String, voice: String, rate: Float): String {
            val parts = voice.split('-', limit = 3)
            val name = if (parts.size == 3) "Microsoft Server Speech Text to Speech Voice (${parts[0]}-${parts[1]}, ${parts[2]})" else voice
            val speed = Math.round((rate - 1f) * 100)
            val clean = text.map { if (it.code < 32 && it != '\n') ' ' else it }.joinToString("")
                .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            return "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><voice name='$name'>" +
                "<prosody pitch='+0Hz' rate='${if (speed < 0) "" else "+"}$speed%' volume='+0%'>$clean</prosody></voice></speak>"
        }

        /** Long texts are read in several goes, cut after a sentence when there is one. */
        fun pieces(text: String, most: Int): List<String> {
            val out = mutableListOf<String>()
            var rest = text
            while (rest.length > most) {
                val part = rest.substring(0, most)
                var cut = part.indexOfLast { it in ".!?;\n" } + 1
                if (cut < most / 3) cut = part.lastIndexOf(' ') + 1
                if (cut < most / 3) cut = most
                out += rest.substring(0, cut).trim()
                rest = rest.substring(cut).trim()
            }
            if (rest.isNotEmpty()) out += rest
            return out
        }

        // ----- the token Microsoft asks for: a SHA-256 started from a given state, and a checksum made with it

        private val initial = longs(0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19)
        private val started = longs(0xFD9FBEA2, 0x91243CE7, 0xBE499094, 0xCD2E1E0A, 0x6C006F49, 0x04BD35AB, 0xFEB0A7E4, 0x03EFFBD2)
        private val schedule = longs(
            0xEB24BF9E, 0x1558691F, 0xA0C09EE2, 0x0CFA32BA, 0xA622EE8C, 0xD1DD9491, 0xC0DD25A0,
            0xF9E70AB6, 0xF0C31573, 0x7058CE4E, 0x7188E606, 0x00E5AB33, 0xD258B060, 0x72766564,
        )
        private val rounds = longs(
            0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
            0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
            0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
            0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
            0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
            0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
            0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
            0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
        )
        private const val ADJUSTMENT = 0xC9DC06A7L

        private fun longs(vararg v: Long) = IntArray(v.size) { v[it].toInt() }

        private fun sigma0(x: Int) = Integer.rotateRight(x, 7) xor Integer.rotateRight(x, 18) xor (x ushr 3)
        private fun sigma1(x: Int) = Integer.rotateRight(x, 17) xor Integer.rotateRight(x, 19) xor (x ushr 10)

        private fun compress(state: IntArray, words: IntArray, from: Int): IntArray {
            var a = state[0]
            var b = state[1]
            var c = state[2]
            var d = state[3]
            var e = state[4]
            var f = state[5]
            var g = state[6]
            var h = state[7]
            for (i in from until 64) {
                val k = if (from == 14 && i == 14) ADJUSTMENT.toInt() else rounds[i]
                val t1 = h + (Integer.rotateRight(e, 6) xor Integer.rotateRight(e, 11) xor Integer.rotateRight(e, 25)) + (g xor (e and (f xor g))) + k + words[i]
                val t2 = (Integer.rotateRight(a, 2) xor Integer.rotateRight(a, 13) xor Integer.rotateRight(a, 22)) + ((a and b) or (c and (a or b)))
                h = g
                g = f
                f = e
                e = d + t1
                d = c
                c = b
                b = a
                a = t1 + t2
            }
            return intArrayOf(a, b, c, d, e, f, g, h)
        }

        private fun word(data: ByteArray, from: Int, to: Int): Int {
            var value = 0
            for (i in from until to) value = (value shl 8) or (data[i].toInt() and 255)
            return value
        }

        private fun sha(data: ByteArray): ByteArray {
            val w = IntArray(64)
            w[14] = word(data, 0, 3)
            w[15] = word(data, 3, 7)
            for (i in 16 until 30) {
                var value = schedule[i - 16]
                if (i - 2 >= 14) value += if (i == 16) sigma1(w[i - 2]) xor 0x000B92C0 else sigma1(w[i - 2])
                if (i - 7 >= 14) value += w[i - 7]
                if (i - 15 >= 14) value += if (i == 29) sigma0(w[i - 15]) xor 0x059C0B80 else sigma0(w[i - 15])
                w[i] = value
            }
            w[30] = sigma1(w[28]) + w[23] + sigma0(w[15]) + w[14] + ADJUSTMENT.toInt() - rounds[14]
            for (i in 31 until 64) w[i] = sigma1(w[i - 2]) + w[i - 7] + sigma0(w[i - 15]) + w[i - 16]
            var state = compress(started, w, 14).let { done -> IntArray(8) { initial[it] + done[it] } }

            val length = 57 + data.size
            val tail = ByteArrayOutputStream()
            tail.write(data, 7, data.size - 7)
            tail.write(0x80)
            repeat(Math.floorMod(55 - length, 64)) { tail.write(0) }
            for (shift in 56 downTo 0 step 8) tail.write(((length * 8L) shr shift).toInt() and 255)
            val padded = tail.toByteArray()
            for (offset in padded.indices step 64) {
                val block = IntArray(64)
                for (i in 0 until 16) block[i] = word(padded, offset + i * 4, offset + i * 4 + 4)
                for (i in 16 until 64) block[i] = sigma1(block[i - 2]) + block[i - 7] + sigma0(block[i - 15]) + block[i - 16]
                val done = compress(state, block, 0)
                state = IntArray(8) { state[it] + done[it] }
            }
            return ByteArray(32) { (state[it / 4] ushr (24 - 8 * (it % 4))).toByte() }
        }

        private val pairs = arrayOf(
            longs(0xE82E91B1, 0xB32700D0), longs(0x44DE24C6, 0x88DFF51D), longs(0x3BEB65BC, 0x29514038), longs(0xC89C5933, 0xB328CBDF),
            longs(0x8D1EC211, 0xD405B4D5), longs(0x314EF5D5, 0x26E55F3C), longs(0xE92491B1, 0x607801C6), longs(0xF0A5B9D5, 0x82B2C1FB),
            longs(0x06064CF3, 0xFA51A3DA), longs(0xDA79FA60, 0x207CC464), longs(0xBED20560, 0x3C3C74F3), longs(0x89F9C9F8, 0xD2D14B61),
            longs(0x35FA38C6, 0xBB04A2C1), longs(0xCB49E3C6, 0xC5626167),
        )

        private fun swapped(x: Int) = Integer.rotateLeft(x, 16)
        private fun c(v: Long) = v.toInt()

        private fun checksum(data: ByteArray, digest: ByteArray): IntArray {
            fun little(bytes: ByteArray, at: Int): Int {
                var value = 0
                for (i in 3 downTo 0) value = (value shl 8) or (if (at + i < bytes.size) bytes[at + i].toInt() and 255 else 0)
                return value
            }
            val keyA = little(digest, 0) or 1
            val keyB = little(digest, 4) or 1
            val factors = intArrayOf(keyA * c(0x82893933), keyB * c(0x82893933))
            val terms = MutableList(pairs.size) { pairs[it][0] * factors[it % 2] }
            val offsets = MutableList(pairs.size) { pairs[it][1] }
            val shifted = ByteArray(data.size + 1).also { data.copyInto(it, 1) }
            var count = (shifted.size + 3) / 4
            if (count % 2 == 1) count++
            for (i in 0 until count) {
                val w = little(shifted, i * 4)
                var term = w * (if (i % 2 == 0) keyA else keyB)
                var offset = swapped(w) * c(if (i % 2 == 0) 0xEF0569FB else 0xC31713DB)
                if (i == 0) {
                    term += c(0xF2F90B1A) * factors[0]
                    offset += c(0x0B1A0000)
                }
                terms += term
                offsets += offset
            }
            var swapSum = 0
            var swapLast = 0
            var state = 0
            var sum = 0
            for (i in terms.indices step 2) {
                val x = terms[i]
                val y = terms[i + 1]
                var t = swapped(offsets[i] + x)
                var q = t * c(0x76F50F34)
                swapSum += swapped(q) * c(0xC3EFEA97) + q
                t = swapped(offsets[i + 1] + y)
                q = t * c(0x1881CE3C)
                swapLast = swapped(q) * c(0x35BD1EC9) + q
                swapSum += swapLast

                state = state * keyA + x
                state = swapped(state) * c(0xCF98B111)
                state = swapped(state) * c(0x87085B9F)
                state = swapped(state) * c(0x12CEB96D)
                state = swapped(state) * c(0x257E1D83)
                sum += state
                t = state * keyB + y
                t = swapped(t) * c(0xA27416F5)
                t = swapped(t) * c(0xD38396FF)
                state = swapped(swapped(t) * c(0x7C932B89)) * c(0xBFA49F69)
                sum += state
            }
            return intArrayOf(swapLast xor state, swapSum xor sum)
        }

        fun secMsGec(unixSeconds: Long): String {
            var seconds = unixSeconds + 11_644_473_600L
            seconds -= seconds % 300
            val data = "${seconds * 10_000_000L}$TOKEN".toByteArray()
            val digest = sha(data)
            val check = checksum(data, digest)
            val first = ByteArray(8) { (check[it / 4] ushr (8 * (it % 4))).toByte() }
            return CapCut.hex(first).uppercase(Locale.ROOT) + "-" + CapCut.hex(digest).uppercase(Locale.ROOT)
        }
    }
}
