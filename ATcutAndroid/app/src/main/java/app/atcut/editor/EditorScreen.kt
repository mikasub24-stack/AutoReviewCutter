package app.atcut.editor

import androidx.compose.runtime.SideEffect
import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.compose.foundation.layout.size
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun EditorScreen(vm: EditorViewModel) {
    val context = LocalContext.current
    var tool by remember { mutableStateOf<Tool?>(null) }
    var exportDialog by remember { mutableStateOf(false) }
    var coverDialog by remember { mutableStateOf(false) }
    /** Only the video and the play button. */
    var full by remember { mutableStateOf(false) }

    val media = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia()) { vm.addMedia(it) }
    val picture = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> uri?.let(vm::addOverlay) }
    val music = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let { vm.addAudio(it, loop = true) } }
    val sound = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let { vm.addAudio(it, loop = false) } }
    val microphone = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) vm.startRecording() else vm.message = label("Cần quyền micro để ghi âm", "Recording needs the microphone permission")
    }
    val coverPicture = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> uri?.let(vm::coverFromPicture) }
    val replacement = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> uri?.let(vm::replaceClip) }
    fun addClips() = media.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo))

    /** Opens the editor that belongs to an item: tapping a picked title or caption again does this. */
    fun edit(id: Long) {
        vm.pause()
        vm.selectedId = id
        val layer = vm.layer
        tool = when {
            layer?.kind == LayerKind.BLUR -> Tool.COVER
            layer?.kind == LayerKind.VIDEO -> Tool.OVERLAY
            layer != null -> Tool.TEXT
            vm.caption != null -> Tool.CAPTION_TEXT
            vm.effect != null -> Tool.FX
            else -> tool
        }
    }
    fun tap(id: Long) {
        when {
            vm.selectedId != id -> vm.selectedId = id
            vm.caption != null || vm.effect != null || vm.layer?.kind == LayerKind.TEXT || vm.layer?.kind == LayerKind.BLUR -> edit(id)
            else -> vm.selectedId = null
        }
    }
    fun close() {
        // A caption left empty is a caption taken away.
        if (tool == Tool.CAPTION_TEXT && vm.caption?.text?.isBlank() == true) vm.removeSelected()
        tool = null
        vm.commit()
    }

    // A panel for one kind of item does not stay when another kind is picked.
    LaunchedEffect(vm.selectedId) {
        tool = when (tool) {
            Tool.FADE -> tool.takeIf { vm.sound != null }
            Tool.TEXT -> tool.takeIf { vm.layer != null && vm.layer?.kind != LayerKind.VIDEO }
            Tool.OVERLAY -> tool.takeIf { vm.layer?.kind == LayerKind.VIDEO }
            Tool.CAPTION_TEXT -> tool.takeIf { vm.caption != null }
            else -> tool
        }
    }
    // What is being changed has to be in the picture, or a slider seems to do nothing.
    LaunchedEffect(vm.selectedId, tool) {
        if (tool == null) return@LaunchedEffect
        val id = vm.selectedId ?: return@LaunchedEffect
        if (vm.sound != null) return@LaunchedEffect
        val span = vm.project.span(id) ?: return@LaunchedEffect
        if (vm.positionMs < span.from || vm.positionMs >= span.to) vm.seek(span.from + minOf(600L, (span.to - span.from) / 2))
    }

    val actions = PanelActions(
        close = ::close,
        open = { next ->
            // The tools of a clip keep working on the same one while the playhead runs on.
            if (vm.selectedId == null && next in CLIP_TOOLS) vm.selectedId = vm.current?.id
            tool = next
        },
        pickMusic = { music.launch(arrayOf("audio/*")) },
        pickSound = { sound.launch(arrayOf("audio/*")) },
        record = {
            when {
                vm.recording -> vm.stopRecording()
                context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED -> vm.startRecording()
                else -> microphone.launch(Manifest.permission.RECORD_AUDIO)
            }
        },
        captions = vm::autoCaptions,
        editCaption = { edit(it.id) },
    )

    BackHandler {
        when {
            full -> full = false
            tool != null -> actions.close()
            vm.fxMenu -> vm.fxMenu = false
            vm.selectedId != null -> vm.selectedId = null
            else -> vm.close()
        }
    }

    Column(Modifier.fillMaxSize()) {
        if (!full) Row(Modifier.fillMaxWidth().padding(start = 2.dp, end = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            IconAction(R.drawable.ic_close, label("Về trang đầu", "Back"), vm::close)
            Spacer(Modifier.weight(1f))
            Text(
                shortSideLabel(vm.project.resolution) + "  ▾", color = Color.White, fontSize = 12.sp,
                modifier = Modifier.clip(RoundedCornerShape(8.dp)).background(Raised).clickable { exportDialog = true }.padding(horizontal = 10.dp, vertical = 7.dp),
            )
            Spacer(Modifier.width(8.dp))
            BigButton(label("Xuất", "Export"), { exportDialog = true }, enabled = vm.project.clips.isNotEmpty())
        }

        SideEffect { vm.sizing = tool == Tool.RATIO }
        Preview(
            vm, Modifier.fillMaxWidth().weight(1f),
            hint = if (tool == Tool.RATIO) label("Dùng hai ngón tay để phóng to, thu nhỏ video", "Use two fingers to resize the video") else "",
            onEmpty = ::addClips, onEdit = ::edit,
        )

        Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                IconAction(if (full) R.drawable.ic_close else R.drawable.ic_fullscreen, label("Toàn màn hình", "Full screen"), { full = !full }, vm.project.clips.isNotEmpty())
            }
            IconAction(if (vm.playing) R.drawable.ic_pause else R.drawable.ic_play, label("Phát", "Play"), vm::togglePlay, vm.project.clips.isNotEmpty())
            Row(Modifier.weight(1f), horizontalArrangement = Arrangement.End) {
                IconAction(R.drawable.ic_undo, label("Hoàn tác", "Undo"), vm::undo, vm.canUndo)
                IconAction(R.drawable.ic_redo, label("Làm lại", "Redo"), vm::redo, vm.canRedo)
            }
        }

        if (!full && tool != Tool.MOTION) Timeline(
            vm, Modifier.fillMaxWidth().height(if (tool == null) 232.dp else if (tool == Tool.RATIO) 108.dp else 128.dp),
            onAdd = ::addClips,
            onTransition = { id -> vm.selectedId = id; tool = Tool.TRANSITION },
            onTap = ::tap,
            onCover = { vm.pause(); coverDialog = true },
            onAddAudio = { actions.open(Tool.AUDIO) },
            onAddText = { vm.addText(tr("Nhập chữ", "Your text")); tool = Tool.TEXT },
        )

        val open = tool
        if (full) Unit
        else if (open != null) ToolPanel(vm, open, actions)
        else Toolbar(
            vm, open = actions.open,
            addPicture = { picture.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo)) },
            replace = { replacement.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo)) },
        )
    }

    if (exportDialog) ExportDialog(vm) { exportDialog = false }

    if (coverDialog) AlertDialog(
        onDismissRequest = { coverDialog = false },
        title = { Text(label("Ảnh bìa", "Cover"), fontSize = 18.sp) },
        text = {
            Column {
                if (vm.project.cover.isNotEmpty()) Thumb(vm.project.cover, 0, true, Modifier.size(120.dp, 180.dp).clip(RoundedCornerShape(10.dp)))
                Text(label("Ảnh bìa nằm ở khung hình đầu của video xuất ra.", "The cover is the first frame of the exported video."), color = Muted, fontSize = 12.sp, modifier = Modifier.padding(vertical = 8.dp))
                TextAction(label("Lấy khung hình đang xem", "Use the frame on screen"), { coverDialog = false; vm.coverFromFrame() })
                TextAction(label("Chọn ảnh trong máy", "Choose a picture"), {
                    coverDialog = false
                    coverPicture.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                })
                if (vm.project.cover.isNotEmpty()) TextAction(label("Bỏ ảnh bìa", "Remove the cover"), { coverDialog = false; vm.edit { it.copy(cover = "") } }, Muted)
            }
        },
        confirmButton = { TextAction(label("Xong", "Done"), { coverDialog = false }, Muted) },
    )

    vm.exported?.let { uri ->
        AlertDialog(
            onDismissRequest = { vm.exported = null },
            title = { Text(label("Đã xuất xong", "Export finished")) },
            text = { Text(label("Video nằm trong thư viện, thư mục Movies/ATCut.", "The video is in your gallery, folder Movies/ATCut.")) },
            confirmButton = { TextAction(label("Chia sẻ", "Share"), { share(context, uri) }) },
            dismissButton = { TextAction(label("Xong", "Done"), { vm.exported = null }, Muted) },
        )
    }

    vm.busy?.let { busy ->
        AlertDialog(
            onDismissRequest = {},
            title = { Text(busy.title, fontSize = 17.sp) },
            text = {
                Column {
                    if (busy.progress < 0) LinearProgressIndicator(Modifier.fillMaxWidth(), color = Mint)
                    else {
                        LinearProgressIndicator(progress = { busy.progress / 100f }, modifier = Modifier.fillMaxWidth(), color = Mint)
                        Text("${busy.progress}%", color = Muted, modifier = Modifier.padding(top = 8.dp))
                    }
                }
            },
            confirmButton = { TextAction(label("Huỷ", "Cancel"), vm::cancelBusy, Muted) },
        )
    }
}

