package app.atcut.editor

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.util.Log
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.lifecycle.ViewModelProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import kotlin.math.abs

private val instrumentation get() = InstrumentationRegistry.getInstrumentation()
private val app: Context get() = instrumentation.targetContext

private fun asset(name: String): File {
    val out = File(app.cacheDir, "test-$name")
    instrumentation.context.assets.open(name).use { input -> out.outputStream().use { input.copyTo(it) } }
    return out
}

private fun picture(): File {
    val bitmap = Bitmap.createBitmap(640, 480, Bitmap.Config.ARGB_8888)
    for (y in 0 until 480) for (x in 0 until 640) bitmap.setPixel(x, y, Color.rgb(x * 255 / 640, y * 255 / 480, if ((x / 40 + y / 40) % 2 == 0) 220 else 60))
    return File(app.cacheDir, "test-picture.jpg").apply { outputStream().use { bitmap.compress(Bitmap.CompressFormat.JPEG, 90, it) } }
}

/** An export that never ends must fail its test, not hang the whole run. */
private suspend fun export(name: String, project: Project, quality: Int, fps: Int = 0): File {
    Log.i("ATCUT", "export $name starts")
    val from = System.currentTimeMillis()
    try {
        return withTimeout(150_000) { Exporter.video(app, project, quality, fps) {} }.also { Log.i("ATCUT", "export $name ok ${(System.currentTimeMillis() - from) / 1000}s") }
    } catch (e: Throwable) {
        Log.i("ATCUT", "export $name FAIL ${(System.currentTimeMillis() - from) / 1000}s ${e.message?.take(300)}")
        throw e
    }
}

private fun video(file: File, speed: Float = 1f): Clip {
    val info = Media.probe(app, Uri.fromFile(file))!!
    return Clip(uri = Uri.fromFile(file).toString(), sourceMs = info.durationMs, hasAudio = info.hasAudio, speed = speed)
}

private fun image(ms: Long) = Clip(uri = Uri.fromFile(picture()).toString(), sourceMs = IMAGE_MAX_MS, endMs = ms, image = true, hasAudio = false)

private data class Result(val durationMs: Long, val width: Int, val height: Int, val brightness: Int)

private fun read(file: File): Result {
    val r = MediaMetadataRetriever()
    r.setDataSource(file.absolutePath)
    fun number(key: Int) = r.extractMetadata(key)!!.toInt()
    val rotated = number(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION) % 180 != 0
    val w = number(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)
    val h = number(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)
    val duration = r.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)!!.toLong()
    val frame = r.getFrameAtTime(duration * 500, MediaMetadataRetriever.OPTION_CLOSEST)!!
    var sum = 0L
    var n = 0
    for (y in 0 until frame.height step 16) for (x in 0 until frame.width step 16) {
        val c = frame.getPixel(x, y)
        sum += (Color.red(c) + Color.green(c) + Color.blue(c)) / 3
        n++
    }
    r.release()
    return Result(duration, if (rotated) h else w, if (rotated) w else h, (sum / n).toInt())
}

@RunWith(AndroidJUnit4::class)
class ExportTest {
    @Test
    fun exportsAProjectWithEverything() = runBlocking<Unit> {
        val a = video(asset("a.mp4")).copy(filter = Filter.VIVID, fx = Fx.GLOW, motion = Motion.ZOOM_IN, adjust = Adjust(sharpen = 0.5f, vignette = 0.5f, grain = 0.3f, warmth = 0.3f))
        val still = image(2000).copy(transition = Transition.DISSOLVE, fx = Fx.SNOW)
        val b = video(asset("b.mp4"), speed = 2f).copy(transition = Transition.BLUR, fx = Fx.SHAKE_RGB, mirror = true, rotation = 180)
        val music = asset("music.m4a")
        val length = Media.probe(app, Uri.fromFile(music))!!.durationMs
        var project = Project(
            clips = listOf(a, still, b),
            canvas = Canvas.BLUR,
            resolution = 720,
            layers = listOf(
                Layer(LayerKind.TEXT, 0, 3000, "Xin chào ATCut", y = 0.2f, anim = Anim.POP, style = TextStyle(font = "lobster", box = 0xCC000000.toInt())),
                Layer(LayerKind.STICKER, 500, 2000, "🔥", x = 0.75f, anim = Anim.SWING),
                Layer(LayerKind.IMAGE, 1000, 2000, uri = Uri.fromFile(picture()).toString(), x = 0.3f, y = 0.35f, scale = 0.8f, rotation = 10f),
            ),
            sounds = listOf(
                Sound(Uri.fromFile(music).toString(), "bg", length, loop = true, volume = 0.4f),
                Sound(Uri.fromFile(music).toString(), "fx", length, startMs = 1500, outMs = minOf(1500L, length), speed = 1.5f, fadeIn = true, fadeOut = true),
            ),
        )
        project = project.addCaption(200, "phụ đề thử nghiệm chạy chữ")

        val out = export("everything", project, 1)
        val result = read(out)
        assertEquals(720, result.width)
        assertEquals(1280, result.height)
        assertTrue("length ${result.durationMs} for ${project.durationMs}", abs(result.durationMs - project.durationMs) < 500)
        assertTrue("picture is black", result.brightness > 12)
        out.delete()

        val speech = Exporter.speech(app, project) {}
        assertNotNull(speech)
        assertTrue(speech!!.length() > 1000)
        speech.delete()
    }

