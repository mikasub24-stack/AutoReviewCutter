"""Tab Edit nang cao voi Tk THAT (2.6.26): thanh keo bong, nut toc do kieu CapCut, hieu ung / bo loc moi, mo dan + am luong + cao do cua lop am thanh.
Bo qua neu may khong co man hinh / Tk; tren Windows CI chay that."""
import os, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import tkinter as tk
    from PIL import Image
    ROOT = tk.Tk()
    ROOT.withdraw()
    ROOT.destroy()
    HAVE_TK = True
except Exception:
    HAVE_TK = False


@unittest.skipUnless(HAVE_TK, "can Tk that va man hinh")
class ProTk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import edit_tab, edit_adjust, edit_fx
        cls.T, cls.A, cls.FX = edit_tab, edit_adjust, edit_fx
        cls.d = Path(tempfile.mkdtemp(prefix="protk-"))
        im = Image.new("RGB", (640, 360), (60, 120, 200))
        im.paste((230, 60, 60), (0, 0, 320, 180))
        cls.png = cls.d / "pic.png"
        im.save(cls.png)
        cls.vid = cls.d / "v.mp4"
        cls.vid.write_bytes(b"\0" * 64)
        cls.root = tk.Tk()
        cls.root.geometry("1420x900+10+10")
        cls.root.configure(bg=edit_tab.BG)
        cls.page = edit_tab.Page(cls.root, SimpleNamespace())
        cls.page.pack(fill="both", expand=True)
        cls.root.update_idletasks()
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        pg = self.page
        pg.p["clips"] = [dict(path=str(self.vid), **{"in": 0., "out": 6.}, max=8., audio=True), dict(path=str(self.png), **{"in": 0., "out": 4.}, max=3600., audio=False)]
        pg.p["audio"], pg.p["layers"] = [dict(kind="audio", path=str(self.vid), start=1., end=5., raw=4., gain=1., speed=1., pitch=False)], []
        pg.p["source_gain"] = .25
        pg.undo, pg.redo = [], []
        pg.sel, pg.t = ("clips", 0), 1.
        pg._clip_tab = "basic"
        pg._slide_undo = pg._mask_undo = pg._txs_undo = False
        pg.frame = None
        pg.frame_key = None
        for var, v in ((pg.tts_fx, "Không"), (pg.tts_pitch, "0"), (pg.tts_gain, "1"), (pg.tts_speed, "1"), (pg.tts_voice, "Giọng đang chọn ở tab Lồng tiếng")):
            var.set(v)
        pg.inspect()
        self.root.update()

    def test_every_new_row_is_a_slider_and_shows_for_a_video_clip(self):
        pg = self.page
        seen = set()                                                     # 2.6.39: cac hang nam o cac tab Video / Am thanh / Toc do / Dieu chinh / Hieu ung
        for tab, _ in pg.CLIP_TABS:
            pg._clip_tab = tab; pg.inspect()
            seen |= {k for k, r in pg.inspect_rows.items() if r.winfo_manager() and (k not in pg.pair_halves or pg.pair_halves[k][0].winfo_manager())}
        pg._clip_tab = "basic"; pg.inspect()
        for k in ("adj_br", "adj_ct", "adj_sa", "adj_wm", "adj_hu", "adj_fi", "adj_fo", "zoom", "ox", "oy", "gain") + tuple("adj_" + k for k in self.FX.KEYS):
            self.assertIn(k, pg.gloss, k)
            self.assertIn(k, seen, k)
        self.assertIn("sec_adj", seen)

    def test_dragging_applies_live_and_is_one_undo_step(self):
        pg = self.page
        pg.fields["adj_br"].set("30")
        pg.live_param("adj_br")
        self.assertEqual(pg.p["clips"][0]["br"], 30.)
        pg.fields["adj_br"].set("55")
        pg.live_param("adj_br")
        pg.fields["adj_fxblur"].set("40")
        pg.live_param("adj_fxblur")
        c = pg.p["clips"][0]
        self.assertEqual((c["br"], c["fxblur"]), (55., 40.))
        self.assertEqual(len(pg.undo), 1, "ca lan keo chi la MOT buoc Ctrl+Z")
        pg.param_done("adj_br")
        self.assertEqual(len(pg.undo), 1)
        self.assertEqual(pg.fields["adj_br"].get(), "55")
        pg.do_undo()
        self.assertTrue(self.A.is_default(pg.p["clips"][0]))
        pg.fields["adj_br"].set("0")
        pg.live_param("adj_br")                                                 # ve 0 thi bo khoa, khong them buoc
        self.assertEqual(len(pg.undo), 0)

    def test_real_mouse_on_the_slider_changes_the_value(self):
        pg = self.page
        pg._clip_tab = "adjust"; pg.inspect()
        bar = pg.gloss["adj_sa"]
        self.root.update()
        w = bar.winfo_width()
        bar.event_generate("<Button-1>", x=int(w * .2), y=10)
        self.root.update()
        v = float(pg.fields["adj_sa"].get())
        self.assertLess(v, -20)
        self.assertEqual(pg.p["clips"][0]["sa"], v)
        bar.event_generate("<B1-Motion>", x=int(w * .62), y=10)
        bar.event_generate("<ButtonRelease-1>", x=int(w * .62), y=10)
        self.root.update()
        self.assertGreater(pg.p["clips"][0]["sa"], -5)
        self.assertEqual(len(pg.undo), 1)
        for ev in ("<Button-1>", "<ButtonRelease-1>", "<Button-1>", "<ButtonRelease-1>"):      # bam dup = ve 0
            bar.event_generate(ev, x=int(w * .3), y=10)
        self.root.update()
        self.assertNotIn("sa", pg.p["clips"][0])

    def test_speed_is_one_slider_and_sets_speed(self):
        pg = self.page
        self.assertEqual((pg.speed_bar.lo, pg.speed_bar.hi), (.1, 4.))           # mot thanh keo kieu CapCut, khong con hang nut
        self.assertEqual(pg.speed_buttons, [])
        pg.set_speed(2.)
        self.assertEqual(pg.p["clips"][0]["speed"], 2.)
        self.assertEqual(len(pg.undo), 1)
        pg.set_speed(.25)
        self.assertEqual(pg.p["clips"][0]["speed"], .25)
        self.assertAlmostEqual(pg.speed_bar.value(), .25)
        pg.set_speed(1.)
        self.assertNotIn("speed", pg.p["clips"][0])
        errors = []
        pg.err = lambda e: errors.append(str(e))
        try:
            pg.fields["speed"].set("9")
            self.assertFalse(pg.apply())
        finally:
            del pg.err
        self.assertTrue(errors)

    def test_audio_item_has_speed_buttons_volume_pitch_and_fades(self):
        pg = self.page
        pg.sel = ("audio", 0)
        pg.inspect()
        self.root.update()
        self.assertEqual((pg.speed_bar.lo, pg.speed_bar.hi), (min(pg.SPEED_VOICE), max(pg.SPEED_VOICE)))
        for k in ("speed", "gain", "semitones", "adj_fi", "adj_fo"):
            self.assertTrue(pg.inspect_rows[k].winfo_manager(), k)
        self.assertFalse(pg.inspect_rows["adj_br"].winfo_manager())
        pg.fields["gain"].set("1.8")
        pg.fields["semitones"].set("3")
        pg.fields["adj_fi"].set("0.5")
        pg.fields["adj_fo"].set("1")
        self.assertTrue(pg.apply())
        a = pg.p["audio"][0]
        self.assertEqual((a["gain"], a["semitones"], a["fi"], a["fo"]), (1.8, 3.0, .5, 1.0))
        self.assertEqual(len(pg.undo), 1)
        pg.set_speed(1.5)
        self.assertEqual(pg.p["audio"][0]["speed"], 1.5)
        errors = []
        pg.err = lambda e: errors.append(str(e))
        try:
            pg.fields["adj_fi"].set("30")
            self.assertFalse(pg.apply())
        finally:
            del pg.err
        self.assertIn("Mờ dần", errors[0])
        pg.fields["adj_fi"].set("0")
        pg.fields["adj_fo"].set("0")
        self.assertTrue(pg.apply())
        self.assertNotIn("fi", pg.p["audio"][0])
        self.assertNotIn("fo", pg.p["audio"][0])

    def test_video_layer_volume_slider_goes_to_2(self):
        pg = self.page
        pg.p["layers"] = [dict(kind="video", path=str(self.vid), start=0., end=3., audio=True, x=.5, y=.5, w=.3, **{"in": 0.}, gain=0.)]
        pg.sel = ("layers", 0)
        pg.inspect()
        self.assertEqual(pg.gloss["gain"].hi, 2.)
        pg.sel = ("clips", 0)
        pg.inspect()
        self.assertEqual(pg.gloss["gain"].hi, float(self.T.core.VOICE_GAIN_MAX))

    def test_vignette_slider_darkens_the_corners_of_the_preview(self):
        pg = self.page
        pg.p["clips"] = [dict(path=str(self.png), **{"in": 0., "out": 6.}, max=3600., audio=False)]
        pg.sel, pg.t = ("clips", 0), 1.
        pg.refresh()
        end = time.monotonic() + 15
        while pg.frame is None and time.monotonic() < end:
            self.root.update()
            time.sleep(.03)
        self.assertIsNotNone(pg.frame)
        pg.fields["adj_fxvig"].set("100")
        pg.live_param("adj_fxvig")
        self.assertEqual(pg.p["clips"][0]["fxvig"], 100.)
        shown = []
        real = self.T.ImageTk.PhotoImage
        self.T.ImageTk.PhotoImage = lambda *a, **k: (shown.append(a[0]) if a and hasattr(a[0], "getbbox") else None, real(*a, **k))[1]
        try:
            pg.draw(request=False)
        finally:
            self.T.ImageTk.PhotoImage = real
        im = [p for p in shown if p.width * p.height == max(q.width * q.height for q in shown)][-1].convert("L")
        w, h = im.size
        bb = im.getbbox()
        cx, cy = (bb[0] + bb[2]) // 2, (bb[1] + bb[3]) // 2
        corner = im.getpixel((bb[0] + 3, bb[1] + 3))
        self.assertLess(corner, 40, "goc anh phai toi di")
        self.assertGreater(im.getpixel((cx, cy)), 40)

    def _texts(self):
        pg = self.page
        mk = lambda t, a, b, **kw: dict(kind="text", text=t, start=a, end=b, x=.5, y=.8, size=.048, look="Trắng", font="Arial", **kw)
        pg.p["layers"] = [mk("Xin chào các bạn", 1., 3., sub=True), mk("Chữ thêm tay", 8., 9.), mk("Tạm biệt", 4., 6., sub=True)]
        pg.undo, pg.redo = [], []

    def test_text_layer_shows_the_tts_buttons_and_reads_one_line(self):
        pg = self.page
        self._texts()
        pg.sel = ("layers", 1)
        pg._text_tab = "edit"
        pg.inspect()
        self.root.update()
        self.assertTrue(pg.text_tabs.winfo_manager())                         # lop chu: tab Văn bản | Hoạt ảnh | Đọc văn bản kieu CapCut
        self.assertTrue(pg.inspect_rows["text"].winfo_manager())
        self.assertFalse(pg.tts_buttons.winfo_manager())
        pg.show_text_tab("anim")
        self.root.update()
        self.assertTrue(pg.anim_tiles.winfo_manager())                        # o bam hoat anh, o ⊘ dau tien
        self.assertFalse(pg.inspect_rows["text"].winfo_manager())
        pg.pick_anim("anim_in", "Đánh máy")
        self.assertEqual(pg.p["layers"][1]["anim_in"], "Đánh máy")
        pg.pick_anim("anim_in", "Không")
        self.assertNotIn("anim_in", pg.p["layers"][1])
        pg.undo, pg.redo = [], []
        pg.show_text_tab("tts")
        self.root.update()
        self.assertTrue(pg.tts_buttons.winfo_manager())
        got = []
        pg.app = SimpleNamespace(tts_for_edit=lambda items, cb, voice=None: got.append((items, cb)))
        pg.read_text_layers("one")
        items, cb = got[0]
        self.assertEqual(items, [("Chữ thêm tay", 8., 1.)])
        cb([dict(path="a.wav", start=8., slot=1., dur=2.5, text="Chữ thêm tay")])
        a = pg.p["audio"][-1]
        self.assertEqual((a["start"], a["role"], a["raw"]), (8., "voice", 2.5))
        self.assertEqual(a["speed"], 2.0)                                       # dai hon cho chu -> tang toc toi da 2x
        self.assertAlmostEqual(a["end"], 8. + 2.5 / 2.0, places=3)
        self.assertEqual(len(pg.p["audio"]), 2)                                 # giong cu van con
        self.assertEqual(len(pg.undo), 1)
        pg.do_undo()
        self.assertEqual(len(pg.p["audio"]), 1)
        pg.sel = ("clips", 0)
        pg.inspect()
        self.assertFalse(pg.tts_buttons.winfo_manager())

    def test_find_replace_and_txt_import(self):
        pg = self.page
        self._texts()
        w = pg.find_replace()
        api = pg._fr_api
        api["find"].set("tạm")
        api["repl"].set("Hẹn gặp lại")
        api["next"]()
        self.assertEqual(pg.sel, ("layers", 2))
        api["all"]()
        self.assertEqual(pg.p["layers"][2]["text"], "Hẹn gặp lại biệt")
        self.assertEqual(len(pg.undo), 1)
        pg.do_undo()
        self.assertEqual(pg.p["layers"][2]["text"], "Tạm biệt")
        w.destroy()
        import tempfile, os
        f = os.path.join(tempfile.mkdtemp(), "a.txt")
        open(f, "w", encoding="utf-8").write("Dòng một\n\n  Dòng hai  \n")
        pg.t = 2.
        cues = pg.txt_cues(f)
        self.assertEqual([c["text"] for c in cues], ["Dòng một", "Dòng hai"])
        self.assertEqual(cues[0]["start"], 2.)
        self.assertAlmostEqual(cues[1]["start"], cues[0]["end"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "can ffmpeg")
    def test_clip_tools_freeze_detach_sfx_flags(self):
        pg = self.page
        ff = shutil.which("ffmpeg")
        real = self.d / "real.mp4"
        if not real.exists():
            subprocess.run([ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=4:r=25", "-f", "lavfi", "-i", "sine=f=440:d=4",
                            "-shortest", "-pix_fmt", "yuv420p", str(real)], check=True)
        old_ff = pg.ff
        pg.ff = lambda: ff
        try:
            pg.p["clips"] = [dict(path=str(real), **{"in": 0., "out": 4.}, max=4., audio=True)]
            pg.sel, pg.t = ("clips", 0), 1.5
            pg.inspect(); self.root.update()
            self.assertTrue(pg.xform_buttons.winfo_manager())
            pg.freeze_frame()
            self.assertEqual(len(pg.p["clips"]), 3)
            frz = pg.p["clips"][1]
            self.assertTrue(frz["path"].endswith(".png") and os.path.isfile(frz["path"]))
            self.assertAlmostEqual(pg.p["clips"][0]["out"], 1.5, places=2)
            self.assertAlmostEqual(pg.p["clips"][2]["in"], 1.5, places=2)
            pg.do_undo()
            self.assertEqual(len(pg.p["clips"]), 1)
            pg.sel = ("clips", 0)
            n = len(pg.p["audio"])
            pg.detach_audio()
            self.assertEqual(len(pg.p["audio"]), n + 1)
            self.assertEqual(pg.p["clips"][0]["gain"], 0.)
            self.assertAlmostEqual(pg.p["audio"][-1]["end"] - pg.p["audio"][-1]["start"], 4., delta=.15)
            pg.sel = ("clips", 0)
            pg.set_clip_flag("dn", True); pg.set_clip_flag("stab", True)
            self.assertTrue(pg.p["clips"][0]["dn"] and pg.p["clips"][0]["stab"])
            pg.set_clip_flag("dn", False)
            self.assertNotIn("dn", pg.p["clips"][0])
            pg.do_undo(); pg.do_undo(); pg.do_undo(); pg.do_undo()
            pg.sel = ("clips", 0)
            import edit_separate
            if edit_separate.available():
                n = len(pg.p["audio"])
                pg.split_vocals()
                t0 = time.time()
                while pg.__dict__.get("_separating") and time.time() - t0 < 60:
                    self.root.update(); time.sleep(.05)
                self.root.update()
                self.assertEqual(len(pg.p["audio"]), n + 2)
                self.assertEqual([a["label"].split(" · ")[0] for a in pg.p["audio"][-2:]], ["Giọng", "Nhạc"])
                self.assertEqual(pg.p["clips"][0]["gain"], 0.)
            pg.t = 0.5
            pg.add_sfx("pop")
            self.assertEqual(pg.p["audio"][-1]["role"], "sfx")
            self.assertEqual(pg.p["audio"][-1]["start"], .5)
        finally:
            pg.ff = old_ff

    def test_keyframes_add_follow_and_sync(self):
        pg = self.page
        import edit_keyframes as KF
        pg.p["layers"] = [dict(kind="image", path=str(self.png), start=0., end=4., x=.3, y=.5, w=.2, h=.2)]
        pg.sel, pg.t = ("layers", 0), .5
        pg.inspect(); self.root.update()
        self.assertTrue(pg.kf_bar.winfo_manager())
        pg.toggle_keyframe()
        lay = pg.p["layers"][0]
        self.assertEqual(len(KF.points(lay)), 1)
        pg.t = 2.5; pg.inspect()
        lay["x"] = .7; pg._kf_sync()                       # keo lop sang phai o vach phat moi -> tu them diem
        self.assertEqual([p["t"] for p in KF.points(lay)], [.5, 2.5])
        self.assertAlmostEqual(KF.value(lay, "x", 1.5), .5)
        pg.t = 1.5; pg.draw(request=False)
        self.assertAlmostEqual(lay["x"], .5, places=4)      # o thuoc tinh theo gia tri tai vach phat
        pg.kf_jump(1); self.assertAlmostEqual(pg.t, 2.5)
        pg.kf_jump(-1); self.assertAlmostEqual(pg.t, .5)
        pg.toggle_keyframe()
        self.assertEqual(len(KF.points(lay)), 1)
        pg.do_undo()
        self.assertEqual(len(KF.points(pg.p["layers"][0])), 2)
        pg.sel, pg.t = ("clips", 0), 1.
        pg.inspect(); self.root.update()
        pg.toggle_keyframe()
        pg.t = 3.; pg.inspect()
        pg.fields["zoom"].set("150"); pg.live_param("zoom")
        c = pg.p["clips"][0]
        self.assertEqual([p["t"] for p in KF.points(c)], [1., 3.])
        self.assertAlmostEqual(KF.value(c, "zoom", 2., True), 1.25, places=3)

    def test_chroma_key_on_video_layer(self):
        pg = self.page
        pg.p["layers"] = [dict(kind="video", path=str(self.vid), start=0, end=3, x=.5, y=.5, w=.3, h=.3, **{"in": 0.}, max=3., audio=False, gain=0.)]
        pg.sel = ("layers", 0); pg._clip_tab = "bg"                       # 2.6.39: xoa nen mau / xoa nen nguoi o tab «Xóa nền»
        pg.inspect(); self.root.update()
        self.assertTrue(pg.layer_tools.winfo_manager())
        self.assertTrue(pg.bg_tools.winfo_manager())
        pg.ck_var.set("Xanh lá"); pg.set_layer_key()
        self.assertEqual(pg.p["layers"][0]["ck"], "Xanh lá")
        pg.ck_var.set("Không"); pg.set_layer_key()
        self.assertNotIn("ck", pg.p["layers"][0])

    def test_read_all_subtitles_uses_only_sub_lines_in_time_order(self):
        pg = self.page
        self._texts()
        pg.sel = ("layers", 0)
        got = []
        pg.app = SimpleNamespace(tts_for_edit=lambda items, cb, voice=None: got.append((items, cb)))
        pg.read_text_layers("all")
        items, cb = got[0]
        self.assertEqual([i[0] for i in items], ["Xin chào các bạn", "Tạm biệt"])
        self.assertEqual([i[1] for i in items], [1., 4.])
        cb([dict(path="a.wav", start=1., slot=2., dur=1.5, text="Xin chào các bạn"), dict(path="b.wav", start=4., slot=2., dur=1.0, text="Tạm biệt")])
        new = pg.p["audio"][1:]
        self.assertEqual([(a["start"], a["speed"]) for a in new], [(1., 1.), (4., 1.)])      # vua cho chu: giu toc do 1
        self.assertEqual(pg.sel, ("audio", 1))
        self.assertEqual(len(pg.undo), 1)

    def test_new_tts_clips_take_the_chosen_filter_pitch_volume_and_speed(self):
        pg = self.page
        self._texts()
        pg.sel = ("layers", 0)
        pg.tts_fx.set(self.T.core.VOICE_CHOICES[1])
        pg.tts_pitch.set("3")
        pg.tts_gain.set("1.5")
        pg.tts_speed.set("1.25")
        pg.add_tts_clips([dict(path="a.wav", start=1., slot=5., dur=2., text="Xin chào")])
        a = pg.p["audio"][-1]
        self.assertEqual((a["voice_fx"], a["semitones"], a["gain"], a["speed"]), (self.T.core.VOICE_CHOICES[1], 3.0, 1.5, 1.25))
        self.assertAlmostEqual(a["end"], 1. + 2. / 1.25, places=3)
        pg.sel = ("audio", len(pg.p["audio"]) - 1)
        pg.inspect()
        self.assertEqual((pg.fields["voice_fx"].get(), pg.fields["gain"].get()), (self.T.core.VOICE_CHOICES[1], "1.5"))   # chinh tiep tung clip duoc o bang thuoc tinh
        pg.tts_fx.set("Không"); pg.tts_pitch.set("x"); pg.tts_gain.set("99"); pg.tts_speed.set("0")
        pg.add_tts_clips([dict(path="b.wav", start=9., slot=0, dur=1., text="b")])
        b = pg.p["audio"][-1]
        self.assertEqual((b.get("voice_fx"), b.get("semitones"), b["gain"], b["speed"]), (None, None, float(self.T.core.VOICE_GAIN_MAX), .5))

    def test_clone_voice_choice_is_passed_to_the_app(self):
        pg = self.page
        self._texts()
        pg.sel = ("layers", 0)
        got = []
        pg.app = SimpleNamespace(tts_for_edit=lambda items, cb, voice=None: got.append(voice), tts_voice_choices=lambda: ["Giọng đang chọn ở tab Lồng tiếng", "★ Chị Hoa"])
        pg._tts_voices()
        self.assertEqual(tuple(pg.tts_combo["values"]), ("Giọng đang chọn ở tab Lồng tiếng", "★ Chị Hoa"))
        pg.read_text_layers("one")
        pg.tts_voice.set("★ Chị Hoa")
        pg.read_text_layers("one")
        self.assertEqual(got, [None, "★ Chị Hoa"])
        pg.app = SimpleNamespace(tts_for_edit=lambda items, cb, voice=None: got.append(voice), tts_voice_choices=lambda: ["Giọng đang chọn ở tab Lồng tiếng"])
        pg._tts_voices()                                                         # giong ★ da bi xoa: tu ve giong mac dinh
        self.assertEqual(pg.tts_voice.get(), "Giọng đang chọn ở tab Lồng tiếng")

    def test_every_voice_picked_in_the_grid_is_the_one_that_reads(self):
        pg = self.page
        self._texts()
        pg.sel = ("layers", 0)
        got = []
        pg.app = SimpleNamespace(tts_for_edit=lambda items, cb, voice=None: got.append(voice))
        picks = ["CapCut · Cô gái hoạt ngôn (vi-VN) · BV074_streaming", "Microsoft · Hoài My (vi-VN) · vi-VN-HoaiMyNeural", "VieNeu · Trúc Ly (vi-VN) · Trúc Ly"]
        for v in picks:
            pg.tts_voice.set(v)
            pg.read_text_layers("one")
        self.assertEqual(got, picks)

    def test_no_text_or_no_engine_says_so_and_does_nothing(self):
        pg = self.page
        pg.p["layers"] = []
        pg.app = SimpleNamespace(tts_for_edit=lambda *a: self.fail("khong duoc goi"))
        pg.sel = ("clips", 0)
        pg.read_text_layers("all")
        self.assertIn("Chưa có chữ", pg.message.get())
        self._texts()
        pg.app = SimpleNamespace()
        errors = []
        pg.err = lambda e: errors.append(str(e))
        try:
            pg.read_text_layers("all")
        finally:
            del pg.err
        self.assertTrue(errors)

    def test_reset_clears_effects_too(self):
        pg = self.page
        pg.p["clips"][0].update(fxblur=30., fxpix=20., hu=15., flt="Neon")
        pg.reset_adjust()
        self.assertTrue(self.A.is_default(pg.p["clips"][0]))


    def test_capcut_tabs_mask_text_style_and_subtitle_export_2639(self):
        """2.6.39: tab Video/Am thanh/Toc do/Dieu chinh/Hieu ung, mat na, kieu chu rieng, luoi giong, xuat SRT/TXT."""
        import edit_mask, edit_render as core
        pg = self.page
        pg.sel = ("clips", 1); pg._clip_tab = "basic"; pg.inspect(); self.root.update()
        self.assertTrue(pg.clip_tabs.winfo_ismapped())
        pg.show_clip_tab("mask"); self.root.update()
        self.assertTrue(pg.mask_box.winfo_ismapped())
        pg.mask_pick("circle")
        self.assertEqual(edit_mask.get(pg.p["clips"][1])["t"], "circle")
        pg.mask_vars["fe"].set("20"); pg.mask_set("fe", None, final=True)
        self.assertAlmostEqual(pg.p["clips"][1]["mask"]["fe"], 20.)
        pg.do_undo(); pg.do_undo()
        self.assertIsNone(edit_mask.get(pg.p["clips"][1]))
        pg.sel = ("clips", 1); pg.show_clip_tab("adjust"); self.root.update()
        self.assertFalse(pg.mask_box.winfo_ismapped())
        self.assertTrue(pg.inspect_rows["adj_br"].winfo_manager())
        self.assertFalse(pg.inspect_rows["zoom"].winfo_manager())
        pg.apply_adj_preset("Ấm", dict(wm=30))
        self.assertEqual(pg.p["clips"][1].get("wm"), 30.)
        pg._clip_tab = "basic"
        for k in ("vfx", "tr", "flt", "caps", "adjust", "media"):
            pg.show_cat(k); self.root.update()
        pg.look_query.set("hoang hon"); pg.show_looks("flt", keep=True)
        self.assertIn("Hoàng hôn", pg.look_cells); self.assertNotIn("Ấm", pg.look_cells)
        pg.look_query.set("")
        pg.p["layers"] = [dict(kind="text", text="Một", start=0, end=2, x=.5, y=.5, size=.06, font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look=core.PLAIN_LOOK),
                          dict(kind="text", text="Hai", start=2, end=4, x=.5, y=.5, size=.06, font="Be Vietnam Pro", font_file="@Be Vietnam Pro", look=core.PLAIN_LOOK)]
        pg.sel = ("layers", 0); pg._text_tab = "edit"; pg.inspect(); pg.draw(); self.root.update()
        pg.txs_on["glow"].set(True); pg.txs_toggle("glow")
        pg.txs_vars["rot"].set("15"); pg.txs_num("rot", None, final=True)
        pg.txs_bubble("speech")
        x = core.txs(pg.p["layers"][0])
        self.assertTrue(x.get("glow")); self.assertEqual(x.get("rot"), 15.); self.assertEqual(x.get("bub"), "speech")
        ass = core.make_ass(pg.p["layers"], 1920, 1080)
        self.assertIn(r"\frz-15", ass); self.assertIn(r"\blur", ass)
        pg.draw(); self.root.update()
        self.assertIsNotNone(pg._rot_btn); self.assertIsNotNone(pg._del_btn)
        out = self.d / "subs.txt"
        self.assertEqual(pg.export_subs(out), out)
        self.assertEqual(out.read_text(encoding="utf-8").splitlines(), ["Một", "Hai"])
        srt = self.d / "subs.srt"; pg.export_subs(srt)
        self.assertIn("00:00:02,000 --> 00:00:04,000", srt.read_text(encoding="utf-8-sig"))
        pg._text_tab = "tts"; pg.inspect(); self.root.update()
        pg._voice_all = ("Giọng đang chọn ở tab Lồng tiếng", "CapCut · A (vi-VN) · a1", "Microsoft · B · en-US-BNeural")
        pg._voice_set_cat("Tiếng Việt"); self.root.update()
        self.assertEqual(list(pg.voice_cells), ["CapCut · A (vi-VN) · a1"])
        pg.voice_cells["CapCut · A (vi-VN) · a1"].event_generate("<Button-1>"); self.root.update()
        self.assertEqual(pg.tts_voice.get(), "CapCut · A (vi-VN) · a1")
        pg._text_tab = "anim"; pg.inspect(); self.root.update()
        self.assertTrue(pg.inspect_rows["anim_di"].winfo_manager())
        pg.fields["anim_di"].set("1.2"); pg.apply()
        self.assertEqual(pg.p["layers"][0].get("anim_dur_in"), 1.2)
        pg._text_tab = "edit"


if __name__ == "__main__":
    unittest.main()
