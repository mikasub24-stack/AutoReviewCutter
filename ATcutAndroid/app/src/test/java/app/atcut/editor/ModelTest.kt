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
    fun bilingualCaptionsKeepOrDropOneLanguage() {
        val p = Project(clips = listOf(clip(5000))).withCaptions(listOf(Cap(500, 1500, "xin chao", second = "hello")))
        val line = p.timedCaptions().single()
        assertEquals("xin chao\nhello", line.shown)
        assertEquals("hello", p.placeCaption(line.id, 1000, 2000).timedCaptions().single().second)
        assertEquals("xin chao\nhello\n", toTxt(p.timedCaptions()))
        assertTrue(toSrt(p.timedCaptions()).contains("xin chao\nhello"))
        assertEquals("xin chao", p.dropCaptionLanguage(first = false).timedCaptions().single().shown)
        assertEquals("hello", p.dropCaptionLanguage(first = true).timedCaptions().single().shown)
        assertEquals("", p.dropCaptionLanguage(first = true).timedCaptions().single().second)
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
        val cases = listOf(
            longArrayOf(1_000_000, 500_000, 500_000, 0, 0), longArrayOf(2_345_678, 0, 1_000_000, 0, 0), longArrayOf(5_000_000, 3_000_000, 0, 0, 0),
            // A piece in the middle of a repeated sound, and one at its end.
            longArrayOf(1_000_000, 1_500_000, 1_500_000, 1_000_000, 1_000_000), longArrayOf(500_000, 0, 2_000_000, 3_000_000, 0),
        )
        for ((duration, rise, fall, head, tail) in cases) {
            val fade = Fade(duration, rise, fall, head, tail)
            val rate = 44_100
            var at = 0L
            while (at <= duration * rate / 1_000_000) {
                if (fade.getGainFactorAtSamplePosition(at, rate) == 1f) assertTrue("at $at", fade.isUnityUntil(at, rate) > at || fade.isUnityUntil(at, rate) == Long.MIN_VALUE)
                at += 7
            }
        }
        // The last half second of a two second fade out that began in an earlier piece.
        assertEquals(0.25f, Fade(500_000, 0, 2_000_000, 3_000_000, 0).getGainFactorAtSamplePosition(0, 44_100), 0.01f)
    }

    @Test
    fun draggingTheEndsOfAClipTrimsIt() {
        val p = Project(clips = listOf(clip(4000), clip(3000)))
        val first = p.clips[0].id
        assertEquals(3000L, p.dragged(first, 1, -1000).clips[0].durationMs)
        assertEquals(500L, p.dragged(first, -1, 500).clips[0].startMs)
        // Never past the file.
        assertEquals(4000L, p.dragged(first, 1, 99_000).clips[0].endMs)
        assertEquals(0L, p.dragged(first, -1, -99_000).clips[0].startMs)
        val photo = Project(clips = listOf(Clip(uri = "p", sourceMs = IMAGE_MAX_MS, endMs = 3000, image = true, hasAudio = false)))
        assertEquals(8000L, photo.dragged(photo.clips[0].id, 1, 5000).durationMs)
        assertEquals(5000L, photo.dragged(photo.clips[0].id, -1, -2000).durationMs)
    }

    @Test
    fun draggingTitlesSoundsAndCaptions() {
        val title = Layer(LayerKind.TEXT, 1000, 2000, "a")
        val sound = Sound("s", "s", 5000, startMs = 500)
        val music = Sound("m", "m", 3000, loop = true)
        val p = Project(clips = listOf(clip(10_000)), layers = listOf(title), sounds = listOf(sound, music)).addCaption(4000, "x")
        assertEquals(Span(1500, 3500), p.dragged(title.id, 0, 500).span(title.id))
        assertEquals(Span(1000, 6000), p.dragged(title.id, 1, 3000).span(title.id))
        assertEquals(Span(2000, 3000), p.dragged(title.id, -1, 1000).span(title.id))
        assertEquals(Span(1500, 6500), p.dragged(sound.id, 0, 1000).span(sound.id))
        val later = p.dragged(sound.id, -1, 1000).sound(sound.id)!!
        assertEquals(1000L, later.inMs)
        assertEquals(1500L, later.startMs)
        // Music starts and stops where it is pulled to.
        assertEquals(Span(0, 7000), p.dragged(music.id, 1, -3000).span(music.id))
        assertEquals(Span(2000, 10_000), p.dragged(music.id, -1, 2000).span(music.id))
        val line = p.timedCaptions().single()
        assertEquals(Span(4000, 6000), p.span(line.id))
        assertEquals(Span(4000, 9000), p.dragged(line.id, 1, 3000).span(line.id))
        assertEquals(Span(3000, 6000), p.dragged(line.id, -1, -1000).span(line.id))
        assertEquals(Span(1000, 3000), p.dragged(line.id, 0, -3000).span(line.id))
    }

    @Test
    fun aCaptionCanBeCarriedToAnotherClip() {
        val p = Project(clips = listOf(clip(3000), clip(5000))).addCaption(500, "x")
        val line = p.timedCaptions().single()
        val moved = p.dragged(line.id, 0, 4000)
        assertTrue(moved.clips[0].captions.isEmpty())
        assertEquals(Span(4500, 6500), moved.span(line.id))
    }

    @Test
    fun cuttingAndCopyingItems() {
        val title = Layer(LayerKind.TEXT, 0, 4000, "a")
        val music = Sound("m", "m", 3000, loop = true, fadeInMs = 1000, fadeOutMs = 2000)
        val p = Project(clips = listOf(clip(8000)), layers = listOf(title), sounds = listOf(music)).addCaption(1000, "x")
        assertEquals(listOf(0L to 1500L, 1500L to 4000L), p.splitItem(title.id, 1500).layers.map { it.startMs to it.endMs })
        val cut = p.splitItem(music.id, 4000).sounds
        assertEquals(listOf(0L, 3000L, 4000L, 6000L), cut.map { it.startMs })
        assertEquals(listOf(1000L, 0L, 0L, 0L), cut.map { it.fadeInMs })
        assertEquals(listOf(0L, 0L, 0L, 2000L), cut.map { it.fadeOutMs })
        assertEquals(cut.size, cut.map { it.id }.distinct().size)
        val line = p.timedCaptions().single()
        assertEquals(listOf(1000L to 2000L, 2000L to 3000L), p.splitItem(line.id, 2000).timedCaptions().map { it.startMs to it.endMs })
        val copied = p.duplicate(line.id).timedCaptions()
        assertEquals(listOf(1000L to 3000L, 3000L to 5000L), copied.map { it.startMs to it.endMs })
        assertEquals(2, copied.map { it.id }.distinct().size)
        assertTrue(p.remove(line.id).timedCaptions().isEmpty())
    }

    @Test
    fun musicRepeatsToTheEndAndFadesOverTheWholeRun() {
        val pieces = Sound("m", "m", 3000, startMs = 1000, loop = true, fadeInMs = 500, fadeOutMs = 2000).pieces(8000)
        assertEquals(listOf(1000L, 4000L, 7000L), pieces.map { it.startMs })
        assertEquals(listOf(3000L, 3000L, 1000L), pieces.map { it.durationMs })
        assertEquals(listOf(0L, 3000L, 6000L), pieces.map { it.headMs })
        assertEquals(listOf(4000L, 1000L, 0L), pieces.map { it.tailMs })
    }

    @Test
    fun edgesStickToTheirNeighbours() {
        assertEquals(1000L, stick(960, listOf(0), listOf(1000), 50))
        assertEquals(900L, stick(900, listOf(0), listOf(1000), 50))
        assertEquals(500L, stick(470, listOf(100, 600), listOf(1100), 50))
    }

    @Test
    fun titlesCanBePutInFrontOfEachOther() {
        val a = Layer(LayerKind.TEXT, 0, 3000, "a")
        val b = Layer(LayerKind.TEXT, 1000, 3000, "b")
        val c = Layer(LayerKind.TEXT, 5000, 1000, "c")
        val p = Project(clips = listOf(clip(8000)), layers = listOf(a, b, c))
        assertEquals(listOf(0, 1, 0), stacked(p.layers, { it.startMs }, { it.endMs }))
        val back = p.restacked(b.id, -1)
        assertEquals(listOf("b", "a", "c"), back.layers.map { it.text })
        assertEquals(listOf("a", "b", "c"), back.restacked(b.id, 3).layers.map { it.text })
        // Nothing to pass: nothing changes.
        assertEquals(p, p.restacked(c.id, -2))
    }

    @Test
    fun aTwistedPictureSettlesWhenNearlyUpright() {
        assertEquals(0f, settledAngle(2.5f))
        assertEquals(90f, settledAngle(92f))
        assertEquals(30f, settledAngle(30f))
        assertEquals(-90f, settledAngle(270f))
        assertEquals(-170f, settledAngle(190f))
    }

    @Test
    fun itemsThatOverlapGetTheirOwnLanes() {
        val p = Project(clips = listOf(clip(8000))).addCaption(1000, "a").addCaption(2000, "b").addCaption(5000, "c")
        assertEquals(listOf(listOf("a", "c"), listOf("b")), captionLanes(p.timedCaptions()).map { lane -> lane.map { it.text } })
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

    @Test
    fun subtitlesComeOutAsPlainTextInSpokenOrder() {
        val lines = listOf(TimedCap(1, 0, 2000, 3000, "sau", emptyList()), TimedCap(1, 1, 0, 1000, "trước\nđã ", emptyList()))
        assertEquals("trước đã\nsau\n", toTxt(lines))
    }

    @Test
    fun voiceEffectsChangeTheSoundAndStayInRange() {
        val rate = 48000
        val tone = FloatArray(rate) { (0.5 * kotlin.math.sin(2 * Math.PI * 220 * it / rate)).toFloat() }
        for (fx in VoiceFx.entries) {
            val out = tone.copyOf()
            VoiceDsp(fx, false, rate, 1).process(out)
            assertTrue("$fx out of range", out.all { it in -1f..1f })
            val plain = fx == VoiceFx.NONE || fx == VoiceFx.CHIPMUNK || fx == VoiceFx.DEEP
            val changed = out.indices.count { kotlin.math.abs(out[it] - tone[it]) > 0.02f }
            assertTrue("$fx changed $changed samples", if (plain) changed == 0 else changed > 1000)
        }
    }

    @Test
    fun noiseReductionTakesHissAwayAndKeepsATone() {
        val rate = 48000
        val random = java.util.Random(7)
        // Two seconds of hiss; a tone joins for the second one.
        val sound = FloatArray(rate * 2) {
            val hiss = (random.nextGaussian() * 0.02).toFloat()
            if (it < rate) hiss else hiss + (0.4 * kotlin.math.sin(2 * Math.PI * 440 * it / rate)).toFloat()
        }
        val out = sound.copyOf()
        VoiceDsp(VoiceFx.NONE, true, rate, 1).process(out)
        fun loud(a: FloatArray, from: Int, to: Int) = kotlin.math.sqrt((from until to).sumOf { (a[it] * a[it]).toDouble() } / (to - from)).toFloat()
        val before = loud(sound, rate / 2, rate)
        val after = loud(out, rate / 2, rate)
        assertTrue("hiss $before -> $after", after < before * 0.3f)
        val kept = loud(out, rate + rate / 2, rate * 2) / loud(sound, rate + rate / 2, rate * 2)
        assertTrue("tone kept $kept", kept > 0.85f && kept < 1.1f)
    }

    @Test
    fun noiseReductionDelaysByOneFrame() {
        val out = FloatArray(8192)
        // With nothing quieter heard before it, a single click passes mostly untouched.
        out[3000] = 0.9f
        VoiceDsp(VoiceFx.NONE, true, 48000, 1).process(out)
        val at = out.indices.maxBy { kotlin.math.abs(out[it]) }
        assertEquals(3000 + 1024, at)
    }

    @Test
    fun pitchIsCountedInSemitones() {
        assertEquals(1f, pitchRatio(0f, VoiceFx.NONE), 0.0001f)
        assertEquals(2f, pitchRatio(12f, VoiceFx.NONE), 0.0001f)
        assertEquals(1f, pitchRatio(-7f, VoiceFx.CHIPMUNK), 0.0001f)
    }

    @Test
    fun animationsStartGoneAndEndInPlace() {
        val side = 64
        val picture = IntArray(side * side) { 0xFF000000.toInt() or (((it % side) * 4) shl 16) or (((it / side) * 4) shl 8) or 200 }
        for (anim in ClipAnim.entries) {
            for (leaving in listOf(false, true)) {
                val still = animFrame(picture, side, side, anim, 0f, leaving, 0.3f)
                assertTrue("$anim changes a picture that is in place", still.contentEquals(picture))
                val gone = animFrame(picture, side, side, anim, 1f, leaving, 0.3f)
                if (anim != ClipAnim.NONE) assertTrue("$anim leaves the picture as it was", !gone.contentEquals(picture))
                val half = animFrame(picture, side, side, anim, 0.5f, leaving, 0.3f)
                if (anim != ClipAnim.NONE) assertTrue("$anim does nothing half way", !half.contentEquals(picture))
            }
        }
    }

    @Test
    fun clipAnimationsRunAtBothEndsAndStayThereWhenCut() {
        val c = clip(4000).copy(animIn = ClipAnim.FADE, animInMs = 1000, animOut = ClipAnim.SPIN, animOutMs = 500)
        assertEquals(1f, c.animAt(0).away, 0.001f)
        assertEquals(ClipAnim.FADE, c.animAt(500).anim)
        assertEquals(ClipAnim.NONE, c.animAt(2000).anim)
        assertEquals(ClipAnim.SPIN, c.animAt(3750).anim)
        assertEquals(0.5f, c.animAt(3750).away, 0.001f)
        assertTrue(c.animAt(3900).leaving)
        val cut = Project(clips = listOf(c)).split(2000)
        assertEquals(listOf(ClipAnim.FADE, ClipAnim.NONE), cut.clips.map { it.animIn })
        assertEquals(listOf(ClipAnim.NONE, ClipAnim.SPIN), cut.clips.map { it.animOut })
    }

    @Test
    fun everyShapeGivesAFrameThatCanBeEncoded() {
        for (ratio in Ratio.entries) {
            for (side in listOf(360, 720, 1080, 1440, 2160)) {
                val (w, h) = Project(ratio = ratio, originalShape = 1.78f).outputSize(side)
                assertTrue("$ratio $side gives ${w}x$h", w % 2 == 0 && h % 2 == 0 && w <= MAX_SIDE && h <= MAX_SIDE && w > 0 && h > 0)
                assertEquals(Project(ratio = ratio, originalShape = 1.78f).shape, w.toFloat() / h, 0.02f)
            }
        }
        assertEquals(1080 to 1920, Project(ratio = Ratio.PORTRAIT).outputSize(1080))
        assertEquals(1920 to 1080, Project(ratio = Ratio.LANDSCAPE).outputSize(1080))
    }

    @Test
    fun effectsAreItemsOfTheirOwnTrack() {
        val base = Project(clips = listOf(clip(5000)))
        val made = base.newEffect(Fx.GLOW, 1000)!!
        assertEquals(1000L, made.startMs)
        assertEquals(FX_MS, made.durationMs)
        assertEquals(500L, base.newEffect(Fx.GLOW, 4500)!!.durationMs)
        assertEquals(null, Project().newEffect(Fx.GLOW, 0))
        var p = base.copy(effects = listOf(made))
        assertEquals(Span(1000, 4000), p.span(made.id))
        // Each end is pulled on its own, and the whole bar is carried.
        assertEquals(Span(1500, 4000), p.dragged(made.id, -1, 500).span(made.id))
        assertEquals(Span(1000, 4600), p.dragged(made.id, 1, 600).span(made.id))
        assertEquals(Span(1800, 4800), p.dragged(made.id, 0, 800).span(made.id))
        val cut = p.splitItem(made.id, 2000)
        assertEquals(listOf(1000L, 2000L), cut.effects.map { it.startMs })
        assertEquals(listOf(1000L, 2000L), cut.effects.map { it.durationMs })
        assertEquals(2, p.duplicate(made.id).effects.size)
        assertEquals(0, p.remove(made.id).effects.size)
        assertTrue(1000L in p.snapPoints(-1) && 4000L in p.snapPoints(-1))
        p = p.copy(effects = listOf(made, FxItem(Fx.SNOW, 2000, 1000), FxItem(Fx.OUTLINE, 2000, 1000)))
        assertEquals(2, p.effects.depth())
        assertEquals(listOf(Fx.GLOW, Fx.SNOW), p.effects.running(2500, onBody = false).map { it.fx })
        assertEquals(listOf(Fx.OUTLINE), p.effects.running(2500, onBody = true).map { it.fx })
    }

    @Test
    fun effectsSetOnClipsMoveToTheTrack() {
        val old = Project(clips = listOf(clip(2000), clip(3000).copy(fx = Fx.VHS, fxStrength = 0.4f, fxSpeed = 2f)))
        val lifted = old.liftEffects()
        assertTrue(lifted.clips.all { it.fx == Fx.NONE })
        val item = lifted.effects.single()
        assertEquals(2000L, item.startMs)
        assertEquals(3000L, item.durationMs)
        assertEquals(Fx.VHS, item.fx)
        assertEquals(0.4f, item.strength, 0.001f)
        assertEquals(2f, item.speed, 0.001f)
    }

    @Test
    fun anOverlayVideoKeepsItsPlaceInTheFile() {
        val video = Layer(LayerKind.VIDEO, 1000, 4000, uri = "v", sourceMs = 6000, id = 900)
        val project = Project(clips = listOf(Clip("a", 20_000)), layers = listOf(video))
        val halves = project.splitItem(900, 2500).layers
        assertEquals(listOf(0L, 1500L), halves.map { it.inMs })
        assertEquals(listOf(1500L, 2500L), halves.map { it.durationMs })
        // Pulled past either end of its file it stops there.
        assertEquals(7000L, project.dragged(900, 1, 60_000).layer(900)!!.endMs)
        assertEquals(1000L, project.dragged(900, -1, -800).layer(900)!!.startMs)
        val later = project.dragged(900, -1, 700).layer(900)!!
        assertEquals(700L, later.inMs)
        assertEquals(1700L, later.startMs)
        assertEquals(1000L, project.dragged(900, -1, 700).dragged(900, -1, -5000).layer(900)!!.startMs)
    }

    @Test
    fun overlappingOverlayVideosGetRowsOfTheirOwn() {
        fun video(id: Long, from: Long, length: Long) = Layer(LayerKind.VIDEO, from, length, uri = "v", sourceMs = 9000, id = id)
        val rows = listOf(video(1, 0, 3000), video(2, 1000, 3000), video(3, 3000, 1000), video(4, 3500, 1000), video(5, 3600, 500)).videoRows()
        assertEquals(mapOf(1L to 0, 2L to 1, 3L to 0, 4L to 2), rows)
        val (w, h) = videoSize(Layer(LayerKind.VIDEO, 0, 1000, aspect = 0.5f), 1000f, 1000f)
        assertEquals(300f, w, 0.01f)
        assertEquals(600f, h, 0.01f)
    }
}