    /** One thing at a time, so a failure says which part of the pipeline it comes from. */
    @Test
    fun exportsEachPartOnItsOwn() = runBlocking<Unit> {
        val fileA = asset("a.mp4")
        val fileB = asset("b.mp4")
        val music = asset("music.m4a")
        val tune = Uri.fromFile(music).toString()
        val length = Media.probe(app, Uri.fromFile(music))!!.durationMs
        val a = video(fileA)
        val b = video(fileB)
        fun one(vararg clips: Clip) = Project(clips = clips.toList(), resolution = 360)
        val cases = listOf(
            "plain" to one(a, b),
            "blur-canvas" to one(a).copy(canvas = Canvas.BLUR),
            "effects" to one(a.copy(fx = Fx.GLOW, adjust = Adjust(sharpen = 0.5f, grain = 0.3f))),
            "motion-filter" to one(a.copy(motion = Motion.ZOOM_IN, filter = Filter.VIVID)),
            "dissolve" to one(a, image(1500).copy(transition = Transition.DISSOLVE), b.copy(transition = Transition.BLUR)),
            "speed" to one(a, b.copy(speed = 2f)),
            "turned" to one(a.copy(mirror = true, rotation = 90)),
            "titles" to one(a).copy(layers = listOf(Layer(LayerKind.TEXT, 0, 1500, "ATCut", anim = Anim.POP))).addCaption(100, "xin chao"),
            "music" to one(a, b).copy(sounds = listOf(Sound(tune, "bg", length, loop = true, volume = 0.4f))),
            "sound" to one(a, b).copy(sounds = listOf(Sound(tune, "fx", length, startMs = 800, outMs = minOf(1500L, length), speed = 1.5f, fadeIn = true, fadeOut = true))),
        )
        val report = StringBuilder("a=${a.durationMs}ms audio=${a.hasAudio} b=${b.durationMs}ms audio=${b.hasAudio} music=${length}ms")
        var failures = 0
        for ((name, project) in cases) {
            val from = System.currentTimeMillis()
            val outcome = runCatching {
                val out = export(name, project, 0)
                val result = read(out)
                out.delete()
                check(abs(result.durationMs - project.durationMs) < 700) { "length ${result.durationMs} not ${project.durationMs}" }
                check(result.brightness > 8) { "black picture" }
            }
            if (outcome.isFailure) failures++
            report.append(" ; $name ${if (outcome.isSuccess) "ok" else "FAIL " + outcome.exceptionOrNull()?.message?.take(90)} ${(System.currentTimeMillis() - from) / 1000}s")
        }
        InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")?.let { File(it).mkdirs(); File(it, "report.txt").writeText(report.toString()) }
        assertTrue(report.toString(), failures == 0)
    }

