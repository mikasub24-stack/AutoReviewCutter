package app.atcut.editor

import android.app.ActivityManager
import android.app.Application
import android.content.Context
import android.media.MediaRecorder
import android.net.Uri
import android.os.Build
import android.media.MediaPlayer
import android.os.SystemClock
import android.util.Log
import android.view.SurfaceView
import androidx.annotation.OptIn
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.ExperimentalApi
import androidx.media3.common.util.UnstableApi
import androidx.media3.transformer.CompositionPlayer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.withContext
import org.json.JSONArray
import java.io.File
import java.util.Locale
import kotlin.math.min
import kotlin.math.roundToLong

/** A long job shown in a dialog that can be cancelled. */
data class Busy(val title: String, val progress: Int = -1)

/** How long a paused player may take over one picture before it counts as stuck. */
private const val STUCK_MS = 10_000L

@OptIn(UnstableApi::class, ExperimentalApi::class)
class EditorViewModel(application: Application) : AndroidViewModel(application) {
    private val context get() = getApplication<Application>()

    /** Null on the home screen. */
    var opened by mutableStateOf(false)
        private set
    var project by mutableStateOf(Project())
        private set
    var projects by mutableStateOf<List<ProjectInfo>>(emptyList())
        private set
    /** Templates the user saved from their own projects. */
    var templates by mutableStateOf<List<Project>>(emptyList())
        private set
    var selectedId by mutableStateOf<Long?>(null)
    var positionMs by mutableLongStateOf(0L)
        private set
    var playing by mutableStateOf(false)
        private set
    var busy by mutableStateOf<Busy?>(null)
        private set
    var exported by mutableStateOf<Uri?>(null)
    var message by mutableStateOf<String?>(null)
    var canUndo by mutableStateOf(false)
        private set
    var canRedo by mutableStateOf(false)
        private set
    var recording by mutableStateOf(false)
        private set
    var settingsOpen by mutableStateOf(false)

    private val undoStack = ArrayDeque<Project>()
    private val redoStack = ArrayDeque<Project>()
    private var beforeLive: Project? = null

    private var player: CompositionPlayer? = null
    private var surface: SurfaceView? = null
    private var loadJob: Job? = null
    private var saveJob: Job? = null
    private var ticker: Job? = null
    private var work: Job? = null
    private var loadedKey: Project? = null
    /** Failures of the preview close together, and when the last one was. */
    private var failures = 0
    private var failedAt = 0L
    /** Read by the preview's effects while they draw. */
    private val live = Live(Project())
    private var shownLook: Any? = null
    /** Where the player was last told to go. */
    private var shownAt = -1L
    private var drawing: Job? = null
    private var watching: Job? = null
    private var resume = false
    private var readyAt = 0L
    private var stale = false
    private var drawWhenReady = false
    /** Where a "watch this part" stops; -1 when playing normally. */
    private var stopAt = -1L
    /** A finger is moving things on the timeline: the player is built again once it lets go. */
    private var holding = false
    private var recorder: MediaRecorder? = null
    private var recordFile: File? = null
    private var recordStart = 0L

    private val previewShortSide: Int by lazy {
        val memory = application.getSystemService(ActivityManager::class.java)
        if (memory.isLowRamDevice || memory.memoryClass < 192) 360 else 540
    }

    val voices: List<Voice> by lazy {
        val a = JSONArray(application.assets.open("voices.json").use { it.readBytes().decodeToString() })
        (0 until a.length()).map { a.getJSONObject(it) }.map { Voice(it.getString("n"), it.getString("v"), it.getString("r"), it.getString("l")) }
    }

    val studio = VoiceStudio(application)

    val clip: Clip? get() = project.clip(selectedId)
    val layer: Layer? get() = project.layer(selectedId)
    val sound: Sound? get() = project.sound(selectedId)
    val caption: TimedCap? get() = if (selectedId == null) null else project.timedCaption(selectedId)

    /** The clip the clip tools work on: the selected one, otherwise the one under the playhead. */
    val current: Clip? get() = clip ?: project.clips.getOrNull(project.indexAt(positionMs))

    init {
        refresh()
    }

    // ----- projects

    fun refresh() {
        viewModelScope.launch {
            projects = withContext(Dispatchers.IO) { Store.list(context) }
            templates = withContext(Dispatchers.IO) { Store.templates(context) }
        }
    }

    fun newProject() = show(Project(name = tr("Dự án", "Project") + " " + (projects.size + 1), ratio = Prefs.ratio, resolution = Prefs.resolution))

    fun open(id: String) {
        viewModelScope.launch {
            val loaded = withContext(Dispatchers.IO) { Store.load(context, id) }
            if (loaded == null) message = tr("Không mở được dự án", "Could not open the project") else show(loaded)
        }
    }

    private fun show(p: Project) {
        undoStack.clear()
        redoStack.clear()
        flags()
        beforeLive = null
        selectedId = null
        positionMs = 0
        loadedKey = null
        holding = false
        project = p
        live.project = p
        opened = true
        reload()
    }

    fun close() {
        commit()
        stopRecording()
        releasePlayer()
        opened = false
        val p = project
        viewModelScope.launch {
            withContext(Dispatchers.IO) {
                if (p.clips.isEmpty() && p.layers.isEmpty() && p.sounds.isEmpty()) Store.delete(context, p.id) else Store.save(context, p)
            }
            refresh()
        }
    }

    fun deleteProject(id: String) = manage { Store.delete(context, id) }
    fun duplicateProject(id: String) = manage { Store.duplicate(context, id) }
    fun renameProject(id: String, name: String) = manage { Store.rename(context, id, name) }

    private fun manage(job: () -> Unit) {
        viewModelScope.launch {
            withContext(Dispatchers.IO) { job() }
            refresh()
        }
    }

    // ----- editing

    fun edit(change: (Project) -> Project) {
        commit()
        val next = change(project)
        if (next == project) return
        push(project)
        apply(next)
    }

    /** A change still in progress (slider, drag, typing); [commit] makes it one undo step. */
    fun live(change: (Project) -> Project) {
        val next = change(project)
        if (next == project) return
        if (beforeLive == null) beforeLive = project
        apply(next)
    }

    fun commit() {
        val before = beforeLive
        beforeLive = null
        if (before != null && before != project) push(before)
        if (holding) {
            holding = false
            reload()
        }
    }

    /** A drag on the timeline begins; [commit] ends it. */
    fun hold() {
        commit()
        pause()
        holding = true
    }

