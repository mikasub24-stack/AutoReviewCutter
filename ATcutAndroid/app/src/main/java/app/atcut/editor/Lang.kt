package app.atcut.editor

import android.content.Context
import org.json.JSONObject
import java.util.Locale

/*
 * Interface languages. Vietnamese and English are written where they are used;
 * the others are looked up by the English text in assets/i18n.json.
 */

private var words: Map<String, Map<String, String>> = emptyMap()

fun loadWords(context: Context) {
    words = runCatching {
        val root = JSONObject(context.assets.open("i18n.json").use { it.readBytes().decodeToString() })
        val columns = root.getJSONArray("languages")
        val rows = root.getJSONObject("words")
        val keys = rows.keys().asSequence().toList()
        (0 until columns.length()).associate { i -> columns.getString(i) to keys.associateWith { rows.getJSONArray(it).getString(i) } }
    }.getOrDefault(emptyMap())
}

fun languageCode(): String {
    val code = if (Ui.language == "auto") Locale.getDefault().language else Ui.language
    // Android still reports Indonesian by its old code.
    return if (code == "in") "id" else code
}

fun tr(vi: String, en: String): String = when (val code = languageCode()) {
    "vi" -> vi
    "en" -> en
    else -> words[code]?.get(en) ?: en
}
