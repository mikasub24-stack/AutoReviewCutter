package app.autostudio.editor

import android.graphics.Bitmap
import android.graphics.Color
import android.media.MediaMetadataRetriever
import android.net.Uri
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.math.abs

@RunWith(AndroidJUnit4::class)
class DeviceTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val app = instrumentation.targetContext

    private fun asset(name: String): Uri {
        val file = File(app.cacheDir, name)
        instrumentation.context.assets.open(name).use { input -> file.outputStream().use { input.copyTo(it) } }
        return Uri.fromFile(file)
    }

    private fun sample(frame: Bitmap): List<Int> =
        listOf(0.2f, 0.4f, 0.6f, 0.8f).map { frame.getPixel((frame.width * it).toInt(), frame.height / 2) }

    private fun brightness(c: Int) = (Color.red(c) + Color.green(c) + Color.blue(c)) / 3

    /** Trim + speed + filter + text + transition + motion + music, then check the written file. */
    @Test
    fun exportsAnEditedVideo() {
        val project = Project(
            clips = listOf(
                Clip(asset("a.mp4").toString(), 3000, startMs = 500, endMs = 2500, speed = 2f, filter = Filter.MONO, text = "Xin chào Auto Studio"),
                Clip(asset("b.mp4").toString(), 3000, transition = Transition.FADE_BLACK, motion = Motion.ZOOM_IN, volume = 0.5f),
            ),
            music = Music(asset("music.m4a").toString(), "music", 2000),
            hd = false,
        )
        val done = CountDownLatch(1)
        var output: File? = null
        var error: String? = null
        instrumentation.runOnMainSync {
            Exporter(app).start(project, {}, { output = it; done.countDown() }, { error = it; done.countDown() })
        }
        assertTrue("export timed out", done.await(4, TimeUnit.MINUTES))
        assertNull(error, error)
        val retriever = MediaMetadataRetriever()
        retriever.setDataSource(output!!.absolutePath)
        val duration = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)!!.toLong()
        assertTrue("duration $duration", abs(duration - 4000) < 300)
        assertEquals("yes", retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO))
        fun frame(ms: Long) = retriever.getFrameAtTime(ms * 1000, MediaMetadataRetriever.OPTION_CLOSEST)!!

        val first = frame(300)
        assertTrue("portrait ${first.width}x${first.height}", abs(first.width.toFloat() / first.height - 9f / 16f) < 0.03f)
        sample(first).forEach {
            assertTrue("black and white ${Integer.toHexString(it)}", abs(Color.red(it) - Color.green(it)) < 24 && abs(Color.green(it) - Color.blue(it)) < 24)
        }
        val fadedIn = sample(frame(1030)).map(::brightness)
        assertTrue("start of the fade is dark $fadedIn", fadedIn.all { it < 60 })
        for (at in longArrayOf(2030, 2500)) {
            val later = sample(frame(at))
            assertTrue("orange at $at ${later.map { Integer.toHexString(it) }}", later.all { Color.red(it) > 180 && Color.blue(it) < 90 })
        }
        retriever.release()

        val saved = saveToGallery(app, output!!)
        app.contentResolver.openInputStream(saved)!!.use { assertTrue(it.read() >= 0) }
        app.contentResolver.delete(saved, null, null)
    }

    /** The app opens, takes two videos, previews them and survives the basic edits. */
    @Test
    fun previewsAndEditsTheTimeline() {
        val a = asset("a.mp4")
        val b = asset("b.mp4")
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            lateinit var model: EditorViewModel
            scenario.onActivity { model = it.model; model.newProject(); model.addVideos(listOf(a, b)) }
            waitFor(model, "clips added") { model.project.clips.size == 2 }
            Thread.sleep(3000)
            instrumentation.runOnMainSync { model.togglePlay() }
            waitFor(model, "playback moves") { model.positionMs > 700 }
            instrumentation.runOnMainSync {
                model.pause()
                model.seek(1500)
                model.edit { it.split(model.positionMs) }
                model.edit { p -> p.update(p.clips[0].id) { it.copy(filter = Filter.SEPIA, speed = 1.5f, motion = Motion.SHAKE) } }
                model.edit { it.copy(ratio = Ratio.SQUARE) }
            }
            assertEquals(3, model.project.clips.size)
            Thread.sleep(2000)
            instrumentation.runOnMainSync { model.seek(0); model.togglePlay() }
            waitFor(model, "plays after edits") { model.positionMs > 700 }
            assertNull(model.message, model.message)
            instrumentation.runOnMainSync {
                model.pause()
                model.undo()
                model.newProject()
            }
        }
    }

    /** Polls on the main thread; fails as soon as the editor reports an error. */
    private fun waitFor(model: EditorViewModel, what: String, condition: () -> Boolean) {
        val end = System.currentTimeMillis() + 40_000
        var state = ""
        while (System.currentTimeMillis() < end) {
            var ok = false
            var error: String? = null
            instrumentation.runOnMainSync {
                ok = condition()
                error = model.message
                state = "position=${model.positionMs} playing=${model.playing} clips=${model.project.clips.size}"
            }
            assertNull("$what: $error", error)
            if (ok) return
            Thread.sleep(100)
        }
        fail("timed out: $what ($state)")
    }
}
