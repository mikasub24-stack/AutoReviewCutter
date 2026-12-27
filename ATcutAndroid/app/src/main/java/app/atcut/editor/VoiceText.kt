package app.atcut.editor

/*
 * Cuts a text into the pieces the on-device voice reads one at a time, the way VieNeu-TTS does it:
 * sentences are written out as words first, then packed up to [MAX] characters, with a pause between pieces.
 */
object VoiceText {
    const val MAX = 140
    private const val MIN = 20

    /** A piece to read and the silence wanted before it, in seconds. */
    data class Piece(val text: String, val pauseBefore: Float)

    fun sentences(paragraph: String): List<String> =
        paragraph.split(Regex("(?<=[.!?…])\\s+")).map { it.trim() }.filter { it.isNotEmpty() }

    /** [normalize] writes numbers and dates out; [settle] fixes the last punctuation mark of a piece. */
    fun pieces(text: String, normalize: (String) -> String, settle: (String) -> String): List<Piece> {
        val chunks = mutableListOf<String>()
        val gaps = mutableListOf<Boolean>()   // true: a new paragraph begins between chunk i and i + 1
        for (paragraph in text.split(Regex("[\\r\\n]+")).filter { it.isNotBlank() }) {
            val packed = pack(sentences(paragraph).map(normalize))
            if (packed.isEmpty()) continue
            if (chunks.isNotEmpty()) gaps += true
            packed.forEachIndexed { i, chunk ->
                if (i > 0) gaps += false
                chunks += chunk
            }
        }
        val settled = chunks.map(settle).toMutableList()
        // A piece of a word or two on its own comes out badly: join it to a neighbour.
        while (settled.size > 1) {
            val i = settled.indices.filter { settled[it].length < MIN }.minByOrNull { settled[it].length } ?: break
            val right = i < settled.lastIndex && (i == 0 || !gaps[i] || gaps[i - 1])
            val first = if (right) i else i - 1
            settled[first] = settled[first] + " " + settled.removeAt(first + 1)
            gaps.removeAt(first)
        }
        return settled.mapIndexed { i, chunk ->
            val pause = when {
                i == 0 -> 0f
                gaps[i - 1] -> 0.7f
                settled[i - 1].trimEnd().lastOrNull() in listOf('.', '!', '?') -> 0.5f
                else -> 0.3f
            }
            Piece(chunk, pause)
        }
    }

    /** Sentences packed into pieces no longer than [MAX]; a longer sentence is cut at commas, then between words. */
    fun pack(sentences: List<String>): List<String> {
        val out = mutableListOf<String>()
        var buffer = ""
        fun add(part: String) {
            if (buffer.isNotEmpty() && buffer.length + 1 + part.length > MAX) {
                out += buffer
                buffer = ""
            }
            buffer = if (buffer.isEmpty()) part else "$buffer $part"
        }
        for (sentence in sentences.map { it.trim() }.filter { it.isNotEmpty() }) {
            if (sentence.length <= MAX) {
                add(sentence)
                continue
            }
            for (part in sentence.split(Regex("(?<=[,;:\\-–—])\\s+"))) {
                if (part.length <= MAX) add(part.trim()) else for (word in part.split(' ').filter { it.isNotEmpty() }) add(word)
            }
        }
        if (buffer.isNotEmpty()) out += buffer
        return out
    }
}
