package app.autostudio.editor

import android.content.Intent
import android.net.Uri
import android.view.SurfaceView
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun EditorScreen(model: EditorViewModel) {
    var tool by remember { mutableStateOf<Tool?>(null) }
    var askNew by remember { mutableStateOf(false) }

    val videos = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia()) { model.addVideos(it) }
    val music = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? -> uri?.let(model::setMusic) }
    val addVideos = {
        model.pause()
        videos.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.VideoOnly))
    }
    val pickMusic = {
        model.pause()
        music.launch(arrayOf("audio/*"))
    }
    val open = { next: Tool ->
        model.pause()
        if (next.forClip) model.current?.let { model.selectedId = it.id }
        tool = next
    }
    val close = {
        model.commit()
        tool = null
    }
    BackHandler(enabled = tool != null) { close() }

    Column(Modifier.fillMaxSize().background(Bg).safeDrawingPadding()) {
        TopBar(model, onNew = { askNew = true })
        Preview(model, addVideos, Modifier.weight(1f).fillMaxWidth())
        Transport(model)
        Timeline(
            model,
            onAdd = addVideos,
            onTransition = { id -> model.selectedId = id; open(Tool.TRANSITION) },
            onMusic = { open(Tool.MUSIC) },
        )
        val active = tool
        if (active != null && (!active.forClip || model.current != null)) {
            ToolPanel(model, active, onPickMusic = pickMusic, onClose = { close() })
        } else {
            Toolbar(model, addVideos) { open(it) }
        }
    }

    if (askNew) {
        AlertDialog(
            onDismissRequest = { askNew = false },
            text = { Text(stringResource(R.string.new_project_ask)) },
            confirmButton = { TextButton(onClick = { askNew = false; tool = null; model.newProject() }) { Text(stringResource(R.string.yes)) } },
            dismissButton = { TextButton(onClick = { askNew = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
    ExportDialogs(model)
    model.message?.let { text ->
        AlertDialog(
            onDismissRequest = { model.message = null },
            text = { Text(text) },
            confirmButton = { TextButton(onClick = { model.message = null }) { Text(stringResource(R.string.yes)) } },
        )
    }
}

@Composable
private fun TopBar(model: EditorViewModel, onNew: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        IconAction(R.drawable.ic_new, stringResource(R.string.new_project), enabled = model.project.clips.isNotEmpty(), onClick = onNew)
        Text("Auto Studio", fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 4.dp))
        Spacer(Modifier.weight(1f))
        Chip(if (model.project.hd) "1080p" else "720p", false) { model.edit { it.copy(hd = !it.hd) } }
        Button(
            onClick = model::export,
            enabled = model.project.clips.isNotEmpty() && model.exportProgress == null,
            modifier = Modifier.padding(horizontal = 8.dp),
        ) { Text(stringResource(R.string.export)) }
    }
}

@Composable
private fun Preview(model: EditorViewModel, onAdd: () -> Unit, modifier: Modifier) {
    BoxWithConstraints(modifier.background(Color.Black), contentAlignment = Alignment.Center) {
        if (model.project.clips.isEmpty()) {
            Column(Modifier.clickable(onClick = onAdd).padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                Box(Modifier.size(72.dp).clip(CircleShape).background(Mint), contentAlignment = Alignment.Center) {
                    Icon(painterResource(R.drawable.ic_add), null, Modifier.size(36.dp), tint = Color.Black)
                }
                Text(stringResource(R.string.add_video), modifier = Modifier.padding(top = 12.dp))
            }
        } else {
            val ratio = model.project.ratio.w.toFloat() / model.project.ratio.h
            val width = if (maxWidth / maxHeight > ratio) maxHeight * ratio else maxWidth
            AndroidView(
                factory = { context -> SurfaceView(context).also(model::attach) },
                modifier = Modifier.size(width, width / ratio),
            )
        }
    }
}

@Composable
private fun Transport(model: EditorViewModel) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("${timeLabel(model.positionMs)} / ${timeLabel(model.project.durationMs)}", fontSize = 12.sp, color = Muted, modifier = Modifier.width(124.dp))
        Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
            IconAction(
                if (model.playing) R.drawable.ic_pause else R.drawable.ic_play,
                stringResource(if (model.playing) R.string.pause else R.string.play),
                enabled = model.project.clips.isNotEmpty(),
                onClick = model::togglePlay,
            )
        }
        Row(Modifier.width(124.dp), horizontalArrangement = Arrangement.End) {
            IconAction(R.drawable.ic_undo, stringResource(R.string.undo), enabled = model.canUndo, onClick = model::undo)
            IconAction(R.drawable.ic_redo, stringResource(R.string.redo), enabled = model.canRedo, onClick = model::redo)
        }
    }
}

