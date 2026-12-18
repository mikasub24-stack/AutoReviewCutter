"""Sao chep / dan thuoc tinh (edit_attrs.py): quy tac chep + phim Ctrl+Shift+C / Ctrl+Shift+V tren Tk that."""
import copy, os, sys, tempfile, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import edit_attrs as AT
import edit_shapes as S
import edit_render as R
from PIL import Image

try:
    import tkinter as tk
    _r = tk.Tk()
    _r.withdraw()
    _r.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False


def vid(**k):
    return {**dict(path="/x/a.mp4", max=20., audio=True, **{"in": 0., "out": 6.}), **k}


class Rules(unittest.TestCase):
    def test_clip_attributes_are_copied_exactly_and_not_the_cut_or_file(self):
        src = vid(speed=1.5, gain=2., zoom=1.3, ox=.1, oy=-.05, flip="h", flt="Cổ điển", br=10., wm=20., fi=.5, fo=1., turn=90)
        snap = AT.copy_attrs("clips", src)
        dst = {"path": "/x/b.mp4", "in": 1., "out": 7., "max": 9., "audio": True, "sa": 30., "fo": 0.8}
        new = AT.paste_attrs(snap, "clips", dst)
        for k in ("speed", "gain", "zoom", "ox", "oy", "flip", "flt", "br", "wm", "fi", "fo", "turn"):
            self.assertEqual(new[k], src[k], k)
        self.assertNotIn("sa", new)                                           # nguon khong co: bo khoi dich (dan dung nhu nguon)
        self.assertEqual((new["path"], new["in"], new["out"], new["max"]), ("/x/b.mp4", 1., 7., 9.))     # khong chep tep / doan cat
        self.assertIn("sa", dst)                                              # ban goc khong bi sua
        new["flt"] = "Ấm"
        self.assertEqual(snap["attrs"]["flt"], "Cổ điển")                      # ban chup khong dung chung bo nho

    def test_picture_and_silent_clips_do_not_get_speed_or_volume(self):
        snap = AT.copy_attrs("clips", vid(speed=2., gain=3., br=15.))
        pic = AT.paste_attrs(snap, "clips", {"path": "/x/p.png", "in": 0., "out": 3., "max": 3600., "audio": False})
        self.assertEqual(pic.get("br"), 15.)
        self.assertNotIn("speed", pic)
        self.assertNotIn("gain", pic)
        silent = AT.paste_attrs(snap, "clips", vid(audio=False))
        self.assertEqual(silent["speed"], 2.)
        self.assertNotIn("gain", silent)

    def test_faster_speed_shortens_the_clip_so_the_fades_are_capped(self):
        snap = AT.copy_attrs("clips", vid(speed=4.))
        dst = vid(fi=1., fo=1.)                                               # 6 s o toc do 1 → 1,5 s o toc do 4
        dst["out"] = 2.                                                       # 2 s nguon / 4 = 0,5 s
        new = AT.paste_attrs(snap, "clips", dst)
        self.assertAlmostEqual(R.amount(new), .5)
        self.assertLessEqual(new.get("fi", 0) + new.get("fo", 0), R.amount(new) + 1e-9)

    def test_only_same_kind_and_never_gaps(self):
        snap = AT.copy_attrs("clips", vid(br=5.))
        self.assertIsNone(AT.paste_attrs(snap, "layers", dict(kind="text", text="x", start=0, end=1)))
        self.assertIsNone(AT.paste_attrs(snap, "clips", dict(gap=True, **{"in": 0., "out": 1.}, path="")))
        self.assertIsNone(AT.copy_attrs("clips", dict(gap=True, path="", **{"in": 0., "out": 1.})))
        self.assertIsNone(AT.copy_attrs("layers", dict(kind="weird")))
        self.assertIsNone(AT.paste_attrs(None, "clips", vid()))

    def test_text_style_moves_but_not_the_words_or_place(self):
        src = dict(kind="text", text="Xin chào", start=1, end=3, x=.2, y=.3, font="Bangers", font_file="@Bangers", size=.08, look="Vàng nổi", bg_round=40,
                   outline_1080=3, opacity=.7, anim_in="Bật nảy", anim_out="Mờ dần")
        dst = dict(kind="text", text="Tạm biệt", start=5, end=8, x=.5, y=.88, font="Anton", size=.05, look="Trắng", wrap_width=.5, anim_loop="Lắc lư")
        new = AT.paste_attrs(AT.copy_attrs("layers", src), "layers", dst)
        for k in ("font", "font_file", "size", "look", "bg_round", "outline_1080", "opacity", "anim_in", "anim_out"):
            self.assertEqual(new[k], src[k], k)
        for k in ("wrap_width", "anim_loop"):
            self.assertNotIn(k, new, k)
        self.assertEqual((new["text"], new["start"], new["end"], new["x"], new["y"]), ("Tạm biệt", 5, 8, .5, .88))

    def test_shape_colours_move_but_the_form_stays(self):
        src = dict(kind="image", path="/a.png", shape={"t": "ellipse", "fill": "#00ff00", "line": "#ffffff", "lw": 3.}, opacity=.5, start=0, end=2, x=.5, y=.5, w=.2, h=.2)
        dst = dict(kind="image", path="/b.png", shape=S.new("star"), start=1, end=4, x=.3, y=.3, w=.1, h=.1)
        new = AT.paste_attrs(AT.copy_attrs("layers", src), "layers", dst)
        self.assertEqual((new["shape"]["t"], new["shape"]["fill"], new["shape"]["line"], new["shape"]["lw"]), ("star", "#00ff00", "#ffffff", 3.))
        self.assertEqual((new["opacity"], new["x"], new["w"], new["path"]), (.5, .3, .1, "/b.png"))
        plain = dict(kind="image", path="/c.png", start=0, end=1, x=.5, y=.5, w=.1, h=.1)
        self.assertNotIn("shape", AT.paste_attrs(AT.copy_attrs("layers", src), "layers", plain))     # anh thuong khong bien thanh hinh ve
        shape_only_effects = AT.paste_attrs(AT.copy_attrs("layers", plain), "layers", dst)
        self.assertEqual(shape_only_effects["shape"], dst["shape"])                                     # nguon khong phai hinh ve: giu mau cu

    def test_a_paste_never_makes_a_shape_invisible(self):
        src = dict(kind="image", path="/a.png", shape={"t": "rect", "line": "#ff0000", "lw": 0.}, start=0, end=1, x=.5, y=.5, w=.1, h=.1)   # khong nen, vien day 0: vo hinh
        dst = dict(kind="image", path="/b.png", shape=S.new("rect"), start=0, end=1, x=.5, y=.5, w=.1, h=.1)
        new = AT.paste_attrs(AT.copy_attrs("layers", src), "layers", dst)
        self.assertTrue(S.visible(new["shape"]))

    def test_other_layer_kinds(self):
        a = dict(kind="audio", path="/v.wav", start=0, end=3, raw=3., speed=1., gain=2., semitones=2., voice_fx="Robot", pitch=True)
        b = dict(kind="audio", path="/w.wav", start=5, end=9, raw=4., speed=1., gain=1.)
        new = AT.paste_attrs(AT.copy_attrs("layers", a), "layers", b)
        self.assertEqual((new["gain"], new["semitones"], new["voice_fx"], new["pitch"], new["speed"], new["end"]), (2., 2., "Robot", True, 1., 9))
        blur = AT.paste_attrs(AT.copy_attrs("layers", dict(kind="blur", strength=30, start=0, end=1)), "layers", dict(kind="blur", strength=5, start=2, end=3))
        self.assertEqual(blur["strength"], 30)
        ov = AT.paste_attrs(AT.copy_attrs("layers", dict(kind="video", path="/o.mp4", opacity=.4, gain=.5, start=0, end=2)), "layers", dict(kind="video", path="/p.mp4", start=1, end=3))
        self.assertEqual((ov["opacity"], ov["gain"]), (.4, .5))

    def test_paste_many_counts_changes_and_skips(self):
        snap = AT.copy_attrs("clips", vid(br=9.))
        items = [("clips", 0, vid()), ("clips", 1, vid(br=9.)), ("layers", 0, dict(kind="text", text="a", start=0, end=1))]
        changed, skipped = AT.paste_many(snap, items)
        self.assertEqual(([(g, i) for g, i, _ in changed], skipped), ([("clips", 0)], 1))      # muc da giong nhau khong tinh la doi


