package app.atcut.editor

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.util.Log
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.click
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTextReplacement
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.pinch
import androidx.compose.ui.test.swipeRight
import androidx.compose.ui.unit.dp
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

private fun skinPicture(): File {
    val bitmap = Bitmap.createBitmap(640, 360, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.rgb(198, 148, 120)) }
    return File(app.cacheDir, "test-skin.jpg").apply { outputStream().use { bitmap.compress(Bitmap.CompressFormat.JPEG, 95, it) } }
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
                Layer(LayerKind.STICKER, 500, 2000, "🔥", x = 0.75f, loop = Loop.SWING),
                Layer(LayerKind.IMAGE, 1000, 2000, uri = Uri.fromFile(picture()).toString(), x = 0.3f, y = 0.35f, scale = 0.8f, rotation = 10f),
            ),
            sounds = listOf(
                Sound(Uri.fromFile(music).toString(), "bg", length, loop = true, volume = 0.4f),
                Sound(Uri.fromFile(music).toString(), "fx", length, startMs = 1500, outMs = minOf(1500L, length), speed = 1.5f, fadeInMs = 500, fadeOutMs = 500),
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
            "titles" to one(a).copy(
                layers = listOf(
                    Layer(LayerKind.TEXT, 0, 1500, "ATCut", anim = Anim.POP),
                    Layer(LayerKind.TEXT, 0, 1500, "Xin chào", y = 0.7f, style = TextStyle("paytone", effect = TextFx.GOLD, bubble = Bubble.CLOUD), anim = Anim.FLIP, animOut = Anim.SPIN, loop = Loop.JELLY),
                ),
            ).addCaption(100, "xin chao"),
            "music" to one(a, b).copy(sounds = listOf(Sound(tune, "bg", length, loop = true, volume = 0.4f))),
            "sound" to one(a, b).copy(sounds = listOf(Sound(tune, "fx", length, startMs = 800, outMs = minOf(1500L, length), speed = 1.5f, fadeInMs = 500, fadeOutMs = 500))),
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

    /** A tall video laid over a wide one, in a square frame. */
    @Test
    fun laysVideoOverVideo() = runBlocking<Unit> {
        val base = video(asset("a.mp4"))
        val top = video(asset("b.mp4"))
        val plain = Project(clips = listOf(base), resolution = 360, ratio = Ratio.SQUARE)
        val overlay = Layer(LayerKind.VIDEO, 500, 2000, uri = top.uri, inMs = 300, sourceMs = top.sourceMs, hasAudio = top.hasAudio, aspect = 360f / 640f)
        fun frames(file: File): List<Bitmap> {
            val r = MediaMetadataRetriever().apply { setDataSource(file.absolutePath) }
            val out = listOf(200_000L, 1_200_000L, 2_800_000L).map { r.getFrameAtTime(it, MediaMetadataRetriever.OPTION_CLOSEST)!! }
            r.release()
            return out
        }
        /** How different two pictures are inside a box given in fractions of the frame. */
        fun apart(x: Bitmap, y: Bitmap, left: Float, right: Float, upper: Float, lower: Float): Double {
            var sum = 0L
            var n = 0
            for (py in (x.height * upper).toInt() until (x.height * lower).toInt() step 4) for (px in (x.width * left).toInt() until (x.width * right).toInt() step 4) {
                val a = x.getPixel(px, py)
                val b = y.getPixel(px, py)
                sum += abs(Color.red(a) - Color.red(b)) + abs(Color.green(a) - Color.green(b)) + abs(Color.blue(a) - Color.blue(b))
                n += 3
            }
            return sum.toDouble() / n
        }
        suspend fun made(name: String, project: Project): List<Bitmap> {
            val out = export(name, project, 0)
            assertTrue("$name length", abs(read(out).durationMs - project.durationMs) < 700)
            return frames(out).also { out.delete() }
        }
        val without = made("overlay-none", plain)
        val normal = made("overlay-normal", plain.copy(layers = listOf(overlay)))
        // Nothing before it starts and after it ends; while it runs it covers the middle and leaves the sides.
        /** Both pictures side by side, among the screenshots, when a comparison is about to fail. */
        fun seen(name: String, i: Int) {
            val both = Bitmap.createBitmap(540, 270, Bitmap.Config.ARGB_8888)
            android.graphics.Canvas(both).apply {
                drawBitmap(Bitmap.createScaledBitmap(without[i], 270, 270, true), 0f, 0f, null)
                drawBitmap(Bitmap.createScaledBitmap(normal[i], 270, 270, true), 270f, 0f, null)
            }
            val dir = InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")?.let(::File) ?: File(app.filesDir, "shots")
            dir.mkdirs()
            File(dir, "$name.jpg").outputStream().use { both.compress(Bitmap.CompressFormat.JPEG, 40, it) }
        }
        val early = apart(without[0], normal[0], 0.35f, 0.65f, 0.3f, 0.7f)
        if (early >= 12) seen("0-overlay-early", 0)
        assertTrue("there too early: $early", early < 12)
        assertTrue("not drawn ${apart(without[1], normal[1], 0.4f, 0.6f, 0.3f, 0.7f)}", apart(without[1], normal[1], 0.4f, 0.6f, 0.3f, 0.7f) > 20)
        val spill = apart(without[1], normal[1], 0f, 0.12f, 0f, 1f)
        if (spill >= 12) seen("0-overlay-spill", 1)
        assertTrue("spills to the side: $spill", spill < 12)
        val late = apart(without[2], normal[2], 0.35f, 0.65f, 0.3f, 0.7f)
        if (late >= 12) seen("0-overlay-late", 2)
        assertTrue("there too long: $late", late < 12)

        val multiplied = made("overlay-multiply", plain.copy(layers = listOf(overlay.copy(blend = Blend.MULTIPLY))))
        assertTrue("blend changes nothing", apart(normal[1], multiplied[1], 0.4f, 0.6f, 0.3f, 0.7f) > 6)
        // Two at once, one moved aside and keyed, with a keyframe.
        val second = overlay.copy(id = nextId(), x = 0.18f, scale = 0.5f, rotation = 15f, chroma = 0xFF00B140.toInt()).withKey(500).posed(2000) { it.copy(y = 0.3f) }
        val two = made("overlay-two", plain.copy(layers = listOf(overlay, second)))
        assertTrue("second not drawn", apart(normal[1], two[1], 0.1f, 0.26f, 0.35f, 0.65f) > 12)

        // The overlay's own sound goes into the file, under a clip that has none.
        val heard = Layer(LayerKind.VIDEO, 500, 2000, uri = base.uri, sourceMs = base.sourceMs, hasAudio = true, aspect = 16f / 9f)
        val sounding = export("overlay-sound", Project(clips = listOf(top.copy(volume = 0f)), resolution = 360, layers = listOf(heard)), 0)
        val levels = Audio.levels(app, Uri.fromFile(sounding).toString(), 0, top.durationMs, 100) { false }
        assertTrue("overlay is silent ${levels.maxOrNull()}", levels.drop(levels.size / 4).take(levels.size / 3).any { it > 0.01f })
        sounding.delete()

        val still = stillFrame(app, plain.copy(layers = listOf(overlay)), 1200)
        val bare = stillFrame(app, plain, 1200)
        assertTrue("not in the still", apart(still!!, bare!!, 0.4f, 0.6f, 0.3f, 0.7f) > 20)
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
        rule.onNodeWithText("Templates").performClick()
        rule.onNodeWithText("Travel").assertExists()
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
        rule.runOnUiThread { Prefs.setLanguage("zh") }
        rule.onNodeWithText("应用语言").assertExists()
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

/** Fingers on the real screen: what the timeline and the sliders do when they are touched. */
@RunWith(AndroidJUnit4::class)
class TouchTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    private val vm get() = ViewModelProvider(rule.activity)[EditorViewModel::class.java]

    private fun ui(block: EditorViewModel.() -> Unit) {
        val model = vm
        rule.runOnUiThread { model.block() }
        rule.waitForIdle()
    }

    private fun screen(): Bitmap {
        // The test drives the screen's clock: without this the picture shows the screen before the last change.
        rule.waitForIdle()
        rule.mainClock.advanceTimeBy(1000)
        Thread.sleep(2500)
        // A busy emulator sometimes hands back no picture at all.
        var picture = instrumentation.uiAutomation.takeScreenshot()
        repeat(5) {
            if (picture == null) {
                Thread.sleep(1000)
                picture = instrumentation.uiAutomation.takeScreenshot()
            }
        }
        return picture!!.copy(Bitmap.Config.ARGB_8888, false)
    }

    private fun shot(name: String) {
        val full = screen()
        val small = Bitmap.createScaledBitmap(full, 270, full.height * 270 / full.width, true)
        val dir = InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")?.let(::File) ?: File(app.filesDir, "shots")
        dir.mkdirs()
        File(dir, "$name.jpg").outputStream().use { small.compress(Bitmap.CompressFormat.JPEG, 28, it) }
    }

    /** A grid of points of the video as it is on the screen right now. */
    private fun sample(): IntArray {
        rule.waitForIdle()
        rule.waitUntil(60_000) { !vm.previewBusy }
        val full = screen()
        val node = rule.onNodeWithTag("preview").fetchSemanticsNode()
        val window = IntArray(2)
        rule.runOnUiThread { rule.activity.window.decorView.getLocationOnScreen(window) }
        val at = node.positionInWindow
        return IntArray(19 * 19) { n ->
            val x = window[0] + at.x + node.size.width * (n % 19 + 1) / 20f
            val y = window[1] + at.y + node.size.height * (n / 19 + 1) / 20f
            full.getPixel(x.toInt(), y.toInt())
        }
    }

    private fun IntArray.colourful() = map { c -> maxOf(Color.red(c), Color.green(c), Color.blue(c)) - minOf(Color.red(c), Color.green(c), Color.blue(c)) }.average()
    private fun IntArray.light() = map { (Color.red(it) + Color.green(it) + Color.blue(it)) / 3 }.average()
    private fun IntArray.differs(other: IntArray) =
        indices.map { abs(Color.red(this[it]) - Color.red(other[it])) + abs(Color.green(this[it]) - Color.green(other[it])) + abs(Color.blue(this[it]) - Color.blue(other[it])) }.average()

    /** Puts a finger on [tag] and slides it sideways; with [hold] it rests there first. */
    private fun drag(tag: String, by: Float, hold: Boolean = false, down: Float = 0f) {
        rule.onNodeWithTag(tag).performTouchInput {
            down(center)
            if (hold) advanceEventTime(900)
            repeat(12) {
                advanceEventTime(16)
                moveBy(Offset(by.dp.toPx() / 12, down.dp.toPx() / 12))
            }
            advanceEventTime(16)
            up()
        }
        rule.waitForIdle()
    }

    private fun tool(name: String) {
        rule.onNodeWithText(name).performScrollTo().performClick()
        rule.waitForIdle()
    }

    private fun back() {
        rule.runOnUiThread { rule.activity.onBackPressedDispatcher.onBackPressed() }
        rule.waitForIdle()
    }

    /** Puts a slider at one of its ends. What fingers do to sliders has a test of its own. */
    private fun slide(tag: String, up: Boolean) {
        rule.onNodeWithTag(tag).performSemanticsAction(SemanticsActions.SetProgress) { it(if (up) 1e6f else -1e6f) }
        rule.waitForIdle()
    }

    private fun near(want: Long, got: Long, what: String) = assertTrue("$what: wanted about $want, got $got", abs(want - got) <= 200)

    /** A picture of the screen at the moment a test failed says more than its message. */
    private fun explained(name: String, test: () -> Unit) {
        try {
            test()
        } catch (e: Throwable) {
            // What the app was doing: a screen that never comes to rest looks the same in every failure message.
            runCatching {
                repeat(4) {
                    android.util.Log.w("ATCUT", "main thread: " + android.os.Looper.getMainLooper().thread.stackTrace.take(16).joinToString(" < "))
                    Thread.sleep(400)
                }
                android.util.Log.w("ATCUT", "at failure: playing=${vm.playing} at=${vm.positionMs} preview busy=${vm.previewBusy} message=${vm.message} line=" + e.stackTrace.firstOrNull { it.fileName == "DeviceTest.kt" })
            }
            runCatching { shot(name) }
            throw e
        }
    }

    /** The text tool: a ready-made look, an effect, a bubble and the animations, each seen in the project. */
    @Test
    fun theTextToolDressesATitle() = explained("0-text-failed") {
        ui {
            newProject()
            addMedia(listOf(Uri.fromFile(asset("a.mp4"))))
        }
        rule.waitUntil(30_000) { vm.project.clips.size == 1 }
        ui { selectedId = null }
        tool("Text")
        fun title() = vm.project.layers.first { it.kind == LayerKind.TEXT }
        rule.onNodeWithTag("look-2").performClick()
        rule.waitForIdle()
        assertTrue("template: ${title().style}", title().style.box != 0)
        shot("14-text-templates")
        tool("Effects")
        rule.onNodeWithTag("look-1").performClick()
        rule.waitForIdle()
        assertEquals(TextFx.NEON_PINK, title().style.effect)
        tool("Bubble")
        rule.onNodeWithTag("look-3").performClick()
        rule.waitForIdle()
        assertEquals(Bubble.SPEECH, title().style.bubble)
        shot("15-text-bubble")
        tool("Animation")
        rule.onNodeWithText("Fade").performClick()
        tool("Out")
        rule.onNodeWithText("Fade").performClick()
        tool("Loop")
        rule.onNodeWithText("Pulse").performClick()
        rule.waitForIdle()
        assertEquals(Anim.FADE, title().anim)
        assertEquals(Anim.FADE, title().animOut)
        assertEquals(Loop.PULSE, title().loop)
        ui { pause() }
        shot("16-text-animation")
        ui { assertEquals(null, message) }
    }

    /** A slider under a finger: the one Android sends, and the three kinds a test can make up. */
    @Test
    fun fingersMoveTheSliders() = explained("0-slider-failed") {
        ui {
            newProject()
            addMedia(listOf(Uri.fromFile(asset("a.mp4"))))
        }
        rule.waitUntil(30_000) { vm.project.clips.size == 1 }
        ui { selectedId = project.clips[0].id }
        tool("Volume")
        val slider = rule.onNodeWithTag("slider-Volume")
        fun volume() = vm.project.clips[0].volume
        fun reset() = ui {
            liveClip { it.copy(volume = 1f) }
            commit()
        }
        val seen = StringBuilder("slider at ${slider.fetchSemanticsNode().boundsInWindow}")
        shot("0-slider")

        slider.performTouchInput { swipeRight() }
        rule.waitForIdle()
        seen.append(" / test swipe ${volume()}")
        reset()
        slider.performTouchInput {
            down(Offset(width * 0.3f, center.y))
            repeat(20) {
                advanceEventTime(16)
                moveBy(Offset(width * 0.03f, 0f))
            }
            advanceEventTime(100)
            up()
        }
        rule.waitForIdle()
        seen.append(" / test drag ${volume()}")
        reset()
        slider.performTouchInput { click(Offset(width * 0.9f, center.y)) }
        rule.waitForIdle()
        seen.append(" / test tap ${volume()}")
        reset()

        val window = IntArray(2)
        rule.runOnUiThread { rule.activity.window.decorView.getLocationOnScreen(window) }
        val box = slider.fetchSemanticsNode().boundsInWindow
        val y = (window[1] + box.center.y).toInt()
        val from = (window[0] + box.left + box.width * 0.3f).toInt()
        val to = (window[0] + box.left + box.width * 0.9f).toInt()
        finger("input swipe $from $y $to $y 500")
        seen.append(" / finger drag ${volume()}")
        val dragged = volume()
        reset()
        finger("input tap $to $y")
        seen.append(" / finger tap ${volume()}")
        Log.i("ATCUT", "sliders $seen")
        assertTrue("a finger does not move the slider: $seen", dragged > 1.2f && volume() > 1.2f)
    }

    /** A touch sent through Android itself, the way a finger on the glass arrives. */
    private fun finger(command: String) {
        ParcelFileDescriptor.AutoCloseInputStream(instrumentation.uiAutomation.executeShellCommand(command)).use { it.readBytes() }
        repeat(5) {
            Thread.sleep(300)
            rule.waitForIdle()
        }
    }

    @Test
    fun fingersEditTheTimeline() = explained("0-timeline-failed") {
        val a = Uri.fromFile(asset("a.mp4"))
        val b = Uri.fromFile(asset("b.mp4"))
        val music = Uri.fromFile(asset("music.m4a"))
        ui {
            newProject()
            addMedia(listOf(a, b, Uri.fromFile(picture())))
        }
        rule.waitUntil(30_000) { vm.project.clips.size == 3 }
        rule.waitForIdle()
        val first = vm.project.clips[0].id

        // A tap picks, and the ends can then be pulled.
        rule.onNodeWithTag("clip0").performClick()
        rule.waitForIdle()
        assertEquals(first, vm.selectedId)
        shot("1-picked")
        drag("clip0-end", -56f)
        near(2000, vm.project.clips[0].durationMs, "right end of a clip")
        // (a finger near the edge of the screen scrolls the timeline, so ends are brought to the middle first)
        ui { seek(1500) }
        drag("clip0-end", 56f)
        near(3000, vm.project.clips[0].durationMs, "right end pulled back out")
        drag("clip0-start", 56f)
        near(1000, vm.project.clips[0].startMs, "left end of a clip")
        ui { undo() }
        assertEquals(0L, vm.project.clips[0].startMs)

        // Cut in two at the playhead.
        ui {
            selectedId = first
            seek(1500)
        }
        tool("Split")
        assertEquals(4, vm.project.clips.size)
        ui {
            undo()
            selectedId = null
            seek(0)
        }

        // Holding a clip turns the track into squares, and it can be carried elsewhere.
        rule.onNodeWithTag("clip0").performTouchInput {
            down(center)
            advanceEventTime(900)
            moveBy(Offset(30.dp.toPx(), 0f))
        }
        shot("5-reorder")
        rule.onNodeWithTag("clip0").performTouchInput {
            advanceEventTime(16)
            moveBy(Offset(75.dp.toPx(), 0f))
            advanceEventTime(16)
            up()
        }
        rule.waitForIdle()
        assertEquals(first, vm.project.clips.last().id)
        ui {
            undo()
            selectedId = null
            seek(0)
        }

        // Titles: move by holding, then pull an end.
        ui {
            addText("Chữ thử")
            selectedId = null
        }
        drag("layer0", 56f, hold = true)
        near(1000, vm.project.layers[0].startMs, "moved title")
        ui { seek(2000) }
        drag("layer0-end", -56f)
        near(2000, vm.project.layers[0].durationMs, "shortened title")

        // A second title over the first is in front; pulled up a row it goes behind.
        ui {
            selectedId = null
            seek(2000)
            addText("Hai")
        }
        drag("layer1", 0f, down = -36f)
        assertEquals(listOf("Hai", "Chữ thử"), vm.project.layers.map { it.text })
        near(2000, vm.project.layers[0].startMs, "a title moved up keeps its time")
        drag("layer0", 0f, down = 36f)
        assertEquals(listOf("Chữ thử", "Hai"), vm.project.layers.map { it.text })

        // A sound that was added: move, trim, fade, volume.
        ui {
            selectedId = null
            seek(0)
            addAudio(music, loop = false)
        }
        rule.waitUntil(15_000) { vm.project.sounds.size == 1 }
        rule.waitForIdle()
        drag("sound0", 56f)
        near(1000, vm.project.sounds[0].startMs, "moved sound")
        drag("sound0-end", -28f)
        near(1500, vm.project.sounds[0].durationMs, "trimmed sound")
        tool("Fade")
        slide("slider-Fade in", true)
        assertTrue("fade slider: ${vm.project.sounds[0].fadeInMs}", vm.project.sounds[0].fadeInMs > 3000)
        back()
        tool("Volume")
        slide("slider-Volume", true)
        assertTrue("volume slider: ${vm.project.sounds[0].volume}", vm.project.sounds[0].volume > 2f)
        back()

        // Captions: tap, tap again, type in the bar at the bottom.
        ui {
            selectedId = null
            seek(0)
            edit { it.addCaption(0, "phu de") }
        }
        drag("caption0", 56f, hold = true)
        near(1000, vm.project.timedCaptions()[0].startMs, "moved caption")
        ui { seek(1500) }
        drag("caption0-end", 56f)
        near(3000, vm.project.timedCaptions()[0].let { it.endMs - it.startMs }, "longer caption")
        rule.onNodeWithTag("caption0").performClick()
        rule.waitForIdle()
        rule.onNodeWithTag("caption-text").performTextReplacement("Xin chao ban")
        rule.waitForIdle()
        assertEquals("Xin chao ban", vm.project.timedCaptions()[0].text)
        shot("6-caption")
        back()
        // Two languages: each row can be taken off on its own.
        ui {
            selectedId = null
            edit { p -> p.copy(clips = p.clips.map { c -> c.copy(captions = c.captions.map { it.copy(second = "Hello there") }) }) }
        }
        tool("Captions")
        shot("6-bilingual")
        rule.onNodeWithText("Delete translation").performScrollTo().performClick()
        rule.waitForIdle()
        assertEquals("Xin chao ban", vm.project.timedCaptions()[0].shown)
        ui { undo() }
        rule.onNodeWithText("Delete original").performScrollTo().performClick()
        rule.waitForIdle()
        assertEquals("Hello there", vm.project.timedCaptions()[0].shown)
        back()
        ui {
            assertEquals(null, message)
            close()
        }
    }

    @Test
    fun slidersChangeThePausedPicture() = explained("0-sliders-failed") {
        val a = Uri.fromFile(asset("a.mp4"))
        ui {
            newProject()
            addMedia(listOf(a))
        }
        rule.waitUntil(30_000) { vm.project.clips.size == 1 }
        // The wide test video then fills the frame, which is what the colour thresholds below count on.
        ui {
            edit { it.copy(ratio = Ratio.LANDSCAPE) }
            seek(1500)
        }
        Thread.sleep(3000)
        var plain = sample()
        repeat(4) { if (plain.colourful() <= 90) plain = sample() }
        if (plain.colourful() <= 90) {
            // Say what it takes to make the video appear.
            val seen = StringBuilder("first ${plain.colourful().toInt()}")
            Thread.sleep(10_000)
            seen.append(", after waiting ${sample().colourful().toInt()}")
            ui { seek(500) }
            seen.append(", after a seek ${sample().colourful().toInt()}")
            ui { togglePlay() }
            Thread.sleep(2000)
            ui { pause() }
            seen.append(", after playing ${sample().colourful().toInt()}")
            throw AssertionError("the video is not on the screen: $seen")
        }

        // The picture moves under one finger and turns under two, wherever it is pushed.
        rule.onNodeWithTag("preview").performTouchInput {
            down(center)
            repeat(10) {
                advanceEventTime(16)
                moveBy(Offset(width / 40f, height / 40f))
            }
            up()
        }
        rule.waitForIdle()
        assertTrue("drag on the video: ${vm.project.clips[0].panX}", vm.project.clips[0].panX > 0.1f && vm.project.clips[0].panY > 0.1f)
        ui { undo() }
        rule.onNodeWithTag("preview").performTouchInput {
            val r = height / 3f
            pinch(center + Offset(-r, 0f), center + Offset(0f, -r), center + Offset(r, 0f), center + Offset(0f, r))
        }
        rule.waitForIdle()
        assertTrue("twist on the video: ${vm.project.clips[0].tilt}", abs(vm.project.clips[0].tilt - 90f) < 15f)
        val turnedOver = sample()
        assertTrue("the picture did not turn: ${plain.differs(turnedOver)}", plain.differs(turnedOver) > 40)
        ui { undo() }

        ui { selectedId = project.clips[0].id }
        tool("Filters")
        tool("Mono")
        val mono = sample()
        assertTrue("the filter did not show: ${plain.colourful()} then ${mono.colourful()}", mono.colourful() < 30)
        shot("8-filter")
        slide("slider-Strength", false)
        val weak = sample()
        assertTrue("filter strength did nothing: ${weak.colourful()}", weak.colourful() > 90)
        back()

        tool("Adjust")
        val before = sample()
        slide("slider-Brightness", false)
        val dark = sample()
        assertTrue("brightness did nothing: ${before.light()} then ${dark.light()}", dark.light() < before.light() - 30)
        back()
        ui {
            undo()
        }

        // The picture and the skin can be made better.
        ui { selectedId = project.clips[0].id }
        tool("Enhance")
        val rough = sample()
        rule.onNodeWithText("Auto").performClick()
        rule.waitForIdle()
        assertEquals(AUTO_ENHANCE, vm.project.clips[0].enhance)
        val better = sample()
        assertTrue("enhancing did nothing: ${rough.differs(better)}", rough.differs(better) > 0.5)
        shot("12-enhance")
        back()
        // The test card's colours are pure and cannot get any lighter: skin is tried on a skin-coloured picture.
        ui {
            undo()
            selectedId = null
            addMedia(listOf(Uri.fromFile(skinPicture())))
        }
        rule.waitUntil(30_000) { vm.project.clips.size == 2 }
        ui {
            seek(project.clips[0].durationMs + 500)
            selectedId = project.clips[1].id
        }
        Thread.sleep(3000)
        tool("Retouch")
        var skin = sample()
        repeat(4) { if (skin.light() < 100) skin = sample() }
        slide("slider-Brighten skin", true)
        var brighter = sample()
        repeat(4) { if (brighter.light() <= skin.light() + 4) brighter = sample() }
        shot("13-retouch")
        assertTrue("brightening did nothing: ${skin.light()} then ${brighter.light()}", brighter.light() > skin.light() + 4)
        back()
        ui {
            undo()
            undo()
        }

        // A second video laid over the first: it shows on the paused picture and follows the finger.
        ui {
            selectedId = null
            seek(700)
        }
        val alone = sample()
        ui {
            seek(500)
            addOverlay(Uri.fromFile(asset("b.mp4")))
        }
        rule.waitUntil(30_000) { vm.project.layers.any { it.kind == LayerKind.VIDEO } }
        // Its frame and buttons are not the picture.
        ui { selectedId = null }
        Thread.sleep(3000)
        ui { seek(700) }
        var covered = sample()
        repeat(4) { if (alone.differs(covered) <= 6) covered = sample() }
        shot("14-overlay")
        assertTrue("the overlay did not show: ${alone.differs(covered)}", alone.differs(covered) > 6)
        rule.onNodeWithTag("preview").performTouchInput {
            down(center)
            repeat(10) {
                advanceEventTime(16)
                moveBy(Offset(width / 40f, 0f))
            }
            up()
        }
        rule.waitForIdle()
        val pushed = vm.project.layers.first { it.kind == LayerKind.VIDEO }
        assertTrue("dragging the overlay: ${pushed.x}", pushed.x > 0.6f)
        ui { selectedId = null }
        val aside = sample()
        assertTrue("the picture did not follow: ${covered.differs(aside)}", covered.differs(aside) > 6)
        ui { selectedId = pushed.id }
        tool("Blend")
        rule.onNodeWithText("Multiply").performClick()
        rule.waitForIdle()
        assertEquals(Blend.MULTIPLY, vm.project.layers.first { it.kind == LayerKind.VIDEO }.blend)
        shot("15-blend")
        back()
        ui { edit { it.copy(layers = emptyList()) } }

        // An effect goes on a track of its own, from the playhead, and shows on the picture.
        ui {
            selectedId = null
            seek(0)
        }
        tool("Effects")
        tool("Looks")
        rule.onNodeWithText("Negative").performClick()
        rule.waitForIdle()
        assertEquals(listOf(Fx.NEGATIVE), vm.project.effects.map { it.fx })
        ui {
            pause()
            seek(1500)
        }
        val negative = sample()
        assertTrue("the effect did not show: ${plain.differs(negative)}", plain.differs(negative) > 40)
        shot("10-effect")
        slide("slider-Strength", false)
        val faint = sample()
        assertTrue("effect strength did nothing: ${negative.differs(faint)}", negative.differs(faint) > 40)
        back()
        rule.onNodeWithTag("effect0").assertExists()

        // One that follows the person: with a finder that sees a person in the middle third, the sides go dark.
        finderForTest = { picture ->
            ByteArray(picture.width * picture.height) { i -> if (i % picture.width in picture.width / 3 until picture.width * 2 / 3) -1 else 0 }
        }
        ui {
            edit { it.copy(effects = listOf(FxItem(Fx.DIM_BACK, 0, 3000, strength = 1f))) }
            seek(1500)
        }
        Thread.sleep(2000)
        // The preview is built again for this effect, which takes a slow emulator a while.
        var dimmed = sample()
        repeat(10) {
            if (dimmed.light() >= plain.light() - 20) {
                Thread.sleep(1000)
                dimmed = sample()
            }
        }
        assertTrue("the body effect did not show: ${plain.light()} then ${dimmed.light()}; ${vm.message}", dimmed.light() < plain.light() - 20)
        shot("11-body")
        ui { edit { it.copy(effects = emptyList()) } }
        finderForTest = null
        ui { selectedId = project.clips[0].id }

        tool("Zoom, crop")
        val whole = sample()
        slide("slider-Zoom", true)
        val close = sample()
        assertTrue("zoom did nothing: ${whole.differs(close)}", whole.differs(close) > 30)
        back()

        // An animation: a card picks it, and the video shows it at the end it belongs to.
        tool("Animation")
        rule.onNodeWithText("Fade").performClick()
        rule.waitForIdle()
        assertEquals(ClipAnim.FADE, vm.project.clips[0].animIn)
        slide("slider-Duration", true)
        rule.waitForIdle()
        assertTrue("duration slider: ${vm.project.clips[0].animInMs}", vm.project.clips[0].animInMs > 1000)
        ui {
            pause()
            seek(0)
        }
        shot("9-animation")
        val gone = sample()
        ui { seek(2500) }
        val there = sample()
        assertTrue("the animation did not show: ${gone.light()} then ${there.light()}", gone.light() < there.light() - 30)
        back()
        ui { setClip { it.copy(animIn = ClipAnim.NONE) } }

        // A title: its own sliders move it on the picture.
        ui {
            selectedId = null
            seek(1500)
            addText("ATCUT ATCUT")
            setLayer { it.copy(startMs = 0, scale = 2f) }
        }
        tool("Edit")
        tool("Size")
        val middle = sample()
        slide("slider-Up and down", false)
        val top = sample()
        assertTrue("moving the title did nothing: ${middle.differs(top)}", middle.differs(top) > 2)
        back()
        ui {
            assertEquals(null, message)
            close()
        }
    }
}