    /** Cover boxes, zoom and crop, speed curve, library stickers and sounds, keyframes, frame rate. */
    @Test
    fun exportsTheNewTools() = runBlocking<Unit> {
        val a = video(asset("a.mp4"))
        fun one(clip: Clip) = Project(clips = listOf(clip), resolution = 360)
        val ids = Library.stickers(app).flatMap { it.ids }
        val moving = ids.first { it.startsWith("motion_") }
        val effect = Library.sounds(app).first()
        val covers = Cover.entries.mapIndexed { i, cover -> Layer(LayerKind.BLUR, 0, 60_000, y = 0.2f + i * 0.3f, w = 0.9f, h = 0.15f, cover = cover) }
        val moved = Layer(LayerKind.IMAGE, 0, 1500, uri = Library.stickerUri(ids.first())).withKey(0).posed(1000) { it.copy(x = 0.2f, scale = 1.8f) }
        val curved = one(a).let { it.curve(it.clips[0].id, Curve.BULLET) }
        assertEquals(Curve.BULLET.speeds.size, curved.clips.size)
        val cases = listOf(
            "covers" to one(a).copy(layers = covers),
            "zoom-crop" to one(a.copy(zoom = 1.6f, panX = 0.2f, panY = -0.1f, crop = Edges(0.1f, 0.05f, 0.1f, 0.05f))).copy(canvas = Canvas.BLUR),
            "zoom-out" to one(a.copy(zoom = 0.6f)),
            "curve" to curved,
            "stickers" to one(a).copy(layers = listOf(moved, Layer(LayerKind.IMAGE, 0, 1500, uri = Library.stickerUri(moving), y = 0.2f))),
            "effect-sound" to one(a).copy(sounds = listOf(Sound(Library.soundUri(effect.id), effect.en, effect.ms, startMs = 300))),
        )
        val report = StringBuilder()
        var failures = 0
        for ((name, project) in cases) {
            val outcome = runCatching {
                val out = export(name, project, 0, if (name == "covers") 30 else 0)
                val result = read(out)
                out.delete()
                check(abs(result.durationMs - project.durationMs) < 700) { "length ${result.durationMs} not ${project.durationMs}" }
                check(result.brightness > 8) { "black picture" }
            }
            if (outcome.isFailure) failures++
            report.append(" ; $name ${if (outcome.isSuccess) "ok" else "FAIL " + outcome.exceptionOrNull()?.message?.take(90)}")
        }
        assertTrue(report.toString(), failures == 0)

        // A black box above the middle must be black there in the exported file, and nowhere near its mirror place.
        val black = one(a).copy(layers = listOf(Layer(LayerKind.BLUR, 0, 60_000, y = 0.42f, w = 0.6f, h = 0.08f, cover = Cover.SOLID)))
        val covered = export("black-box", black, 0)
        val retriever = MediaMetadataRetriever().apply { setDataSource(covered.absolutePath) }
        val middle = retriever.getFrameAtTime(1_000_000, MediaMetadataRetriever.OPTION_CLOSEST)!!
        retriever.release()
        fun light(y: Float) = middle.getPixel(middle.width / 2, (middle.height * y).toInt()).let { Color.red(it) + Color.green(it) + Color.blue(it) }
        assertTrue("box not drawn: ${light(0.42f)}", light(0.42f) < 90)
        assertTrue("box drawn upside down: ${light(0.58f)}", light(0.58f) > 90)
        covered.delete()

        val levels = Audio.levels(app, a.uri, 0, a.durationMs, 30) { false }
        assertTrue("levels ${levels.size}", levels.size > 50 && levels.any { it > 0.01f })
        val frame = stillFrame(app, one(a).copy(layers = covers), 500)
        assertNotNull(frame)
        assertTrue(frame!!.width >= 360)
    }

    @Test
    fun removesTheBackground() = runBlocking<Unit> {
        fun save(name: String, draw: (android.graphics.Canvas) -> Unit): String {
            val bitmap = Bitmap.createBitmap(480, 480, Bitmap.Config.ARGB_8888)
            draw(android.graphics.Canvas(bitmap))
            val file = File(app.cacheDir, "test-$name.png").apply { outputStream().use { bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) } }
            return Uri.fromFile(file).toString()
        }
        fun paint(color: Int) = android.graphics.Paint().apply { this.color = color }
        // A green screen with a red thing in the upper left and a grey one in the lower right.
        val shot = save("screen") {
            it.drawColor(Color.rgb(0, 177, 64))
            it.drawRect(60f, 60f, 200f, 200f, paint(Color.rgb(210, 30, 30)))
            it.drawRect(280f, 280f, 420f, 420f, paint(Color.rgb(128, 128, 128)))
        }
        val behind = save("behind") {
            it.drawColor(Color.YELLOW)
            it.drawRect(0f, 240f, 480f, 480f, paint(Color.MAGENTA))
        }
        val clip = Clip(uri = shot, sourceMs = IMAGE_MAX_MS, endMs = 1000, image = true, hasAudio = false, cutout = Cutout.SCREEN, behind = Behind.COLOR, backColor = Color.BLUE, keyColor = Color.rgb(0, 177, 64))
        fun project(c: Clip) = Project(clips = listOf(c), resolution = 360, ratio = Ratio.SQUARE)
        suspend fun middle(name: String, c: Clip): Bitmap {
            val out = export(name, project(c), 2)
            val retriever = MediaMetadataRetriever().apply { setDataSource(out.absolutePath) }
            val frame = retriever.getFrameAtTime(500_000, MediaMetadataRetriever.OPTION_CLOSEST)!!
            retriever.release()
            out.delete()
            return frame
        }
        // What is at a point given in the 480 pixel drawing above.
        fun Bitmap.sees(x: Int, y: Int, color: Int, what: String) {
            val p = getPixel(x * width / 480, y * height / 480)
            val off = maxOf(abs(Color.red(p) - Color.red(color)), abs(Color.green(p) - Color.green(color)), abs(Color.blue(p) - Color.blue(color)))
            assertTrue("$what at $x,$y is ${Color.red(p)},${Color.green(p)},${Color.blue(p)}", off < 60)
        }
        fun screenResult(frame: Bitmap, how: String) {
            frame.sees(130, 130, Color.rgb(210, 30, 30), "$how: the red thing")
            frame.sees(350, 350, Color.rgb(128, 128, 128), "$how: the grey thing")
            frame.sees(350, 130, Color.BLUE, "$how: the screen")
            frame.sees(130, 350, Color.BLUE, "$how: the screen")
        }
        screenResult(middle("cut-screen", clip), "export")
        screenResult(stillFrame(app, project(clip), 500)!!, "still")

