package app.autostudio.editor

import android.app.Application
import android.content.Intent
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.provider.OpenableColumns
import android.view.SurfaceView
import androidx.annotation.OptIn
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.PlaybackException
import androidx.media3.common.util.ExperimentalApi
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.transformer.CompositionPlayer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private const val PREVIEW_SHORT_SIDE = 540

@OptIn(UnstableApi::class, ExperimentalApi::class)
class EditorViewModel(application: Application) : AndroidViewModel(application) {
    private val context get() = getApplication<Application>()

    var project by mutableStateOf(Store.load(application))
        private set
    var selectedId by mutableStateOf<Long?>(null)
    var positionMs by mutableLongStateOf(0L)
        private set
    var playing by mutableStateOf(false)
        private set
    var exportProgress by mutableStateOf<Int?>(null)
        private set
    var exported by mutableStateOf<Uri?>(null)
    var message by mutableStateOf<String?>(null)
    var canUndo by mutableStateOf(false)
        private set
    var canRedo by mutableStateOf(false)
        private set

    private val undoStack = ArrayDeque<Project>()
    private val redoStack = ArrayDeque<Project>()
    private var beforeLive: Project? = null

    private var player: CompositionPlayer? = null
    private var surface: SurfaceView? = null
    private var loadJob: Job? = null
    private var ticker: Job? = null
    private val exporter = Exporter(application)

    /** The clip the toolbar works on: the selected one, otherwise the one under the playhead. */
    val current: Clip? get() = project.clip(selectedId) ?: project.clips.getOrNull(project.indexAt(positionMs))

    init {
        if (project.clips.isNotEmpty()) reload()
    }

    // ----- editing

    fun edit(change: (Project) -> Project) {
        commit()
        val next = change(project)
        if (next == project) return
        push(project)
        apply(next)
    }

    /** A change that is still in progress (slider, trim handle, typing); [commit] makes it one undo step. */
    fun live(change: (Project) -> Project) {
        val next = change(project)
        if (next == project) return
        if (beforeLive == null) beforeLive = project
        apply(next)
    }

    fun commit() {
        val before = beforeLive ?: return
        beforeLive = null
        if (before != project) push(before)
    }

    private fun push(state: Project) {
        undoStack.addLast(state)
        if (undoStack.size > 60) undoStack.removeFirst()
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
        if (next.clip(selectedId) == null) selectedId = null
        positionMs = positionMs.coerceIn(0, (next.durationMs - 1).coerceAtLeast(0))
        Store.save(context, next)
        reload()
    }

    fun newProject() {
        selectedId = null
        positionMs = 0
        edit { Project(ratio = it.ratio, crop = it.crop, hd = it.hd) }
    }

    // ----- adding media

    fun addVideos(uris: List<Uri>) {
        if (uris.isEmpty()) return
        viewModelScope.launch {
            val clips = withContext(Dispatchers.IO) {
                uris.mapNotNull { uri ->
                    keepAccess(uri)
                    duration(uri)?.let { Clip(uri = uri.toString(), sourceMs = it) }
                }
            }
            if (clips.size < uris.size) message = context.getString(R.string.cannot_open)
            if (clips.isNotEmpty()) edit { it.copy(clips = it.clips + clips) }
        }
    }

    fun setMusic(uri: Uri) {
        viewModelScope.launch {
            val music = withContext(Dispatchers.IO) {
                keepAccess(uri)
                duration(uri)?.let { Music(uri.toString(), displayName(uri), it) }
            }
            if (music == null) message = context.getString(R.string.cannot_open)
            else edit { it.copy(music = music) }
        }
    }

    private fun keepAccess(uri: Uri) {
        runCatching { context.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }
    }

    private fun duration(uri: Uri): Long? {
        val retriever = MediaMetadataRetriever()
        return try {
            retriever.setDataSource(context, uri)
            retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()?.takeIf { it >= MIN_CLIP_MS }
        } catch (e: Exception) {
            null
        } finally {
            retriever.release()
        }
    }

    private fun displayName(uri: Uri): String = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        }
    }.getOrNull() ?: uri.lastPathSegment ?: "audio"

    // ----- preview

    fun attach(view: SurfaceView) {
        surface = view
        player?.setVideoSurfaceView(view)
    }

    private fun reload() {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            delay(150)
            load()
        }
    }

    private fun load() {
        if (project.clips.isEmpty()) {
            releasePlayer()
            return
        }
        try {
            val target = player ?: newPlayer().also { player = it }
            target.setComposition(buildComposition(project, PREVIEW_SHORT_SIDE), positionMs)
            if (target.playbackState == Player.STATE_IDLE) target.prepare()
        } catch (e: Exception) {
            message = context.getString(R.string.preview_failed) + ": " + (e.message ?: e.javaClass.simpleName)
            releasePlayer()
        }
    }

    private fun newPlayer(): CompositionPlayer {
        val created = CompositionPlayer.Builder(context)
            .setAudioAttributes(
                AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(),
                true,
            )
            .build()
        surface?.let { created.setVideoSurfaceView(it) }
        created.addListener(object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                playing = isPlaying
                if (isPlaying) follow() else ticker?.cancel()
            }

            override fun onPlaybackStateChanged(playbackState: Int) {
                if (playbackState == Player.STATE_ENDED) {
                    created.pause()
                    positionMs = project.durationMs
                }
            }

            override fun onPlayerError(error: PlaybackException) {
                message = context.getString(R.string.preview_failed) + ": " + error.errorCodeName
            }
        })
        return created
    }

    private fun follow() {
        ticker?.cancel()
        ticker = viewModelScope.launch {
            while (isActive) {
                player?.let { if (it.isPlaying) positionMs = it.currentPosition.coerceIn(0, project.durationMs) }
                delay(33)
            }
        }
    }

    fun togglePlay() {
        val p = player ?: return
        if (p.playWhenReady && p.playbackState != Player.STATE_ENDED) {
            p.pause()
            return
        }
        if (positionMs >= project.durationMs - 50) {
            positionMs = 0
            p.seekTo(0)
        }
        if (p.playbackState == Player.STATE_IDLE) p.prepare()
        p.play()
    }

    fun pause() {
        player?.pause()
    }

    fun seek(ms: Long) {
        val target = ms.coerceIn(0, project.durationMs)
        if (target == positionMs) return
        player?.pause()
        positionMs = target
        player?.seekTo(target.coerceAtMost((project.durationMs - 1).coerceAtLeast(0)))
    }

    private fun releasePlayer() {
        ticker?.cancel()
        playing = false
        player?.release()
        player = null
    }

    // ----- export

    fun export() {
        commit()
        if (project.clips.isEmpty() || exportProgress != null) return
        // Phones have few video codecs: free the preview's before encoding.
        loadJob?.cancel()
        releasePlayer()
        exportProgress = 0
        exporter.start(
            project,
            onProgress = { if (exportProgress != null) exportProgress = it },
            onDone = { file ->
                viewModelScope.launch {
                    try {
                        exported = withContext(Dispatchers.IO) { saveToGallery(context, file) }
                    } catch (e: Exception) {
                        message = context.getString(R.string.export_failed) + ": " + e.message
                    }
                    finishExport()
                }
            },
            onError = {
                message = context.getString(R.string.export_failed) + ": " + it
                finishExport()
            },
        )
    }

    fun cancelExport() {
        exporter.cancel()
        finishExport()
    }

    private fun finishExport() {
        exportProgress = null
        reload()
    }

    override fun onCleared() {
        exporter.cancel()
        releasePlayer()
    }
}