/** The panels that change one clip of the main track. */
private val CLIP_TOOLS = setOf(Tool.FILTER, Tool.ADJUST, Tool.MOTION, Tool.TRANSITION, Tool.FRAME, Tool.CUTOUT, Tool.SOUND_FX, Tool.BEAUTY, Tool.ENHANCE)

internal fun shortSideLabel(side: Int) = when (side) {
    1440 -> "2K"
    2160 -> "4K"
    else -> "${side}p"
}

@Composable
private fun Toolbar(vm: EditorViewModel, open: (Tool) -> Unit, addPicture: () -> Unit, replace: () -> Unit) {
    val clip = vm.clip
    val layer = vm.layer
    val sound = vm.sound
    val caption = vm.caption
    val effect = vm.effect
    val soundFile = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> uri?.let(vm::replaceSound) }
    Row(Modifier.fillMaxWidth().background(Panel).horizontalScroll(rememberScrollState()).padding(horizontal = 6.dp, vertical = 4.dp)) {
        if (!vm.fxMenu && (clip != null || layer != null || sound != null || caption != null || effect != null)) {
            ToolButton(R.drawable.ic_back, label("Trở lại", "Back"), { vm.selectedId = null })
        }
        when {
            vm.fxMenu -> {
                fun group(family: Int) {
                    vm.fxMenu = false
                    vm.selectedId = null
                    vm.fxFamily = family
                    open(Tool.FX)
                }
                ToolButton(R.drawable.ic_back, label("Trở lại", "Back"), { vm.fxMenu = false })
                ToolButton(R.drawable.ic_effect, label("Hiệu ứng video", "Video effects"), { group(0) })
                ToolButton(R.drawable.ic_cutout, label("Hiệu ứng cơ thể", "Body effects"), { group(1) })
                ToolButton(R.drawable.ic_filter, label("Phong cách", "Looks"), { group(2) })
            }
            effect != null -> {
                ToolButton(R.drawable.ic_effect, label("Đổi hiệu ứng", "Change effect"), { vm.fxFamily = effect.fx.family; open(Tool.FX) })
                ToolButton(R.drawable.ic_split, label("Cắt đôi", "Split"), vm::splitSelected)
                ToolButton(R.drawable.ic_duplicate, label("Nhân bản", "Copy"), vm::duplicateSelected)
                ToolButton(R.drawable.ic_delete, label("Xoá", "Delete"), vm::removeSelected)
            }
            clip != null -> {
                ToolButton(R.drawable.ic_split, label("Cắt đôi", "Split"), vm::splitSelected)
                ToolButton(R.drawable.ic_speed, label("Tốc độ", "Speed"), { open(Tool.SPEED) }, enabled = !clip.image)
                ToolButton(R.drawable.ic_volume, label("Âm lượng", "Volume"), { open(Tool.VOLUME) }, enabled = clip.hasAudio)
                ToolButton(R.drawable.ic_voice, label("Đổi giọng", "Voice FX"), { open(Tool.SOUND_FX) }, enabled = clip.hasAudio && !clip.image,
                    active = clip.voiceFx != VoiceFx.NONE || clip.pitch != 0f || clip.denoise)
                ToolButton(R.drawable.ic_adjust, label("Chỉnh màu", "Adjust"), { open(Tool.ADJUST) })
                ToolButton(R.drawable.ic_filter, label("Bộ lọc", "Filters"), { open(Tool.FILTER) })
                ToolButton(R.drawable.ic_beauty, label("Làm đẹp", "Retouch"), { open(Tool.BEAUTY) }, active = clip.beauty != Beauty())
                ToolButton(R.drawable.ic_enhance, label("Chất lượng video", "Enhance"), { open(Tool.ENHANCE) }, active = clip.enhance != Enhance())
                ToolButton(R.drawable.ic_cutout, label("Xoá nền", "Remove BG"), { open(Tool.CUTOUT) }, active = clip.cutout != Cutout.NONE)
                ToolButton(R.drawable.ic_crop, label("Phóng, cắt", "Zoom, crop"), { open(Tool.FRAME) })
                ToolButton(R.drawable.ic_silence, label("Cắt lặng", "Cut silence"), { vm.cutSilence(all = false) }, enabled = clip.hasAudio && !clip.image)
                ToolButton(R.drawable.ic_effect, label("Hiệu ứng", "Effects"), { vm.fxMenu = true })
                ToolButton(R.drawable.ic_motion, label("Hiệu ứng động", "Animation"), { open(Tool.MOTION) }, active = clip.animIn != ClipAnim.NONE || clip.animOut != ClipAnim.NONE || clip.motion != Motion.NONE)
                ToolButton(R.drawable.ic_transition, label("Chuyển cảnh", "Transition"), { open(Tool.TRANSITION) })
                ToolButton(R.drawable.ic_cut_left, label("Cắt trái", "Cut left"), { vm.edit { it.cutSide(vm.positionMs, keepRight = true) } })
                ToolButton(R.drawable.ic_cut_right, label("Cắt phải", "Cut right"), { vm.edit { it.cutSide(vm.positionMs, keepRight = false) } })
                ToolButton(R.drawable.ic_rotate, label("Xoay", "Rotate"), { vm.setClip { it.copy(rotation = (it.rotation + 90) % 360) } })
                ToolButton(R.drawable.ic_mirror, label("Lật", "Mirror"), { vm.setClip { it.copy(mirror = !it.mirror) } }, active = clip.mirror)
                ToolButton(R.drawable.ic_freeze, label("Đóng băng", "Freeze"), vm::freeze, enabled = !clip.image)
                ToolButton(R.drawable.ic_extract, label("Tách tiếng", "Extract"), vm::extractAudio, enabled = clip.hasAudio && !clip.image)
                ToolButton(R.drawable.ic_duplicate, label("Nhân bản", "Copy"), { vm.edit { it.duplicate(clip.id) } })
                ToolButton(R.drawable.ic_replace, label("Đổi tệp", "Replace"), replace)
                ToolButton(R.drawable.ic_photo, label("Lưu ảnh", "Save frame"), vm::saveFrame)
                ToolButton(R.drawable.ic_left, label("Sang trái", "Move left"), { vm.edit { it.move(clip.id, -1) } })
                ToolButton(R.drawable.ic_right, label("Sang phải", "Move right"), { vm.edit { it.move(clip.id, 1) } })
                ToolButton(R.drawable.ic_delete, label("Xoá", "Delete"), { vm.edit { it.remove(clip.id) } })
            }
            caption != null -> {
                ToolButton(R.drawable.ic_text, label("Sửa chữ", "Edit text"), { open(Tool.CAPTION_TEXT) })
                ToolButton(R.drawable.ic_split, label("Cắt đôi", "Split"), vm::splitSelected)
                ToolButton(R.drawable.ic_caption, label("Kiểu chữ", "Style"), { open(Tool.CAPTION_STYLE) })
                ToolButton(R.drawable.ic_voice, label("Đọc chữ", "Read aloud"), { open(Tool.VOICE) })
                ToolButton(R.drawable.ic_duplicate, label("Nhân bản", "Copy"), vm::duplicateSelected)
                ToolButton(R.drawable.ic_delete, label("Xoá", "Delete"), vm::removeSelected)
            }
            layer != null && layer.kind == LayerKind.VIDEO -> {
                fun panel(tab: Int) {
                    vm.overlayTab = tab
                    open(Tool.OVERLAY)
                }
                ToolButton(R.drawable.ic_split, label("Cắt đôi", "Split"), vm::splitSelected)
                ToolButton(R.drawable.ic_volume, label("Âm lượng", "Volume"), { panel(OVERLAY_SOUND) }, enabled = layer.hasAudio)
                ToolButton(R.drawable.ic_blend, label("Hoà trộn", "Blend"), { panel(OVERLAY_BLEND) }, active = layer.blend != Blend.NORMAL || layer.alpha < 1f)
                ToolButton(R.drawable.ic_motion, label("Hiệu ứng động", "Animation"), { panel(OVERLAY_ANIMATION) }, active = layer.anim != Anim.NONE || layer.animOut != Anim.NONE || layer.loop != Loop.NONE)
                ToolButton(R.drawable.ic_cutout, label("Phông xanh", "Green screen"), { panel(OVERLAY_SCREEN) }, active = layer.chroma != 0)
                ToolButton(R.drawable.ic_crop, label("Cỡ và chỗ", "Size"), { panel(OVERLAY_PLACE) })
                ToolButton(R.drawable.ic_keyframe, label("Khung chính", "Keyframe"), vm::toggleKey, active = layer.keyNear(vm.positionMs) != null)
                ToolButton(R.drawable.ic_cut_left, label("Bắt đầu đây", "Start here"), { vm.edit { p -> p.dragged(layer.id, -1, vm.positionMs.coerceAtMost(layer.endMs - MIN_ITEM_MS) - layer.startMs) } })
                ToolButton(R.drawable.ic_cut_right, label("Kết thúc đây", "End here"), { vm.edit { p -> p.dragged(layer.id, 1, vm.positionMs - layer.endMs) } })
                ToolButton(R.drawable.ic_duplicate, label("Nhân bản", "Copy"), { vm.edit { it.duplicate(layer.id) } })
                ToolButton(R.drawable.ic_delete, label("Xoá", "Delete"), { vm.edit { it.remove(layer.id) } })
            }
            layer != null -> {
                ToolButton(R.drawable.ic_text, label("Chỉnh sửa", "Edit"), { open(if (layer.kind == LayerKind.BLUR) Tool.COVER else Tool.TEXT) })
                ToolButton(R.drawable.ic_split, label("Cắt đôi", "Split"), vm::splitSelected)
                ToolButton(R.drawable.ic_keyframe, label("Khung chính", "Keyframe"), vm::toggleKey, active = layer.keyNear(vm.positionMs) != null)
                ToolButton(R.drawable.ic_ratio, label("Cả video", "Whole video"), {
                    vm.edit { p -> p.updateLayer(layer.id) { it.copy(startMs = 0, durationMs = p.durationMs.coerceAtLeast(200)) } }
                })
                if (layer.kind == LayerKind.TEXT) ToolButton(R.drawable.ic_voice, label("Đọc chữ", "Read aloud"), { open(Tool.VOICE) })
                ToolButton(R.drawable.ic_cut_left, label("Bắt đầu đây", "Start here"), {
                    vm.edit { p -> p.updateLayer(layer.id) { val at = vm.positionMs.coerceAtMost(it.endMs - 200); it.copy(startMs = at, durationMs = it.endMs - at) } }
                })
                ToolButton(R.drawable.ic_cut_right, label("Kết thúc đây", "End here"), {
                    vm.edit { p -> p.updateLayer(layer.id) { it.copy(durationMs = (vm.positionMs - it.startMs).coerceAtLeast(200)) } }
                })
                ToolButton(R.drawable.ic_duplicate, label("Nhân bản", "Copy"), { vm.edit { it.duplicate(layer.id) } })
                ToolButton(R.drawable.ic_delete, label("Xoá", "Delete"), { vm.edit { it.remove(layer.id) } })
            }
            sound != null -> {
                ToolButton(R.drawable.ic_split, label("Cắt đôi", "Split"), vm::splitSelected)
                ToolButton(R.drawable.ic_volume, label("Âm lượng", "Volume"), { open(Tool.VOLUME) })
                ToolButton(R.drawable.ic_voice, label("Đổi giọng", "Voice FX"), { open(Tool.SOUND_FX) },
                    active = sound.voiceFx != VoiceFx.NONE || sound.pitch != 0f || sound.denoise)
                ToolButton(R.drawable.ic_speed, label("Tốc độ", "Speed"), { open(Tool.SPEED) })
                ToolButton(R.drawable.ic_fade, label("Mờ dần", "Fade"), { open(Tool.FADE) })
                ToolButton(R.drawable.ic_redo, label("Lặp lại", "Loop"), {
                    vm.edit { p -> p.updateSound(sound.id) { it.copy(loop = !it.loop, untilMs = 0) } }
                }, active = sound.loop)
                ToolButton(R.drawable.ic_replace, label("Đổi tệp", "Replace"), { soundFile.launch(arrayOf("audio/*")) })
                ToolButton(R.drawable.ic_duplicate, label("Nhân bản", "Copy"), vm::duplicateSelected)
                ToolButton(R.drawable.ic_delete, label("Xoá", "Delete"), vm::removeSelected)
            }
            else -> {
                val any = vm.project.clips.isNotEmpty()
                ToolButton(R.drawable.ic_split, label("Sửa đoạn", "Edit clip"), { vm.selectedId = vm.current?.id }, enabled = any)
                ToolButton(R.drawable.ic_music, label("Âm thanh", "Audio"), { open(Tool.AUDIO) }, enabled = any)
                ToolButton(R.drawable.ic_text, label("Chữ", "Text"), { vm.addText(tr("Nhập chữ", "Your text")); open(Tool.TEXT) }, enabled = any)
                ToolButton(R.drawable.ic_sticker, label("Nhãn dán", "Stickers"), { open(Tool.STICKER) }, enabled = any)
                ToolButton(R.drawable.ic_overlay, label("Lớp phủ", "Overlay"), addPicture, enabled = any)
                ToolButton(R.drawable.ic_caption, label("Phụ đề", "Captions"), { open(Tool.CAPTIONS) }, enabled = any)
                ToolButton(R.drawable.ic_filter, label("Bộ lọc", "Filters"), { open(Tool.FILTER) }, enabled = any)
                ToolButton(R.drawable.ic_adjust, label("Chỉnh màu", "Adjust"), { open(Tool.ADJUST) }, enabled = any)
                ToolButton(R.drawable.ic_beauty, label("Làm đẹp", "Retouch"), { vm.selectedId = vm.current?.id; open(Tool.BEAUTY) }, enabled = any)
                ToolButton(R.drawable.ic_enhance, label("Chất lượng video", "Enhance"), { vm.selectedId = vm.current?.id; open(Tool.ENHANCE) }, enabled = any)
                ToolButton(R.drawable.ic_effect, label("Hiệu ứng", "Effects"), { vm.fxMenu = true }, enabled = any)
                ToolButton(R.drawable.ic_ratio, label("Khung hình", "Ratio"), { open(Tool.RATIO) })
                ToolButton(R.drawable.ic_image, label("Nền", "Background"), { open(Tool.RATIO) })
                ToolButton(R.drawable.ic_cutout, label("Xoá nền", "Remove BG"), { vm.selectedId = vm.current?.id; open(Tool.CUTOUT) }, enabled = any)
                ToolButton(R.drawable.ic_blur, label("Che mờ", "Hide"), { vm.addCover(); open(Tool.COVER) }, enabled = any)
                ToolButton(R.drawable.ic_crop, label("Phóng, cắt", "Zoom, crop"), { vm.selectedId = vm.current?.id; open(Tool.FRAME) }, enabled = any)
                ToolButton(R.drawable.ic_silence, label("Cắt lặng", "Cut silence"), { vm.cutSilence(all = true) }, enabled = any)
                ToolButton(R.drawable.ic_photo, label("Lưu ảnh", "Save frame"), vm::saveFrame, enabled = any)
                ToolButton(R.drawable.ic_template, label("Lưu mẫu", "Save template"), { vm.saveAsTemplate() }, enabled = any)
            }
        }
    }
}

