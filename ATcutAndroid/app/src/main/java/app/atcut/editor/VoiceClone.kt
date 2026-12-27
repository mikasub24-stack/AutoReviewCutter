package app.atcut.editor

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.material3.TextFieldDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

/* The voices that run on the phone: fetching them once, picking one, and copying a voice from a recording. */
@Composable
fun PhoneVoices(vm: EditorViewModel, selected: Voice?, onPick: (Voice) -> Unit) {
    val studio = vm.studio
    var copying by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { studio.refresh() }
    DisposableEffect(Unit) { onDispose { studio.rest() } }
    val voices = studio.voices
    if (voices == null) {
        Text(
            tr("Giọng đọc chạy ngay trên máy và nhân bản được giọng của bạn. Tải một lần, sau đó không cần mạng.",
                "Voices that run on the phone, including a copy of yours. Fetched once, then no internet is needed."),
            color = Muted, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp),
        )
        BigButton(
            tr("Tải bộ giọng", "Download the voices") + " (${LocalVoices.DOWNLOAD_MB} MB)", vm::installPhoneVoices,
            Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 4.dp),
        )
        return
    }
    if (copying) {
        CopyVoice(vm) { made ->
            copying = false
            made?.let(onPick)
        }
        return
    }
    ChipRow {
        Chip("+ " + tr("Nhân bản giọng", "Copy a voice"), false) { copying = true }
        if (selected != null && selected.type.startsWith(LocalVoices.PREFIX + "mine-")) {
            Chip(tr("Xóa giọng này", "Delete this voice"), false) { vm.removeVoice(selected) }
        }
    }
    LazyVerticalGrid(
        GridCells.Adaptive(132.dp), Modifier.height(132.dp).padding(horizontal = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(voices, key = { it.type }) { v ->
            val mark = if (v.type.startsWith(LocalVoices.PREFIX + "mine-")) "★ " else ""
            Chip((if (vm.previewing == v.type) "… " else if (selected == v) "▶ " else "") + mark + v.name, selected == v) {
                onPick(v)
                vm.previewVoice(v)
            }
        }
    }
}

/** The form for a new voice. [done] gets the voice, or null when the person goes back. */
@Composable
private fun CopyVoice(vm: EditorViewModel, done: (Voice?) -> Unit) {
    val studio = vm.studio
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var name by remember { mutableStateOf("") }
    var allowed by remember { mutableStateOf(false) }
    fun record() {
        vm.stopVoicePreview()
        if (!studio.startRecording()) vm.message = tr("Không ghi âm được", "Could not record")
    }
    val microphone = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { if (it) record() }
    val file = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) scope.launch { if (!studio.read(uri)) vm.message = tr("Tệp này không có tiếng", "This file has no sound") }
    }
    Column(Modifier.height(230.dp).verticalScroll(rememberScrollState())) {
        Text(
            tr("Ghi 5–15 giây ở chỗ yên tĩnh, đọc to và rõ. Ví dụ: “Chào mọi người, hôm nay mình sẽ kể cho các bạn nghe một câu chuyện thú vị.”",
                "Record 5–15 seconds somewhere quiet, reading clearly. For example: “Hello everyone, today I am going to tell you an interesting story.”"),
            color = Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 14.dp, vertical = 4.dp),
        )
        val sample = studio.sample
        ChipRow {
            if (studio.recording) {
                Chip("■ " + tr("Dừng", "Stop") + " (${studio.seconds}s)", true) { studio.stopRecording() }
            } else {
                Chip("● " + tr("Ghi âm", "Record"), false) {
                    if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) record()
                    else microphone.launch(Manifest.permission.RECORD_AUDIO)
                }
                Chip(tr("Chọn tệp", "Choose a file"), false) { file.launch(arrayOf("audio/*", "video/*")) }
                if (sample != null) Chip("▶ " + tr("Nghe lại", "Listen") + " (${sample.seconds}s)", false) { studio.playSample() }
                Chip(tr("Quay lại", "Back"), false) { done(null) }
            }
        }
        TextField(
            value = name,
            onValueChange = { name = it.take(30) },
            placeholder = { Text(tr("Tên giọng", "Name of the voice"), color = Muted) },
            singleLine = true,
            colors = TextFieldDefaults.colors(focusedContainerColor = Raised, unfocusedContainerColor = Raised, focusedTextColor = Color.White, unfocusedTextColor = Color.White),
            modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 2.dp),
        )
        ChipRow {
            Chip((if (allowed) "☑ " else "☐ ") + tr("Giọng của tôi, hoặc người đó đã đồng ý", "My voice, or its owner agreed"), allowed) { allowed = !allowed }
        }
        BigButton(
            tr("Tạo giọng", "Make the voice"),
            { sample?.let { vm.cloneVoice(name.trim().ifEmpty { tr("Giọng của tôi", "My voice") }, it, done) } },
            Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 4.dp),
            enabled = allowed && sample != null && !studio.recording,
        )
    }
}