        val photo = middle("cut-photo", clip.copy(behind = Behind.PICTURE, backUri = behind))
        photo.sees(350, 130, Color.YELLOW, "photo behind, upright")
        photo.sees(130, 350, Color.MAGENTA, "photo behind, upright")
        photo.sees(130, 130, Color.rgb(210, 30, 30), "photo behind: the red thing")

        // The person path with a finder that calls red things people: the mask must land exactly on them.
        finderForTest = { small ->
            ByteArray(small.width * small.height) { i ->
                val p = small.getPixel(i % small.width, i / small.width)
                if (Color.red(p) > 150 && Color.green(p) < 100) -1 else 0
            }
        }
        try {
            val person = clip.copy(cutout = Cutout.PERSON)
            for ((how, frame) in listOf("person export" to middle("cut-mask", person), "person still" to stillFrame(app, project(person), 500)!!)) {
                frame.sees(130, 130, Color.rgb(210, 30, 30), "$how: found")
                frame.sees(130, 350, Color.BLUE, "$how: mirrored place")
                frame.sees(350, 350, Color.BLUE, "$how: the rest")
            }
        } finally {
            finderForTest = null
        }

        // The real person finder: it must load and run on a video, and find nobody in a flat drawing.
        val empty = middle("cut-nobody", clip.copy(cutout = Cutout.PERSON))
        empty.sees(350, 130, Color.BLUE, "nobody here")
        val moving = video(asset("a.mp4")).copy(cutout = Cutout.PERSON, behind = Behind.BLUR)
        val out = export("cut-video", Project(clips = listOf(moving), resolution = 360), 0)
        assertTrue(abs(read(out).durationMs - moving.durationMs) < 700)
        out.delete()
    }

    @Test
    fun exportsBuiltInTemplates() = runBlocking<Unit> {
        val media = listOf(video(asset("a.mp4")), image(3000))
        for (t in builtInTemplates { _, en -> en }.filter { it.id in listOf("product", "travel", "before-after") }) {
            val made = fillTemplate(t.recipe, media, t.name).copy(resolution = 360)
            val out = export("template-${t.id}", made, 0)
            val result = read(out)
            assertTrue("${t.id}: ${result.durationMs} not ${made.durationMs}", abs(result.durationMs - made.durationMs) < 700)
            assertTrue("${t.id} is black", result.brightness > 8)
            out.delete()
        }
        // A saved template comes back from disk as it was.
        val kept = asTemplate(fillTemplate(builtInTemplates { _, en -> en }.first().recipe, media, "mine"), "mine")
        Store.saveTemplate(app, kept)
        assertEquals(kept, Store.templates(app).first { it.id == kept.id })
        Store.deleteTemplate(app, kept.id)
        assertTrue(Store.templates(app).none { it.id == kept.id })
    }

    @Test
    fun exportsEveryTransitionAndRatio() = runBlocking<Unit> {
        val clips = Transition.entries.mapIndexed { i, t -> image(700).copy(transition = t, fx = Fx.entries[(i * 2 + 1) % Fx.entries.size], motion = Motion.entries[i % Motion.entries.size]) }
        val project = Project(clips = clips, resolution = 360, ratio = Ratio.SQUARE, canvas = Canvas.FILL)
        val out = export("transitions", project, 0)
        val result = read(out)
        assertEquals(360, result.width)
        assertEquals(360, result.height)
        assertTrue(abs(result.durationMs - project.durationMs) < 700)
        out.delete()
    }
}