    private fun push(state: Project) {
        undoStack.addLast(state)
        if (undoStack.size > 80) undoStack.removeFirst()
        redoStack.clear()
        flags()
    }

    fun undo() {
        commit()
        val previous = undoStack.removeLastOrNull() ?: return
        redoStack.addLast(project)
        apply(previous)
        flags()
    }

    fun redo() {
        commit()
        val next = redoStack.removeLastOrNull() ?: return
        undoStack.addLast(project)
        apply(next)
        flags()
    }

    private fun flags() {
        canUndo = undoStack.isNotEmpty()
        canRedo = redoStack.isNotEmpty()
    }

    private fun apply(next: Project) {
        project = next
        live.project = next
        val id = selectedId
        if (id != null && next.clip(id) == null && next.layer(id) == null && next.sound(id) == null && next.effect(id) == null && next.clips.none { c -> c.captions.any { it.id == id } }) selectedId = null
        positionMs = positionMs.coerceIn(0, (next.durationMs - 1).coerceAtLeast(0))
        saveJob?.cancel()
        saveJob = viewModelScope.launch {
            delay(500)
            withContext(Dispatchers.IO) { Store.save(context, next) }
        }
        reload()
    }

    /** Puts the change in place for the selected item. */
    fun setClip(all: Boolean = false, change: (Clip) -> Clip) {
        val id = current?.id ?: return
        edit { if (all) it.updateAll(change) else it.update(id, change) }
    }

    fun liveClip(change: (Clip) -> Clip) {
        val id = current?.id ?: return
        live { it.update(id, change) }
    }

    val effect: FxItem? get() = project.effect(selectedId)

    /** The effects buttons are showing, and which group of effects was asked for. */
    var fxMenu by mutableStateOf(false)
    var fxFamily by mutableIntStateOf(0)

    fun setEffect(change: (FxItem) -> FxItem) {
        val id = effect?.id ?: return
        edit { it.updateEffect(id, change) }
    }

    fun liveEffect(change: (FxItem) -> FxItem) {
        val id = effect?.id ?: return
        live { it.updateEffect(id, change) }
    }

    /** Gives the picked effect another look, or puts a new one on the track at the playhead; either way it is then shown. */
    fun applyEffect(fx: Fx) {
        val picked = effect
        val item = if (picked != null) picked.copy(fx = fx) else project.newEffect(fx, positionMs) ?: return
        edit { p -> if (picked != null) p.updateEffect(item.id) { item } else p.copy(effects = p.effects + item) }
        selectedId = item.id
        watchEffect()
    }

    fun watchEffect() {
        val item = effect ?: return
        playRange(item.startMs, item.endMs)
    }

    fun setLayer(change: (Layer) -> Layer) {
        val id = layer?.id ?: return
        edit { it.updateLayer(id, change) }
    }

    fun liveLayer(change: (Layer) -> Layer) {
        val id = layer?.id ?: return
        live { it.updateLayer(id, change) }
    }

    // ----- the picked item

    /** Cuts the picked item, or the clip under the playhead, in two at the playhead. */
    fun splitSelected() {
        val id = selectedId
        val next = if (id == null || project.clip(id) != null) project.split(positionMs) else project.splitItem(id, positionMs)
        if (next === project || next == project) message = tr("Đưa vạch trắng vào giữa mục cần cắt", "Move the playhead inside the item you want to cut")
        else edit { next }
    }

    fun duplicateSelected() {
        val id = selectedId ?: return
        edit { it.duplicate(id) }
    }

    fun removeSelected() {
        val id = selectedId ?: return
        edit { it.remove(id) }
        selectedId = null
    }

    fun liveSecondCaption(text: String) {
        val id = caption?.id ?: return
        live { p -> p.updateCaption(id) { it.copy(second = text) } }
    }

    fun liveCaption(text: String) {
        val id = caption?.id ?: return
        live { p -> p.updateCaption(id) { it.copy(text = text, words = emptyList()) } }
    }

    /** Puts another file in place of the picked sound, keeping where it is and how it is set. */
    fun replaceSound(uri: Uri) {
        val old = sound ?: return
        viewModelScope.launch {
            val next = withContext(Dispatchers.IO) {
                Media.keepAccess(context, uri)
                Media.probe(context, uri)?.let {
                    val length = if (old.loop) it.durationMs else (old.outMs - old.inMs).coerceAtMost(it.durationMs)
                    old.copy(uri = uri.toString(), name = Media.displayName(context, uri), sourceMs = it.durationMs, inMs = 0, outMs = length)
                }
            }
            if (next == null) message = tr("Không mở được tệp này", "Could not open this file")
            else edit { p -> p.updateSound(old.id) { next } }
        }
    }

    // ----- adding media

    /** The picked files as whole clips; the ones that cannot be opened are left out. */
    private suspend fun importClips(uris: List<Uri>): List<Clip> = withContext(Dispatchers.IO) {
        uris.mapNotNull { uri ->
            Media.keepAccess(context, uri)
            if (Media.isImage(context, uri)) {
                Media.importImage(context, uri)?.let { Clip(uri = it, sourceMs = IMAGE_MAX_MS, endMs = Prefs.photoSeconds * 1000L, image = true, hasAudio = false) }
            } else {
                Media.probe(context, uri)?.let { Clip(uri = uri.toString(), sourceMs = it.durationMs, hasAudio = it.hasAudio) }
            }
        }
    }

    fun addMedia(uris: List<Uri>) {
        if (uris.isEmpty()) return
        viewModelScope.launch {
            val clips = importClips(uris)
            if (clips.size < uris.size) message = tr("Không mở được một số tệp", "Some files could not be opened")
            if (clips.isNotEmpty()) edit { it.copy(clips = it.clips + clips) }
            if (project.ratio == Ratio.ORIGINAL && project.originalShape == 0f) setRatio(Ratio.ORIGINAL)
        }
    }

    /** True while the shape of the frame is being chosen. */
    var sizing by mutableStateOf(false)

    fun setRatio(ratio: Ratio) {
        val first = project.clips.firstOrNull()
        if (ratio != Ratio.ORIGINAL || first == null) return edit { it.copy(ratio = ratio) }
        viewModelScope.launch {
            val shape = withContext(Dispatchers.IO) { Media.shapeOf(context, first) }
            edit { it.copy(ratio = ratio, originalShape = shape) }
        }
    }

    // ----- templates

