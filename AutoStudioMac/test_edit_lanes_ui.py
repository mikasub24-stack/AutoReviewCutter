"""Chay thu logic Edit (bam icon dau hang, khoa chan sua, tach / cat / xoa, hoan tac / lam lai, ve timeline + khung xem co hang bi an) khong can man hinh:
Tk duoc thay bang ban gia (fake_tk) va canvas ghi lai cac lenh ve. Chay trong tien trinh con de khong lam hong tkinter that cua cac test khac."""
import os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CHILD = os.environ.get("AUTOSTUDIO_FAKE_TK") == "1"
if CHILD:
    import fake_tk  # noqa: F401  (phai nap truoc edit_tab)
    from unittest import mock
    from PIL import Image
    import edit_tab
    import edit_render as core
    import edit_timeline as TLm
    edit_tab.ImageTk = mock.MagicMock()


class Runner(unittest.TestCase):
    @unittest.skipIf(CHILD, "dang chay trong tien trinh con")
    def test_headless_page_logic(self):
        env = dict(os.environ, AUTOSTUDIO_FAKE_TK="1")
        r = subprocess.run([sys.executable, "-m", "unittest", "test_edit_lanes_ui.Headless", "-v"], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])


if CHILD:
    class Canvas:
        def __init__(self, w=1000, h=240):
            self.w, self.h, self.calls, self.n = w, h, [], 0

        def winfo_width(self):
            return self.w

        def winfo_height(self):
            return self.h

        def delete(self, *a):
            self.calls = []

        def bbox(self, *a):
            return (10, 10, 60, 30)

        def __getattr__(self, name):
            if name.startswith("create_"):
                def f(*a, **k):
                    self.n += 1
                    self.calls.append((name, a, k))
                    return self.n
                return f
            return mock.MagicMock()

    class Var:
        def __init__(self, v=None):
            self.v = v

        def get(self):
            return self.v

        def set(self, v):
            self.v = v

    class Store:
        def peaks(self, path):
            import numpy as np
            return np.array([0.2 + 0.5 * ((i % 7) / 7) for i in range(400)], dtype="float32")

        def thumb(self, path, t=0, pic=False, height=None):
            return Image.new("RGB", (64, 36), (90, 60, 40))

    TLm.compose_strip = lambda *a, **k: Image.new("RGB", (max(1, int(a[5])), max(1, int(a[6]))), (30, 40, 50))

    def make(store=False):
        pg = edit_tab.Page.__new__(edit_tab.Page)
        pg.timeline, pg.preview = Canvas(), Canvas(640, 360)
        pg.p = {"clips": [dict(path="/x/a.mp4", **{"in": 0., "out": 10.}, max=30., audio=True), dict(path="/x/b.mp4", **{"in": 2., "out": 8.}, max=30., audio=True)],
                "audio": [dict(kind="audio", path="/x/1.wav", start=0.5, end=3, raw=2.5, gain=1, speed=1, cue=0, label="Xin chào các bạn", voice="Hoài My"),
                          dict(kind="audio", path="/x/m.wav", start=0, end=16, raw=16, gain=.3, speed=1, role="bgm", label="nhạc nền")],
                "layers": [dict(kind="text", text="Xin chào", start=1, end=4, x=.5, y=.8, size=.05, font="Be Vietnam Pro"),
                           dict(kind="image", path="/x/l.png", start=0, end=16, x=.8, y=.2, w=.2, h=.2),
                           dict(kind="blur", start=0, end=16, x=.5, y=.85, w=.8, h=.1, strength=16),
                           dict(kind="video", path="/x/pip.mp4", start=2, end=6, x=.2, y=.2, w=.3, h=.3, audio=True, gain=.5, **{"in": 0.}, max=9.)],
                "size": next(iter(core.SIZES)), "fps": 30, "source_gain": .25}
        pg.sel, pg.t, pg.drag, pg.undo, pg.redo, pg.dirty, pg.suggestions, pg.tleft, pg.tzoom = None, 1.5, None, [], [], False, [], 0., 1.
        pg.seek = mock.MagicMock()
        pg.seek.cget = lambda k: 16.
        pg.scale, pg.message, pg.res, pg.fps = Var(0.), Var(""), Var(""), Var("")
        pg.tc, pg.tc_now, pg.tc_total, pg.frame_info = (mock.MagicMock() for _ in range(4))
        pg._tl_store = (lambda: Store()) if store else (lambda: None)
        pg._grow_wait = True
        pg.snap_main = pg.snap_auto = True
        pg._snap_t = pg._hbar = pg._hover_cur = None            # Tk that bao AttributeError cho thuoc tinh chua co; ban gia tra MagicMock nen khoi tao san
        pg.on_hide = lambda: None
        pg.inspect = lambda: None
        pg.refresh = lambda inspect=True: pg.draw_timeline()
        pg.draw = lambda request=True: None
        pg._drag_soon = lambda: None
        pg.draw_media = pg._sync_zoom = lambda: None
        return pg

    def click(pg, r, flag):
        r_, f_, x0, y0, x1, y1 = [h for h in pg.tlheads if h[0] == r and h[1] == flag][0]
        pg.t_press(mock.Mock(x=(x0 + x1) / 2, y=(y0 + y1) / 2))

    def spans(pg, group="audio"):
        return [(o["start"], o["end"], o.get("in")) for o in pg.p[group]]

    class Headless(unittest.TestCase):
        def test_header_has_the_right_buttons_per_row(self):
            pg = make()
            pg.draw_timeline()
            self.assertEqual([(r, f) for r, f, *_ in pg.tlheads],
                             [(0, "hide"), (0, "lock"), (0, "mute"), (1, "hide"), (1, "lock"), (1, "mute"), (2, "hide"), (2, "lock"), (3, "hide"), (3, "lock"), (4, "lock"), (4, "mute")])
            xs = {f: round(x0, 1) for r, f, x0, *_ in pg.tlheads}
            self.assertEqual(len({round(x0, 1) for r, f, x0, *_ in pg.tlheads if f == "lock"}), 1)      # cot nut thang hang giua cac hang
            self.assertTrue(all(0 < x0 < edit_tab.TL_X for r, f, x0, *_ in pg.tlheads), xs)

        def test_click_icon_toggles_and_undo_restores(self):
            pg = make()
            pg.draw_timeline()
            click(pg, 3, "hide")
            self.assertEqual(pg.p["lanes"], {"3": {"hide": True}})
            self.assertIn("Chữ/SRT", pg.message.get())
            pg.do_undo()
            self.assertNotIn("lanes", pg.p)
            pg.do_redo()
            self.assertTrue(core.lane_flag(pg.p, 3, "hide"))
            self.assertAlmostEqual(pg.t, 1.5)                          # bam icon khong lam nhay vach phat

        def test_locked_row_blocks_select_delete_cut_and_move(self):
            pg = make()
            pg.draw_timeline()
            click(pg, 4, "lock")
            box = [b for b in pg.tboxes if b[0][0] == "audio"][0]
            pg.t_press(mock.Mock(x=(box[1] + box[3]) / 2, y=(box[2] + box[4]) / 2))
            self.assertIsNone(pg.sel)
            self.assertEqual(pg.drag[0], "scrub")                      # bam xuyen qua nhu cho trong
            pg.drag = None
            pg.sel = ("audio", 0)
            before = spans(pg)
            pg.remove()
            pg.t = 2.
            pg.cut_at_playhead("split")
            self.assertEqual(spans(pg), before)
            self.assertIn("khóa", pg.message.get())
            click(pg, 4, "lock")                                       # mo khoa
            pg.sel = ("audio", 0)
            pg.cut_at_playhead("split")
            self.assertEqual(len(pg.p["audio"]), 3)

        def test_locking_the_row_of_the_selected_item_clears_selection(self):
            pg = make()
            pg.draw_timeline()
            pg.sel = ("layers", 0)
            click(pg, 3, "lock")
            self.assertIsNone(pg.sel)

        def test_split_head_tail_on_audio_and_text(self):
            pg = make()
            pg.draw_timeline()
            pg.sel, pg.t = ("audio", 0), 2.
            pg.cut_at_playhead("split")
            self.assertEqual(spans(pg)[:2], [(0.5, 2., None), (2., 3, 1.5)])
            self.assertEqual(pg.sel, ("audio", 1))
            pg.t = 2.5
            pg.cut_at_playhead("head")
            self.assertEqual(spans(pg)[1], (2.5, 3, 2.0))               # tiep tuc bo phan dau, tep nguon cong don
            pg.sel, pg.t = ("layers", 0), 2.5
            pg.cut_at_playhead("tail")
            self.assertEqual(pg.p["layers"][0]["end"], 2.5)
            pg.t = 9.
            pg.cut_at_playhead("tail")                                  # ngoai lop: khong doi
            self.assertEqual(pg.p["layers"][0]["end"], 2.5)
            self.assertIn("vạch phát", pg.message.get())

        def test_undo_redo_round_trip_and_new_edit_clears_redo(self):
            pg = make()
            pg.draw_timeline()
            pg.sel, pg.t = ("audio", 0), 2.
            pg.cut_at_playhead("split")
            pg.do_undo()
            self.assertEqual(len(pg.p["audio"]), 2)
            self.assertEqual(len(pg.redo), 1)
            pg.do_redo()
            self.assertEqual(len(pg.p["audio"]), 3)
            pg.do_undo()
            pg.sel = ("layers", 0)
            pg.remove()                                                 # sua moi -> het lam lai
            self.assertEqual(pg.redo, [])
            pg.do_redo()
            self.assertIn("Không còn", pg.message.get())

        def test_ctrl_z_and_shift_variant_and_delete_key(self):
            pg = make()
            pg.draw_timeline()
            pg.sel = ("layers", 1)
            self.assertEqual(pg.delete_key(), "break")
            self.assertEqual(len(pg.p["layers"]), 3)
            self.assertEqual(pg.ctrl_z(mock.Mock(state=0x4)), "break")           # Ctrl+Z
            self.assertEqual(len(pg.p["layers"]), 4)
            pg.ctrl_z(mock.Mock(state=0x4 | 0x1))                                # Ctrl+Shift+Z
            self.assertEqual(len(pg.p["layers"]), 3)
            pg.ctrl_z(mock.Mock(state=0x4 | 0x2))                                # Ctrl+Z khi bat Caps Lock van la hoan tac
            self.assertEqual(len(pg.p["layers"]), 4)

        def test_delete_without_selection_says_so(self):
            pg = make()
            pg.remove()
            self.assertIn("Chọn", pg.message.get())
            self.assertEqual(pg.undo, [])

        def test_timeline_draws_every_state_without_error(self):
            for store in (False, True):
                for flags in ((), ((0, "hide"),), ((4, "mute"), (1, "hide"), (3, "lock")), ((0, "lock"), (0, "mute"), (1, "mute"), (2, "hide"), (2, "lock"))):
                    pg = make(store)
                    for r, f in flags:
                        pg.toggle_lane(r, f)
                    pg.sel = ("audio", 0)
                    pg.draw_timeline()
                    self.assertGreater(len(pg.timeline.calls), 100)

        def test_hidden_row_dims_and_locked_row_gets_stripes(self):
            pg = make()
            pg.draw_timeline()
            plain = len(pg.timeline.calls)
            pg.toggle_lane(3, "lock")
            pg.draw_timeline()
            self.assertGreater(len(pg.timeline.calls), plain + 20)       # soc cheo ke chong hang khoa

        def test_many_voice_layers_still_draw_with_flags(self):
            pg = make(True)
            pg.p["audio"] = [dict(kind="audio", path="/x/%d.wav" % i, start=i * .5, end=i * .5 + .4, raw=.4, gain=1, speed=1, cue=i, label="c%d" % i) for i in range(2000)]
            pg.p["lanes"] = {"4": {"mute": True, "lock": True}}
            pg.draw_timeline()
            self.assertGreater(len(pg.timeline.calls), 100)

        def test_preview_skips_hidden_rows(self):
            pg = make(True)
            pg.draw = edit_tab.Page.draw.__get__(pg)
            pg.frame_request = lambda w, h: None
            pg.frame = Image.new("RGB", (320, 180), (200, 200, 200))
            pg.caption_photos = []
            pg.t = 2.5
            pg.draw(False)
            self.assertEqual(sorted(j for j, _ in pg.boxes), [0, 1, 2, 3])
            pg.toggle_lane(3, "hide")
            pg.draw(False)
            self.assertEqual(sorted(j for j, _ in pg.boxes), [1, 2, 3])
            pg.toggle_lane(1, "hide")
            pg.toggle_lane(2, "hide")
            pg.draw(False)
            self.assertEqual(pg.boxes, [])

        def test_preview_press_ignores_locked_layer(self):
            pg = make(True)
            pg.draw = edit_tab.Page.draw.__get__(pg)
            pg.frame_request = lambda w, h: None
            pg.frame = Image.new("RGB", (320, 180), (200, 200, 200))
            pg.caption_photos = []
            pg.t = 2.5
            pg.draw(False)
            j, (x, y, x2, y2) = [b for b in pg.boxes if b[0] == 1][0]
            pg.toggle_lane(1, "lock")
            pg.preview.focus_set = lambda: None
            pg.p_press(mock.Mock(x=(x + x2) / 2, y=(y + y2) / 2))
            self.assertNotEqual(pg.sel, ("layers", 1))

        def single(self, layer):
            pg = make(True)
            pg.p["layers"] = [layer]
            pg.draw = edit_tab.Page.draw.__get__(pg)
            pg.frame_request = lambda w, h: None
            pg.frame = Image.new("RGB", (320, 180), (200, 200, 200))
            pg.caption_photos = []
            pg.preview.focus_set = lambda: None
            pg.t = 2.
            pg.draw(False)
            return pg

        def drag(self, pg, dx, dy):
            j, (x, y, x2, y2) = pg.boxes[0]
            cx, cy = (x + x2) / 2, (y + y2) / 2
            pg.p_press(mock.Mock(x=cx, y=cy))
            self.assertEqual(pg.sel, ("layers", 0))
            pg.p_motion(mock.Mock(x=cx + dx, y=cy + dy))
            pg.release(mock.Mock())
            return pg.p["layers"][0]

        def test_text_drags_out_of_frame_but_keeps_a_visible_part(self):
            txt = dict(kind="text", text="Việt Nam Văn Minh", start=0, end=5, x=.5, y=.5, size=.08, font="Be Vietnam Pro")
            pg = self.single(txt)
            _, _, fw, fh = pg.geom()
            ew, eh = 50 / fw, 20 / fh                                    # hop chu gia (10,10,60,30) cua Tk gia
            o = self.drag(pg, 99999, 99999)
            self.assertAlmostEqual(o["x"], 1 + .3 * ew, places=4)
            self.assertAlmostEqual(o["y"], 1 + .3 * eh, places=4)
            self.assertGreater(o["x"], 1.0)                                # that su ra ngoai mep (truoc day dung o 1.0)
            pg = self.single(dict(txt))
            o = self.drag(pg, -99999, -99999)
            self.assertAlmostEqual(o["x"], -.3 * ew, places=4)
            self.assertAlmostEqual(o["y"], -.3 * eh, places=4)
            self.assertLess(o["x"], 0)

        def test_dragging_follows_cursor_exactly_inside_the_range(self):
            pg = self.single(dict(kind="text", text="abc", start=0, end=5, x=.5, y=.5, size=.08, font="Be Vietnam Pro"))
            _, _, fw, fh = pg.geom()
            o = self.drag(pg, fw * .25, -fh * .1)
            self.assertAlmostEqual(o["x"], .75, places=3)
            self.assertAlmostEqual(o["y"], .4, places=3)

        def test_image_and_sticker_reach_and_pass_the_frame_edge(self):
            for kind_extra in (dict(), dict(anim_in="Bật nảy")):                      # anh / logo va nhan dan co hieu ung
                img = dict(kind="image", path="/x/logo.png", start=0, end=5, x=.5, y=.5, w=.2, h=.12, **kind_extra)
                pg = self.single(img)
                o = self.drag(pg, 99999, 99999)
                self.assertAlmostEqual(o["x"], 1 + .3 * .2, delta=.003)       # bien do do tren khung xem (lam tron chan pixel)
                self.assertAlmostEqual(o["y"], 1 + .3 * .12, delta=.003)
                x, y, ww, hh = core.rect(o, 1920, 1080, False)
                self.assertEqual(x + ww * .2 - 1920 <= 2, True)                   # con >= 20 % trong khung
                pg = self.single(dict(img))
                o = self.drag(pg, -99999, -99999)
                x, y, ww, hh = core.rect(o, 1920, 1080, False)
                self.assertLessEqual(x, 0)                                         # mep trai cua hop da ra toi mep khung / ngoai
                self.assertGreaterEqual(x + ww, ww * .2 - 3)

        def test_blur_stays_inside_the_frame(self):
            pg = self.single(dict(kind="blur", start=0, end=5, x=.5, y=.5, w=.5, h=.2, strength=16))
            o = self.drag(pg, 99999, 99999)
            self.assertAlmostEqual(o["x"], .75, delta=.003)
            self.assertAlmostEqual(o["y"], .9, delta=.003)
            x, y, ww, hh = core.rect(o, 1920, 1080)
            self.assertLessEqual(1920 - (x + ww), 8)                                 # sat mep phai / duoi nhung khong ra ngoai
            self.assertLessEqual(1080 - (y + hh), 8)
            self.assertGreaterEqual(1920, x + ww)

        def test_text_outside_the_frame_is_masked_in_preview(self):
            pg = self.single(dict(kind="text", text="abc", start=0, end=5, x=1.02, y=.5, size=.08, font="Be Vietnam Pro"))
            names = [(n, a, k) for n, a, k in pg.preview.calls if n == "create_rectangle" and k.get("fill") == edit_tab.INPUT]
            self.assertGreaterEqual(len(names), 4)                                 # 4 tam che quanh khung cat phan chu thua ra ngoai

        def zoomed(self):
            pg = make(True)
            pg.seek.cget = lambda k: 120.
            pg.tzoom, pg.tleft, pg.t = 4., 10., 20.
            pg.draw_timeline()
            return pg

        def test_scrollbar_appears_only_when_zoomed_in_and_drag_pans(self):
            pg = make()
            pg.draw_timeline()
            self.assertIsNone(pg._hbar)                                  # thay het ban dung: khong co thanh cuon
            pg = self.zoomed()
            self.assertIsNotNone(pg._hbar)
            x0, y0, x1, y1, tx0, tx1 = pg._hbar
            self.assertEqual(y1, 240)
            self.assertGreater(y1 - y0, 6)                               # dai co do cao de bam
            self.assertLessEqual(pg.timeline.n, pg.timeline.n)
            left0 = pg.tleft
            pg.t_press(mock.Mock(x=(tx0 + tx1) / 2, y=(y0 + y1) / 2 + 2))     # bam vao con truot roi keo sang phai 100 px
            self.assertEqual(pg.drag[0], "hbar")
            pg.t_motion(mock.Mock(x=(tx0 + tx1) / 2 + 100, y=y0 + 4))
            pg.draw_timeline()
            self.assertGreater(pg.tleft, left0)
            pg.t_motion(mock.Mock(x=(tx0 + tx1) / 2 - 9999, y=y0 + 4))
            pg.draw_timeline()
            self.assertEqual(pg.tleft, 0.0)                              # keo lo ra ngoai: dung o dau
            pg.release(mock.Mock())
            self.assertIsNone(pg.drag)

        def test_click_on_scrollbar_track_centres_thumb_there(self):
            pg = self.zoomed()
            x0, y0, x1, y1, tx0, tx1 = pg._hbar
            pg.t_press(mock.Mock(x=x1 - 3, y=(y0 + y1) / 2 + 2))         # bam o tan cung ben phai cua dai
            pg.draw_timeline()
            self.assertAlmostEqual(pg.tleft, 120. - 30., delta=.01)       # toi cuoi ban dung (tong 120 s, cua so 30 s)
            self.assertEqual(pg.drag[0], "hbar")

        def test_playhead_line_runs_from_the_very_top_to_the_very_bottom(self):
            pg = make()
            pg.draw_timeline()
            vert = [(a[1], a[3]) for n, a, k in pg.timeline.calls if n == "create_line" and a[0] == a[2] and k.get("width") == 2 and k.get("fill") == edit_tab.T.ACCENT_H]
            self.assertEqual(vert, [(0, 240)])
            pg = self.zoomed()
            vert = [(a[1], a[3]) for n, a, k in pg.timeline.calls if n == "create_line" and a[0] == a[2] and k.get("width") == 2 and k.get("fill") == edit_tab.T.ACCENT_H]
            self.assertEqual(vert, [(0, 240)])                           # cung chay xuyen qua dai thanh cuon

        def test_lanes_leave_room_for_the_scrollbar(self):
            pg = self.zoomed()
            bottom = pg._hbar[1]
            self.assertLessEqual(bottom + 12, 240)
            self.assertEqual(bottom, 240 - 12 - 1)                       # cac hang dung ngay tren dai thanh cuon


if __name__ == "__main__":
    unittest.main()