@Composable
private fun Toolbar(model: EditorViewModel, onAdd: () -> Unit, open: (Tool) -> Unit) {
    val clip = model.current
    val has = clip != null
    Row(Modifier.fillMaxWidth().background(Panel).horizontalScroll(rememberScrollState())) {
        ToolButton(R.drawable.ic_add, stringResource(R.string.add), onClick = onAdd)
        ToolButton(R.drawable.ic_split, stringResource(R.string.split), has) { model.edit { it.split(model.positionMs) } }
        ToolButton(R.drawable.ic_text, stringResource(R.string.text), has) { open(Tool.TEXT) }
        ToolButton(R.drawable.ic_filter, stringResource(R.string.filter), has) { open(Tool.FILTER) }
        ToolButton(R.drawable.ic_effect, stringResource(R.string.effect), has) { open(Tool.EFFECT) }
        ToolButton(R.drawable.ic_transition, stringResource(R.string.transition), has) { open(Tool.TRANSITION) }
        ToolButton(R.drawable.ic_speed, stringResource(R.string.speed), has) { open(Tool.SPEED) }
        ToolButton(R.drawable.ic_music, stringResource(R.string.music), has) { open(Tool.MUSIC) }
        ToolButton(R.drawable.ic_volume, stringResource(R.string.volume), has) { open(Tool.VOLUME) }
        ToolButton(R.drawable.ic_ratio, stringResource(R.string.ratio)) { open(Tool.RATIO) }
        ToolButton(R.drawable.ic_delete, stringResource(R.string.delete), has) { clip?.let { c -> model.edit { it.remove(c.id) } } }
        ToolButton(R.drawable.ic_duplicate, stringResource(R.string.duplicate), has) { clip?.let { c -> model.edit { it.duplicate(c.id) } } }
        ToolButton(R.drawable.ic_left, stringResource(R.string.move_left), has) { clip?.let { c -> model.selectedId = c.id; model.edit { it.move(c.id, -1) } } }
        ToolButton(R.drawable.ic_right, stringResource(R.string.move_right), has) { clip?.let { c -> model.selectedId = c.id; model.edit { it.move(c.id, 1) } } }
    }
}

@Composable
private fun ExportDialogs(model: EditorViewModel) {
    val context = LocalContext.current
    model.exportProgress?.let { progress ->
        val view = LocalView.current
        DisposableEffect(Unit) {
            view.keepScreenOn = true
            onDispose { view.keepScreenOn = false }
        }
        AlertDialog(
            onDismissRequest = {},
            title = { Text(stringResource(R.string.exporting)) },
            text = {
                Column {
                    LinearProgressIndicator(progress = { progress / 100f }, modifier = Modifier.fillMaxWidth())
                    Text("$progress%", modifier = Modifier.padding(top = 8.dp))
                }
            },
            confirmButton = { TextButton(onClick = model::cancelExport) { Text(stringResource(R.string.cancel)) } },
        )
    }
    model.exported?.let { uri ->
        val share = stringResource(R.string.share)
        AlertDialog(
            onDismissRequest = { model.exported = null },
            text = { Text(stringResource(R.string.exported)) },
            confirmButton = {
                TextButton(onClick = {
                    val send = Intent(Intent.ACTION_SEND).setType("video/mp4").putExtra(Intent.EXTRA_STREAM, uri)
                        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    context.startActivity(Intent.createChooser(send, share))
                    model.exported = null
                }) { Text(share) }
            },
            dismissButton = { TextButton(onClick = { model.exported = null }) { Text(stringResource(R.string.close)) } },
        )
    }
}