    /** A new project made of [recipe] filled with the picked photos and videos. */
    fun useTemplate(recipe: Project, uris: List<Uri>) {
        if (uris.isEmpty()) return
        viewModelScope.launch {
            val media = importClips(uris)
            if (media.isEmpty()) {
                message = tr("Không mở được một số tệp", "Some files could not be opened")
                return@launch
            }
            val made = fillTemplate(recipe, media, recipe.name + " " + (projects.size + 1)).copy(resolution = Prefs.resolution)
            withContext(Dispatchers.IO) { Store.save(context, made) }
            show(made)
            if (media.size < uris.size) message = tr("Không mở được một số tệp", "Some files could not be opened")
        }
    }

    private fun keepTemplate(source: Project) {
        viewModelScope.launch {
            withContext(Dispatchers.IO) { Store.saveTemplate(context, asTemplate(source, source.name)) }
            refresh()
            message = tr("Đã lưu vào tab Mẫu", "Saved to the Templates tab")
        }
    }

    fun saveAsTemplate() {
        commit()
        if (project.clips.isNotEmpty()) keepTemplate(project)
    }

    fun saveAsTemplate(id: String) {
        viewModelScope.launch {
            val source = withContext(Dispatchers.IO) { Store.load(context, id) }
            if (source == null || source.clips.isEmpty()) message = tr("Không mở được dự án", "Could not open the project") else keepTemplate(source)
        }
    }

    fun deleteTemplate(id: String) = manage { Store.deleteTemplate(context, id) }

    /** Background music ([loop]) or a sound placed at the playhead. */
    fun addAudio(uri: Uri, loop: Boolean) {
        val at = positionMs
        viewModelScope.launch {
            val sound = withContext(Dispatchers.IO) {
                Media.keepAccess(context, uri)
                Media.probe(context, uri)?.let { Sound(uri.toString(), Media.displayName(context, uri), it.durationMs, if (loop) 0 else at, loop = loop, volume = if (loop) 0.5f else 1f) }
            }
            if (sound == null) message = tr("Không mở được tệp này", "Could not open this file")
            else {
                edit { p -> p.copy(sounds = p.sounds + sound) }
                selectedId = sound.id
            }
        }
    }

    fun addText(text: String) {
        val layer = Layer(LayerKind.TEXT, positionMs, 3000, text, anim = Anim.NONE)
        edit { it.copy(layers = it.layers + layer) }
        selectedId = layer.id
    }

    fun addSticker(emoji: String) {
        val layer = Layer(LayerKind.STICKER, positionMs, 3000, emoji, anim = Anim.POP)
        edit { it.copy(layers = it.layers + layer) }
        selectedId = layer.id
    }

    /** A photo or a video laid over the video, starting where the playhead is. */
    fun addOverlay(uri: Uri) {
        if (Media.isImage(context, uri)) addPicture(uri) else addVideoOverlay(uri)
    }

    private fun addVideoOverlay(uri: Uri) {
        val at = positionMs.coerceIn(0, (project.durationMs - MIN_ITEM_MS).coerceAtLeast(0))
        if (project.layers.count { it.kind == LayerKind.VIDEO && it.startMs <= at && it.endMs > at } >= VIDEO_ROWS) {
            message = tr("Một lúc chỉ chồng được 3 video", "Only 3 videos can overlap at once")
            return
        }
        viewModelScope.launch {
            val layer = withContext(Dispatchers.IO) {
                Media.keepAccess(context, uri)
                val info = Media.probe(context, uri) ?: return@withContext null
                val shape = Media.shapeOf(context, Clip(uri.toString(), info.durationMs))
                Layer(
                    LayerKind.VIDEO, at, min(info.durationMs, (project.durationMs - at).coerceAtLeast(MIN_ITEM_MS)), uri = uri.toString(),
                    sourceMs = info.durationMs, hasAudio = info.hasAudio, aspect = if (shape > 0f) shape else 9f / 16f,
                )
            }
            if (layer == null) message = tr("Không mở được video", "Could not open the video")
            else {
                edit { it.copy(layers = it.layers + layer) }
                selectedId = layer.id
            }
        }
    }

    /** Which tab of the overlay panel is open. */
    var overlayTab by mutableIntStateOf(OVERLAY_BLEND)

    /** The screen colour of the picked overlay video, read from the frame on screen. */
    fun findOverlayScreen() {
        val l = layer?.takeIf { it.kind == LayerKind.VIDEO } ?: return
        val source = l.inMs + (positionMs - l.startMs).coerceIn(0, l.durationMs)
        viewModelScope.launch {
            val color = withContext(Dispatchers.IO) {
                Media.frame(context, l.uri, source, 320)?.let { frame ->
                    val soft = frame.copy(android.graphics.Bitmap.Config.ARGB_8888, false)
                    val pixels = IntArray(soft.width * soft.height)
                    soft.getPixels(pixels, 0, soft.width, 0, 0, soft.width, soft.height)
                    screenColorOf(pixels, soft.width, soft.height)
                }
            }
            if (color == null) message = tr("Không thấy phông màu trong video này", "No coloured screen found in this video")
            else edit { p -> p.updateLayer(l.id) { it.copy(chroma = color) } }
        }
    }

    fun addPicture(uri: Uri) {
        val at = positionMs
        viewModelScope.launch {
            val path = withContext(Dispatchers.IO) { Media.importImage(context, uri, keepAlpha = true) }
            if (path == null) message = tr("Không mở được ảnh", "Could not open the picture")
            else {
                val layer = Layer(LayerKind.IMAGE, at, 4000, uri = path)
                edit { it.copy(layers = it.layers + layer) }
                selectedId = layer.id
            }
        }
    }

