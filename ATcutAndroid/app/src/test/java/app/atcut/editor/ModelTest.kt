package app.atcut.editor

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ModelTest {
    private fun clip(ms: Long, speed: Float = 1f) = Clip(uri = "file:///v.mp4", sourceMs = ms, speed = speed)

    @Test
    fun splitKeepsTheTotalLength() {
        val p = Project(clips = listOf(clip(4000, 2f), clip(3000)))
        assertEquals(5000L, p.durationMs)
        val cut = p.split(1000)
        assertEquals(3, cut.clips.size)
        assertEquals(5000L, cut.durationMs)
        assertEquals(2000L, cut.clips[0].endMs)
        assertEquals(2000L, cut.clips[1].startMs)
        assertEquals(p, p.split(10))
    }

    @Test
    fun cutSideKeepsOneHalf() {
        val p = Project(clips = listOf(clip(4000)))
        assertEquals(3000L, p.cutSide(1000, keepRight = true).durationMs)
        assertEquals(1000L, p.cutSide(1000, keepRight = false).durationMs)
    }

    @Test
    fun captionsFollowTheirClips() {
        val p = Project(clips = listOf(clip(4000, 2f), clip(3000)))
            .withCaptions(listOf(Cap(500, 1500, "xin chao"), Cap(2500, 3500, "tam biet")))
        assertEquals(listOf(500L to 1500L, 2500L to 3500L), p.timedCaptions().map { it.startMs to it.endMs })
        assertEquals(1000L, p.clips[0].captions[0].startMs)
        val moved = p.move(p.clips[1].id, -1).timedCaptions()
        assertEquals("tam biet", moved[0].text)
        assertEquals(500L, moved[0].startMs)
    }

    @Test
    fun editingAndRemovingCaptions() {
        val p = Project(clips = listOf(clip(5000))).addCaption(1000, "a")
        val line = p.timedCaptions().single()
        assertEquals("b", p.editCaption(line.clipId, line.index, "b").timedCaptions().single().text)
        assertTrue(p.removeCaption(line.clipId, line.index).timedCaptions().isEmpty())
    }

    @Test
    fun speedCurveCutsTheClipWithoutLosingSource() {
        val p = Project(clips = listOf(clip(8000)))
        val curved = p.curve(p.clips[0].id, Curve.MONTAGE)
        assertEquals(8, curved.clips.size)
        assertEquals(p.clips[0].id, curved.clips[0].id)
        assertEquals(0L, curved.clips.first().startMs)
        assertEquals(8000L, curved.clips.last().endMs)
        curved.clips.zipWithNext().forEach { (a, b) -> assertEquals(a.endMs, b.startMs) }
        val short = Project(clips = listOf(clip(400)))
        assertTrue(short === short.curve(short.clips[0].id, Curve.HERO))
    }

    @Test
    fun silencesAreCutOut() {
        val levels = FloatArray(40) { if (it < 10 || it >= 30) 0.5f else 0f }
        val ranges = voicedRanges(levels, 100)
        assertEquals(listOf(0L..1150L, 2850L..4000L), ranges)
        val p = Project(clips = listOf(clip(4000)))
        val kept = p.keep(p.clips[0].id, ranges)
        assertEquals(2, kept.clips.size)
        assertEquals(2300L, kept.durationMs)
    }

    @Test
    fun keyframesMoveALayer() {
        val layer = Layer(LayerKind.TEXT, 1000, 4000, "a", x = 0.2f).withKey(1000).posed(3000) { it.copy(x = 0.8f) }
        assertEquals(2, layer.keys.size)
        assertEquals(0.5f, layer.at(2000).x, 0.001f)
        assertEquals(0.8f, layer.at(4500).x, 0.001f)
        val still = layer.withoutKey(3000).withoutKey(1000)
        assertTrue(still.keys.isEmpty())
        assertEquals(0.2f, still.x, 0.001f)
    }

    @Test
    fun greenScreenKeepsTheSubject() {
        val screen = 0xFF00B140.toInt()
        for (level in listOf(0f, 0.5f, 1f)) {
            assertEquals(0f, keyKeep(screen, screen, level), 0.001f)
            // Skin, white, grey, black and red stay, however strongly the screen is removed.
            for (color in listOf(0xFFC89678, 0xFFFFFFFF, 0xFF808080, 0xFF000000, 0xFFE02020)) assertEquals(1f, keyKeep(color.toInt(), screen, level), 0.001f)
        }
        // The shaded part of a screen goes too.
        assertEquals(0f, keyKeep(0xFF006428.toInt(), screen, 0.5f), 0.001f)
    }

    @Test
    fun screenColourIsReadFromTheEdges() {
        val w = 80
        val h = 60
        val red = 0xFFD02020.toInt()
        val green = IntArray(w * h) { i -> if (i % w in 25..55 && i / w > 20) red else if (i % 2 == 0) 0xFF00B140.toInt() else 0xFF00A03A.toInt() }
        val found = screenColorOf(green, w, h)!!
        assertEquals(0f, keyKeep(0xFF00B140.toInt(), found, 0.5f), 0.001f)
        assertEquals(1f, keyKeep(red, found, 0.5f), 0.001f)
        assertEquals(null, screenColorOf(IntArray(w * h) { 0xFF909090.toInt() }, w, h))
    }

    @Test
    fun templatesTakeTheUsersPictures() {
        val all = builtInTemplates { _, en -> en }
        assertEquals(all.size, all.map { it.id }.distinct().size)
        val video = Clip(uri = "v", sourceMs = 20_000)
        val photo = Clip(uri = "p", sourceMs = IMAGE_MAX_MS, endMs = 3000, image = true, hasAudio = false)
        for (t in all) {
            val made = fillTemplate(t.recipe, listOf(video, photo), t.name)
            // The same places and the same length as the template, with every place filled.
            assertEquals(t.id, t.recipe.clips.size, made.clips.size)
            assertEquals(t.id, t.recipe.durationMs, made.durationMs)
            assertTrue(t.id, made.clips.all { it.uri == "v" || it.uri == "p" })
            assertTrue(t.id, made.layers.all { it.startMs >= 0 && it.endMs <= made.durationMs })
            assertTrue(t.id, made.sounds.all { it.startMs in 0 until made.durationMs })
        }
        // A video used again goes on from where it stopped.
        val memories = all.first { it.id == "memories" }.recipe
        val one = fillTemplate(memories, listOf(video), "x")
        assertEquals(listOf(0L, 3000L, 6000L), one.clips.take(3).map { it.startMs })
        // More files than places make more places, and what closed the template still closes the video.
        val many = fillTemplate(memories, List(8) { photo }, "x")
        assertEquals(8, many.clips.size)
        assertEquals(many.durationMs, many.layers.last().endMs)
        // A video shorter than its place is used whole.
        assertEquals(1000L, fillTemplate(memories, listOf(Clip(uri = "s", sourceMs = 1000)), "x").clips[0].durationMs)
    }

    @Test
    fun savingATemplateLeavesNothingPersonal() {
        val project = Project(
            clips = listOf(Clip(uri = "content://mine", sourceMs = 9000, startMs = 1000, endMs = 3000, filter = Filter.WARM, backUri = "file://me", captions = listOf(Cap(0, 500, "secret")))),
            layers = listOf(Layer(LayerKind.TEXT, 0, 1000, "Title"), Layer(LayerKind.IMAGE, 0, 1000, uri = "file://private.png"), Layer(LayerKind.IMAGE, 0, 1000, uri = "asset:///stickers/a.webp")),
            sounds = listOf(Sound("content://song", "song", 5000), Sound("asset:///sfx/pop.m4a", "pop", 300)),
        )
        val recipe = asTemplate(project, "mine")
        assertEquals("", recipe.clips[0].uri)
        assertEquals("", recipe.clips[0].backUri)
        assertTrue(recipe.clips[0].captions.isEmpty())
        assertEquals(2000L, recipe.durationMs)
        assertEquals(Filter.WARM, recipe.clips[0].filter)
        assertEquals(2, recipe.layers.size)
        assertEquals(listOf("asset:///sfx/pop.m4a"), recipe.sounds.map { it.uri })
    }

    @Test
    fun translationAnswerIsRead() {
        assertEquals("xin chao ban", Translator.parse("""[[["xin chao ","hello ",null],["ban","friend",null]],null,"en"]"""))
    }

    @Test
    fun activeWordWithoutWordTimes() {
        val line = TimedCap(1, 0, 0, 1000, "mot hai ba", emptyList())
        assertEquals(0, activeWord(line, 0))
        assertEquals(2, activeWord(line, 999))
    }

    @Test
    fun soundsThatOverlapGetTheirOwnRows() {
        val a = Sound("a", "a", 2000)
        val b = Sound("b", "b", 2000, startMs = 1000)
        val c = Sound("c", "c", 1000, startMs = 2500)
        val rows = soundRows(listOf(a, b, c))
        assertEquals(2, rows.size)
        assertEquals(listOf("a", "c"), rows[0].map { it.name })
    }

    @Test
    fun poses() {
        assertEquals(0f, poseAt(Anim.FADE, 0, 3000).alpha)
        assertEquals(1f, poseAt(Anim.FADE, 1500, 3000).alpha)
        assertEquals(1f, poseAt(Anim.TYPE, 2900, 3000).reveal)
    }

    @Test
    fun fadesAlwaysSayWhereFullVolumeEnds() {
        for ((duration, fadeIn, fadeOut) in listOf(Triple(1_000_000L, true, true), Triple(2_345_678L, false, true), Triple(5_000_000L, true, false))) {
            val fade = Fade(duration, fadeIn, fadeOut)
            val rate = 44_100
            var at = 0L
            while (at <= duration * rate / 1_000_000) {
                if (fade.getGainFactorAtSamplePosition(at, rate) == 1f) assertTrue("at $at", fade.isUnityUntil(at, rate) > at || fade.isUnityUntil(at, rate) == Long.MIN_VALUE)
                at++
            }
        }
    }

    @Test
    fun srt() {
        val text = toSrt(listOf(TimedCap(1, 0, 1500, 3_600_000, "hello", emptyList())))
        assertEquals("1\n00:00:01,500 --> 01:00:00,000\nhello\n", text)
    }

    @Test
    fun sizesAreEven() {
        for (r in Ratio.entries) for (s in listOf(360, 720, 1080)) {
            val (w, h) = Project(ratio = r).outputSize(s)
            assertEquals(0, w % 2)
            assertEquals(0, h % 2)
        }
    }

    @Test
    fun sentencesAreFoundInsideNestedJson() {
        val inner = JSONObject().put(
            "utterances",
            JSONArray().put(
                JSONObject().put("text", " xin chao ").put("start_time", 100).put("end_time", 900)
                    .put("words", JSONArray().put(JSONObject().put("text", "xin").put("start_time", 100).put("end_time", 400))),
            ),
        )
        val outer = JSONObject().put("resp", JSONObject().put("payload", inner.toString()))
        val found = CapCut.findUtterances(outer, 0)
        assertNotNull(found)
        val lines = CapCut.parseUtterances(found!!)
        assertEquals("xin chao", lines.single().text)
        assertEquals(1, lines.single().words.size)
        assertNull(CapCut.findUtterances(JSONObject().put("a", "b"), 0))
    }

    @Test
    fun voiceLinkIsFound() {
        val answer = JSONObject().put("data", JSONObject().put("cover", "https://x/y.png").put("payload", JSONObject().put("audio_url", "https://x/voice.mp3").toString()))
        assertEquals("https://x/voice.mp3", CapCut.findAudioUrl(answer))
    }
}