@unittest.skipUnless(HAVE_TK, "can Tk that va man hinh")
class Keys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from types import SimpleNamespace
        import edit_tab
        cls.edit_tab = edit_tab
        cls.d = Path(tempfile.mkdtemp(prefix="attr-"))
        Image.new("RGB", (320, 180), (40, 80, 160)).save(cls.d / "p.png")
        cls.root = tk.Tk()
        cls.root.geometry("1420x820+10+10")
        cls.page = edit_tab.Page(cls.root, SimpleNamespace())
        cls.page.pack(fill="both", expand=True)
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        pg = self.page
        png = str(self.d / "p.png")
        pg.p["clips"] = [dict(path=png, **{"in": 0., "out": 4.}, max=3600., audio=False, zoom=1.4, br=20., fi=.5),
                         dict(path=png, **{"in": 0., "out": 3.}, max=3600., audio=False),
                         dict(path=png, **{"in": 0., "out": 3.}, max=3600., audio=False, sa=-30.)]
        pg.p["audio"], pg.p["layers"] = [], [dict(kind="text", text="Một", start=0, end=2, x=.5, y=.88, size=.05, font="Be Vietnam Pro", look="Vàng nổi"),
                                             dict(kind="text", text="Hai", start=2, end=4, x=.5, y=.88, size=.06, font="Anton", look="Trắng")]
        pg.undo, pg.redo, pg._group_selection = [], [], frozenset()
        pg._attr_clipboard = None
        pg._clip_clipboard = []
        pg.sel = ("clips", 0)
        pg.refresh()
        self.root.update()

    def key(self, widget, keysym, state):
        widget.focus_force()
        self.root.update()
        widget.event_generate("<Control-KeyPress-%s>" % keysym, state=state)
        self.root.update()

    CTRL, SHIFT, LOCK = 0x4, 0x1, 0x2

    def test_ctrl_shift_c_v_copy_and_paste_attributes_with_one_undo_step(self):
        pg = self.page
        self.key(pg.timeline, "C", self.CTRL | self.SHIFT)
        self.assertIsNotNone(pg._attr_clipboard)
        self.assertEqual(pg._clip_clipboard, [])                               # khong bi nham thanh sao chep clip
        pg.sel = ("clips", 1)
        self.key(pg.timeline, "V", self.CTRL | self.SHIFT)
        c = pg.p["clips"][1]
        self.assertEqual((c["zoom"], c["br"], c["fi"]), (1.4, 20., .5))
        self.assertEqual(len(pg.p["clips"]), 3)                                 # khong them clip
        self.assertEqual(len(pg.undo), 1)
        pg.do_undo()
        self.assertNotIn("zoom", pg.p["clips"][1])

    def test_plain_ctrl_c_still_copies_clips_even_with_caps_lock(self):
        pg = self.page
        self.key(pg.timeline, "c", self.CTRL)
        self.assertEqual(len(pg._clip_clipboard), 1)
        self.assertIsNone(pg._attr_clipboard)
        pg._clip_clipboard = []
        self.key(pg.timeline, "C", self.CTRL | self.LOCK)                       # Caps Lock: keysym «C» nhung KHONG co Shift
        self.assertEqual(len(pg._clip_clipboard), 1)
        self.assertIsNone(pg._attr_clipboard)

    def test_group_paste_and_other_kinds_are_skipped(self):
        pg = self.page
        self.key(pg.timeline, "C", self.CTRL | self.SHIFT)
        pg._group_selection = frozenset({("clips", 1), ("clips", 2), ("layers", 0)})
        pg.sel = None
        self.key(pg.timeline, "V", self.CTRL | self.SHIFT)
        self.assertEqual([c.get("zoom") for c in pg.p["clips"]], [1.4, 1.4, 1.4])
        self.assertNotIn("sa", pg.p["clips"][2])                                # dan dung nhu nguon
        self.assertNotIn("zoom", pg.p["layers"][0])                             # lop chu khac loai: khong dung
        self.assertIn("Bỏ qua 1", pg.message.get())
        self.assertEqual(len(pg.undo), 1)

    def test_text_style_and_the_preview_canvas_key(self):
        pg = self.page
        pg.sel = ("layers", 0)
        self.key(pg.preview, "C", self.CTRL | self.SHIFT)                       # tu khung xem cung duoc
        pg.sel = ("layers", 1)
        self.key(pg.preview, "V", self.CTRL | self.SHIFT)
        t = pg.p["layers"][1]
        self.assertEqual((t["font"], t["look"], t["size"], t["text"]), ("Be Vietnam Pro", "Vàng nổi", .05, "Hai"))
        n = len(pg.undo)
        self.key(pg.preview, "v", self.CTRL)                                    # Ctrl+V thuong trong khung xem: khong lam gi
        self.assertEqual(len(pg.undo), n)

    def test_messages_when_nothing_to_copy_or_paste(self):
        pg = self.page
        pg._attr_clipboard = None
        self.key(pg.timeline, "V", self.CTRL | self.SHIFT)
        self.assertIn("Chưa sao chép", pg.message.get())
        pg.sel = None
        self.key(pg.timeline, "C", self.CTRL | self.SHIFT)
        self.assertIn("Chọn đúng một", pg.message.get())


if __name__ == "__main__":
    unittest.main()