@RunWith(AndroidJUnit4::class)
class ScreenTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    private fun shot(name: String) {
        // The test drives the screen's clock: without this the picture shows the screen before the last change.
        rule.mainClock.advanceTimeBy(1000)
        Thread.sleep(1500)
        val full = instrumentation.uiAutomation.takeScreenshot() ?: return
        val small = Bitmap.createScaledBitmap(full, 270, full.height * 270 / full.width, true)
        val dir = InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")?.let(::File) ?: File(app.filesDir, "shots")
        dir.mkdirs()
        File(dir, "$name.jpg").outputStream().use { small.compress(Bitmap.CompressFormat.JPEG, 28, it) }
    }

    @Test
    fun editsAndPlaysOnScreen() {
        val vm = ViewModelProvider(rule.activity)[EditorViewModel::class.java]
        shot("1-home")
        rule.onNodeWithText("Templates").performClick()
        rule.onNodeWithText("Travel").assertExists()
        shot("8-templates")
        rule.onNodeWithText("Projects").performClick()
        val a = asset("a.mp4")
        val b = asset("b.mp4")
        rule.runOnUiThread {
            vm.newProject()
            vm.addMedia(listOf(Uri.fromFile(a), Uri.fromFile(b), Uri.fromFile(picture())))
        }
        rule.waitUntil(30_000) { vm.project.clips.size == 3 }
        rule.runOnUiThread {
            vm.addText("Xin chào ATCut")
            vm.edit { it.addCaption(100, "phụ đề đang chạy chữ") }
            vm.addSticker("🔥")
            vm.setLayer { it.copy(x = 0.75f, y = 0.3f) }
            vm.selectedId = null
        }
        Thread.sleep(4000)
        rule.runOnUiThread { vm.togglePlay() }
        rule.waitUntil(40_000) { vm.positionMs > 600 }
        rule.runOnUiThread {
            vm.pause()
            assertEquals(null, vm.message)
            vm.seek(900)
        }
        Thread.sleep(2000)
        shot("2-editor")
        rule.runOnUiThread { vm.selectedId = vm.project.clips[0].id }
        rule.onNodeWithText("Filters").performScrollTo().performClick()
        rule.runOnUiThread { vm.setClip { it.copy(filter = Filter.TEAL_ORANGE) } }
        rule.onNodeWithText("Strength").assertExists()
        back()
        rule.onNodeWithText("Effects").performScrollTo().performClick()
        back()
        rule.runOnUiThread { vm.selectedId = null }
        rule.onNodeWithText("Captions").performScrollTo().performClick()
        back()
        rule.onNodeWithText("Stickers").performScrollTo().performClick()
        shot("3-stickers")
        back()
        rule.onNodeWithText("Hide").performScrollTo().performClick()
        rule.waitUntil(10_000) { vm.project.layers.any { it.kind == LayerKind.BLUR } }
        // Over the picture, so that the screenshot shows what the box does to it.
        rule.runOnUiThread { vm.setLayer { it.copy(y = 0.42f, h = 0.06f, cover = Cover.SOLID) } }
        Thread.sleep(5000)
        shot("4-cover")
        // The panel covers the toolbar until it is closed.
        back()
        rule.runOnUiThread { vm.selectedId = vm.project.clips[0].id }
        rule.onNodeWithText("Remove BG").performScrollTo().performClick()
        rule.onNodeWithText("Person").performClick()
        rule.onNodeWithText("New background").assertExists()
        rule.onNodeWithText("Color").performClick()
        Thread.sleep(6000)
        shot("7-remove-bg")
        rule.runOnUiThread {
            assertEquals(null, vm.message)
            vm.setClip { it.copy(cutout = Cutout.NONE) }
        }
        back()
        rule.runOnUiThread {
            assertEquals(null, vm.message)
            vm.close()
        }
        rule.waitUntil(20_000) { vm.projects.isNotEmpty() }
        rule.runOnUiThread { vm.settingsOpen = true }
        rule.onNodeWithText("App language").assertExists()
        shot("5-settings")
        rule.runOnUiThread { Prefs.setLanguage("zh") }
        rule.onNodeWithText("应用语言").assertExists()
        shot("6-settings-zh")
        rule.runOnUiThread {
            Prefs.setLanguage("auto")
            vm.settingsOpen = false
        }
    }

    private fun back() {
        rule.waitForIdle()
        rule.runOnUiThread { rule.activity.onBackPressedDispatcher.onBackPressed() }
    }
}
