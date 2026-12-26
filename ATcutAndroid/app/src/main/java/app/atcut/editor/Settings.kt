package app.atcut.editor

import android.content.Context
import android.content.SharedPreferences
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.io.File

/* What the person chose once and for all: language, colours, defaults for new videos. */

/** The part of the settings the screen redraws for. */
object Ui {
    var language by mutableStateOf("auto")
    var accent by mutableIntStateOf(0)
    var backdrop by mutableIntStateOf(0)
}

val LANGUAGES = listOf(
    "auto" to "Auto", "vi" to "Tiếng Việt", "en" to "English", "zh" to "中文", "ja" to "日本語",
    "ko" to "한국어", "th" to "ไทย", "id" to "Indonesia", "es" to "Español",
)

val ACCENTS = listOf(
    Color(0xFF2FE0C8) to Color(0xFF3B82F6), Color(0xFF5AA9FF) to Color(0xFF8B5CF6), Color(0xFFC084FC) to Color(0xFFFF6FB5),
    Color(0xFFFFA53D) to Color(0xFFFF4D5E), Color(0xFFFF7AB8) to Color(0xFFB57CFF), Color(0xFF5BE37D) to Color(0xFF2FC6E0),
    Color(0xFFFFD84D) to Color(0xFFFF8A34),
)

/** Window, panel and raised surface. */
class Backdrop(val vi: String, val en: String, val bg: Color, val panel: Color, val raised: Color)

val BACKDROPS = listOf(
    Backdrop("Tối", "Dark", Color(0xFF0B0C0E), Color(0xFF16171B), Color(0xFF26282E)),
    Backdrop("Đen tuyền", "Black", Color(0xFF000000), Color(0xFF0D0D0F), Color(0xFF1C1D21)),
    Backdrop("Xanh đêm", "Midnight", Color(0xFF0A0F1E), Color(0xFF131A2E), Color(0xFF222B45)),
    Backdrop("Xám than", "Graphite", Color(0xFF191A1D), Color(0xFF232428), Color(0xFF34363C)),
)

object Prefs {
    private lateinit var store: SharedPreferences

    fun init(context: Context) {
        store = context.getSharedPreferences("atcut", Context.MODE_PRIVATE)
        Ui.language = store.getString("language", "auto")!!
        Ui.accent = store.getInt("accent", 0).coerceIn(ACCENTS.indices)
        Ui.backdrop = store.getInt("backdrop", 0).coerceIn(BACKDROPS.indices)
    }

    fun setLanguage(code: String) {
        Ui.language = code
        store.edit().putString("language", code).apply()
    }

    fun setAccent(index: Int) {
        Ui.accent = index
        store.edit().putInt("accent", index).apply()
    }

    fun setBackdrop(index: Int) {
        Ui.backdrop = index
        store.edit().putInt("backdrop", index).apply()
    }

    var ratio: Ratio
        get() = Ratio.entries.firstOrNull { it.name == store.getString("ratio", null) } ?: Ratio.PORTRAIT
        set(v) = store.edit().putString("ratio", v.name).apply()
    var resolution: Int
        get() = store.getInt("resolution", 1080)
        set(v) = store.edit().putInt("resolution", v).apply()
    var quality: Int
        get() = store.getInt("quality", 1)
        set(v) = store.edit().putInt("quality", v).apply()

    /** 0 keeps the frame rate of the videos. */
    var fps: Int
        get() = store.getInt("fps", 0)
        set(v) = store.edit().putInt("fps", v).apply()
    var photoSeconds: Int
        get() = store.getInt("photoSeconds", 3)
        set(v) = store.edit().putInt("photoSeconds", v).apply()

    /** The language spoken in the videos, for captions. */
    var captionLanguage: String
        get() = store.getString("spoken", "auto")!!
        set(v) = store.edit().putString("spoken", v).apply()
}

@Composable
private fun Section(title: String) {
    Text(title, color = Color.White, fontSize = 14.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 16.dp, top = 18.dp, bottom = 6.dp))
}

private fun megabytes(dir: File): Long = dir.walkTopDown().filter { it.isFile }.sumOf { it.length() } / (1024 * 1024)

