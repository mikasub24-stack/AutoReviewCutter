package app.atcut.editor

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Text
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.text.DateFormat
import java.util.Date

/* The first screen: the logo, a button for a new project and the saved ones. */

@Composable
fun Home(vm: EditorViewModel) {
    var renaming by remember { mutableStateOf<ProjectInfo?>(null) }
    var deleting by remember { mutableStateOf<ProjectInfo?>(null) }
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        Row(Modifier.fillMaxWidth().padding(top = 14.dp, bottom = 18.dp), verticalAlignment = Alignment.CenterVertically) {
            Image(painterResource(R.drawable.ic_logo), null, Modifier.size(42.dp))
            Spacer(Modifier.width(12.dp))
            Text("ATCut", color = Color.White, fontSize = 28.sp, fontWeight = FontWeight.Black)
            Spacer(Modifier.weight(1f))
            IconAction(R.drawable.ic_settings, label("Cài đặt", "Settings"), { vm.settingsOpen = true })
        }
        Column(
            Modifier.fillMaxWidth().height(124.dp).clip(RoundedCornerShape(18.dp)).background(Brand).clickable(onClick = vm::newProject),
            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
        ) {
            Text("＋", color = Color(0xFF06110F), fontSize = 38.sp, fontWeight = FontWeight.Light)
            Text(label("Dự án mới", "New project"), color = Color(0xFF06110F), fontSize = 17.sp, fontWeight = FontWeight.Bold)
        }
        Text(
            label("Dự án của bạn", "Your projects") + if (vm.projects.isEmpty()) "" else "  (${vm.projects.size})",
            color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 22.dp, bottom = 8.dp),
        )
        if (vm.projects.isEmpty()) {
            Text(label("Chưa có dự án nào. Bấm «Dự án mới» để bắt đầu.", "No projects yet. Tap “New project” to start."), color = Muted, fontSize = 13.sp)
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(vm.projects, key = { it.id }) { info ->
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(Panel).clickable { vm.open(info.id) }.padding(10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    val cover = Modifier.size(62.dp).clip(RoundedCornerShape(10.dp))
                    if (info.cover.isEmpty()) Box(cover.background(Raised)) else Thumb(info.cover, 0, info.coverImage, cover)
                    Column(Modifier.weight(1f).padding(start = 12.dp)) {
                        Text(info.name, color = Color.White, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Spacer(Modifier.height(4.dp))
                        Text(
                            timeLabel(info.durationMs) + "  ·  " + DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(Date(info.modified)),
                            color = Muted, fontSize = 12.sp,
                        )
                    }
                    Box {
                        var menu by remember { mutableStateOf(false) }
                        Text("⋮", color = Color.White, fontSize = 22.sp, modifier = Modifier.clickable { menu = true }.padding(horizontal = 14.dp, vertical = 8.dp))
                        DropdownMenu(menu, { menu = false }) {
                            DropdownMenuItem({ Text(label("Đổi tên", "Rename")) }, { menu = false; renaming = info })
                            DropdownMenuItem({ Text(label("Nhân bản", "Duplicate")) }, { menu = false; vm.duplicateProject(info.id) })
                            DropdownMenuItem({ Text(label("Xoá", "Delete"), color = Danger) }, { menu = false; deleting = info })
                        }
                    }
                }
            }
        }
    }

    renaming?.let { info ->
        var text by remember(info.id) { mutableStateOf(info.name) }
        AlertDialog(
            onDismissRequest = { renaming = null },
            title = { Text(label("Đổi tên dự án", "Rename project"), fontSize = 17.sp) },
            text = { TextField(text, { text = it }, singleLine = true) },
            confirmButton = { TextAction(label("Lưu", "Save"), { if (text.isNotBlank()) vm.renameProject(info.id, text.trim()); renaming = null }) },
            dismissButton = { TextAction(label("Huỷ", "Cancel"), { renaming = null }, Muted) },
        )
    }
    deleting?.let { info ->
        AlertDialog(
            onDismissRequest = { deleting = null },
            title = { Text(label("Xoá dự án?", "Delete project?"), fontSize = 17.sp) },
            text = { Text("«${info.name}» — " + label("Dự án sẽ bị xoá. Video gốc trong máy vẫn còn.", "The project will be deleted. Your original videos stay.")) },
            confirmButton = { TextAction(label("Xoá", "Delete"), { vm.deleteProject(info.id); deleting = null }, Danger) },
            dismissButton = { TextAction(label("Huỷ", "Cancel"), { deleting = null }, Muted) },
        )
    }
}
