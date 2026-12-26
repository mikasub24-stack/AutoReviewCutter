package app.autostudio.editor

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

class ModelTest {
    private fun clip(ms: Long, speed: Float = 1f) = Clip(uri = "x", sourceMs = ms, speed = speed)

    @Test fun speedChangesTimelineLength() {
        assertEquals(2000, clip(4000, 2f).durationMs)
        assertEquals(8000, clip(4000, 0.5f).durationMs)
    }

    @Test fun splitCutsTheClipUnderThePlayhead() {
        val p = Project(listOf(clip(4000), clip(6000, 2f)))
        val cut = p.split(5000)          // 1s into the second clip = 2s of its source
        assertEquals(3, cut.clips.size)
        assertEquals(2000, cut.clips[1].endMs)
        assertEquals(2000, cut.clips[2].startMs)
        assertEquals(p.durationMs, cut.durationMs)
        assertTrue(cut.clips.map { it.id }.distinct().size == 3)
    }

    @Test fun splitNearAnEdgeDoesNothing() {
        val p = Project(listOf(clip(4000)))
        assertSame(p, p.split(20))
        assertSame(p, p.split(3990))
    }

    @Test fun trimStaysInsideTheSource() {
        val c = clip(4000)
        val p = Project(listOf(c)).trim(c.id, -500, 9000)
        assertEquals(0, p.clips[0].startMs)
        assertEquals(4000, p.clips[0].endMs)
        val q = p.trim(c.id, 3990, 3000)
        assertTrue(q.clips[0].endMs - q.clips[0].startMs >= MIN_CLIP_MS)
    }

    @Test fun moveRemoveDuplicate() {
        val a = clip(1000)
        val b = clip(2000)
        val p = Project(listOf(a, b))
        assertEquals(listOf(b.id, a.id), p.move(a.id, 1).clips.map { it.id })
        assertSame(p, p.move(a.id, -1))
        assertEquals(1, p.remove(a.id).clips.size)
        assertEquals(4000, p.duplicate(a.id).durationMs)
        assertEquals(1, p.indexAt(1000))
        assertEquals(1, p.indexAt(99999))
    }

    @Test fun outputSizes() {
        assertEquals(1080 to 1920, Project(ratio = Ratio.PORTRAIT).outputSize(1080))
        assertEquals(1280 to 720, Project(ratio = Ratio.LANDSCAPE).outputSize(720))
        assertEquals(1080 to 1350, Project(ratio = Ratio.FEED).outputSize(1080))
    }

    @Test fun longProjectsStayWithinTheLayoutLimit() {
        assertEquals(0.15f, timelineScale(0.15f, 1f, 60_000), 0.0001f)
        val hour = 3_600_000L
        assertTrue(timelineScale(0.15f, 6f, hour) * hour <= MAX_TIMELINE_PX + 1)
    }

    @Test fun textWraps() {
        assertEquals("mot hai\nba bon", wrapText("mot hai ba bon", 7))
        assertEquals("abcd\nefgh", wrapText("abcdefgh", 4))
    }

    @Test fun blackAndWhiteMakesAllChannelsEqual() {
        val v = ColorMath.apply(ColorMath.rows(Filter.MONO), 0.9f, 0.2f, 0.1f)
        assertEquals(v[0], v[1], 0.001f)
        assertEquals(v[1], v[2], 0.001f)
        assertArrayEquals(floatArrayOf(0.3f, 0.5f, 0.7f), ColorMath.apply(ColorMath.rows(Filter.NONE), 0.3f, 0.5f, 0.7f), 0.001f)
    }
}
