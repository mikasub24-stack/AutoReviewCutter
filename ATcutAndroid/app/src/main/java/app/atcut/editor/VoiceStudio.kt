package app.atcut.editor

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import kotlin.concurrent.thread

/** A recording a voice can be made from. */
class VoiceSample(val wav: FloatArray, val rate: Int) {
    val seconds: Int get() = wav.size / rate
}

/* What the phone's own voices need: the model's files, the person's recording, and the voices made so far. */
class VoiceStudio(private val context: Context) {
    val engine = LocalVoices(File(context.filesDir, "localvoice")) { context.assets.open("nano_voices.json").use { it.readBytes().decodeToString() } }

    /** The voices that can be used, or null while the model is not on the phone. */
    var voices by mutableStateOf<List<Voice>?>(null)
        private set
    var recording by mutableStateOf(false)
        private set
    var seconds by mutableIntStateOf(0)
        private set
    var sample by mutableStateOf<VoiceSample?>(null)

    @Volatile
    private var listening = false
    private var player: MediaPlayer? = null

    suspend fun refresh() {
        voices = withContext(Dispatchers.IO) { if (engine.installed) engine.voices() else null }
    }

    /** Listens to the microphone until [stopRecording], at most 30 seconds. The caller holds the permission. */
    @SuppressLint("MissingPermission")
    fun startRecording(): Boolean {
        if (recording) return true
        stopSample()
        val rate = 44_100
        val smallest = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val record = runCatching {
            AudioRecord(MediaRecorder.AudioSource.MIC, rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(smallest * 2, rate))
        }.getOrNull() ?: return false
        if (record.state != AudioRecord.STATE_INITIALIZED || runCatching { record.startRecording() }.isFailure) {
            record.release()
            return false
        }
        seconds = 0
        sample = null
        recording = true
        listening = true
        thread {
            val all = FloatArray(rate * 30)
            var n = 0
            val part = ShortArray(rate / 10)
            while (listening && n < all.size) {
                val got = record.read(part, 0, part.size)
                if (got <= 0) break
                for (i in 0 until minOf(got, all.size - n)) all[n++] = part[i] / 32768f
                seconds = n / rate
            }
            runCatching { record.stop() }
            record.release()
            sample = VoiceSample(all.copyOf(n), rate)
            listening = false
            recording = false
        }
        return true
    }

    fun stopRecording() {
        listening = false
    }

    /** Takes the recording from a sound or video file instead. False when the file has no sound. */
    suspend fun read(uri: Uri): Boolean {
        val found = withContext(Dispatchers.IO) { runCatching { Audio.samples(context, uri, 30) }.getOrNull() } ?: return false
        sample = VoiceSample(found.first, found.second)
        return true
    }

    fun playSample() {
        val s = sample ?: return
        stopSample()
        runCatching {
            val file = File(context.cacheDir, "my-sample.wav").apply { writeBytes(VoiceAudio.wav(s.wav, s.rate)) }
            player = MediaPlayer().apply {
                setDataSource(file.absolutePath)
                prepare()
                start()
            }
        }
    }

    private fun stopSample() {
        player?.release()
        player = null
    }

    /** Called when the voice panel closes. */
    fun rest() {
        stopRecording()
        stopSample()
    }
}
