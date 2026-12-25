"""Quet chon nhieu doan video roi chinh mot lan (kieu CapCut), va bo goc doan tren timeline."""
import pathlib, tempfile, time, unittest
from types import SimpleNamespace
from unittest import mock

try:
    import tkinter as tk
    _probe = tk.Tk(); _probe.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False


def clip(path="a.mp4", a=0., b=4., **kw):
    return dict(path=path, **{"in": a, "out": b}, max=20., audio=True, **kw)


class MultiApplyTest(unittest.TestCase):
    """Phan thuan (khong can man hinh)."""

    def test_only_the_changed_keys_are_copied(self):
        import edit_attrs
        src, other = clip(zoom=1.5, br=20.), clip("b.mp4", 1., 3., br=-5., flip="h")
        new = edit_attrs.multi_apply(src, other, ("br",))
        self.assertEqual(new["br"], 20.)
        self.assertNotIn("zoom", new)
        self.assertEqual((new["flip"], new["in"], new["out"], new["path"]), ("h", 1., 3., "b.mp4"))

    def test_pictures_skip_speed_and_volume_and_fades_fit(self):
        import edit_attrs
        src = clip(speed=2., gain=.5, fi=3., fo=3.)
        pic = dict(path="p.png", **{"in": 0., "out": 2.}, max=600., audio=False)
        new = edit_attrs.multi_apply(src, pic, ("speed", "gain", "fi", "fo"))
        self.assertNotIn("speed", new); self.assertNotIn("gain", new)
        self.assertLessEqual(new.get("fi", 0) + new.get("fo", 0), 2.0001)
        self.assertIsNone(edit_attrs.multi_apply(src, dict(gap=True, path="", **{"in": 0., "out": 1.}), ("speed",)))


@unittest.skipUnless(HAVE_TK, "can man hinh Tk")
class MultiSelectTest(unittest.TestCase):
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
        self.page.p["clips"] = [clip("a.mp4"), clip("b.mp4"), clip("c.mp4"), clip("d.mp4")]
        self.page.refresh(); self.pump(.3)

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update(); time.sleep(.02)

    def pick(self, *ids, t=0.):
        self.page.t = t
        self.page._select_group([("clips", i) for i in ids]); self.pump(.2)

    def test_panel_shows_and_an_edit_reaches_every_selected_clip_in_one_undo_step(self):
        pg = self.page
        self.pick(0, 1, 2)
        self.assertEqual(pg.sel, ("clips", 0))
        self.assertIn("3 đoạn", pg.ins.get())
        steps = len(pg.undo)
        pg.fields["zoom"].set("150"); pg.apply(); self.pump(.2)
        self.assertEqual([c.get("zoom") for c in pg.p["clips"]], [1.5, 1.5, 1.5, None])
        self.assertEqual(len(pg.undo), steps + 1)
        self.assertEqual(len(pg._group_selection), 3, "chinh xong van con chon ca cum")
        pg.do_undo(); self.pump(.2)
        self.assertEqual([c.get("zoom") for c in pg.p["clips"]], [None] * 4)

    def test_slider_drag_applies_to_all(self):
        pg = self.page
        self.pick(1, 3, t=5.)
        pg.fields["adj_br"].set("30"); pg.live_param("adj_br"); pg.param_done("adj_br"); self.pump(.2)
        self.assertEqual([c.get("br") for c in pg.p["clips"]], [None, 30., None, 30.])

    def test_choosing_the_value_the_first_clip_already_has_still_reaches_the_others(self):
        pg = self.page
        pg.p["clips"][0]["speed"] = 2.; pg.refresh()
        self.pick(0, 1, 2)
        pg.set_speed(2.); self.pump(.2)
        self.assertEqual([c.get("speed") for c in pg.p["clips"]], [2., 2., 2., None])

    def test_filter_and_switches(self):
        import edit_adjust
        pg = self.page
        self.pick(0, 2)
        name = next(n for n in edit_adjust.FILTERS if n != "Không")
        pg.pick_look(name, kind="flt"); self.pump(.2)
        self.assertEqual([c.get("flt") for c in pg.p["clips"]], [name, None, name, None])
        pg.set_clip_flag("dn", True); self.pump(.2)
        self.assertEqual([bool(c.get("dn")) for c in pg.p["clips"]], [True, False, True, False])
        self.assertEqual(len(pg._group_selection), 2)

    def test_picking_one_clip_again_leaves_the_group(self):
        pg = self.page
        self.pick(0, 1)
        pg._select_group([("clips", 0)]); self.pump(.2)
        pg.fields["adj_br"].set("15"); pg.apply(); self.pump(.2)
        self.assertEqual([c.get("br") for c in pg.p["clips"]], [15., None, None, None])
        self.assertIsNone(pg._multi)

    def test_delete_still_removes_the_whole_group(self):
        pg = self.page
        self.pick(1, 2)
        pg.remove(); self.pump(.3)
        self.assertEqual([c["path"] for c in pg.p["clips"]], ["a.mp4", "d.mp4"])
        self.assertIsNone(pg._multi)

    def test_split_cuts_the_clip_under_the_playhead(self):
        pg = self.page
        self.pick(0, 1, 2, t=0.)
        pg.t = 6.
        pg.cut_at_playhead("split"); self.pump(.3)
        self.assertEqual([c["path"] for c in pg.p["clips"]], ["a.mp4", "b.mp4", "b.mp4", "c.mp4", "d.mp4"])

    def test_clip_corners_are_drawn_as_images(self):
        q = self.page.timeline
        images = [i for i in q.find_all() if q.type(i) == "image"]
        self.assertGreaterEqual(len(images), 4 * len(self.page.p["clips"]))


if __name__ == "__main__":
    unittest.main()
