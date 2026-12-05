"""Chay thu logic Edit (bam icon dau hang, khoa chan sua, tach / cat / xoa, hoan tac / lam lai, ve timeline + khung xem co hang bi an) khong can man hinh:
Tk duoc thay bang ban gia (fake_tk) va canvas ghi lai cac lenh ve. Chay trong tien trinh con de khong lam hong tkinter that cua cac test khac."""
import copy, os, subprocess, sys, unittest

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
        r = subprocess.run([sys.executable, "-m", "unittest", "test_edit_lanes_ui.Headless", "test_edit_lanes_ui.KeysAndZoom", "test_edit_lanes_ui.TimelineTailAndWheel", "test_edit_lanes_ui.PreviewFrames", "test_edit_lanes_ui.PreviewGuidesAndLink", "test_edit_lanes_ui.ImeSwitch", "test_edit_lanes_ui.ArrowsAndStart", "test_edit_lanes_ui.ClearAndImport", "-v"], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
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
        pg._snap_t = pg._hbar = pg._hover_cur = pg._guides = pg._link = None            # Tk that bao AttributeError cho thuoc tinh chua co; ban gia tra MagicMock nen khoi tao san
        pg.snap_link, pg.tvy, pg._max_vy, pg.drag_recorded = True, 0, 0, False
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
            total = TLm.window_total(120.)                                # ban dung 120 s + cho trong phia sau
            self.assertAlmostEqual(pg.tleft, total - total / 4., delta=.01)       # toi cuoi thuoc (cua so = 1/4 tong)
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

    class W:
        """Widget gia cho focus_get(): chi du cac ham ma _global_key hoi."""
        def __init__(self, cls="Canvas", viewable=True, state="normal", top="root"):
            self.cls, self.viewable, self.state, self.top = cls, viewable, state, top

        def winfo_class(self):
            return self.cls

        def winfo_viewable(self):
            return self.viewable

        def cget(self, k):
            return self.state

        def winfo_toplevel(self):
            return self.top

    def key(keysym="z", char=None, state=0):
        return mock.Mock(keysym=keysym, char=keysym if char is None else char, state=state)

    class KeysAndZoom(unittest.TestCase):
        def page(self, focus=None):
            pg = make()
            pg.seek.cget = lambda k: 120.
            pg.winfo_viewable = lambda: True
            pg.winfo_toplevel = lambda: "root"
            pg.focus_get = lambda: focus
            return pg

        def test_z_zooms_in_and_x_zooms_out_with_any_focus_widget(self):
            for focus in (None, W("Canvas"), W("Button"), W("Tk"), W("TScale")):
                pg = self.page(focus)
                self.assertEqual(pg._global_key(key("z")), "break")
                self.assertAlmostEqual(pg.tzoom, edit_tab.ZOOM_STEP)
                self.assertEqual(pg._global_key(key("x")), "break")
                self.assertAlmostEqual(pg.tzoom, 1.0)
            pg = self.page(W())
            pg._global_key(key("Z", state=2))                           # Caps Lock
            self.assertGreater(pg.tzoom, 1.4)
            pg._global_key(key("equal", "=", state=4))                   # Ctrl + =
            self.assertGreater(pg.tzoom, 2.0)
            pg._global_key(key("minus", "-", state=4))
            pg._global_key(key("minus", "-"))
            self.assertAlmostEqual(pg.tzoom, 1.0, places=3)                # 1,5 x 1,5 / 1,5 / 1,5 = 1

        def test_keys_still_work_when_the_ime_changes_the_keysym(self):
            pg = self.page(W())
            pg._global_key(key("Unidentified", "z"))
            self.assertAlmostEqual(pg.tzoom, edit_tab.ZOOM_STEP)

        def test_typing_in_a_visible_field_is_left_alone(self):
            for cls in ("Entry", "TEntry", "Text", "Spinbox"):
                pg = self.page(W(cls))
                self.assertIsNone(pg._global_key(key("z")))
                self.assertEqual(pg.tzoom, 1.0)
            pg = self.page(W("TCombobox", state="normal"))
            self.assertIsNone(pg._global_key(key("x")))                  # o chon co the go chu
            self.assertEqual(pg.tzoom, 1.0)

        def test_stale_focus_in_a_hidden_or_readonly_field_does_not_block(self):
            # Tieu diem con nam o o nhap cua trang khac da bi an (vd. o chu cua Long tieng): truoc day Z / X chet vi vay
            pg = self.page(W("Entry", viewable=False))
            self.assertEqual(pg._global_key(key("z")), "break")
            self.assertAlmostEqual(pg.tzoom, edit_tab.ZOOM_STEP)
            pg = self.page(W("TCombobox", state="readonly"))             # o chon san (Do phan giai / FPS): khong go chu
            self.assertEqual(pg._global_key(key("z")), "break")
            self.assertAlmostEqual(pg.tzoom, edit_tab.ZOOM_STEP)

        def test_other_dialog_and_ctrl_combos_are_ignored(self):
            pg = self.page(W("Canvas", top="dialog"))
            self.assertIsNone(pg._global_key(key("z")))
            self.assertEqual(pg.tzoom, 1.0)
            pg = self.page(W())
            pg._global_key(key("z", "\x1a", state=4))                    # Ctrl+Z = hoan tac, khong phong
            pg._global_key(key("x", "\x18", state=4))
            self.assertEqual(pg.tzoom, 1.0)
            pg.winfo_viewable = lambda: False                            # trang Edit dang an
            self.assertIsNone(pg._global_key(key("z")))
            self.assertEqual(pg.tzoom, 1.0)

        def test_popdown_keyerror_is_survived(self):
            pg = self.page()
            def boom():
                raise KeyError("popdown")
            pg.focus_get = boom
            self.assertIsNone(pg._global_key(key("z")))

        def test_n_p_and_tilde_toggle_switches(self):
            pg = self.page(W())
            pg.snap_btns = {}
            pg._paint_snap = lambda: None
            pg._global_key(key("n"));pg._global_key(key("p"))
            self.assertFalse(pg.snap_auto)
            self.assertFalse(pg.snap_main)
            self.assertTrue(pg.snap_link)
            pg._global_key(key("grave", "`"))
            self.assertFalse(pg.snap_link)
            self.assertIn("TẮT", pg.message.get())
            pg._global_key(key("asciitilde", "~", state=1))
            self.assertTrue(pg.snap_link)
            self.assertIn("BẬT", pg.message.get())

        def test_keys_are_bound_on_the_canvases_too_and_page_takes_focus_when_shown(self):
            from pathlib import Path
            src = (Path(edit_tab.__file__)).read_text(encoding="utf8")
            self.assertIn('self.bind_all("<KeyPress>",self._global_key,add="+")', src)
            self.assertIn('canvas.bind("<KeyPress>",self._global_key)', src)
            pg = self.page(W("Entry", viewable=False))
            calls = []
            pg.timeline.focus_set = lambda: calls.append(1)
            pg._take_focus()
            self.assertEqual(calls, [1])                                  # tieu diem o o nhap da an -> keo ve timeline

    class TimelineTailAndWheel(unittest.TestCase):
        def test_free_space_after_the_end_with_border_line(self):
            pg = make()
            pg.seek.cget = lambda k: 16.
            pg.draw_timeline()
            total, span = pg._t_window()
            self.assertAlmostEqual(total, TLm.window_total(16.))
            self.assertAlmostEqual(span, total)                            # thu het co van thay ca cho trong
            xe = edit_tab.TL_X + 16. * pg.tscale
            edge = edit_tab.TL_X + 1000 - edit_tab.TL_X - 10
            self.assertLess(xe, edge - 40)                                 # diem cuoi khong con sat mep phai
            lines = [a for n, a, k in pg.timeline.calls if n == "create_line" and k.get("dash") == (4, 3) and abs(a[0] - xe) < .01 and a[0] == a[2]]
            self.assertEqual(len(lines), 1)                                # vach ranh gioi diem cuoi ban dung
            veil = [a for n, a, k in pg.timeline.calls if n == "create_rectangle" and abs(a[0] - xe) < .01 and a[2] == 1000]
            self.assertEqual(len(veil), 5)                                 # moi hang toi hon di sau diem cuoi
            pg.tc_total.configure.assert_called_with(text="/ " + pg._tcfmt(16.))          # tong thoi gian van la do dai that, khong cong cho trong

        def test_zoom_and_scrollbar_reach_the_empty_space(self):
            pg = make()
            pg.seek.cget = lambda k: 120.
            pg.tzoom, pg.tleft = 4., 0.
            pg.draw_timeline()
            self.assertIsNotNone(pg._hbar)
            pg.pan_timeline(5.)
            total, span = pg._t_window()
            self.assertAlmostEqual(pg.tleft, total - span)
            self.assertGreater(pg.tleft + span, 120.)                      # cuon toi cuoi la thay khoang trong sau diem cuoi

        def test_wheel_scrolls_rows_when_they_do_not_fit_and_ruler_stays_on_top(self):
            pg = make()
            pg.timeline = Canvas(1000, 100)                                # thap hon tong cac hang -> co hang bi khuat
            pg.draw_timeline()
            self.assertGreater(pg._max_vy, 0)
            y_before = [h[3] for h in pg.tlheads]
            self.assertEqual(pg.scroll_tracks(1), "break")
            self.assertEqual(pg.tvy, edit_tab.TRACK_STEP)
            self.assertEqual([h[3] for h in pg.tlheads], [y - edit_tab.TRACK_STEP for y in y_before])
            rulers = [a for n, a, k in pg.timeline.calls if n == "create_rectangle" and a[:2] == (0, 0) and a[3] == TLm.RULER]
            self.assertEqual(len(rulers), 2)                               # thuoc ve lai de len tren cung
            for _ in range(10):
                pg.scroll_tracks(1)
            self.assertEqual(pg.tvy, pg._max_vy)                           # dung o hang cuoi
            pg.scroll_tracks(-1)
            self.assertEqual(pg.tvy, pg._max_vy - edit_tab.TRACK_STEP)
            for _ in range(10):
                pg.scroll_tracks(-1)
            self.assertEqual(pg.tvy, 0)

        def test_wheel_does_nothing_when_all_rows_fit_and_never_pans_sideways(self):
            pg = make()
            pg.seek.cget = lambda k: 120.
            pg.tzoom, pg.tleft = 4., 10.
            pg.draw_timeline()
            self.assertEqual(pg._max_vy, 0)
            self.assertEqual(pg.scroll_tracks(1), "break")
            self.assertEqual((pg.tvy, pg.tleft), (0, 10.))                 # lan chuot khong troi ngang nhu keo thanh duoi

        def test_click_on_ruler_scrubs_even_when_a_scrolled_bar_sits_under_it(self):
            pg = make()
            pg.timeline = Canvas(1000, 100)
            pg.draw_timeline()
            pg.scroll_tracks(1)
            pg.draw_timeline()
            x = 300
            pg.t_press(mock.Mock(x=x, y=5))
            self.assertEqual(pg.drag[0], "scrub")

    class PreviewFrames(unittest.TestCase):
        def page(self):
            import queue
            pg = make()
            pg.p["clips"] = [dict(path="/x/a.mp4", **{"in": 0., "out": 10.}, max=30., audio=True)]
            pg.frame, pg.frame_key, pg.busy_frame, pg.q = None, None, False, queue.Queue()
            pg.play_start = None
            pg._tlstore = None
            pg.ff = lambda: "ffmpeg"
            return pg

        def test_busy_decoder_does_not_start_another_but_shows_a_placeholder(self):
            pg = self.page()
            started = []
            ph = Image.new("RGB", (10, 6), (9, 9, 9))
            pg._tlstore = mock.Mock(peek=lambda path, pos: ph)
            pg.busy_frame = True
            pg.t = 3.
            with mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: started.append(1))):
                pg.frame_request(640, 360)
            self.assertEqual(started, [])
            self.assertIs(pg.frame, ph)                                    # khong dung nguyen hinh cu trong khi cho

        def test_cached_frame_is_shown_immediately(self):
            pg = self.page()
            hit = Image.new("RGB", (4, 4), (1, 2, 3))
            pg._fcache = {("/x/a.mp4", 3.0, 640, 360): hit}
            started = []
            pg.t = 3.04
            with mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: started.append(1))):
                pg.frame_request(640, 360)
            self.assertEqual(started, [])
            self.assertIs(pg.frame, hit)
            self.assertEqual(pg.frame_key, ("/x/a.mp4", 3.0, 640, 360))

        def test_new_frame_arrival_requests_the_latest_position_and_is_cached(self):
            pg = self.page()
            old = ("/x/a.mp4", 3.0, 640, 360)
            img = Image.new("RGB", (4, 4), (5, 5, 5))
            pg.busy_frame = True
            pg.q.put(("frame", (old, img, None)))
            pg.t = 7.                                                      # trong luc giai ma, vach phat da chuyen cho khac
            pg.draw = mock.Mock()
            pg.clock()
            self.assertFalse(pg.busy_frame)
            self.assertIs(pg._fcache[old], img)
            pg.draw.assert_called_once_with()                              # draw() co yeu cau khung -> lay khung cua cho moi

        def test_failed_frame_is_not_retried_forever(self):
            pg = self.page()
            key = ("/x/a.mp4", 3.0, 640, 360)
            pg.busy_frame = True
            pg.q.put(("frame", (key, None, "")))
            pg.draw = mock.Mock()
            pg.clock()
            self.assertEqual(pg.frame_key, key)                            # danh dau da thu -> khong lap vo han khi loi khong co thong bao
            started = []
            pg.t = 3.
            with mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: started.append(1))):
                pg.frame_request(640, 360)
            self.assertEqual(started, [])

    class PreviewGuidesAndLink(unittest.TestCase):
        def subs(self, link=True, extra=()):
            pg = make(True)
            mk = lambda i, **k: dict(kind="text", text="c%d" % i, start=0, end=5, x=.5, y=.8, size=.05, font="Be Vietnam Pro", **k)
            manual = dict(mk(9), x=.3, y=.2)                                # chu them tay (khong co sub / cue), nam truoc: dong phu de cuoi cung nam tren cung
            pg.p["layers"] = [manual, mk(0, sub=True), mk(1, sub=True), mk(2, cue=2), *extra]
            pg.snap_link = link
            pg.draw = edit_tab.Page.draw.__get__(pg)
            pg.frame_request = lambda w, h: None
            pg.frame = Image.new("RGB", (320, 180), (200, 200, 200))
            pg.caption_photos = []
            pg.preview.focus_set = lambda: None
            pg.t = 2.
            pg.draw(False)
            return pg

        def press_motion(self, pg, dx, dy, corner=False):
            j, (x, y, x2, y2) = pg.boxes[-1]
            cx, cy = (x2, y2) if corner else ((x + x2) / 2, (y + y2) / 2)
            pg.p_press(mock.Mock(x=cx, y=cy))
            pg.p_motion(mock.Mock(x=cx + dx, y=cy + dy))
            return j

        def test_link_on_moves_every_subtitle_line_together(self):
            pg = self.subs(True)
            _, _, fw, fh = pg.geom()
            j = self.press_motion(pg, fw * .1, -fh * .05)
            self.assertEqual(j, 3)
            L = pg.p["layers"]
            for o in L[1:]:
                self.assertAlmostEqual(o["x"], .6, places=3)
                self.assertAlmostEqual(o["y"], .75, places=3)
            self.assertEqual((L[0]["x"], L[0]["y"]), (.3, .2))              # chu them tay giu nguyen
            self.assertIn("Liên kết BẬT", pg.message.get())
            self.assertIn("3", pg.message.get())
            pg.release(mock.Mock())
            self.assertIsNone(pg._link)

        def test_link_off_moves_only_the_dragged_line(self):
            pg = self.subs(False)
            _, _, fw, fh = pg.geom()
            self.press_motion(pg, fw * .1, 0)
            L = pg.p["layers"]
            self.assertAlmostEqual(L[3]["x"], .6, places=3)
            self.assertEqual([o["x"] for o in L[:3]], [.3, .5, .5])
            self.assertNotIn("Liên kết BẬT", pg.message.get())

        def test_link_resize_shares_the_font_size_and_manual_text_keeps_its_own(self):
            pg = self.subs(True)
            _, _, fw, fh = pg.geom()
            self.press_motion(pg, 0, fh * .03, corner=True)
            L = pg.p["layers"]
            self.assertGreater(L[3]["size"], .05)
            self.assertEqual(L[1]["size"], L[3]["size"])
            self.assertEqual(L[2]["size"], L[3]["size"])
            self.assertEqual(L[0]["size"], .05)

        def test_link_drag_is_one_undo_step(self):
            pg = self.subs(True)
            _, _, fw, fh = pg.geom()
            before = copy.deepcopy(pg.p)
            self.press_motion(pg, fw * .1, 0)
            self.press_motion_again = None
            pg.release(mock.Mock())
            pg.do_undo()
            self.assertEqual(pg.p["layers"], before["layers"])

        def test_centre_snap_and_guide_lines(self):
            pg = self.subs(False)
            _, _, fw, fh = pg.geom()
            L = pg.p["layers"]
            j, (x, y, x2, y2) = pg.boxes[-1]
            cx, cy = (x + x2) / 2, (y + y2) / 2
            pg.p_press(mock.Mock(x=cx, y=cy))
            pg.p_motion(mock.Mock(x=cx + 4, y=cy))                         # lech 4 px quanh giua ngang
            self.assertEqual(L[3]["x"], .5)
            self.assertEqual(pg._guides, (True, False))
            gx, gy, w, h = pg.geom()
            guides = [a for n, a, k in pg.preview.calls if n == "create_line" and k.get("fill") == edit_tab.T.GUIDE]
            self.assertEqual(len(guides), 1)
            self.assertEqual((guides[0][0], guides[0][2]), (gx + w / 2, gx + w / 2))          # vach dung chinh giua khung
            pg.p_motion(mock.Mock(x=cx + 60, y=cy))                         # keo xa ra: het hut, het vach
            self.assertNotEqual(L[3]["x"], .5)
            self.assertEqual(pg._guides, (False, False))
            self.assertFalse([1 for n, a, k in pg.preview.calls if n == "create_line" and k.get("fill") == edit_tab.T.GUIDE])
            pg.p_motion(mock.Mock(x=cx + 3, y=cy + 2))
            pg.release(mock.Mock())
            self.assertIsNone(pg._guides)
            pg.draw(False)
            self.assertFalse([1 for n, a, k in pg.preview.calls if n == "create_line" and k.get("fill") == edit_tab.T.GUIDE])

        def test_centre_snap_vertical_too(self):
            pg = self.subs(False, extra=())
            pg.p["layers"][3]["y"] = .5
            pg.draw(False)
            _, _, fw, fh = pg.geom()
            j, (x, y, x2, y2) = pg.boxes[-1]
            cx, cy = (x + x2) / 2, (y + y2) / 2
            pg.p_press(mock.Mock(x=cx, y=cy))
            pg.p_motion(mock.Mock(x=cx + fw * .2, y=cy + 3))
            self.assertEqual(pg.p["layers"][3]["y"], .5)
            self.assertEqual(pg._guides, (False, True))

        def test_selected_sub_outside_its_time_is_not_drawn_over_the_running_one(self):
            pg = self.subs(False)
            pg.p["layers"].append(dict(kind="text", text="xa", start=50, end=52, x=.5, y=.8, size=.05, font="Be Vietnam Pro", sub=True))
            pg.sel = ("layers", 4)
            pg.t = 2.
            pg.draw(False)
            self.assertNotIn(4, [j for j, _ in pg.boxes])
            pg.t = 51.
            pg.draw(False)
            self.assertIn(4, [j for j, _ in pg.boxes])
            img = dict(kind="image", path="/x/none.png", start=60, end=70, x=.5, y=.5, w=.2, h=.2)
            pg.p["layers"].append(img)
            pg.sel = ("layers", 5)
            pg.t = 2.
            pg.draw(False)
            self.assertIn(5, [j for j, _ in pg.boxes])                      # anh / logo dang chon van hien de chinh khi vach phat o ngoai


    class ImeSwitch(unittest.TestCase):
        """Windows: bo go Telex nuot Z / X -> tat bo go khi tieu diem o timeline / khung xem, bat khi go chu vao o nhap."""
        def page(self, focus, viewable=True):
            pg = make()
            pg.winfo_viewable = lambda: viewable
            pg.winfo_toplevel = lambda: "root"
            pg.focus_get = lambda: focus
            return pg

        def sync(self, pg, aware=True):
            calls = []
            with mock.patch.object(edit_tab, "IME_AWARE", aware), mock.patch.object(edit_tab, "ime_enable", lambda w, on: calls.append(on) or True):
                pg._ime_sync()
            return calls

        def test_off_on_canvas_and_buttons_on_in_entries(self):
            for cls in ("Canvas", "Button", "TScale", "Frame"):
                self.assertEqual(self.sync(self.page(W(cls))), [False], cls)
            for cls in ("Entry", "TEntry", "Text", "Spinbox"):
                self.assertEqual(self.sync(self.page(W(cls))), [True], cls)
            self.assertEqual(self.sync(self.page(W("TCombobox", state="normal"))), [True])
            self.assertEqual(self.sync(self.page(W("TCombobox", state="readonly"))), [False])      # o chon san khong go chu

        def test_stale_hidden_entry_counts_as_not_typing(self):
            self.assertEqual(self.sync(self.page(W("Entry", viewable=False))), [False])

        def test_only_calls_the_system_when_the_state_changes(self):
            pg = self.page(W("Canvas"))
            self.assertEqual(self.sync(pg), [False])
            self.assertEqual(self.sync(pg), [])
            pg.focus_get = lambda: W("Entry")
            self.assertEqual(self.sync(pg), [True])
            self.assertEqual(self.sync(pg), [])
            pg.focus_get = lambda: W("Canvas")
            self.assertEqual(self.sync(pg), [False])

        def test_other_dialog_and_no_focus_are_left_alone(self):
            self.assertEqual(self.sync(self.page(W("Entry", top="dialog"))), [])
            self.assertEqual(self.sync(self.page(None)), [])

        def test_leaving_the_edit_page_gives_the_ime_back(self):
            pg = self.page(W("Canvas"))
            self.assertEqual(self.sync(pg), [False])
            pg.winfo_viewable = lambda: False                           # chuyen sang trang khac
            self.assertEqual(self.sync(pg), [True])

        def test_not_windows_does_nothing(self):
            self.assertEqual(self.sync(self.page(W("Canvas")), aware=False), [])
            if os.name != "nt":
                self.assertFalse(edit_tab.ime_enable(self.page(W()), False))

        def test_tcl_errors_are_survived(self):
            pg = self.page(W())
            pg.focus_get = mock.Mock(side_effect=KeyError("popdown"))
            self.assertEqual(self.sync(pg), [])


    class ArrowsAndStart(unittest.TestCase):
        """← → dich vach phat tung khung (Shift: 1 giay), C ve dau ban dung."""
        def page(self, focus=None, t=1.5):
            pg = make()
            pg.t = t
            pg.seek.cget = lambda k: 120.
            pg.winfo_viewable = lambda: True
            pg.winfo_toplevel = lambda: "root"
            pg.focus_get = lambda: focus
            pg.play_start = pg.play_token = None
            return pg

        def test_left_right_move_one_frame_and_stay_on_the_frame_grid(self):
            for focus in (None, W("Canvas"), W("Button"), W("Tk")):
                pg = self.page(focus, 1.5)
                self.assertEqual(pg._global_key(key("Right", "", 0)), "break")
                self.assertAlmostEqual(pg.t, 1.5 + 1 / 30, places=6)
                pg._global_key(key("Left", "", 0))
                pg._global_key(key("Left", "", 0))
                self.assertAlmostEqual(pg.t, 1.5 - 1 / 30, places=6)
                self.assertEqual(pg.scale.get(), pg.t)
            pg = self.page(W(), 1.512)                                       # lech luoi -> roi dung len khung
            pg._global_key(key("Right", "", 0))
            self.assertAlmostEqual(pg.t * 30, round(pg.t * 30), places=6)

        def test_shift_moves_a_second_and_edges_clamp(self):
            pg = self.page(W(), 5.)
            pg._global_key(key("Right", "", 1))
            self.assertAlmostEqual(pg.t, 6.)
            pg._global_key(key("Left", "", 1))
            pg._global_key(key("Left", "", 1))
            self.assertAlmostEqual(pg.t, 4.)
            pg = self.page(W(), .01)
            pg._global_key(key("Left", "", 0))
            self.assertEqual(pg.t, 0.)
            pg = self.page(W(), 119.99)
            pg._global_key(key("Right", "", 1))
            self.assertEqual(pg.t, 120.)

        def test_holding_the_key_keeps_stepping(self):
            pg = self.page(W(), 0.)
            for _ in range(45):
                pg._global_key(key("Right", "", 0))
            self.assertAlmostEqual(pg.t, 1.5, places=6)

        def test_fields_sliders_and_modifiers_keep_their_own_arrows(self):
            for focus in (W("Entry"), W("Text"), W("TScale"), W("TCombobox", state="readonly"), W("Listbox"), W("TSpinbox")):
                pg = self.page(focus, 3.)
                self.assertIsNone(pg._global_key(key("Right", "", 0)), focus.cls)
                self.assertEqual(pg.t, 3.)
            pg = self.page(W(), 3.)
            self.assertIsNone(pg._global_key(key("Left", "", 4)))             # Ctrl + mui ten
            self.assertEqual(pg.t, 3.)

        def test_playing_stops_when_stepping(self):
            pg = self.page(W(), 3.)
            stopped = []
            pg.on_hide = lambda: stopped.append(1)
            pg.play_start = 10.
            pg._global_key(key("Right", "", 0))
            self.assertEqual(stopped, [1])

        def test_c_goes_back_to_the_start(self):
            pg = self.page(W(), 77.)
            pg.tleft = 60.
            self.assertEqual(pg._global_key(key("c")), "break")
            self.assertEqual(pg.t, 0.)
            self.assertEqual(pg.tleft, 0.)
            pg = self.page(W(), 5.)
            pg._global_key(key("C", "C", 2))                                 # Caps Lock
            self.assertEqual(pg.t, 0.)
            pg = self.page(W("Entry"), 5.)
            self.assertIsNone(pg._global_key(key("c")))                      # dang go chu
            self.assertEqual(pg.t, 5.)
            pg = self.page(W(), 5.)
            self.assertIsNone(pg._global_key(key("c", "\x03", 4)))           # Ctrl+C
            self.assertEqual(pg.t, 5.)

        def test_pure_key_actions(self):
            for ks, st, want in (("Left", 0, "step_left"), ("Right", 0, "step_right"), ("Left", 1, "step_left_big"), ("Right", 1, "step_right_big"), ("KP_Left", 0, "step_left"),
                                 ("Left", 4, None), ("c", 0, "to_start"), ("C", 0, "to_start"), ("c", 4, None)):
                self.assertEqual(TLm.key_action(ks, "", st, True), want, (ks, st))


    class ClearAndImport(unittest.TestCase):
        def page(self):
            pg = make()
            pg.rendering, pg.aligning, pg.scan_token = False, False, None
            pg.src_path = "/old/file.autoedit.json"
            pg.ff = lambda: "ffmpeg"
            pg._auto_zoom = lambda: None
            pg.winfo_viewable = lambda: True
            return pg

        def voiced(self):
            pg = self.page()
            pg.p["audio"] = [dict(kind="audio", path="/x/v1.wav", start=0., end=20., raw=20., gain=1, speed=1, role="voice", label="v1")]
            pg.p["layers"] = [dict(kind="text", text="cau 1", start=1, end=4, x=.5, y=.8, size=.05, font="Be Vietnam Pro", sub=True),
                              dict(kind="text", text="tay", start=2, end=3, x=.5, y=.5, size=.05, font="Be Vietnam Pro"),
                              dict(kind="image", path="/x/l.png", start=0, end=16, x=.8, y=.2, w=.2, h=.2)]
            return pg

        def clear(self, pg, yes=True):
            with mock.patch.object(edit_tab.messagebox, "askyesno", return_value=yes) as ask:
                pg.clear_project()
            return ask

        def test_clear_project_asks_then_empties_but_keeps_canvas_and_can_be_undone(self):
            pg = self.voiced()
            pg.p["size"] = list(core.SIZES)[1]
            pg.p["fps"] = 25
            before = copy.deepcopy(pg.p)
            ask = self.clear(pg, False)
            self.assertEqual(ask.call_count, 1)
            self.assertEqual(pg.p, before)                                     # Khong -> khong doi gi
            self.assertEqual(pg.undo, [])
            self.clear(pg, True)
            self.assertEqual((pg.p["clips"], pg.p["audio"], pg.p["layers"]), ([], [], []))
            self.assertEqual((pg.p["size"], pg.p["fps"]), (list(core.SIZES)[1], 25))
            self.assertIsNone(pg.src_path)
            self.assertFalse(pg.dirty)
            self.assertEqual(pg.t, 0.)
            pg.do_undo()                                                        # Ctrl+Z lay lai ca ban dung
            self.assertEqual(pg.p, before)
            self.assertTrue(pg.dirty)

        def test_clear_on_empty_or_busy_project_does_not_ask(self):
            pg = self.page()
            pg.p["clips"], pg.p["audio"], pg.p["layers"] = [], [], []
            ask = self.clear(pg)
            self.assertEqual(ask.call_count, 0)
            self.assertIn("trống", pg.message.get())
            pg = self.voiced()
            pg.rendering = True
            with mock.patch.object(edit_tab.messagebox, "showerror"), mock.patch.object(edit_tab.messagebox, "askyesno") as ask:
                pg.clear_project()
            self.assertEqual(ask.call_count, 0)
            self.assertTrue(pg.p["clips"])

        def cuts(self, pg, mode, **kw):
            new = [dict(path="/y/c1.mp4", **{"in": 0., "out": 10.}, max=30., audio=True), dict(path="/y/c2.mp4", **{"in": 5., "out": 15.}, max=30., audio=True)]
            import edit_align
            with mock.patch.object(edit_align, "cuts_to_clips", return_value=new), mock.patch.object(core, "probe", return_value=dict(audio=True, dur=20., size=None)):
                return pg.import_cuts([("a", 0, 10)], "/y/n.wav", [dict(text="moi", start=0., end=2.)], None, mode=mode, **kw)

        def test_cuts_append_moves_voice_and_subs_to_the_join(self):
            pg = self.voiced()                                                  # 2 clip = 16 giay
            self.assertTrue(self.cuts(pg, "append"))
            self.assertEqual(len(pg.p["clips"]), 4)
            nar = [a for a in pg.p["audio"] if a["path"] == "/y/n.wav"][0]
            self.assertEqual((nar["start"], nar["end"]), (16., 36.))            # truoc day: tu giay 0 chong len giong cu
            sub = [l for l in pg.p["layers"] if l.get("text") == "moi"][0]
            self.assertEqual((sub["start"], sub["end"]), (16., 18.))
            old = [a for a in pg.p["audio"] if a["path"] == "/x/v1.wav"][0]
            self.assertEqual((old["start"], old["end"]), (0., 20.))
            self.assertEqual(pg.p["source_gain"], 0.)

        def test_cuts_replace_starts_over_and_keeps_canvas(self):
            pg = self.voiced()
            pg.p["fps"] = 24
            self.assertTrue(self.cuts(pg, "replace"))
            self.assertEqual([c["path"] for c in pg.p["clips"]], ["/y/c1.mp4", "/y/c2.mp4"])
            self.assertEqual([a["path"] for a in pg.p["audio"]], ["/y/n.wav"])
            self.assertEqual(pg.p["audio"][0]["start"], 0.)
            self.assertEqual([l["text"] for l in pg.p["layers"]], ["moi"])
            self.assertEqual(pg.p["fps"], 24)
            pg.do_undo()                                                        # lo tay: Ctrl+Z lay lai ban cu
            self.assertEqual(len(pg.p["clips"]), 2)
            self.assertEqual(pg.p["clips"][0]["path"], "/x/a.mp4")

        def test_cuts_ask_only_when_there_is_already_video(self):
            pg = self.voiced()
            with mock.patch.object(pg, "_ask_import_mode", return_value=None, create=True) as ask:
                pg._ask_import_mode = ask
                self.assertFalse(self.cuts(pg, None))
            self.assertEqual(ask.call_count, 1)
            self.assertEqual(len(pg.p["clips"]), 2)                             # Huy -> khong doi gi
            self.assertEqual(pg.undo, [])
            pg = self.page()
            pg.p["clips"] = []
            pg._ask_import_mode = mock.Mock(return_value="append")
            self.assertTrue(self.cuts(pg, None))
            self.assertEqual(pg._ask_import_mode.call_count, 0)                 # ban dung chua co video: khong hoi

        def voice(self, pg, mode, cues=True):
            with mock.patch.object(core, "probe", return_value=dict(audio=True, dur=8., size=None)):
                return pg.import_tts("/y/t.wav", [dict(text="moi", start=0., end=3.)] if cues else None, None, mode=mode)

        def test_tts_second_import_asks_and_append_goes_after_the_old_voice(self):
            pg = self.voiced()
            pg._ask_import_mode = mock.Mock(return_value="append")
            self.assertTrue(self.voice(pg, None))
            self.assertEqual(pg._ask_import_mode.call_count, 1)
            new = [a for a in pg.p["audio"] if a["path"] == "/y/t.wav"][0]
            self.assertEqual((new["start"], new["end"]), (20., 28.))
            sub = [l for l in pg.p["layers"] if l.get("text") == "moi"][0]
            self.assertEqual((sub["start"], sub["end"]), (20., 23.))
            self.assertEqual(len(pg.p["clips"]), 2)

        def test_tts_replace_drops_old_voice_and_subs_but_keeps_video_and_other_layers(self):
            pg = self.voiced()
            self.assertTrue(self.voice(pg, "replace"))
            self.assertEqual([a["path"] for a in pg.p["audio"]], ["/y/t.wav"])
            self.assertEqual(pg.p["audio"][0]["start"], 0.)
            kinds = sorted((l["kind"], l.get("text")) for l in pg.p["layers"])
            self.assertEqual(kinds, [("image", None), ("text", "moi"), ("text", "tay")])       # chu them tay + anh van con
            self.assertEqual(len(pg.p["clips"]), 2)

        def test_tts_first_voice_into_a_video_only_project_does_not_ask(self):
            pg = self.page()
            pg.p["audio"] = [a for a in pg.p["audio"] if a.get("role") != "voice"]
            pg._ask_import_mode = mock.Mock(return_value=None)
            self.assertTrue(self.voice(pg, None))
            self.assertEqual(pg._ask_import_mode.call_count, 0)
            self.assertEqual(pg.p["audio"][-1]["start"], 0.)

        def test_tts_cancel_changes_nothing(self):
            pg = self.voiced()
            before = copy.deepcopy(pg.p)
            pg._ask_import_mode = mock.Mock(return_value=None)
            self.assertFalse(self.voice(pg, None))
            self.assertEqual(pg.p, before)
            self.assertEqual(pg.undo, [])

        def test_toolbar_and_menu_have_the_clear_button(self):
            with open(edit_tab.__file__, encoding="utf-8") as fh:
                src = fh.read()
            self.assertIn('"✕ Xóa bản dựng",self.clear_project', src)
            self.assertIn('("Bản dựng mới (xóa hết)…",self.clear_project)', src)


if __name__ == "__main__":
    unittest.main()
