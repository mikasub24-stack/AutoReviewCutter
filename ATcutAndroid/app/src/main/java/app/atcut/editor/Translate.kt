package app.atcut.editor

import org.json.JSONArray
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/* Translates caption lines with Google Translate's public web endpoint. Only the text of the captions is sent. */
/** The server refused: usually too many requests from one address. */
class TranslateRefused(val code: Int) : Exception("HTTP $code")

object Translator {
    private const val BATCH = 1500

    /** One translated line for every line given. Blocking. */
    fun translate(lines: List<String>, target: String, progress: (Int) -> Unit = {}): List<String> {
        val out = ArrayList<String>(lines.size)
        var from = 0
        while (from < lines.size) {
            var to = from + 1
            var size = lines[from].length
            while (to < lines.size && size + lines[to].length < BATCH) size += lines[to++].length
            val part = lines.subList(from, to).map { it.replace('\n', ' ') }
            val joined = request(part.joinToString("\n"), target).split('\n').map { it.trim() }
            // The service usually keeps one line per line; when it does not, ask line by line.
            out += if (joined.size == part.size) joined else part.map { request(it, target).trim() }
            from = to
            progress(to * 100 / lines.size)
        }
        return out
    }

    /** The answer is nested arrays: [[["translated","original",…],…],…]. */
    fun parse(body: String): String {
        val parts = JSONArray(body).getJSONArray(0)
        return (0 until parts.length()).joinToString("") { parts.getJSONArray(it).getString(0) }
    }

    private fun request(text: String, target: String): String {
        val url = URL("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=$target&dt=t&q=" + URLEncoder.encode(text, "UTF-8"))
        val connection = url.openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 15_000
            connection.readTimeout = 20_000
            connection.setRequestProperty("User-Agent", "Mozilla/5.0")
            if (connection.responseCode != 200) throw TranslateRefused(connection.responseCode)
            return parse(connection.inputStream.use { it.readBytes().decodeToString() })
        } finally {
            connection.disconnect()
        }
    }
}