    /** The picture on screen becomes the cover: the exported video starts with it. */
    fun coverFromFrame() {
        if (project.clips.isEmpty()) return
        pause()
        val snapshot = project.copy(cover = "")
        val at = positionMs.coerceAtMost((snapshot.durationMs - 1).coerceAtLeast(0))
        viewModelScope.launch {
            val path = withContext(Dispatchers.IO) {
                runCatching {
                    stillFrame(context, snapshot, at)?.let { bitmap ->
                        val file = File(File(context.filesDir, "media").apply { mkdirs() }, "cover-${nextId()}.jpg")
                        file.outputStream().use { bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 94, it) }
                        Uri.fromFile(file).toString()
                    }
                }.getOrNull()
            }
            if (path == null) message = tr("Không lấy được khung hình", "Could not read the frame")
            else edit { it.copy(cover = path) }
        }
    }

    fun coverFromPicture(uri: Uri) {
        viewModelScope.launch {
            val path = withContext(Dispatchers.IO) { Media.importImage(context, uri) }
            if (path == null) message = tr("Không mở được ảnh", "Could not open the picture")
            else edit { it.copy(cover = path) }
        }
    }

    /** Puts the clip's sound on the audio track and mutes the clip. */
    fun extractAudio() {
        val c = current ?: return
        if (c.image || !c.hasAudio) {
            message = tr("Đoạn này không có tiếng", "This clip has no sound")
            return
        }
        val index = project.clips.indexOfFirst { it.id == c.id }
        val sound = Sound(
            c.uri, tr("Tiếng đã tách", "Extracted sound"), c.sourceMs, project.startOf(index), c.startMs, c.endMs, c.speed,
            pitch = c.pitch, voiceFx = c.voiceFx, denoise = c.denoise,
        )
        edit { p -> p.update(c.id) { it.copy(volume = 0f) }.copy(sounds = p.sounds + sound) }
        selectedId = sound.id
    }

    /** Holds the picture under the playhead for three seconds. */
    fun freeze() {
        val index = project.indexAt(positionMs)
        val c = project.clips.getOrNull(index) ?: return
        if (c.image) return
        val at = positionMs
        val source = c.startMs + ((at - project.startOf(index)) * c.speed.toDouble()).roundToLong()
        viewModelScope.launch {
            val path = withContext(Dispatchers.IO) {
                Media.frame(context, c.uri, source, 2160)?.let { bitmap ->
                    val file = File(File(context.filesDir, "media").apply { mkdirs() }, "freeze-${nextId()}.jpg")
                    file.outputStream().use { bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 94, it) }
                    Uri.fromFile(file).toString()
                }
            } ?: return@launch
            val still = c.copy(uri = path, sourceMs = IMAGE_MAX_MS, startMs = 0, endMs = 3000, image = true, hasAudio = false, speed = 1f, transition = Transition.NONE, captions = emptyList(), id = nextId())
            edit { p ->
                val cut = p.split(at)
                val i = cut.clips.indexOfFirst { it.id == c.id }
                if (i < 0) return@edit p
                val where = if (cut === p) { if (at - p.startOf(i) < c.durationMs / 2) i else i + 1 } else i + 1
                cut.copy(clips = cut.clips.take(where) + still + cut.clips.drop(where))
            }
        }
    }

    // ----- voice recording

    fun startRecording() {
        if (recording) return
        pause()
        val dir = File(context.filesDir, "media").apply { mkdirs() }
        val file = File(dir, "voice-${nextId()}.m4a")
        @Suppress("DEPRECATION")
        val r = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(context) else MediaRecorder()
        try {
            r.setAudioSource(MediaRecorder.AudioSource.MIC)
            r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            r.setAudioSamplingRate(44100)
            r.setAudioEncodingBitRate(128_000)
            r.setOutputFile(file.absolutePath)
            r.prepare()
            r.start()
        } catch (e: Exception) {
            r.release()
            message = tr("Không ghi âm được", "Could not record")
            return
        }
        recorder = r
        recordFile = file
        recordStart = positionMs
        recording = true
    }

    fun stopRecording() {
        val r = recorder ?: return
        recorder = null
        recording = false
        val ok = runCatching { r.stop() }.isSuccess
        r.release()
        val file = recordFile ?: return
        if (!ok) {
            file.delete()
            return
        }
        val info = Media.probe(context, Uri.fromFile(file)) ?: return
        val sound = Sound(Uri.fromFile(file).toString(), tr("Lời ghi âm", "Voice-over"), info.durationMs, recordStart)
        edit { it.copy(sounds = it.sounds + sound) }
        selectedId = sound.id
    }

    // ----- speech: captions and voices

    private fun job(title: String, block: suspend () -> Unit) {
        if (busy != null) return
        commit()
        pause()
        busy = Busy(title)
        work = viewModelScope.launch {
            try {
                block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                ensureActive()
                // The wording of the online services' own errors is for the log, not for the screen.
                val online = e is CapCutException || e is java.net.UnknownHostException || e is java.net.SocketException ||
                    e is java.net.SocketTimeoutException || e is javax.net.ssl.SSLException
                if (online || e is TranslateRefused) android.util.Log.w("ATCut", "online service", e)
                message = if (e is TranslateRefused) {
                    tr("Máy chủ dịch đang bận. Thử lại sau vài phút.", "The translation server is busy. Try again in a few minutes.")
                } else if (online) {
                    tr("Không xử lý được. Kiểm tra mạng rồi thử lại.", "It did not work. Check your connection and try again.")
                } else e.message ?: e.javaClass.simpleName
            } finally {
                busy = null
                reload()
            }
        }
    }

    fun cancelBusy() {
        work?.cancel()
    }

    fun autoCaptions(language: String) {
        Prefs.captionLanguage = language
        val title = tr("Đang làm phụ đề…", "Making captions…")
        job(title) {
            val snapshot = project
            releasePlayer()
            val audio = Exporter.speech(context, snapshot) { busy = Busy(title, it * 3 / 10) }
            if (audio == null) {
                message = tr("Video không có tiếng để làm phụ đề", "There is no speech to caption")
                return@job
            }
            try {
                val lines = runInterruptible(Dispatchers.IO) {
                    CapCut().transcribe(audio, language) { busy = Busy(title, 30 + it * 7 / 10) }
                }
                if (lines.isEmpty()) message = tr("Không nghe thấy lời nói", "No speech was heard")
                else edit { it.withCaptions(lines) }
            } finally {
                audio.delete()
            }
        }
    }

    /** The voice whose sample is being fetched, for the picker to say so. */
    var previewing by mutableStateOf("")
        private set
    private var sample: MediaPlayer? = null
    private var sampleJob: Job? = null

    /** Lets a voice be heard before anything is made with it. Each sample is fetched once. */
    fun previewVoice(voice: Voice) {
        stopVoicePreview()
        sampleJob = viewModelScope.launch {
            previewing = voice.type
            try {
                val file = withContext(Dispatchers.IO) {
                    val dir = File(context.cacheDir, "voices").apply { mkdirs() }
                    // Names with accents would otherwise fall together into one file name.
                    val cached = File(dir, voice.type.replace(Regex("[^A-Za-z0-9_-]"), "_") + "_" + Integer.toHexString(voice.type.hashCode()) + soundEnding(voice))
                    if (cached.length() < 300) cached.writeBytes(read(voiceSample(voice.language), voice))
                    cached
                }
                pause()
                sample = MediaPlayer().apply {
                    setDataSource(file.absolutePath)
                    setOnCompletionListener { stopVoicePreview() }
                    prepare()
                    start()
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w("ATCUT", "voice sample", e)
                message = if (LocalVoices.isLocal(voice.type)) tr("Không nghe thử được giọng này.", "This voice could not be played.")
                    else tr("Không nghe thử được giọng này. Kiểm tra mạng.", "This voice could not be played. Check your connection.")
            } finally {
                previewing = ""
            }
        }
    }

    fun stopVoicePreview() {
        sampleJob?.cancel()
        sample?.release()
        sample = null
        previewing = ""
    }

    // ----- voices that run on the phone

    private fun soundEnding(voice: Voice) = if (LocalVoices.isLocal(voice.type)) ".wav" else ".mp3"

    /** The sound of [text] read by [voice], by the phone itself or by the online service. */
    private suspend fun read(text: String, voice: Voice): ByteArray = withContext(Dispatchers.IO) {
        val running = coroutineContext
        runInterruptible {
            if (LocalVoices.isLocal(voice.type)) studio.engine.speak(text, voice.type, cancelled = { !running.isActive })
            else CapCut().speak(text, voice)
        }
    }

    fun installPhoneVoices() {
        val title = tr("Đang tải bộ giọng…", "Downloading the voices…")
        job(title) {
            try {
                withContext(Dispatchers.IO) {
                    val running = coroutineContext
                    studio.engine.install({ busy = Busy(title, it) }) { !running.isActive }
                }
            } catch (e: java.io.IOException) {
                Log.w("ATCUT", "voices download", e)
                error(tr("Tải bộ giọng chưa xong. Kiểm tra mạng và chỗ trống rồi bấm lại, máy sẽ tải tiếp.",
                    "The download did not finish. Check your connection and free space, then tap again to carry on."))
            }
            studio.refresh()
        }
    }

    fun cloneVoice(name: String, sample: VoiceSample, done: (Voice) -> Unit) {
        job(tr("Đang tạo giọng của bạn…", "Making your voice…")) {
            val made = try {
                withContext(Dispatchers.IO) { studio.engine.clone(name, sample.wav, sample.rate) }
            } catch (e: IllegalArgumentException) {
                Log.w("ATCUT", "copy voice", e)
                error(tr("Đoạn ghi âm ngắn quá hoặc không nghe thấy tiếng. Hãy ghi ít nhất 3 giây.", "The recording is too short or silent. Record at least 3 seconds."))
            }
            studio.refresh()
            studio.sample = null
            done(made)
        }
    }

    fun removeVoice(voice: Voice) {
        viewModelScope.launch {
            withContext(Dispatchers.IO) { studio.engine.remove(voice.type) }
            studio.refresh()
        }
    }

    /** Reads [text] with a voice and puts the sound at [atMs]. */
    fun speak(text: String, voice: Voice, atMs: Long) {
        if (text.isBlank()) return
        job(tr("Đang tạo giọng đọc…", "Making the voice…")) {
            val file = withContext(Dispatchers.IO) {
                val bytes = read(text, voice)
                val dir = File(context.filesDir, "media").apply { mkdirs() }
                File(dir, "tts-${nextId()}${soundEnding(voice)}").apply { writeBytes(bytes) }
            }
            val info = withContext(Dispatchers.IO) { Media.probe(context, Uri.fromFile(file)) } ?: error(tr("Tệp giọng đọc bị lỗi", "The voice file is broken"))
            val sound = Sound(Uri.fromFile(file).toString(), voice.name, info.durationMs, atMs)
            edit { it.copy(sounds = it.sounds + sound) }
            selectedId = sound.id
        }
    }

    // ----- stickers, sounds, covers, keyframes

    /** A picture sticker from the library. Moving ones keep still otherwise. */
    fun addArt(id: String) {
        val anim = if (id.startsWith("motion_")) Anim.NONE else Anim.POP
        val layer = Layer(LayerKind.IMAGE, positionMs, 3000, uri = Library.stickerUri(id), scale = 0.7f, anim = anim)
        edit { it.copy(layers = it.layers + layer) }
        selectedId = layer.id
    }

    fun addEffectSound(effect: Sfx) {
        val sound = Sound(Library.soundUri(effect.id), tr(effect.vi, effect.en), effect.ms, positionMs)
        edit { it.copy(sounds = it.sounds + sound) }
        selectedId = sound.id
    }

    /** A box that hides part of the video, over the whole length, where subtitles usually are. */
    fun addCover() {
        val layer = Layer(LayerKind.BLUR, 0, project.durationMs.coerceAtLeast(200), x = 0.5f, y = 0.82f, w = 0.9f, h = 0.1f)
        edit { it.copy(layers = it.layers + layer) }
        selectedId = layer.id
    }

    /** Position, size or turn of the selected layer at the playhead (goes into a keyframe when it has any). */
    fun liveLayerPose(change: (Layer) -> Layer) {
        val at = positionMs
        liveLayer { it.posed(at, change) }
    }

    fun toggleKey() {
        val l = layer ?: return
        if (positionMs < l.startMs || positionMs > l.endMs) {
            message = tr("Đưa vạch phát vào trong đoạn của lớp này", "Move the playhead inside this layer")
            return
        }
        val at = positionMs
        setLayer { if (it.keyNear(at) != null) it.withoutKey(at) else it.withKey(at) }
    }

    // ----- clip tools

    fun curveClip(curve: Curve) {
        val c = current ?: return
        if (project.curve(c.id, curve) === project) message = tr("Đoạn này quá ngắn", "This clip is too short")
        else edit { it.curve(c.id, curve) }
    }

    /** Cuts out the stretches where nothing is heard: of the current clip, or of every clip. */
    fun cutSilence(all: Boolean) {
        val targets = (if (all) project.clips else listOfNotNull(current)).filter { !it.image && it.hasAudio }
        if (targets.isEmpty()) {
            message = tr("Không có đoạn nào có tiếng", "No clip has sound")
            return
        }
        val title = tr("Đang tìm khoảng lặng…", "Looking for silence…")
        job(title) {
            val before = project
            var next = before
            targets.forEachIndexed { i, c ->
                busy = Busy(title, i * 100 / targets.size)
                val levels = runInterruptible(Dispatchers.IO) {
                    Audio.levels(context, c.uri, c.startMs, c.endMs, 30) { Thread.currentThread().isInterrupted }
                }
                val ranges = voicedRanges(levels, 30).map { (it.first + c.startMs)..(it.last + c.startMs) }
                // A clip that is silent from end to end is left alone: it may be meant that way.
                if (ranges.isNotEmpty()) next = next.keep(c.id, ranges)
            }
            val removed = before.durationMs - next.durationMs
            if (removed < 300) message = tr("Không có khoảng lặng đáng kể", "No silence worth cutting")
            else {
                edit { next }
                message = tr("Đã cắt bỏ", "Removed") + " %.1f".format(Locale.ROOT, removed / 1000f) + tr(" giây lặng", " s of silence")
            }
        }
    }

    /** Puts another video or photo in place of the current clip, keeping its effects. */
    /** Turns background removal on or off; a green screen's colour is read from the picture right away. */
    fun chooseCutout(cutout: Cutout) {
        setClip {
            // A blurred green screen is only a green wall, so a screen starts on a plain colour.
            val behind = if (cutout == Cutout.SCREEN && it.behind == Behind.BLUR) Behind.COLOR else it.behind
            it.copy(cutout = cutout, behind = behind)
        }
        if (cutout == Cutout.SCREEN) findScreen()
    }

    fun findScreen() {
        val c = current ?: return
        val start = project.startOf(project.clips.indexOfFirst { it.id == c.id })
        val at = (c.startMs + ((positionMs - start).coerceAtLeast(0) * c.speed.toDouble()).toLong()).coerceIn(c.startMs, (c.endMs - 1).coerceAtLeast(c.startMs))
        viewModelScope.launch {
            val color = withContext(Dispatchers.IO) { findScreenColor(context, c, at) }
            if (color == null) {
                message = tr("Không thấy phông màu trong khung hình này", "No screen color found in this frame")
            } else {
                edit { p -> p.update(c.id) { it.copy(keyColor = color) } }
            }
        }
    }

    /** Puts a picture of the user's behind the subject of the current clip. */
    fun setBackground(uri: Uri) {
        val id = current?.id ?: return
        viewModelScope.launch {
            val picture = withContext(Dispatchers.IO) {
                Media.keepAccess(context, uri)
                Media.importImage(context, uri)
            }
            if (picture == null) {
                message = tr("Không mở được ảnh này", "Could not open this picture")
            } else {
                edit { p -> p.update(id) { it.copy(behind = Behind.PICTURE, backUri = picture) } }
            }
        }
    }

    fun replaceClip(uri: Uri) {
        val c = current ?: return
        viewModelScope.launch {
            val next = withContext(Dispatchers.IO) {
                Media.keepAccess(context, uri)
                if (Media.isImage(context, uri)) {
                    Media.importImage(context, uri)?.let {
                        c.copy(uri = it, sourceMs = IMAGE_MAX_MS, startMs = 0, endMs = c.durationMs.coerceIn(500, IMAGE_MAX_MS), image = true, hasAudio = false, speed = 1f, captions = emptyList())
                    }
                } else {
                    Media.probe(context, uri)?.let {
                        val length = (c.endMs - c.startMs).coerceAtMost(it.durationMs).coerceAtLeast(MIN_CLIP_MS)
                        c.copy(uri = uri.toString(), sourceMs = it.durationMs, startMs = 0, endMs = length, image = false, hasAudio = it.hasAudio, captions = emptyList())
                    }
                }
            }
            if (next == null) message = tr("Không mở được tệp này", "Could not open this file")
            else edit { p -> p.update(c.id) { next } }
        }
    }

    /** Saves the picture under the playhead to Pictures/ATCut. */
    fun saveFrame() {
        if (project.clips.isEmpty()) return
        pause()
        val snapshot = project
        val at = positionMs.coerceAtMost((snapshot.durationMs - 1).coerceAtLeast(0))
        viewModelScope.launch {
            message = try {
                withContext(Dispatchers.IO) {
                    val bitmap = checkNotNull(stillFrame(context, snapshot, at)) { tr("Không lấy được khung hình", "Could not read the frame") }
                    saveImage(context, bitmap)
                }
                tr("Đã lưu ảnh vào Pictures/ATCut", "Saved the picture to Pictures/ATCut")
            } catch (e: Exception) {
                e.message
            }
        }
    }

    // ----- captions: reading them aloud, translating them

    /** Reads every caption line with one voice and puts each at its line. */
    fun speakAll(voice: Voice, muteVideo: Boolean, translation: Boolean = false) {
        // Bilingual captions are read in one of their languages, never both in one breath.
        val lines = project.timedCaptions().map { if (translation && it.second.isNotEmpty()) it.copy(text = it.second) else it }
        if (lines.isEmpty()) return
        val title = tr("Đang đọc phụ đề…", "Reading the captions…")
        job(title) {
            val made = mutableListOf<Sound>()
            lines.forEachIndexed { i, line ->
                busy = Busy(title, i * 100 / lines.size)
                val file = withContext(Dispatchers.IO) {
                    val bytes = read(line.text.replace('\n', ' '), voice)
                    val dir = File(context.filesDir, "media").apply { mkdirs() }
                    File(dir, "tts-${nextId()}${soundEnding(voice)}").apply { writeBytes(bytes) }
                }
                val info = withContext(Dispatchers.IO) { Media.probe(context, Uri.fromFile(file)) } ?: return@forEachIndexed
                // A line that reads longer than its slot is read a little faster.
                val room = (lines.getOrNull(i + 1)?.startMs ?: project.durationMs) - line.startMs
                val speed = if (room > 300 && info.durationMs > room) (info.durationMs / room.toFloat()).coerceAtMost(1.6f) else 1f
                made += Sound(Uri.fromFile(file).toString(), voice.name, info.durationMs, line.startMs, speed = speed)
            }
            edit { p -> p.copy(sounds = p.sounds + made, clips = if (muteVideo) p.clips.map { it.copy(volume = 0f) } else p.clips) }
        }
    }

    fun translateCaptions(target: String, both: Boolean) {
        val texts = project.clips.flatMap { c -> c.captions.map { it.text } }
        if (texts.isEmpty()) return
        val title = tr("Đang dịch phụ đề…", "Translating the captions…")
        job(title) {
            val done = runInterruptible(Dispatchers.IO) { Translator.translate(texts, target) { busy = Busy(title, it) } }
            edit { p ->
                var n = 0
                p.copy(clips = p.clips.map { c ->
                    c.copy(captions = c.captions.map { cap ->
                        val line = done[n++]
                        if (both) cap.copy(second = line) else cap.copy(text = line, second = "", words = emptyList())
                    })
                })
            }
        }
    }

    fun exportSubtitles(plain: Boolean) {
        val lines = project.timedCaptions()
        if (lines.isEmpty()) {
            message = tr("Chưa có phụ đề để xuất", "There are no captions to export")
            return
        }
        viewModelScope.launch {
            message = try {
                withContext(Dispatchers.IO) { saveSubtitles(context, if (plain) toTxt(lines) else toSrt(lines), plain) }
                if (plain) tr("Đã lưu tệp .txt vào Download/ATCut", "Saved the .txt file to Download/ATCut")
                else tr("Đã lưu tệp .srt vào Download/ATCut", "Saved the .srt file to Download/ATCut")
            } catch (e: Exception) {
                e.message
            }
        }
    }

    // ----- preview

    /** The size the preview is rendered at; the surface keeps it however big the view on screen is. */
    val previewSize: Pair<Int, Int> get() = project.outputSize(previewShortSide)

    fun attach(view: SurfaceView) {
        surface = view
        player?.setVideoSurfaceView(view)
    }

    /**
     * What the player has to be built again for. Sliders for colour, effects, zoom, movement and the like are
     * not in it: the running effects read them, and only the picture has to be drawn again.
     */
    private fun key(p: Project): Project {
        // A clip whose last picture is laid over the next one: that picture is made when the player is built.
        val pictured = p.clips.indices.filter { p.clips.getOrNull(it + 1)?.transition?.usesPrevious == true }.toSet()
        return p.copy(
            layers = p.layers.filter { it.kind == LayerKind.BLUR }.map { Layer(LayerKind.BLUR, 0, 1, id = it.id) } +
                p.layers.filter { it.kind == LayerKind.VIDEO }.map { Layer(LayerKind.VIDEO, it.startMs, it.durationMs, uri = it.uri, id = it.id, inMs = it.inMs, sourceMs = it.sourceMs, volume = it.volume, hasAudio = it.hasAudio) },
            captionStyle = CaptionStyle(), name = "", resolution = 0, canvas = if (pictured.isEmpty()) Canvas.FIT else p.canvas,
            // Effects are read while drawing; the player is only built again when it needs another pass for them.
            effects = List(p.effects.depth()) { FxItem(Fx.NONE, 0, 1, id = it.toLong()) } +
                listOfNotNull(FxItem(Fx.OUTLINE, 0, 1, id = -1).takeIf { p.effects.any { e -> e.fx.onBody } }),
            clips = p.clips.mapIndexed { i, c ->
                val plain = c.copy(captions = emptyList(), fx = Fx.NONE, fxStrength = 0f, fxSpeed = 1f, motion = Motion.NONE, motionStrength = 1f, motionSpeed = 1f, transitionMs = 0, animIn = ClipAnim.NONE, animInMs = 0, animOut = ClipAnim.NONE, animOutMs = 0)
                if (i in pictured) plain else plain.copy(filter = Filter.NONE, filterStrength = 1f, adjust = Adjust(), beauty = Beauty(), enhance = Enhance(), zoom = 1f, panX = 0f, panY = 0f, tilt = 0f)
            },
        )
    }

    /** What the running effects draw with. */
    private fun look(p: Project): Any = listOf(p.canvas, p.effects, p.layers.filter { it.kind == LayerKind.BLUR || it.kind == LayerKind.VIDEO }, p.clips.map { it.copy(captions = emptyList(), volume = 0f) })

    private fun reload() {
        if (!opened || busy != null || holding) return
        val key = key(project)
        val look = look(project)
        if (key == loadedKey && player != null) {
            if (look != shownLook) {
                shownLook = look
                redraw()
            }
            return
        }
        shownLook = look
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            delay(200)
            load(key)
        }
    }

    private suspend fun load(key: Project) {
        val snapshot = project
        if (snapshot.clips.isEmpty()) {
            releasePlayer()
            return
        }
        try {
            val composition = withContext(Dispatchers.Default) { buildComposition(context, snapshot, previewShortSide, burnText = false, live = live) }
            // A new player for every new composition. Handed another one, the old player gives its decoders half a
            // second to close and fails for good when a slow phone takes longer.
            val wasPlaying = resume || player?.let { it.playWhenReady && it.playbackState != Player.STATE_ENDED } == true
            resume = false
            dropPlayer()
            val target = newPlayer().also { player = it }
            val at = positionMs.coerceIn(0, (snapshot.durationMs - 1).coerceAtLeast(0))
            target.setComposition(composition, at)
            shownAt = at
            drawWhenReady = true
            target.prepare()
            if (wasPlaying) target.play()
            loadedKey = key
            // Changed again while it was being built (an undo, say): build once more.
            if (key(project) != key) return reload()
            // A paused player does not always show a new composition by itself.
            delay(350)
            redraw()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            message = tr("Lỗi xem trước", "Preview failed") + ": " + (e.message ?: e.javaClass.simpleName)
            releasePlayer()
        }
    }

    /** Has a paused player draw the picture at the playhead again, with the settings as they are now. */
    fun redraw() {
        stale = true
        if (drawing?.isActive == true) return
        drawing = viewModelScope.launch {
            while (stale) {
                stale = false
                val p = player ?: break
                if (!p.playWhenReady || p.playbackState == Player.STATE_ENDED) {
                    // One picture at a time: a seek sent while the last one is still being drawn can leave the
                    // player waiting for good.
                    if (!drawn(p)) return@launch unstick()
                    val end = (project.durationMs - 1).coerceAtLeast(0)
                    val at = positionMs.coerceIn(0, end)
                    // Players ignore a seek to where they already are, so step a millisecond aside and back.
                    val target = if (shownAt != at) at else if (at < end) at + 1 else (at - 1).coerceAtLeast(0)
                    shownAt = target
                    p.seekTo(target)
                }
                // A slider moves faster than pictures can be drawn: one draw at a time.
                delay(90)
                if (!stale && !p.playWhenReady && !drawn(p)) return@launch unstick()
            }
        }
    }

    /** Waits for [p] to finish what it was last told to do; false when it never does. */
    private suspend fun drawn(p: CompositionPlayer): Boolean {
        val from = SystemClock.elapsedRealtime()
        while (player === p && p.playbackState == Player.STATE_BUFFERING) {
            // Counted from the last picture, not through a row of seeks that each come back.
            if (SystemClock.elapsedRealtime() - maxOf(from, readyAt) > STUCK_MS) return false
            delay(30)
        }
        return true
    }

    /** A player that never comes back with a picture is replaced, a few times at most. */
    private fun unstick() {
        val now = SystemClock.elapsedRealtime()
        if (now - failedAt > 60_000) failures = 0
        failedAt = now
        if (++failures > 3) return
        Log.w("ATCUT", "preview stuck at $positionMs, building another")
        viewModelScope.launch {
            // Asked to play when it stuck: the new one plays.
            val again = player?.playWhenReady == true
            releasePlayer()
            resume = again
            reload()
        }
    }

    /** True while the preview still owes a picture; the tests wait for it. */
    internal val previewBusy get() = loadJob?.isActive == true || drawing?.isActive == true || watching?.isActive == true

    /** Shows the picture at [ms] without moving the playhead: the edge of a clip while it is being trimmed. */
    fun peek(ms: Long) {
        val p = player ?: return
        val target = ms.coerceIn(0, (project.durationMs - 1).coerceAtLeast(0))
        if (target == shownAt) return
        shownAt = target
        p.seekTo(target)
    }

    private fun newPlayer(): CompositionPlayer {
        val created = CompositionPlayer.Builder(context)
            .setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), true)
            .build()
        surface?.let { created.setVideoSurfaceView(it) }
        created.addListener(object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                if (player !== created) return
                playing = isPlaying
                if (isPlaying) follow() else ticker?.cancel()
            }

            override fun onRenderedFirstFrame() {
                Log.i("ATCUT", "preview first frame")
            }

            override fun onPlaybackStateChanged(playbackState: Int) {
                Log.i("ATCUT", "preview state $playbackState at ${created.currentPosition} want $positionMs")
                if (player !== created) return
                if (playbackState == Player.STATE_READY) readyAt = SystemClock.elapsedRealtime()
                // Once per newly built preview: every redraw is a seek and ends in READY again.
                if (playbackState == Player.STATE_READY && drawWhenReady && !created.playWhenReady) {
                    drawWhenReady = false
                    redraw()
                }
                if (playbackState == Player.STATE_ENDED) {
                    created.pause()
                    positionMs = project.durationMs
                }
            }

            override fun onPlayerError(error: PlaybackException) {
                if (player !== created) return
                Log.e("ATCUT", "preview failed", error)
                recover(error)
            }
        })
        return created
    }

    /** A player that has failed stays failed, so another one is built; only a phone that keeps failing is told. */
    private fun recover(error: PlaybackException) {
        val now = SystemClock.elapsedRealtime()
        if (now - failedAt > 20_000) failures = 0
        failedAt = now
        val attempt = ++failures
        viewModelScope.launch {
            // Not from inside the failed player's own call.
            delay(250L * attempt.coerceAtMost(4))
            releasePlayer()
            if (attempt <= 3) reload() else message = tr("Lỗi xem trước", "Preview failed") + ": " + error.errorCodeName
        }
    }

    private fun follow() {
        ticker?.cancel()
        ticker = viewModelScope.launch {
            while (isActive) {
                player?.let {
                    if (it.isPlaying) positionMs = it.currentPosition.coerceIn(0, project.durationMs)
                    if (stopAt >= 0 && positionMs >= stopAt) {
                        stopAt = -1
                        it.pause()
                    }
                }
                delay(33)
            }
        }
    }

    fun togglePlay() {
        // Given up on after repeated failures: asking to play tries once more.
        val p = player ?: return reload()
        if (p.playWhenReady && p.playbackState != Player.STATE_ENDED) {
            stopAt = -1
            p.pause()
            return
        }
        if (positionMs >= project.durationMs - 50) {
            positionMs = 0
            p.seekTo(0)
        } else if (shownAt != positionMs) {
            p.seekTo(positionMs)
        }
        shownAt = -1
        if (p.playbackState == Player.STATE_IDLE) p.prepare()
        p.play()
        watch()
    }

    fun pause() {
        stopAt = -1
        resume = false
        player?.pause()
    }

    /** Plays [from] to [to] once, to show a movement or a transition that a still picture cannot. */
    fun playRange(from: Long, to: Long) {
        pause()
        seek(from)
        stopAt = to.coerceAtMost(project.durationMs - 50)
        togglePlay()
    }

    fun seek(ms: Long) {
        val target = ms.coerceIn(0, project.durationMs)
        if (target == positionMs) return
        stopAt = -1
        player?.pause()
        positionMs = target
        shownAt = target.coerceAtMost((project.durationMs - 1).coerceAtLeast(0))
        player?.seekTo(shownAt)
        watch()
    }

    /** Scrubbing sends seek after seek; once it rests, see that the picture really came. */
    private fun watch() {
        watching?.cancel()
        watching = viewModelScope.launch {
            delay(90)
            val p = player ?: return@launch
            if (!drawn(p)) unstick()
        }
    }

    private fun releasePlayer() {
        loadJob?.cancel()
        drawing?.cancel()
        dropPlayer()
    }

    private fun dropPlayer() {
        ticker?.cancel()
        playing = false
        shownAt = -1
        loadedKey = null
        // Forgotten first: what it still reports while being taken down is no longer anybody's business.
        val old = player
        player = null
        old?.release()
    }

    /** The app left the screen. */
    fun background() {
        pause()
        stopRecording()
        commit()
        if (opened) Store.save(context, project)
    }

    // ----- export

    fun export(quality: Int) {
        if (project.clips.isEmpty()) return
        val title = tr("Đang xuất video…", "Exporting…")
        job(title) {
            // Phones have few video codecs: free the preview's before encoding.
            releasePlayer()
            val file = Exporter.video(context, project, quality, Prefs.fps) { busy = Busy(title, it) }
            exported = withContext(Dispatchers.IO) { saveToGallery(context, file) }
        }
    }

    override fun onCleared() {
        studio.rest()
        // Waits for a reading that is still running, so it is not done on this thread.
        kotlin.concurrent.thread { studio.engine.close() }
        recorder?.release()
        stopVoicePreview()
        releasePlayer()
    }
}
