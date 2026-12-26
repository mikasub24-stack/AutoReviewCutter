"""Khung timeline kieu CapCut: keo thap xuong thi dung yen (khong tu nang len), nhieu lop thi them hang va cuon; khong con dong nhac tren khung xem."""
import pathlib, tempfile, time, unittest
from types import SimpleNamespace
from unittest import mock

try:
    import tkinter as tk
    _probe = tk.Tk(); _probe.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False


@unittest.skipUnless(HAVE_TK, "can man hinh Tk")
class TimelineSizeTest(unittest.TestCase):
    def setUp(self):
        import edit_tab, app as APPMOD
        self.tmp = tempfile.TemporaryDirectory()
        patch = mock.patch.object(edit_tab.Page, "_prefs_file", staticmethod(lambda: pathlib.Path(self.tmp.name) / "edit_prefs.json"))
        patch.start(); self.addCleanup(patch.stop); self.addCleanup(self.tmp.cleanup)
        self.root = tk.Tk(); self.root.geometry("1500x900+0+0"); self.addCleanup(self.root.destroy)
        fake = SimpleNamespace(EDIT_VOICE_AUTO=APPMOD.App.EDIT_VOICE_AUTO, clone_voices=lambda: SimpleNamespace(names=lambda: []), _ms_live_voices=lambda: [])
        fake.tts_voice_choices = lambda: APPMOD.App.tts_voice_choices(fake)
        fake.edit_voice_catalog = lambda: APPMOD.App.edit_voice_catalog(fake)
        self.page = edit_tab.Page(self.root, fake); self.page.pack(fill="both", expand=True)
        self.pump(.6)
        pg = self.page
        pg.p["clips"] = [dict(path="a.mp4", **{"in": 0., "out": 8.}, max=20., audio=True)]
        pg.p["layers"] = [dict(kind="blur", start=0., end=6., x=.1, y=.1, w=.2, h=.2) for _ in range(6)]
        pg.refresh(); self.pump(.6)

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update(); time.sleep(.02)

    def video_row_visible(self):
        y, h = self.page._lanes[0]
        return 0 <= y and y + h <= self.page.timeline.winfo_height()

    def test_dragging_the_timeline_down_stays_and_rows_scroll(self):
        pg = self.page
        x, y = pg.dock.sash_coord(0)
        lower = pg.dock.winfo_height() - 215
        pg.dock.sash_place(0, x, lower)
        for _ in range(3):
            pg.draw_timeline(); self.pump(.3)
        self.assertEqual(pg.dock.sash_coord(0)[1], lower, "keo xuong khong duoc tu nhay len")
        self.assertGreater(pg._max_vy, 0, "nhieu lop thi cuon")
        self.assertTrue(self.video_row_visible(), "hang Video van trong tam nhin")
        before = pg.tvy
        pg.scroll_tracks(-1)
        self.assertLess(pg.tvy, before)
        moved = pg.tvy
        pg.draw_timeline()
        self.assertEqual(pg.tvy, moved, "da tu cuon thi giu nguyen cho do")

    def test_every_overlapping_layer_gets_its_own_row(self):
        import edit_timeline as TL
        rows, used = TL.stack_rows([(0., 6.)] * 6, TL.MAX_ROWS)
        self.assertEqual((sorted(rows), used), (list(range(6)), 6))

    def test_no_hint_text_over_the_preview(self):
        pg = self.page
        pg.sel = ("clips", 0); pg.t = 20.; pg.draw(); self.pump(.3)
        canvas = next(w for w in (pg.__dict__.get("preview_canvas"), pg.__dict__.get("canvas"), pg.preview) if isinstance(w, tk.Canvas))
        texts = [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"]
        self.assertFalse([t for t in texts if "vạch phát" in t])


if __name__ == "__main__":
    unittest.main()