@Composable
fun SettingsScreen(onClose: () -> Unit) {
    val context = LocalContext.current
    BackHandler(onBack = onClose)
    // Plain preferences do not redraw by themselves.
    var changed by remember { mutableIntStateOf(0) }
    fun set(change: () -> Unit) {
        change()
        changed++
    }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(start = 2.dp), verticalAlignment = Alignment.CenterVertically) {
            IconAction(R.drawable.ic_back, label("Trở lại", "Back"), onClose)
            Text(label("Cài đặt", "Settings"), color = Color.White, fontSize = 18.sp, fontWeight = FontWeight.Bold)
        }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            // Reading the counter makes this part redraw after a change.
            val tick = changed
            Section(label("Ngôn ngữ giao diện", "App language"))
            ChipRow { LANGUAGES.forEach { (code, title) -> Chip(if (code == "auto") label("Theo máy", "System") else title, Ui.language == code) { Prefs.setLanguage(code) } } }

            Section(label("Màu chủ đạo", "Accent colour"))
            ChipRow {
                ACCENTS.forEachIndexed { i, pair ->
                    Box(
                        Modifier.size(38.dp).clip(CircleShape).border(2.dp, if (Ui.accent == i) Color.White else Color.Transparent, CircleShape)
                            .clickable { Prefs.setAccent(i) }.padding(5.dp).clip(CircleShape).background(Brush.linearGradient(listOf(pair.first, pair.second))),
                    )
                }
            }
            Section(label("Nền giao diện", "Background"))
            ChipRow { BACKDROPS.forEachIndexed { i, b -> Chip(label(b.vi, b.en), Ui.backdrop == i) { Prefs.setBackdrop(i) } } }

            Section(label("Khung hình của dự án mới", "Ratio of new projects"))
            ChipRow { Ratio.entries.forEach { r -> Chip(r.label, tick >= 0 && Prefs.ratio == r) { set { Prefs.ratio = r } } } }

            Section(label("Độ phân giải xuất", "Export resolution"))
            ChipRow { for (side in intArrayOf(720, 1080, 1440, 2160)) Chip(shortSideLabel(side), tick >= 0 && Prefs.resolution == side) { set { Prefs.resolution = side } } }

            Section(label("Số khung hình mỗi giây khi xuất", "Export frame rate"))
            ChipRow { for (f in intArrayOf(0, 30, 24)) Chip(if (f == 0) label("Theo video gốc", "Same as video") else "$f fps", tick >= 0 && Prefs.fps == f) { set { Prefs.fps = f } } }

            Section(label("Chất lượng xuất", "Export quality"))
            ChipRow {
                listOf(label("Nhẹ", "Small"), label("Chuẩn", "Normal"), label("Đẹp", "Best")).forEachIndexed { i, t ->
                    Chip(t, tick >= 0 && Prefs.quality == i) { set { Prefs.quality = i } }
                }
            }

            Section(label("Thời lượng của ảnh thêm vào", "Length of an added photo"))
            ChipRow { for (s in intArrayOf(2, 3, 5, 10)) Chip("${s}s", tick >= 0 && Prefs.photoSeconds == s) { set { Prefs.photoSeconds = s } } }

            Section(label("Bộ nhớ", "Storage"))
            val cache = remember(changed) { megabytes(context.cacheDir) }
            ChipRow {
                Chip(label("Xoá tệp tạm", "Clear temporary files") + " ($cache MB)", false) {
                    set { context.cacheDir.listFiles()?.forEach { it.deleteRecursively() } }
                }
            }

            Section(label("Quyền riêng tư", "Privacy"))
            Text(
                label(
                    "Video được dựng ngay trên máy. Riêng phụ đề tự động, giọng đọc và dịch phụ đề cần mạng: tiếng hoặc chữ được gửi tới máy chủ xử lý.",
                    "Videos are edited on your phone. Auto captions, voices and caption translation need the internet: the sound or text is sent to a processing server.",
                ),
                color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 16.dp),
            )

            Section(label("Giới thiệu", "About"))
            val version = remember { runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull().orEmpty() }
            Text("ATCut $version", color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 16.dp))
            Spacer(Modifier.height(30.dp))
        }
    }
}