@Composable
private fun ExportDialog(vm: EditorViewModel, onDone: () -> Unit) {
    var quality by remember { mutableIntStateOf(Prefs.quality) }
    AlertDialog(
        onDismissRequest = onDone,
        title = { Text(label("Xuất video", "Export video"), fontSize = 18.sp, fontWeight = FontWeight.Bold) },
        text = {
            Column {
                Text(label("Độ phân giải", "Resolution"), color = Muted, fontSize = 12.sp)
                Row(Modifier.horizontalScroll(rememberScrollState()).padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    for (side in intArrayOf(720, 1080, 1440, 2160)) Chip(shortSideLabel(side), vm.project.resolution == side) { vm.edit { it.copy(resolution = side) } }
                }
                Spacer(Modifier.height(6.dp))
                Text(label("Chất lượng", "Quality"), color = Muted, fontSize = 12.sp)
                Row(Modifier.padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(label("Nhẹ", "Small"), label("Chuẩn", "Normal"), label("Đẹp", "Best")).forEachIndexed { i, t -> Chip(t, quality == i) { quality = i } }
                }
                val (w, h) = vm.project.outputSize(vm.project.resolution)
                val fps = Prefs.fps
                Text("$w × $h" + (if (fps > 0) " · $fps fps" else "") + " · H.264 · MP4", color = Muted, fontSize = 12.sp)
                Spacer(Modifier.height(10.dp))
                Text(label("Chỉ xuất phụ đề", "Captions only"), color = Muted, fontSize = 12.sp)
                Row(Modifier.padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Chip(label("Tệp .srt", ".srt file"), false) { onDone(); vm.exportSubtitles(plain = false) }
                    Chip(label("Tệp .txt", ".txt file"), false) { onDone(); vm.exportSubtitles(plain = true) }
                }
            }
        },
        confirmButton = { BigButton(label("Xuất", "Export"), { onDone(); vm.export(quality) }, enabled = vm.project.clips.isNotEmpty()) },
        dismissButton = { Box { TextAction(label("Huỷ", "Cancel"), onDone, Muted) } },
    )
}

private fun share(context: Context, uri: android.net.Uri) {
    val send = Intent(Intent.ACTION_SEND).setType("video/mp4").putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    context.startActivity(Intent.createChooser(send, null))
}
