package app.atcut.editor

/** Vietnamese text to phonemes (sea-g2p by Pham Nguyen Ngoc Bao, Apache-2.0), through native/g2p. */
object SeaG2p {
    /** Loading fails on a build without the library; the on-device voices are then not offered. */
    val available: Boolean by lazy { runCatching { System.loadLibrary("atcutg2p") }.isSuccess }

    @JvmStatic
    external fun open(path: String): Long

    @JvmStatic
    external fun normalize(handle: Long, text: String, punc: Boolean): String

    @JvmStatic
    external fun phonemize(handle: Long, text: String): String

    @JvmStatic
    external fun puncNorm(text: String): String

    @JvmStatic
    external fun close(handle: Long)
}
