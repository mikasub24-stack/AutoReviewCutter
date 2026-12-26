"""Chay thu logic Edit (bam icon dau hang, khoa chan sua, tach / cat / xoa, hoan tac / lam lai, ve timeline + khung xem co hang bi an) khong can man hinh:
Tk duoc thay bang ban gia (fake_tk) va canvas ghi lai cac lenh ve. Chay trong tien trinh con de khong lam hong tkinter that cua cac test khac."""
import copy, json, os, shutil, subprocess, sys, unittest
from pathlib import Path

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
        r = subprocess.run([sys.executable, "-m", "unittest", "test_edit_lanes_ui.Headless", "test_edit_lanes_ui.KeysAndZoom", "test_edit_lanes_ui.TimelineTailAndWheel", "test_edit_lanes_ui.PreviewFrames", "test_edit_lanes_ui.PreviewGuidesAndLink", "test_edit_lanes_ui.ImeSwitch", "test_edit_lanes_ui.ArrowsAndStart", "test_edit_lanes_ui.ClearAndImport", "test_edit_lanes_ui.AutosaveAndExit", "test_edit_lanes_ui.ProgressBar", "test_edit_lanes_ui.UiBits", "test_edit_lanes_ui.SmoothPlayback", "test_edit_lanes_ui.ExportBarShine", "test_edit_lanes_ui.ExportJobsChoice", "test_edit_lanes_ui.ExportLock", "test_edit_lanes_ui.ExportJobsShown", "test_edit_lanes_ui.ClipDrag", "-v"], cwd=HERE, env=env, capture_output=True, text=True, timeout=300)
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
            if a and a[0] != "all":
                self.calls = [c for c in self.calls if a[0] not in (c[2].get("tags") or ())]
            else:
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
            self.assertEqual(sorted((r, f) for r, f, *_ in pg.tlheads),
                             [(0, "hide"), (0, "lock"), (0, "mute"), (1, "hide"), (1, "lock"), (1, "mute"), (2, "hide"), (2, "lock"), (3, "hide"), (3, "lock"), (4, "lock"), (4, "mute")])
            self.assertEqual(list(dict.fromkeys(r for r, *_ in pg.tlheads)), list(TLm.LANE_ORDER))
            xs = {f: round(x0, 1) for r, f, x0, *_ in pg.tlheads}
            self.assertEqual(len({round(x0, 1) for r, f, x0, *_ in pg.tlheads if f == "lock"}), 1)      # cot nut thang hang giua cac hang
            self.assertTrue(all(0 < x0 < edit_tab.TL_X for r, f, x0, *_ in pg.tlheads), xs)

        def test_click_on_empty_row_deselects_so_the_selection_box_leaves_the_preview(self):
            pg = make()
            pg.draw_timeline()
            pg.sel = ("layers", 1)
            sel_calls = []
            pg.inspect = lambda: sel_calls.append(pg.sel)
            row_y = [b for b in pg.tboxes if b[0][0] == "audio"][0][2] + 2                  # hang am thanh, cho khong co khoi (sau cuoi khoi)
            empty_x = max(b[3] for b in pg.tboxes) + 40
            self.assertFalse(any(x <= empty_x <= x2 and y <= row_y <= y2 for _, x, y, x2, y2, _ in pg.tboxes))
            pg.t_press(mock.Mock(x=empty_x, y=row_y))
            self.assertIsNone(pg.sel)
            self.assertEqual(pg.drag[0], "marquee")                                         # click seeks; held drag draws selection
            self.assertEqual(sel_calls[-1], None)                                           # bang thuoc tinh duoc cap nhat

        def test_drag_from_empty_space_selects_three_sticker_rows_and_undoes_together(self):
            pg = make()
            pg.timeline = Canvas(1050, 340)
            pg.p["layers"] = [dict(kind="image", path="/sticker%d.png" % i,
                                  start=.3+i*.05, end=4., x=.8, y=.6, w=.1, h=.1) for i in range(3)]
            pg.draw_timeline()
            rows = [b for b in pg.tboxes if b[0][0] == "layers"]
            self.assertEqual(len({b[2] for b in rows}), 3)
            bg = [b for b in pg.tboxes if b[0][0] == "clips"]
            top = min(b[2] for b in rows)
            bottom = max(b[4] for b in rows)
            self.assertTrue(not bg or bottom < min(b[2] for b in bg))
            x0 = min(b[1] for b in rows) - 3
            x1 = min(pg.timeline.winfo_width()-12, max(b[3] for b in rows) + 10)
            old_t=pg.t
            before = list(pg.p["layers"])
            pg.t_press(mock.Mock(x=x0,y=top,state=0))
            pg.t_motion(mock.Mock(x=x1,y=bottom,state=0))
            pg.release(mock.Mock())
            self.assertEqual(pg._group_selection,{("layers",0),("layers",1),("layers",2)})
            self.assertEqual(pg.t,old_t)
            self.assertEqual(pg.p["layers"],before)
            pg.delete_key()
            self.assertEqual(pg.p["layers"],[])
            self.assertEqual(len(pg.undo),1)
            pg.do_undo()
            self.assertEqual(pg.p["layers"],before)

        def test_control_click_toggle_skips_locked_rows(self):
            pg = make()
            pg.timeline = Canvas(1000, 300)
            pg.draw_timeline()
            layer = next(b for b in pg.tboxes if b[0][0]=="layers")
            voice = next(b for b in pg.tboxes if b[0][0]=="audio")
            def click(b, state):
                pg.t_press(mock.Mock(x=(b[1]+b[3])/2,y=(b[2]+b[4])/2,state=state))
                pg.release(mock.Mock())
            click(layer,0)
            click(voice,4)
            self.assertEqual(pg._group_selection,{layer[0],voice[0]})
            click(layer,4)
            self.assertEqual(pg.sel,voice[0])
            pg.toggle_lane(4,"lock")
            self.assertIsNone(pg.sel)
            click(voice,4)
            self.assertEqual(pg._group_selection,frozenset())

        def test_large_ruler_has_fixed_safe_gap_even_when_rows_scroll(self):
            pg = make()
            pg.timeline = Canvas(1000, 110)
            pg._ruler_px = 36
            pg.draw_timeline()
            self.assertEqual(pg._track_bounds[0], 36 + TLm.RULER_GAP)
            pg.scroll_tracks(1)
            self.assertEqual(pg._track_bounds[0], 36 + TLm.RULER_GAP)
            calls = [a for n,a,k in pg.timeline.calls
                     if n=="create_rectangle" and a[:2]==(0,36) and a[3]==pg._track_bounds[0]]
            self.assertTrue(calls)
            pg.t_press(mock.Mock(x=320,y=35,state=0))
            self.assertEqual(pg.drag[0],"scrub")
            pg.release(mock.Mock())

        def test_click_on_ruler_keeps_the_selection_so_you_can_split_at_the_playhead(self):
            pg = make()
            pg.draw_timeline()
            pg.sel = ("layers", 0)
            pg.t_press(mock.Mock(x=300, y=5))
            self.assertEqual(pg.sel, ("layers", 0))
            self.assertEqual(pg.drag[0], "scrub")

        def test_click_on_a_bar_still_selects_it(self):
            pg = make()
            pg.draw_timeline()
            pg.sel = ("layers", 1)
            box = [b for b in pg.tboxes if b[0] == ("audio", 0)][0]
            pg.t_press(mock.Mock(x=(box[1] + box[3]) / 2, y=(box[2] + box[4]) / 2))
            self.assertEqual(pg.sel, ("audio", 0))

        def test_click_on_empty_preview_deselects_the_layer_but_clicking_it_selects(self):
            pg = make(True)
            pg.draw = edit_tab.Page.draw.__get__(pg)
            pg.frame_request = lambda w, h: None
            pg.frame = Image.new("RGB", (320, 180), (200, 200, 200))
            pg.caption_photos = []
            pg.preview.focus_set = lambda: None
            pg.t = 2.5
            pg.draw(False)
            j, (x, y, x2, y2) = [b for b in pg.boxes if b[0] == 1][0]
            pg.p_press(mock.Mock(x=(x + x2) / 2, y=(y + y2) / 2))
            self.assertEqual(pg.sel, ("layers", 1))
            pg.drag = None
            pg.p_press(mock.Mock(x=2, y=2))                                                 # goc tren-trai: khong co khoi nao
            self.assertIsNone(pg.sel)

        def test_deselect_is_ignored_while_exporting(self):
            pg = make()
            pg.draw_timeline()
            pg.sel = ("layers", 1)
            pg.rendering = True
            pg.t_press(mock.Mock(x=max(b[3] for b in pg.tboxes) + 40, y=[b for b in pg.tboxes if b[0][0] == "audio"][0][2] + 2))
            self.assertEqual(pg.sel, ("layers", 1))

        def test_zoom_out_to_four_project_spans_without_resizing_media(self):
            pg = make()
            pg.draw_timeline()
            original = copy.deepcopy(pg.p)
            total, _ = pg._t_window()
            pg.zoom_timeline(.01)
            self.assertEqual(pg.tzoom, edit_tab.MIN_TL_ZOOM)
            self.assertAlmostEqual(pg._t_window()[1], 4 * total)
            self.assertEqual(pg.tleft, 0.)
            self.assertEqual(pg.p, original)
            pg.reset_timeline()
            self.assertEqual(pg._t_window()[1], total)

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

        def test_flip_button_toggles_selected_clip_or_clip_at_playhead(self):
            pg = make()
            pg.flip_clip()                                              # khong chon gi: lat clip o vach phat (1,5 s -> clip dau)
            self.assertEqual([c.get("flip") for c in pg.p["clips"]], ["h", None])
            self.assertEqual(len(pg.undo), 1)
            pg.sel = ("clips", 1)
            pg.flip_clip()                                              # chon clip 2: lat dung clip do
            self.assertEqual([c.get("flip") for c in pg.p["clips"]], ["h", "h"])
            pg.flip_clip()                                              # bam lan nua: tra lai
            self.assertEqual([c.get("flip") for c in pg.p["clips"]], ["h", None])
            pg.do_undo()
            self.assertEqual([c.get("flip") for c in pg.p["clips"]], ["h", "h"])
            pg.sel = ("layers", 0)                                      # dang chon lop chu: khong lat gi, noi ro ly do
            before = copy.deepcopy(pg.p["clips"])
            pg.flip_clip()
            self.assertEqual(pg.p["clips"], before)
            self.assertIn("hàng «Video»", pg.message.get())
            pg.sel = None
            click(pg, 0, "lock")                                        # hang Video khoa: khong lat
            pg.flip_clip()
            self.assertEqual(pg.p["clips"], before)
            self.assertIn("khóa", pg.message.get())

        def test_flip_survives_cut_and_marks_the_timeline_caption(self):
            pg = make()
            pg.p["clips"][0]["flip"] = "h"
            pg.t = 4.
            pg.cut_at_playhead("split")
            self.assertEqual([c.get("flip") for c in pg.p["clips"]], ["h", "h", None])
            self.assertEqual(core.cut_clip(pg.p["clips"], 0, 2., "tail", 30)[0][0]["flip"], "h")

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
            vert = [(a[1], a[3]) for n, a, k in pg.timeline.calls if n == "create_line" and a[0] == a[2] and k.get("width") == 1 and k.get("fill") == edit_tab.PLAYHEAD]
            self.assertEqual(vert, [(0, 240)])
            pg = self.zoomed()
            vert = [(a[1], a[3]) for n, a, k in pg.timeline.calls if n == "create_line" and a[0] == a[2] and k.get("width") == 1 and k.get("fill") == edit_tab.PLAYHEAD]
            self.assertEqual(vert, [(0, 240)])                           # cung chay xuyen qua dai thanh cuon

        def test_lanes_leave_room_for_the_scrollbar(self):
            pg = self.zoomed()
            bottom = pg._hbar[1]
            self.assertLessEqual(bottom + 12, 240)
            self.assertEqual(bottom, 240 - TLm.HBAR_H)
            self.assertEqual(bottom - pg._track_bounds[1], TLm.TRACK_BOTTOM_GAP)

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
            def video_in_view():
                y, h = pg._lanes[0]
                return TLm.RULER <= y and y + h <= 120
            self.assertTrue(video_in_view(), "hang Video thay ngay tu dau")
            for _ in range(10):
                pg.scroll_tracks(-1)
            self.assertEqual(pg.tvy, 0)
            top_row = pg._lanes[1][0]
            self.assertEqual(pg.scroll_tracks(1), "break")
            self.assertEqual(pg.tvy, edit_tab.TRACK_STEP)
            self.assertEqual(pg._lanes[1][0], top_row - edit_tab.TRACK_STEP)
            self.assertTrue(video_in_view(), "cuon thi hang Video van ghim trong khung")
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
        """← → dich vach phat 10 khung (nhu CapCut; Shift: dung 1 khung), C ve dau ban dung."""
        def page(self, focus=None, t=1.5):
            pg = make()
            pg.t = t
            pg.seek.cget = lambda k: 120.
            pg.winfo_viewable = lambda: True
            pg.winfo_toplevel = lambda: "root"
            pg.focus_get = lambda: focus
            pg.play_start = pg.play_token = None
            return pg

        def test_plain_arrow_moves_ten_frames_and_stays_on_the_frame_grid(self):
            for focus in (None, W("Canvas"), W("Button"), W("Tk")):
                pg = self.page(focus, 1.5)
                self.assertEqual(pg._global_key(key("Right", "", 0)), "break")
                self.assertAlmostEqual(pg.t, 1.5 + 10 / 30, places=6)
                pg._global_key(key("Left", "", 0))
                pg._global_key(key("Left", "", 0))
                self.assertAlmostEqual(pg.t, 1.5 - 10 / 30, places=6)
                self.assertEqual(pg.scale.get(), pg.t)
            pg = self.page(W(), 1.512)                                       # lech luoi -> roi dung len khung
            pg._global_key(key("Right", "", 0))
            self.assertAlmostEqual(pg.t * 30, round(pg.t * 30), places=6)

        def test_shift_nudges_exactly_one_frame_and_edges_clamp(self):
            pg = self.page(W(), 5.)
            pg._global_key(key("Right", "", 1))
            self.assertAlmostEqual(pg.t, 5. + 1 / 30, places=6)
            pg._global_key(key("Left", "", 1))
            pg._global_key(key("Left", "", 1))
            self.assertAlmostEqual(pg.t, 5. - 1 / 30, places=6)
            pg.jump_frames = 25                                              # chinh trong "Khung hinh va FPS"
            pg._global_key(key("Right", "", 0))
            self.assertAlmostEqual(pg.t, 5. - 1 / 30 + 25 / 30, places=6)
            self.assertEqual(pg.jump_frames_now(), 25)
            pg.jump_frames = "rac"
            self.assertEqual(pg.jump_frames_now(), 10)
            pg.jump_frames = 99999
            self.assertEqual(pg.jump_frames_now(), pg.JUMP_MAX)
            pg = self.page(W(), .01)
            pg._global_key(key("Left", "", 0))
            self.assertEqual(pg.t, 0.)
            pg = self.page(W(), 119.99)
            pg._global_key(key("Right", "", 0))
            self.assertEqual(pg.t, 120.)

        def test_holding_the_key_keeps_stepping(self):
            pg = self.page(W(), 0.)
            for _ in range(45):
                pg._global_key(key("Right", "", 1))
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


    class ProgressBar(unittest.TestCase):
        """Thanh tien do xuat: bo tron, chuyen mau ngoc -> xanh troi -> tim, giu giao dien cua ttk.Progressbar de code cu dung lai."""
        def test_image_is_a_rounded_pill_with_a_colour_sweep_and_gloss(self):
            T = edit_tab.T
            im = T.grad_image(240, 14)
            self.assertEqual((im.size, im.mode), ((240, 14), "RGBA"))
            self.assertLess(im.getpixel((0, 0))[3], 60)                      # goc bo tron: gan nhu trong suot
            self.assertLess(im.getpixel((239, 13))[3], 60)
            self.assertEqual(im.getpixel((120, 7))[3], 255)                  # giua thanh dac
            left, mid, right = im.getpixel((9, 9))[:3], im.getpixel((120, 9))[:3], im.getpixel((230, 9))[:3]
            near = lambda c, h: all(abs(c[k] - int(h[1 + 2 * k:3 + 2 * k], 16)) < 40 for k in range(3))
            self.assertTrue(near(left, "#2dd4bf") and near(right, "#8b5cf6"), (left, right))
            self.assertTrue(left != mid != right)
            self.assertGreater(sum(im.getpixel((120, 3))[:3]), sum(im.getpixel((120, 11))[:3]))          # vet sang o nua tren
            self.assertEqual(T.grad_image(1, 1).size, (2, 2))               # be tinh gioi han van khong loi

        def test_bar_keeps_the_ttk_progressbar_calls_used_by_the_page(self):
            T = edit_tab.T
            bar = T.GradBar(mock.MagicMock(), height=14)
            bar["value"] = 40
            self.assertEqual(bar._v, 40)
            bar["value"] = 250
            self.assertEqual(bar._v, 100)
            bar["value"] = -3
            self.assertEqual(bar._v, 0)
            bar.configure(mode="indeterminate")
            self.assertEqual(bar.cget("mode"), "indeterminate")
            bar.stop()
            bar.configure(mode="determinate", maximum=100)
            self.assertEqual(bar.cget("mode"), "determinate")
            bar.start(14)
            self.assertEqual(bar.cget("mode"), "indeterminate")
            bar.stop()

    class ExportBarShine(unittest.TestCase):
        """Thanh xuat: mau giu nguyen, them vet sang mo chay ngang de nhin thay dang chay lien tuc (chi thanh xuat cua Edit bat)."""

        def bar(self, shine=True, w=400):
            import PIL
            T = edit_tab.T
            bar = T.GradBar(mock.MagicMock(), height=14, shine=shine)
            bar.winfo_width = lambda: w
            bar.winfo_exists = lambda: True
            bar.delete = lambda *a: None
            bar.create_image = mock.Mock()
            bar.after = mock.Mock(side_effect=lambda ms, fn=None: "job%d" % bar.after.call_count)
            bar.after_cancel = mock.Mock()
            fake = mock.MagicMock()
            p = mock.patch.object(PIL, "ImageTk", fake, create=True)
            p.start()
            self.addCleanup(p.stop)
            return bar, fake

        def test_shine_image_keeps_colour_shape_and_adds_one_moving_band(self):
            T = edit_tab.T
            base = T.grad_image(300, 14)
            same = lambda a, b: a.tobytes() == b.tobytes()
            self.assertTrue(same(T.shine_image(base, 0.), base))                       # vet con ngoai mep trai: thanh nguyen
            self.assertTrue(same(T.shine_image(base, 1.), base))                       # vet da ra ngoai mep phai
            mid = T.shine_image(base, .5)
            self.assertEqual(mid.size, base.size)
            self.assertEqual(mid.getchannel("A").tobytes(), base.getchannel("A").tobytes())     # hinh bo tron khong doi (khong tran ra goc)
            px = lambda im, x: sum(im.getpixel((x, 7))[:3])
            brighter = [x for x in range(300) if px(mid, x) > px(base, x) + 12]
            self.assertTrue(brighter and max(brighter) - min(brighter) > 20, brighter[:5])              # co mot dai sang
            self.assertLess(max(brighter) - min(brighter), 150)                                          # dai hep, khong sang ca thanh
            self.assertTrue(abs(sum(brighter) / len(brighter) - 150) < 40, sum(brighter) / len(brighter))   # phase 0,5 = giua thanh
            early, late = T.shine_image(base, .25), T.shine_image(base, .75)
            c = lambda im: (lambda xs: sum(xs) / len(xs))([x for x in range(300) if px(im, x) > px(base, x) + 12])
            self.assertLess(c(early), c(mid))
            self.assertLess(c(mid), c(late))                                                             # vet chay tu trai sang phai
            left_end = [x for x in range(300) if px(mid, x) != px(base, x)]
            self.assertTrue(all(5 <= x <= 295 for x in left_end))
            self.assertGreater(base.getpixel((150, 7))[3], 250)

        def test_runs_only_while_there_is_a_percentage_and_it_is_not_full(self):
            bar, _ = self.bar()
            bar["value"] = 0
            self.assertEqual(bar.after.call_count, 0)                                   # chua co %: khong chay
            bar["value"] = 37
            self.assertEqual(bar.after.call_count, 1)                                   # co % : bat dau chay
            bar["value"] = 38
            self.assertEqual(bar.after.call_count, 1)                                   # doi % khong mo them bo dem gio
            bar["value"] = 100
            bar._shine_tick()                                                           # den nhip ke tiep thi dung (da day)
            self.assertEqual(bar.after.call_count, 1)
            self.assertIsNone(bar._sjob)
            bar["value"] = 50
            self.assertEqual(bar.after.call_count, 2)                                   # xuat lai: chay lai

        def test_each_tick_advances_the_band_and_schedules_the_next(self):
            bar, _ = self.bar()
            bar["value"] = 40
            p0 = bar._phase
            bar._shine_tick()
            self.assertGreater(bar._phase, p0)
            self.assertEqual(bar.after.call_count, 2)
            for _ in range(60):
                bar._shine_tick()
            self.assertTrue(0 <= bar._phase < 1)                                        # quay vong
            self.assertAlmostEqual(bar.SHINE_STEP / bar.SHINE_MS * 40, 1., places=6)    # 40 nhip = 1 vong 1,6 giay

        def test_stop_and_indeterminate_cancel_the_shine(self):
            bar, _ = self.bar()
            bar["value"] = 40
            bar.stop()
            self.assertIsNone(bar._sjob)
            bar.after_cancel.assert_called()
            bar._draw()
            bar.configure(mode="indeterminate")
            self.assertFalse(bar._shining())
            bar.stop()

        def test_other_bars_do_not_shine_by_default(self):
            bar, _ = self.bar(shine=False)
            bar["value"] = 40
            self.assertEqual(bar.after.call_count, 0)

        def test_the_edit_page_turns_it_on_for_the_export_bar_only(self):
            src = Path(HERE, "edit_tab.py").read_text(encoding="utf-8")
            self.assertIn("T.GradBar(self.bar,height=14,shine=True)", src)
            self.assertEqual(src.count("shine=True"), 1)
            self.assertEqual(Path(HERE, "theme.py").read_text(encoding="utf-8").count("shine=True"), 0)

    class ExportJobsChoice(unittest.TestCase):
        """Hop thoai Xuat video: o «Lenh xuat song song» (0 = tu dong theo may) di vao tuy chon xuat, «Chi CPU» thi bo qua."""

        def dlg(self, jobs, encoder=None):
            import edit_export_ui
            d = edit_export_ui.ExportDialog.__new__(edit_export_ui.ExportDialog)
            d.v = {"jobs": Var(jobs), "encoder": Var(encoder or core.ENCODERS[0])}
            return d

        def test_choices_and_values(self):
            self.assertEqual(core.JOBS_CHOICES[0], core.JOBS_AUTO)
            self.assertEqual(core.EXPORT_DEFAULTS["jobs"], 0)
            self.assertEqual(self.dlg(core.JOBS_AUTO).jobs_value(), 0)
            self.assertEqual(core.JOBS_CHOICES, (core.JOBS_AUTO, "3", "4", "5", "6"))   # tu chon: x3 den x6 (thap nhat x3)
            self.assertEqual([self.dlg(str(n)).jobs_value() for n in (3, 4, 5, 6)], [3, 4, 5, 6])
            self.assertEqual(self.dlg("9").jobs_value(), 6)                         # ngoai khoang: kep lai
            self.assertEqual(self.dlg("1").jobs_value(), 3)
            self.assertEqual(self.dlg("2").jobs_value(), 3)
            self.assertEqual(self.dlg("abc").jobs_value(), 0)
            self.assertEqual(self.dlg("5", core.ENCODERS[1]).jobs_value(), 0)       # Chi CPU: khong ep so lenh GPU

        def test_dialog_source_wires_the_row_and_the_option(self):
            src = Path(HERE, "edit_export_ui.py").read_text(encoding="utf-8")
            self.assertIn('combo("jobs", core.JOBS_CHOICES, r)', src)
            self.assertIn('"jobs": self.jobs_value()', src)
            self.assertTrue(all(c in core.JOBS_CHOICES for c in ("3", "4", "5", "6")))
            self.assertNotIn("2", core.JOBS_CHOICES)

    class AutosaveAndExit(unittest.TestCase):
        """Thoat app luc dang xuat / chua luu khong mat ban dung: tu luu, nap lai khi mo app, hop thoai thoat khong chan."""
        def setUp(self):
            import tempfile
            self.home = Path(tempfile.mkdtemp())
            self.old_home = os.environ.get("HOME"), os.environ.get("USERPROFILE")
            os.environ["HOME"] = os.environ["USERPROFILE"] = str(self.home)
            self.addCleanup(self.restore_env)
            self.addCleanup(shutil.rmtree, str(self.home), True)

        def restore_env(self):
            for k, v in zip(("HOME", "USERPROFILE"), self.old_home):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

        def page(self, ready=True):
            pg = make()
            pg.rendering, pg.aligning, pg.scan_token = False, False, None
            pg.src_path = "/old/file.autoedit.json"
            pg._auto_zoom = lambda: None
            pg.winfo_viewable = lambda: True
            pg._auto_ready, pg._auto_sig, pg._restored = ready, None, False
            pg.cancel = None
            return pg

        def test_writes_only_when_changed_and_roundtrips(self):
            pg = self.page()
            f = pg.autosave_file()
            self.assertTrue(pg.autosave_now())
            self.assertTrue(f.is_file())
            self.assertFalse(pg.autosave_now())                              # khong doi -> khong ghi lai
            d = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual((d["version"], d["src"], len(d["clips"]), len(d["layers"])), (1, "/old/file.autoedit.json", 2, 4))
            pg.p["layers"].append(dict(kind="text", text="moi", start=0, end=1, x=.5, y=.5, size=.05, font="Be Vietnam Pro"))
            self.assertTrue(pg.autosave_now())
            self.assertEqual(len(json.loads(f.read_text(encoding="utf-8"))["layers"]), 5)

        def test_restore_after_restart_brings_the_project_back_even_if_never_saved(self):
            first = self.page()
            first.autosave_now()
            second = self.page(ready=False)
            second.p = {"clips": [], "audio": [], "layers": [], "size": first.p["size"], "fps": 30, "source_gain": .25}
            second.message = Var("")
            self.assertTrue(second.restore_autosave())
            self.assertEqual(second.p["clips"], first.p["clips"])
            self.assertEqual(second.p["layers"], first.p["layers"])
            self.assertNotIn("version", second.p)                            # khong de «version» lot vao ban dung (se vo luu / sao luu)
            self.assertNotIn("src", second.p)
            self.assertEqual(second.src_path, "/old/file.autoedit.json")
            self.assertTrue(second.dirty)
            self.assertIn("đang làm dở", second.message.get())
            self.assertEqual(second._doc()["version"], 1)

        def test_restore_does_not_overwrite_a_project_already_open_and_archives_the_old_one(self):
            first = self.page()
            first.autosave_now()
            other = self.page()                                              # app mo ra da co ban dung khac (vd gui tu SmartCut)
            other._auto_ready, other._restored, other._auto_sig = True, False, None
            other.p["clips"] = other.p["clips"][:1]
            self.assertFalse(other.restore_autosave())
            self.assertTrue(other.autosave_now())
            import appinfo
            kept = list((self.home / appinfo.DATA_DIR / "edit_backups").glob("Ban-dung-truoc-*.autoedit.json"))
            self.assertEqual(len(kept), 1)
            self.assertEqual(len(json.loads(kept[0].read_text(encoding="utf-8"))["clips"]), 2)
            self.assertEqual(len(json.loads(other.autosave_file().read_text(encoding="utf-8"))["clips"]), 1)

        def test_an_emptied_project_is_not_resurrected(self):
            pg = self.page()
            pg.autosave_now()
            self.assertTrue(pg.autosave_file().is_file())
            pg.p["clips"], pg.p["audio"], pg.p["layers"] = [], [], []
            self.assertFalse(pg.autosave_now())
            self.assertFalse(pg.autosave_file().exists())
            fresh = self.page(ready=False)
            fresh.p["clips"], fresh.p["audio"], fresh.p["layers"] = [], [], []
            self.assertFalse(fresh.restore_autosave())

        def test_empty_page_before_restore_never_deletes_the_saved_project(self):
            pg = self.page()
            pg.autosave_now()
            blank = self.page(ready=False)
            blank.p["clips"], blank.p["audio"], blank.p["layers"] = [], [], []
            blank.autosave_now()                                             # chua nap lai ma da goi (vd dong som): khong duoc xoa
            self.assertTrue(blank.autosave_file().is_file())

        def test_corrupt_or_foreign_autosave_is_ignored(self):
            pg = self.page(ready=False)
            pg.p["clips"], pg.p["audio"], pg.p["layers"] = [], [], []
            f = pg.autosave_file()
            f.parent.mkdir(parents=True)
            f.write_text("{hong", encoding="utf-8")
            with self.assertRaises(Exception):
                pg.restore_autosave()
            f.write_text(json.dumps({"version": 1, "size": "khong co", "clips": [], "audio": [], "layers": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                pg.restore_autosave()

        def test_closing_while_rendering_saves_first_and_only_asks_to_stop(self):
            pg = self.page()
            pg.rendering = True
            with mock.patch.object(edit_tab.messagebox, "askyesno", return_value=False) as ask:
                self.assertFalse(pg.can_close())
                self.assertEqual(ask.call_count, 1)
            self.assertTrue(pg.autosave_file().is_file())                    # dang xuat ma thoat: ban dung da nam tren o dia
            with mock.patch.object(edit_tab.messagebox, "askyesno", return_value=True):
                self.assertTrue(pg.can_close())

        def test_closing_an_unsaved_project_does_not_nag_and_keeps_it(self):
            pg = self.page()
            pg.dirty = True
            with mock.patch.object(edit_tab.messagebox, "askyesno") as ask, mock.patch.object(edit_tab.messagebox, "askyesnocancel") as ask2, mock.patch.object(edit_tab.messagebox, "showinfo") as info:
                self.assertTrue(pg.can_close())
            self.assertEqual((ask.call_count, ask2.call_count, info.call_count), (0, 0, 0))
            self.assertTrue(pg.autosave_file().is_file())

        def test_shutdown_saves_and_stops_running_work(self):
            import threading
            pg = self.page()
            pg.cancel, pg.scan_token = threading.Event(), threading.Event()
            pg.shutdown()
            self.assertTrue(pg.cancel.is_set() and pg.scan_token.is_set())
            self.assertTrue(pg.autosave_file().is_file())

        def test_export_start_saves_the_project(self):
            pg = self.page()
            pg.ff = lambda: "ffmpeg"
            pg.stop_btn = mock.MagicMock()
            pg._bar_show = lambda *a: None
            with mock.patch.object(edit_tab.threading, "Thread"):
                pg.run_export("/tmp/out.mp4", {"encoder": "Chỉ CPU"})
            self.assertTrue(pg.autosave_file().is_file())

        def test_a_loaded_project_can_be_saved_and_backed_up_again(self):
            pg = self.page()
            f = self.home / "x.autoedit.json"
            f.write_text(json.dumps(pg._doc()), encoding="utf-8")
            pg._load_path(f)
            self.assertNotIn("version", pg.p)
            self.assertEqual(pg._doc()["version"], 1)
            self.assertIsNotNone(pg._backup_project())                       # truoc day loi am tham sau khi mo ban da luu (version bi nhan doi)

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

        def home(self):
            import tempfile
            d = tempfile.mkdtemp(prefix="home-")
            self.addCleanup(shutil.rmtree, d, True)
            patcher = mock.patch.dict(os.environ, {"HOME": d, "USERPROFILE": d})
            patcher.start()
            self.addCleanup(patcher.stop)
            return Path(d)

        def backups(self, home):
            import appinfo
            return sorted((home / appinfo.DATA_DIR / "edit_backups").glob("Ban-dung-truoc-*.autoedit.json")) if (home / appinfo.DATA_DIR / "edit_backups").is_dir() else []

        def cuts(self, pg):
            new = [dict(path="/y/c1.mp4", **{"in": 0., "out": 10.}, max=30., audio=True), dict(path="/y/c2.mp4", **{"in": 5., "out": 15.}, max=30., audio=True)]
            import edit_align
            with mock.patch.object(edit_align, "cuts_to_clips", return_value=new), mock.patch.object(core, "probe", return_value=dict(audio=True, dur=20., size=None)):
                return pg.import_cuts([("a", 0, 10)], "/y/n.wav", [dict(text="moi", start=0., end=2.)], None)

        def test_second_cuts_import_is_a_new_project_not_appended_or_overlapped(self):
            home = self.home()
            pg = self.voiced()
            pg.p["fps"] = 24
            self.assertTrue(self.cuts(pg))
            self.assertEqual([c["path"] for c in pg.p["clips"]], ["/y/c1.mp4", "/y/c2.mp4"])           # khong con clip cu
            self.assertEqual([a["path"] for a in pg.p["audio"]], ["/y/n.wav"])
            self.assertEqual((pg.p["audio"][0]["start"], pg.p["audio"][0]["end"]), (0., 20.))
            self.assertEqual([l["text"] for l in pg.p["layers"]], ["moi"])                                # khong con anh / chu cu
            self.assertEqual(pg.p["fps"], 24)
            self.assertEqual(pg.p["source_gain"], 0.)
            self.assertIn("MỚI", pg.message.get())
            saved = self.backups(home)
            self.assertEqual(len(saved), 1)                                                                # ban cu duoc luu tu dong
            old = json.loads(saved[0].read_text(encoding="utf-8"))
            self.assertEqual([c["path"] for c in old["clips"]], ["/x/a.mp4", "/x/b.mp4"])
            self.assertEqual(old["audio"][0]["path"], "/x/v1.wav")
            pg.do_undo()                                                                                   # va Ctrl+Z lay lai
            self.assertEqual([c["path"] for c in pg.p["clips"]], ["/x/a.mp4", "/x/b.mp4"])

        def test_cuts_into_an_empty_page_makes_no_backup(self):
            home = self.home()
            pg = self.page()
            pg.p["clips"], pg.p["audio"], pg.p["layers"] = [], [], []
            self.assertTrue(self.cuts(pg))
            self.assertEqual(self.backups(home), [])
            self.assertEqual(len(pg.p["clips"]), 2)
            self.assertNotIn("MỚI", pg.message.get())

        def test_backups_keep_only_the_latest_twelve(self):
            home = self.home()
            import appinfo
            folder = home / appinfo.DATA_DIR / "edit_backups"
            folder.mkdir(parents=True)
            for i in range(15):
                (folder / ("Ban-dung-truoc-20200101-0000%02d.autoedit.json" % i)).write_text("{}")
            pg = self.voiced()
            self.assertIsNotNone(pg._backup_project())
            names = [f.name for f in self.backups(home)]
            self.assertEqual(len(names), 12)
            self.assertNotIn("Ban-dung-truoc-20200101-000000.autoedit.json", names)

        def test_backup_failure_does_not_block_the_import(self):
            pg = self.voiced()
            with mock.patch.object(os, "replace", side_effect=OSError("disk day")):
                self.assertTrue(self.cuts(pg))
            self.assertEqual(len(pg.p["clips"]), 2)

        def voice(self, pg, cues=True):
            with mock.patch.object(core, "probe", return_value=dict(audio=True, dur=8., size=None)):
                return pg.import_tts("/y/t.wav", [dict(text="moi", start=0., end=3.)] if cues else None, None)

        def test_second_voice_replaces_old_voice_and_subs_but_keeps_video_and_manual_layers(self):
            home = self.home()
            pg = self.voiced()
            self.assertTrue(self.voice(pg))
            self.assertEqual([a["path"] for a in pg.p["audio"]], ["/y/t.wav"])                             # khong noi tiep, khong chong
            self.assertEqual((pg.p["audio"][0]["start"], pg.p["audio"][0]["end"]), (0., 8.))
            kinds = sorted((l["kind"], l.get("text")) for l in pg.p["layers"])
            self.assertEqual(kinds, [("image", None), ("text", "moi"), ("text", "tay")])                  # chu them tay + anh van con
            self.assertEqual(len(pg.p["clips"]), 2)
            self.assertEqual(len(self.backups(home)), 1)
            pg.do_undo()
            self.assertEqual(pg.p["audio"][0]["path"], "/x/v1.wav")

        def test_first_voice_into_a_video_only_project_is_just_added(self):
            home = self.home()
            pg = self.page()
            pg.p["audio"] = [a for a in pg.p["audio"] if a.get("role") != "voice"]
            self.assertTrue(self.voice(pg))
            self.assertEqual(pg.p["audio"][-1]["start"], 0.)
            self.assertEqual(self.backups(home), [])
            self.assertEqual(len(pg.p["audio"]), 3)                                                         # 2 lop san co + giong moi

        def test_toolbar_and_menu_have_the_clear_button(self):
            with open(edit_tab.__file__, encoding="utf-8") as fh:
                src = fh.read()
            self.assertIn('"✕ Xóa bản dựng",self.clear_project', src)
            self.assertIn('("Bản dựng mới (xóa hết)…",self.clear_project)', src)


    class UiBits(unittest.TestCase):
        """Chu moi mac dinh NGUYEN, thanh keo Do mo (mot buoc Ctrl+Z), khung chu kieu CapCut co nut o 4 goc, lop chong nhau co hang rieng thoang."""
        def page(self):
            pg = make(True)
            pg.fields = {n: Var("") for n in ("opacity", "strength", "size", "text", "font", "look")}
            pg.slide_vars = {"opacity": Var(100.), "strength": Var(16.)}
            pg.draw = mock.MagicMock()
            pg.refresh = mock.MagicMock()
            return pg

        def test_new_text_is_plain_white_without_outline_shadow_or_box(self):
            self.assertEqual(core.PLAIN_LOOK, "Chữ thường")
            self.assertEqual(core.palette(core.PLAIN_LOOK), ("#ffffff", None, None, False))
            pg = make()
            pg.layer = mock.MagicMock()
            with mock.patch.object(edit_tab.edit_ask, "ask_text", return_value="Xin chào"):
                pg.add_text()
            kind, data = pg.layer.call_args.args[:2]
            self.assertEqual((kind, data["text"], data["look"]), ("text", "Xin chào", core.PLAIN_LOOK))
            pg.layer.reset_mock()
            with mock.patch.object(edit_tab.edit_ask, "ask_text", return_value=None):
                pg.add_text()
            pg.layer.assert_not_called()

        def test_opacity_slider_applies_live_and_one_drag_is_one_undo_step(self):
            pg = self.page()
            pg.sel = ("layers", 0)
            o = pg.p["layers"][0]
            for v in (90., 70., 55.):
                pg.slide_vars["opacity"].set(v)
                pg.slider_live("opacity")
            self.assertEqual(o["opacity"], .55)
            self.assertEqual(pg.fields["opacity"].get(), "55")
            self.assertEqual(len(pg.undo), 1)
            self.assertTrue(pg.draw.called)
            pg.refresh.assert_not_called()
            pg.slider_done("opacity")
            pg.refresh.assert_called_once()
            pg.slide_vars["opacity"].set(40.)
            pg.slider_live("opacity")
            self.assertEqual(len(pg.undo), 2)                                              # lan keo thu hai: buoc hoan tac rieng
            pg.do_undo()
            self.assertEqual(pg.p["layers"][0]["opacity"], .55)
            pg.do_undo()
            self.assertNotIn("opacity", pg.p["layers"][0])

        def test_slider_back_to_100_removes_opacity_and_unchanged_value_does_nothing(self):
            pg = self.page()
            pg.sel = ("layers", 0)
            pg.p["layers"][0]["opacity"] = .5
            pg.slide_vars["opacity"].set(50.)
            pg.slider_live("opacity")
            self.assertEqual(pg.undo, [])
            pg.slide_vars["opacity"].set(100.)
            pg.slider_live("opacity")
            self.assertNotIn("opacity", pg.p["layers"][0])

        def test_filling_the_inspector_does_not_count_as_a_drag(self):
            pg = self.page()
            pg.sel = ("layers", 0)
            pg._filling = True
            pg.slide_vars["opacity"].set(30.)
            pg.slider_live("opacity")
            self.assertEqual(pg.undo, [])
            self.assertNotIn("opacity", pg.p["layers"][0])

        def test_blur_strength_slider_and_wrong_kind_ignored(self):
            pg = self.page()
            pg.sel = ("layers", 2)
            pg.slide_vars["strength"].set(30.)
            pg.slider_live("strength")
            self.assertEqual(pg.p["layers"][2]["strength"], 30)
            pg.sel = ("layers", 2)
            pg.slide_vars["opacity"].set(50.)
            pg.slider_live("opacity")                                                      # che mo khong co do mo lop
            self.assertNotIn("opacity", pg.p["layers"][2])
            pg.sel = ("clips", 0)
            pg.slide_vars["strength"].set(5.)
            pg.slider_live("strength")
            self.assertEqual(pg.p["layers"][2]["strength"], 30)

        def test_selected_text_frame_has_a_thin_white_line_and_round_handles_on_four_corners(self):
            pg = PreviewGuidesAndLink().subs(True)
            pg.sel = ("layers", 3)
            pg.draw(False)
            calls = pg.preview.calls
            frame = [c for c in calls if c[0] == "create_rectangle" and c[2].get("outline") == "#ffffff"]
            self.assertTrue(frame)
            self.assertEqual(frame[-1][2].get("width"), 1)
            dots = [c for c in calls if c[0] == "create_oval" and c[2].get("fill") == "#ffffff"]
            self.assertEqual(len(dots), 4)

        def test_dragging_any_corner_outwards_makes_the_text_bigger_and_inwards_smaller(self):
            helper = PreviewGuidesAndLink()
            for sx, sy in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
                pg = helper.subs(False)
                pg.sel = ("layers", 3)                                                    # da chon san: ba goc con lai moi la nut
                j, (x, y, x2, y2) = pg.boxes[-1]
                cx, cy = (x2 if sx > 0 else x), (y2 if sy > 0 else y)
                before = pg.p["layers"][3]["size"]
                pg.p_press(mock.Mock(x=cx, y=cy))
                self.assertEqual(pg.drag[4], (sx, sy), (sx, sy))
                pg.p_motion(mock.Mock(x=cx + sx * 10, y=cy + sy * 10))
                self.assertGreater(pg.p["layers"][3]["size"], before, (sx, sy))
                pg.p_motion(mock.Mock(x=cx - sx * 10, y=cy - sy * 10))
                self.assertLess(pg.p["layers"][3]["size"], before, (sx, sy))
                pg.release(mock.Mock())

        def test_title_resize_has_a_small_dead_zone_and_half_sensitivity(self):
            pg = PreviewGuidesAndLink().subs(False)
            pg.sel = ("layers",3)
            pg.draw(False)
            _, (_,_,x,y) = pg.boxes[-1]
            original = pg.p["layers"][3]["size"]
            pg.p_press(mock.Mock(x=x,y=y))
            pg.p_motion(mock.Mock(x=x+1,y=y+1))
            self.assertEqual(pg.p["layers"][3]["size"],original)
            _,_,w,h = pg.geom()
            pg.p_motion(mock.Mock(x=x+12,y=y+10))
            self.assertAlmostEqual(pg.p["layers"][3]["size"], original + .5*(10/h+12/w/3))
            self.assertEqual(len(pg.undo),1)

        def test_side_handle_changes_text_wrap_width_without_changing_font_size(self):
            pg=PreviewGuidesAndLink().subs(False)
            pg.sel=("layers",3)
            layer=pg.p["layers"][3]
            layer["text"]="Văn bản mặc định trên cả một dòng dài"
            pg.draw(False)
            _,(left,top,right,bottom)=pg.boxes[-1]
            initial_font=layer["size"]
            old_x=layer["x"]
            _,_,w,h=pg.geom()
            y=(top+bottom)/2
            pg.p_press(mock.Mock(x=right,y=y))
            self.assertEqual(pg.drag[4],("width",1))
            pg.p_motion(mock.Mock(x=right-24,y=y))
            self.assertEqual(layer["size"],initial_font)
            initial_width=(right-left)/w
            expected=max(.06,initial_width - 24*.65/w)
            self.assertAlmostEqual(layer["wrap_width"],expected)
            self.assertAlmostEqual(layer["x"],old_x+(expected-initial_width)/2)
            pg.release(mock.Mock())
            pg.do_undo()
            self.assertNotIn("wrap_width",pg.p["layers"][3])

        def test_only_bottom_right_corner_is_a_handle_until_the_layer_is_selected(self):
            helper = PreviewGuidesAndLink()
            pg = helper.subs(False)
            pg.sel = None                                                                  # chua chon lop nao
            j, (x, y, x2, y2) = pg.boxes[-1]
            pg.p_press(mock.Mock(x=x, y=y))
            self.assertFalse(pg.drag[4])                                                   # bam goc tren-trai cua lop chua chon: de di chuyen
            pg.release(mock.Mock())
            pg.sel = ("layers", 3)
            pg.p_press(mock.Mock(x=x2, y=y2))
            self.assertEqual(pg.drag[4], (1, 1))                                           # goc duoi-phai luon la nut doi kich thuoc nhu cu

        def test_overlapping_layers_get_their_own_roomy_rows(self):
            lay1 = TLm.lane_layout(400)
            for kw in (dict(audio_rows=3), dict(image_rows=3), dict(blur_rows=2), dict(text_rows=3)):
                lay = TLm.lane_layout(TLm.min_height(**kw), **kw)
                i = {"audio_rows": 4, "image_rows": 1, "blur_rows": 2, "text_rows": 3}[next(iter(kw))]
                rows = next(iter(kw.values()))
                self.assertGreaterEqual(lay[i][1], TLm.MINS[i] + TLm.ROW_STEP * (rows - 1))
            self.assertGreaterEqual(TLm.ROW_STEP, 22)
            pg = make()
            pg.p["layers"] += [dict(kind="text", text="chong %d" % k, start=1, end=4, x=.5, y=.8, size=.05, font="Be Vietnam Pro") for k in range(2)]
            pg.draw_timeline()
            tb = [b for b in pg.tboxes if b[0][0] == "layers" and pg.p["layers"][b[0][1]]["kind"] == "text"]
            heights = sorted(set(round(b[4] - b[2]) for b in tb))
            self.assertTrue(min(heights) >= 16, heights)                                   # thanh cua hang con cao >= 16 px (khong con 7 px dinh sat)
            tops = sorted(set(b[2] for b in tb))
            self.assertGreaterEqual(len(tops), 2)
            self.assertGreaterEqual(min(b - a for a, b in zip(tops, tops[1:])) - heights[0], 2)      # co khe giua hai hang con

        def test_font_picker_picks_by_click_and_calls_apply(self):
            import edit_fontpick
            var = Var("Anton")
            calls = []
            fp = edit_fontpick.FontPicker(mock.MagicMock(), var, ["Anton", "Oswald", "Arial"], files={"Anton": "/x/anton.ttf"}, command=lambda: calls.append(var.get()))
            fp.pop = mock.MagicMock()
            fp.pick("Oswald")
            self.assertEqual((var.get(), calls), ("Oswald", ["Oswald"]))
            self.assertIsNone(fp.pop)


    class SmoothPlayback(unittest.TestCase):
        """Phat video dai 11 gio khong giat: moi nhip dong ho chi doi vach phat (khong ve lai timeline hang chuc nghin thanh), bang clip tinh san,
        va lay khung tu luong ffmpeg doc lien tuc thay vi mot lenh ffmpeg cho moi khung."""

        def page(self, n=3):
            import queue
            pg = make()
            pg.p["clips"] = [dict(path="/x/a%d.mp4" % i, **{"in": 10. * i, "out": 10. * i + 6.}, max=500., audio=True, **({"speed": 2.} if i == 1 else {})) for i in range(n)]
            pg.p["audio"], pg.p["layers"] = [], []
            pg.frame, pg.frame_key, pg.busy_frame, pg.q = None, None, False, queue.Queue()
            pg._tlstore = None
            pg.ff = lambda: "ffmpeg"
            pg.seek.cget = lambda k: 40.
            pg.draw_timeline = type(pg).draw_timeline.__get__(pg)
            pg.draw_playhead = type(pg).draw_playhead.__get__(pg)
            return pg

        def test_clock_tick_moves_only_the_playhead(self):
            pg = self.page()
            pg.draw_timeline()
            full = mock.Mock(wraps=pg.draw_timeline)
            pg.draw_timeline = full
            pg.t = 2.
            pg.draw_playhead()
            x1 = [c for c in pg.timeline.calls if c[0] == "create_line" and "ph" in (c[2].get("tags") or ())][0][1][0]
            pg.t = 4.
            pg.draw_playhead()
            x2 = [c for c in pg.timeline.calls if c[0] == "create_line" and "ph" in (c[2].get("tags") or ())][0][1][0]
            self.assertEqual(full.call_count, 0)                                   # khong ve lai ca timeline
            self.assertGreater(x2, x1)
            ph = [c for c in pg.timeline.calls if "ph" in (c[2].get("tags") or ())]
            self.assertEqual([c[0] for c in ph], ["create_line", "create_polygon"])      # chi mot vach phat + mui ten (cai cu da xoa), phan con lai cua timeline nguyen
            self.assertGreater(len(pg.timeline.calls), 50)
            pg.tc_now.configure.assert_called_with(text=pg._tcfmt(4.))

        def test_anything_that_changes_the_picture_redraws_the_whole_timeline(self):
            for what in ("tleft", "tzoom", "sel", "clip", "layer", "audio", "width", "lane"):
                pg = self.page()
                pg.draw_timeline()
                full = mock.Mock(wraps=pg.draw_timeline)
                pg.draw_timeline = full
                if what == "tleft":
                    pg.tleft = 3.
                elif what == "tzoom":
                    pg.tzoom = 2.
                elif what == "sel":
                    pg.sel = ("clips", 1)
                elif what == "clip":
                    pg.p["clips"].append(dict(path="/x/z.mp4", **{"in": 0., "out": 3.}, max=9., audio=True))
                elif what == "layer":
                    pg.p["layers"].append(dict(kind="text", text="x", start=0, end=1, x=.5, y=.8, size=.05, font="Be Vietnam Pro"))
                elif what == "audio":
                    pg.p["audio"].append(dict(kind="audio", path="/x/1.wav", start=0, end=1, raw=1, gain=1, speed=1))
                elif what == "width":
                    pg.timeline.w = 800
                elif what == "lane":
                    pg.p["lanes"] = {"3": {"hide": True}}
                pg.draw_playhead()
                self.assertEqual(full.call_count, 1, what)

        def test_playhead_before_any_full_draw_draws_everything_once(self):
            pg = self.page()
            full = mock.Mock(wraps=pg.draw_timeline)
            pg.draw_timeline = full
            pg.draw_playhead()
            self.assertEqual(full.call_count, 1)

        def test_clip_table_is_remembered_only_while_playing(self):
            pg = self.page()
            starts, base, total = pg._clip_table()
            self.assertEqual(starts, [0., 6., 9.])                                 # clip 2 toc do 2x: 6 giay nguon = 3 giay ban dung
            self.assertEqual((base, total), (15., 15.))
            self.assertIsNone(pg._ctab)                                            # dung phat: khong nho (sua gi cung ve dung)
            pg.play_start = 1.
            pg._clip_table()
            tab = pg._ctab
            self.assertIsNotNone(tab)
            pg.p["clips"][0]["out"] = 3.                                           # sua luc dang phat nhung chua goi refresh: bang cu con dung (refresh moi xoa)
            self.assertEqual(pg._clip_table()[0], [0., 6., 9.])
            pg._ctab = None
            self.assertEqual(pg._clip_table()[0], [0., 3., 6.])
            pg.p["clips"] = pg.p["clips"][:2]                                      # danh sach clip bi thay (hoan tac): tinh lai
            self.assertEqual(pg._clip_table()[0], [0., 3.])

        def test_length_includes_audio_that_runs_past_the_video(self):
            pg = self.page()
            pg.p["audio"] = [dict(kind="audio", path="/x/1.wav", start=0, end=20., raw=20., gain=1, speed=1)]
            pg.play_start = 1.
            self.assertEqual(pg._play_length(), 20.)

        def test_frame_request_picks_the_clip_with_speed_and_never_starts_ffmpeg_while_streaming(self):
            pg = self.page()
            pg.play_start = 1.
            seen = []

            class Fake:
                def __init__(self, ff):
                    self.ff, self.cur = ff, object()

                def frame(self, t, w, h, now, after):
                    seen.append((t, w, h, now, after))
                    return (7, bytes([10, 20, 30]) * (w * h))

                def stop(self):
                    seen.append("stop")

            started = []
            pg.t = 7.5                                                              # ban dung 7,5 = clip 2 (6..9) sau 1,5 giay, toc do 2x -> 3 giay nguon
            with mock.patch.object(edit_tab.edit_stream, "StreamPlayer", Fake), mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: started.append(1))):
                pg.frame_request(64, 36)
            t, w, h, now, after = seen[0]
            self.assertEqual((w, h), (64, 36))
            self.assertEqual(now[0], "/x/a1.mp4")
            self.assertAlmostEqual(now[1], 10. + 3.)                                # in 10 + 1,5 giay * 2
            self.assertAlmostEqual(now[2], 16. - 13.)                               # con 3 giay nguon toi `out`
            self.assertEqual((now[3], now[4], now[5]), (2., "", 6.))
            self.assertEqual(after[0], "/x/a2.mp4")                                 # clip ke tiep (bat dau 9,0): con 1,5 giay <= LEAD nen bao mo san
            self.assertEqual((after[1], after[3], after[5]), (20., 1., 9.))
            self.assertEqual(started, [])                                           # khong ffmpeg rieng cho tung khung
            self.assertEqual(pg.frame.size, (64, 36))
            self.assertEqual(pg.frame.getpixel((3, 3)), (10, 20, 30))
            frame = pg.frame
            pg.frame_request(64, 36)                                                # cung khung (cung chi so): khong dung lai anh
            self.assertIs(pg.frame, frame)

        def test_flip_and_far_next_clip(self):
            pg = self.page()
            pg.p["clips"][0]["flip"] = "h"
            pg.play_start = 1.
            seen = []

            class Fake:
                def __init__(self, ff):
                    self.cur = object()

                def frame(self, t, w, h, now, after):
                    seen.append((now, after))
                    return None                                                     # luong chua ra khung: giu hinh cu

                def stop(self):
                    pass

            pg.frame = "old"
            pg.t = 1.
            with mock.patch.object(edit_tab.edit_stream, "StreamPlayer", Fake):
                pg.frame_request(64, 36)
            now, after = seen[0]
            self.assertEqual(now[4], "h")
            self.assertIsNone(after)                                                # clip ke tiep con 5 giay > LEAD: chua mo
            self.assertEqual(pg.frame, "old")

        def test_a_failing_stream_falls_back_to_single_frames_and_stays_off(self):
            pg = self.page()
            pg.play_start = 1.
            stopped = []

            class Bad:
                def __init__(self, ff):
                    self.cur = None

                def frame(self, *a):
                    return "failed"

                def stop(self):
                    stopped.append(1)

            started = []
            pg.t = 1.
            with mock.patch.object(edit_tab.edit_stream, "StreamPlayer", Bad), mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: started.append(1))):
                pg.frame_request(64, 36)
            self.assertTrue(pg._stream_off)
            self.assertEqual(started, [1])                                          # da quay ve cach cu cho khung nay
            self.assertEqual(stopped, [1])
            pg.busy_frame = False
            pg.t = 2.
            with mock.patch.object(edit_tab.edit_stream, "StreamPlayer", Bad), mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: started.append(1))):
                pg.frame_request(64, 36)
            self.assertEqual(len(stopped), 1)                                       # khong thu luong lai trong luot phat nay

        def test_stills_and_paused_preview_do_not_use_the_stream(self):
            pg = self.page()
            pg.p["clips"][0]["path"] = "/x/pic.png"
            pg.play_start = 1.
            pg.t = 1.
            called = []
            with mock.patch.object(edit_tab.edit_stream, "StreamPlayer", lambda ff: called.append(1)), mock.patch.object(edit_tab.threading, "Thread", lambda **k: mock.Mock(start=lambda: None)):
                pg.frame_request(64, 36)
                pg.play_start = None
                pg.p["clips"][0]["path"] = "/x/a0.mp4"
                pg.t = 2.
                pg.frame_request(64, 36)
            self.assertEqual(called, [])

        def test_stop_streams_stops_the_player_and_forgets_the_table(self):
            pg = self.page()
            pl = mock.Mock()
            pg._streams, pg._ctab = pl, (1,)
            pg._stop_streams()
            pl.stop.assert_called_once_with()
            self.assertIsNone(pg._streams)
            self.assertIsNone(pg._ctab)

    class ExportJobsShown(unittest.TestCase):
        """Dong «Đã lưu…» cuoi cung noi ro so lenh xuat chay cung luc (NVENC ×3) hay 1 lenh, de khoi doan."""

        def page(self):
            pg = make()
            pg.rendering = True
            pg.apply_button = mock.Mock()
            pg.aligning, pg.scan_token = False, None
            pg.bar_t0 = None
            import queue
            pg.q = queue.Queue()
            return pg

        def run_events(self, pg, statuses, enc="nvenc"):
            pg._export_jobs = 1
            for s in statuses:
                pg.q.put(("status", s))
            pg.q.put(("finish", ("/x/tt103.mp4", enc, 169.7, [], [])))
            with mock.patch.object(edit_tab.messagebox, "askyesno", return_value=False):
                pg.clock()
            return pg.message.get()

        def test_parallel_run_says_how_many_commands(self):
            msg = self.run_events(self.page(), ["Xuất 10% · NVENC ×3", "Xuất 55% · NVENC ×3 · trộn giọng 40%"])
            self.assertIn("Đã lưu tt103.mp4 · NVENC ×3 · 169.7 giây.", msg)

        def test_single_command_says_one(self):
            msg = self.run_events(self.page(), ["Đang xuất bằng NVIDIA NVENC…", "Xuất 30% · NVENC"])
            self.assertIn("Đã lưu tt103.mp4 · NVENC · 1 lệnh · 169.7 giây.", msg)

        def test_card_cut_the_jobs_down_midway(self):
            msg = self.run_events(self.page(), ["Xuất 5% · NVENC ×5", "Card chỉ cho 3 lệnh NVENC chạy cùng lúc: giảm xuống ×3 rồi chạy tiếp.", "Xuất 20% · NVENC ×3"])
            self.assertIn("NVENC ×3 ·", msg)

        def test_fallback_to_the_old_single_command_resets_it(self):
            msg = self.run_events(self.page(), ["Xuất 50% · NVENC ×4", "Đang xuất bằng NVIDIA NVENC…", "Xuất 10% · NVENC"])
            self.assertIn("NVENC · 1 lệnh", msg)
            self.assertNotIn("×4", msg)

        def test_cpu_run_names_cpu(self):
            msg = self.run_events(self.page(), ["Xuất 10% · CPU ×2"], enc="cpu")
            self.assertIn("CPU ×2", msg)

        def test_status_lines_outside_an_export_do_not_touch_it(self):
            pg = self.page()
            pg.rendering = False
            pg._export_jobs = 1
            pg.q.put(("status", "Xuất 10% · NVENC ×9"))
            pg.clock()
            self.assertEqual(pg._export_jobs, 1)

        def finish_with(self, fell):
            pg = self.page()
            pg._export_jobs = 1
            pg.q.put(("finish", ("/x/tt103.mp4", "cpu", 169.7, [], [], fell)))
            asked = []
            with mock.patch.object(edit_tab.messagebox, "askyesno", side_effect=lambda t, m, **k: asked.append(m) or False):
                pg.clock()
            return pg.message.get(), asked

        def test_gpu_given_up_is_told_with_its_reason(self):
            msg, asked = self.finish_with([("nvenc", "card hết bộ nhớ")])
            self.assertIn("⚠ GPU không dùng được: NVENC (card hết bộ nhớ)", msg)
            self.assertIn("edit_export_log.txt", msg)
            self.assertIn("✓ Đã kiểm tra", msg)                                 # kiem tra file van hien nhu cu
            self.assertTrue(asked and "GPU không dùng được: NVENC (card hết bộ nhớ)" in asked[0])

        def test_no_gpu_warning_when_nothing_was_given_up(self):
            for fell in ([], None):
                msg, asked = self.finish_with(fell or [])
                self.assertNotIn("GPU không dùng được", msg)
                self.assertNotIn("GPU không dùng được", asked[0])

        def test_old_five_item_finish_tuple_still_works(self):
            pg = self.page()
            pg._export_jobs = 1
            pg.q.put(("finish", ("/x/tt103.mp4", "nvenc", 10., [], [])))
            with mock.patch.object(edit_tab.messagebox, "askyesno", return_value=False):
                pg.clock()
            self.assertIn("Đã lưu tt103.mp4", pg.message.get())

        def test_fallback_text_lists_each_encoder_once(self):
            f = edit_tab.Page.fallback_text
            self.assertEqual(f([]), "")
            t = f([("nvenc", "card hết bộ nhớ"), ("qsv", "không thấy card hỗ trợ"), ("nvenc", "card hết bộ nhớ")])
            self.assertEqual(t.count("NVENC"), 1)
            self.assertIn("QSV (không thấy card hỗ trợ)", t)

    class ExportLock(unittest.TestCase):
        """Dang xuat video (rendering=True): MOI thao tac sua ban dung bi khoa (keo timeline / khung xem, cat, xoa, lat, them lop, hoan tac, thuoc tinh...) de khong lo tay;
        xem va tua van duoc. Xuat xong (rendering=False) sua lai binh thuong."""

        def page(self, rendering=True):
            pg = make()
            pg.rendering = rendering
            pg.apply_button = mock.Mock()
            pg.aligning, pg.scan_token = False, None
            pg.res.set(pg.p["size"])
            pg.fps.set(str(pg.p["fps"]))
            pg.draw_timeline()
            return pg

        def no_dialogs(self, pg):
            def boom(*a, **k):
                self.fail("hop thoai mo ra luc dang khoa")
            pg.ask_paths = boom
            return mock.patch.multiple(edit_tab, edit_ask=mock.MagicMock(ask_text=boom, ask_number=boom), filedialog=mock.MagicMock(askdirectory=boom, askopenfilename=boom, askopenfilenames=boom), messagebox=mock.MagicMock(askyesno=boom, showerror=boom))

        def test_every_edit_action_changes_nothing_while_exporting(self):
            pg = self.page()
            before = copy.deepcopy(pg.p)
            pg.undo = [copy.deepcopy(pg.p)]
            pg.redo = [copy.deepcopy(pg.p)]
            pg.suggestions = [dict(kind="blur", start=0, end=1, x=.5, y=.5, w=.2, h=.1, strength=16)]
            pg.sel = ("layers", 0)
            self.assertTrue(pg.rendering)
            actions = [
                ("undo", pg.do_undo), ("redo", pg.do_redo), ("ctrl_z", lambda: pg.undo_key()), ("delete_key", lambda: pg.delete_key()),
                ("remove", pg.remove), ("reorder", lambda: pg.reorder(1)),
                ("cut_split", lambda: pg.cut_at_playhead("split")), ("cut_head", lambda: pg.cut_at_playhead("head")), ("cut_tail", lambda: pg.cut_at_playhead("tail")),
                ("cut_layer", lambda: pg.cut_layer("split")), ("flip", pg.flip_clip),
                ("layer", lambda: pg.layer("blur", dict(x=.5, y=.5, w=.5, h=.1, strength=16))),
                ("add_text", pg.add_text), ("add_blur", pg.add_blur), ("add_audio", pg.add_audio), ("add_video", pg.add_video), ("add_image", pg.add_image),
                ("add_video_overlay", pg.add_video_overlay), ("add_overlays", lambda: pg.add_overlays(["/x/q.png"])), ("add_sticker", lambda: pg.add_sticker("sub_like")),
                ("combo", pg.add_subscribe_combo), ("srt", pg.add_srt), ("pieces", pg.import_pieces), ("subs_on_blur", pg.subs_on_blur),
                ("set_canvas", pg.set_canvas), ("preset", lambda: pg.choose_preset(core.LOOKS[1])), ("preset_all", pg.preset_all),
                ("apply", pg.apply), ("accept", pg.accept_suggestions), ("source_gain", pg.source_gain), ("custom_font", pg.custom_font), ("style_all", pg.style_all),
                ("clear", pg.clear_project), ("mixer", pg.open_mixer),
                ("lane_hide", lambda: pg.toggle_lane(3, "hide")), ("lane_lock", lambda: pg.toggle_lane(0, "lock")), ("lane_mute", lambda: pg.toggle_lane(4, "mute")),
            ]
            with self.no_dialogs(pg):
                for name, act in actions:
                    pg.message.set("")
                    act()
                    self.assertEqual(pg.p, before, name)
                    self.assertEqual(len(pg.undo), 1, name)
                    self.assertEqual(len(pg.redo), 1, name)
                    self.assertEqual(len(pg.suggestions), 1, name)
                    if name not in ("ctrl_z", "delete_key"):
                        self.assertEqual(pg.message.get(), edit_tab.Page.LOCK_MSG, name)
            self.assertFalse(pg.dirty)
            self.assertEqual(pg.res.get(), before["size"])

        def test_import_tts_refuses_while_exporting(self):
            pg = self.page()
            before = copy.deepcopy(pg.p)
            with self.assertRaises(ValueError) as cm:
                pg.import_tts("/x/v.wav", start=0)
            self.assertIn("khóa", str(cm.exception))
            self.assertEqual(pg.p, before)

        def test_set_canvas_puts_the_boxes_back(self):
            pg = self.page()
            keep = pg.p["size"]
            pg.res.set("khac")
            pg.fps.set("99")
            pg.set_canvas()
            self.assertEqual((pg.res.get(), pg.fps.get(), pg.p["size"], pg.p["fps"]), (keep, "30", keep, 30))

        def test_slider_drag_is_put_back_and_never_edits(self):
            pg = self.page()
            pg.sel = ("layers", 1)
            pg.slide_vars = {"opacity": Var(40)}
            pg.fields = {"opacity": Var("100")}
            calls = []
            pg.inspect = lambda: calls.append(1)
            before = copy.deepcopy(pg.p)
            pg.slider_live("opacity")
            self.assertEqual(pg.p, before)
            self.assertEqual(pg.undo, [])
            self.assertTrue(calls and not pg.__dict__.get("_filling"))

        def test_timeline_click_only_scrubs_never_selects_or_drags(self):
            pg = self.page()
            before = copy.deepcopy(pg.p)
            for group in ("audio", "layers", "clips"):
                box = [b for b in pg.tboxes if b[0][0] == group][0]
                x, y = (box[1] + box[3]) / 2, (box[2] + box[4]) / 2
                pg.sel = None
                pg.message.set("")
                pg.t_press(mock.Mock(x=x, y=y))
                self.assertIsNone(pg.sel, group)
                self.assertEqual(pg.drag[0], "scrub", group)
                self.assertEqual(pg.message.get(), edit_tab.Page.LOCK_MSG, group)
                pg.t_motion(mock.Mock(x=x + 80, y=y))
                pg.release(mock.Mock())
                self.assertEqual(pg.p, before, group)
            self.assertEqual(pg.undo, [])

        def test_scrub_on_empty_space_still_works_and_stays_quiet(self):
            pg = self.page()
            pg.t_press(mock.Mock(x=edit_tab.TL_X + 5, y=TLm.RULER - 4))
            self.assertEqual(pg.drag[0], "scrub")
            self.assertEqual(pg.message.get(), "")
            t0 = pg.t
            pg.t_motion(mock.Mock(x=edit_tab.TL_X + 300, y=TLm.RULER - 4))
            self.assertNotEqual(pg.t, t0)

        def test_a_drag_already_running_is_dropped_when_exporting_starts(self):
            pg = self.page(False)
            pg.sel = ("layers", 0)
            o = pg.p["layers"][0]
            pg.drag = ("timeline", 100, 50, copy.copy(o), "move", [])
            pg.rendering = True
            before = copy.deepcopy(pg.p)
            pg.t_motion(mock.Mock(x=300, y=50))
            self.assertIsNone(pg.drag)
            self.assertEqual(pg.p, before)
            pg.rendering = False
            pg.drag = ("view", 100, 50, copy.copy(o), False)
            pg.rendering = True
            pg.p_motion(mock.Mock(x=300, y=90))
            self.assertIsNone(pg.drag)
            self.assertEqual(pg.p, before)

        def test_header_icons_do_not_toggle_while_exporting(self):
            pg = self.page()
            click(pg, 3, "hide")
            click(pg, 4, "lock")
            self.assertNotIn("lanes", pg.p)
            pg.rendering = False
            click(pg, 3, "hide")
            self.assertTrue(core.lane_flag(pg.p, 3, "hide"))

        def test_preview_click_neither_selects_nor_drags_layers(self):
            pg = self.page()
            pg.boxes = [(0, (100, 100, 200, 160))]
            pg.sel = None
            pg.drag = None
            pg.p_press(mock.Mock(x=150, y=130))
            self.assertIsNone(pg.sel)
            self.assertIsNone(pg.drag)
            self.assertEqual(pg.message.get(), edit_tab.Page.LOCK_MSG)

        def test_hover_cursor_is_plain_while_exporting(self):
            pg = self.page()
            box = [b for b in pg.tboxes if b[0][0] == "layers"][0]
            pg._hover_cur = "x"
            pg.t_hover(mock.Mock(x=box[1] + 2, y=(box[2] + box[4]) / 2))
            self.assertEqual(pg._hover_cur, "")

        def test_viewing_keys_still_work(self):
            pg = self.page()
            pg.tzoom = 1.
            pg.zoom_timeline(2.)
            self.assertGreater(pg.tzoom, 1.)
            pg.goto_start()
            self.assertEqual(pg.t, 0.)

        def test_everything_works_again_after_the_export_ends(self):
            pg = self.page(False)
            n = len(pg.p["layers"])
            pg.sel = ("layers", 0)
            pg.remove()
            self.assertEqual(len(pg.p["layers"]), n - 1)
            pg.do_undo()
            self.assertEqual(len(pg.p["layers"]), n)
            pg.sel = ("clips", 0)
            self.assertFalse(pg._export_lock())
            pg.flip_clip()
            self.assertEqual(pg.p["clips"][0].get("flip"), "h")

        def test_lock_ui_disables_apply_closes_mixer_and_restores_after(self):
            pg = self.page()
            mixer = mock.Mock()
            pg._mixer = mixer
            calls = []
            pg.inspect = lambda: calls.append(1)
            pg._lock_ui()
            pg.apply_button.configure.assert_called_with(state="disabled")
            mixer.destroy.assert_called_once_with()
            self.assertIsNone(pg._mixer)
            self.assertEqual(calls, [])
            pg.rendering = False
            pg._lock_ui()
            self.assertEqual(calls, [1])                                     # xuat xong: bang thuoc tinh dung lai theo lop dang chon

        def test_lock_message_survives_the_first_status_lines(self):
            src = Path(HERE, "edit_tab.py").read_text(encoding="utf-8")
            self.assertIn("if not (self.rendering and time.time()<self._lock_until):self.message.set(data)", src)
            pg = self.page()
            pg._export_lock()
            self.assertGreater(pg._lock_until, __import__("time").time() + 3)
            run = src[src.index("    def run_export"):src.index("    def open_file")]
            self.assertIn("self._lock_ui()", run)
            self.assertIn("self.drag=None", run)
            fin = src[src.index('elif k=="finish":'):]
            self.assertIn("self.rendering=False;self.stop_btn.pack_forget();self._bar_hide();self._lock_ui()", fin[:400])

        def test_export_refuses_to_start_during_background_jobs_so_they_never_land_mid_export(self):
            src = Path(HERE, "edit_tab.py").read_text(encoding="utf-8")
            exp = src[src.index("    def export(self):"):src.index("    def run_export")]
            self.assertIn("if self.aligning:return self.err(", exp)
            self.assertIn("if self.scan_token is not None:return self.err(", exp)
            for name in ("auto_subs", "auto_align", "scan_subs"):
                body = src[src.index("    def %s(self" % name):]
                body = body[:body.index("\n    def ", 10)]
                self.assertIn("self.rendering", body, name)

        def test_stop_button_is_not_locked(self):
            pg = self.page()
            pg.cancel = mock.Mock()
            pg.stop()
            pg.cancel.set.assert_called_once_with()

        def test_no_edit_method_forgets_the_lock(self):
            """Moi ham goi self.checkpoint() (tru checkpoint / do_*) phai co chot khoa o dau ham hoac nam trong ham da chot."""
            import ast
            src = Path(HERE, "edit_tab.py").read_text(encoding="utf-8")
            tree = ast.parse(src)
            cls = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Page"][0]
            fns = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}

            def calls(fn, what):
                for n in ast.walk(fn):
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == what and isinstance(n.func.value, ast.Name) and n.func.value.id == "self":
                        return True
                return False

            def guarded(fn):
                seg = ast.get_source_segment(src, fn) or ""
                return "_export_lock(" in seg or "self.rendering" in seg
            missing = []
            for name, fn in fns.items():
                if name in ("checkpoint", "drag_checkpoint", "_subs_done", "_align_done", "_autocut_done"):       # drag_checkpoint: chi toi tu t_motion / p_motion (da chot); _subs_done / _align_done: ket qua viec nen, ma xuat tu choi chay khi dang co viec nen (aligning)
                    continue
                if calls(fn, "checkpoint") and not guarded(fn):
                    missing.append(name)
            # ham con (callback long ben trong) dung self.checkpoint: ham cha phai co chot
            self.assertEqual(missing, [], "cac ham sua ban dung chua co chot khoa khi xuat: %s" % missing)


    class ClipDrag(unittest.TestCase):
        """Keo clip tren hang Video de doi cho (truoc: chi doi duoc bang chuot phai → «Đưa clip trước/sau»)."""

        def page(self):
            pg = make()
            pg.p["clips"] = [dict(path="/x/%s.mp4" % n, **{"in": 0., "out": d}, max=30., audio=True) for n, d in (("a", 10.), ("b", 6.), ("c", 4.))]
            pg.draw_timeline()
            return pg

        def at(self, pg, t):
            return edit_tab.TL_X + (t - pg.tleft) * pg.tscale

        def box(self, pg, i):
            return [b for b in pg.tboxes if b[0] == ("clips", i)][0]

        def press(self, pg, i, frac=.5):
            b = self.box(pg, i)
            x, y = b[1] + (b[3] - b[1]) * frac, (b[2] + b[4]) / 2
            pg.t_press(mock.Mock(x=x, y=y))
            return x, y

        def names(self, pg):
            return [Path(c["path"]).stem for c in pg.p["clips"]]

        def test_drag_past_the_neighbour_swaps_and_selection_follows(self):
            pg = self.page()
            x, y = self.press(pg, 1)
            self.assertEqual(pg.drag[0], "clip")
            self.assertEqual(pg.sel, ("clips", 1))
            pg.t_motion(mock.Mock(x=x - 8.2 * pg.tscale, y=y))           # keo clip b (6 s) ve ben trai hon 8 s: tam b qua giua a
            self.assertEqual(self.names(pg), ["b", "a", "c"])
            self.assertEqual(pg.sel, ("clips", 0))
            pg.release(mock.Mock())
            self.assertEqual(len(pg.undo), 1)
            self.assertTrue(pg.dirty)
            pg.draw_timeline()
            self.assertEqual([Path(pg.p["clips"][b[0][1]]["path"]).stem for b in pg.tboxes if b[0][0] == "clips"], ["b", "a", "c"])

        def test_undo_and_redo_restore_the_order(self):
            pg = self.page()
            x, y = self.press(pg, 0)
            pg.t_motion(mock.Mock(x=x + 15 * pg.tscale, y=y))
            pg.release(mock.Mock())
            self.assertEqual(self.names(pg), ["b", "c", "a"])
            pg.do_undo()
            self.assertEqual(self.names(pg), ["a", "b", "c"])
            pg.do_redo()
            self.assertEqual(self.names(pg), ["b", "c", "a"])

        def test_a_whole_drag_is_one_undo_step_even_through_several_swaps(self):
            pg = self.page()
            x, y = self.press(pg, 0)
            for dx in (4, 9, 14, 20):
                pg.t_motion(mock.Mock(x=x + dx * pg.tscale, y=y))
            pg.release(mock.Mock())
            self.assertEqual(self.names(pg), ["b", "c", "a"])
            self.assertEqual(len(pg.undo), 1)

        def test_drag_then_back_to_the_start_leaves_no_undo_step_and_no_dirty_flag(self):
            pg = self.page()
            x, y = self.press(pg, 1)
            pg.t_motion(mock.Mock(x=x - 8.2 * pg.tscale, y=y))
            self.assertEqual(self.names(pg), ["b", "a", "c"])
            pg.t_motion(mock.Mock(x=x, y=y))
            self.assertEqual(self.names(pg), ["a", "b", "c"])
            pg.release(mock.Mock())
            self.assertEqual(pg.undo, [])
            self.assertFalse(pg.dirty)

        def test_click_or_tiny_move_selects_without_scrubbing(self):
            pg = self.page()
            before = copy.deepcopy(pg.p)
            before_t = pg.t
            x, y = self.press(pg, 1)
            pg.t_motion(mock.Mock(x=x + TLm.CLIP_DRAG_PX - 1, y=y))
            pg.release(mock.Mock())
            self.assertEqual(pg.p, before)
            self.assertEqual(pg.t, before_t)
            self.assertEqual(pg.undo, [])
            self.assertFalse(pg.dirty)
            self.assertEqual(pg.sel, ("clips", 1))

        def test_playhead_follows_the_dragged_clip(self):
            pg = self.page()
            x, y = self.press(pg, 2, .25)                              # offset lay theo chuot, khong doi vach cho den khi keo
            off = pg.drag[3]["off"]
            self.assertTrue(0 < off < 2, off)
            pg.t_motion(mock.Mock(x=x - 18 * pg.tscale, y=y))
            self.assertEqual(self.names(pg), ["c", "a", "b"])
            self.assertAlmostEqual(pg.t, off, delta=1e-6)              # c nam dau hang: vach phat van cach dau clip `off` giay
            pg.release(mock.Mock())

        def test_drag_to_the_far_end_and_far_start(self):
            pg = self.page()
            x, y = self.press(pg, 0)
            pg.t_motion(mock.Mock(x=x + 500 * pg.tscale, y=y))
            self.assertEqual(self.names(pg), ["b", "c", "a"])
            pg.t_motion(mock.Mock(x=x - 500 * pg.tscale, y=y))
            self.assertEqual(self.names(pg), ["a", "b", "c"])
            pg.release(mock.Mock())

        def test_total_length_and_clip_data_do_not_change(self):
            pg = self.page()
            total = core.length(pg.p)
            before = sorted((c["path"], c["in"], c["out"]) for c in pg.p["clips"])
            x, y = self.press(pg, 2)
            pg.t_motion(mock.Mock(x=x - 12 * pg.tscale, y=y))
            pg.release(mock.Mock())
            self.assertEqual(sorted((c["path"], c["in"], c["out"]) for c in pg.p["clips"]), before)
            self.assertAlmostEqual(core.length(pg.p), total)

        def test_single_clip_has_nothing_to_drag(self):
            pg = self.page()
            pg.p["clips"] = pg.p["clips"][:1]
            pg.draw_timeline()
            self.press(pg, 0)
            self.assertNotEqual((pg.drag or ("",))[0], "clip")

        def test_locked_video_lane_does_not_start_a_drag(self):
            pg = self.page()
            click(pg, 0, "lock")
            b = self.box(pg, 1)
            pg.t_press(mock.Mock(x=(b[1] + b[3]) / 2, y=(b[2] + b[4]) / 2))
            self.assertEqual(pg.drag[0], "scrub")
            pg.drag = None

        def test_nothing_moves_while_exporting(self):
            pg = self.page()
            pg.rendering = True
            before = copy.deepcopy(pg.p)
            b = self.box(pg, 1)
            x, y = (b[1] + b[3]) / 2, (b[2] + b[4]) / 2
            pg.t_press(mock.Mock(x=x, y=y))
            self.assertEqual(pg.drag[0], "scrub")
            pg.t_motion(mock.Mock(x=x - 200, y=y))
            pg.release(mock.Mock())
            self.assertEqual(pg.p, before)
            self.assertEqual(pg.undo, [])

        def test_a_drag_already_running_is_dropped_when_exporting_starts(self):
            pg = self.page()
            x, y = self.press(pg, 1)
            pg.rendering = True
            before = copy.deepcopy(pg.p)
            pg.t_motion(mock.Mock(x=x - 8 * pg.tscale, y=y))
            self.assertIsNone(pg.drag)
            self.assertEqual(pg.p, before)
            self.assertEqual(pg.undo, [])

        def test_hover_shows_a_hand_over_a_draggable_clip(self):
            pg = self.page()
            b = self.box(pg, 1)
            pg.t_hover(mock.Mock(x=(b[1] + b[3]) / 2, y=(b[2] + b[4]) / 2))
            self.assertEqual(pg._hover_cur, "hand2")

        def test_right_click_menu_reorder_still_works(self):
            pg = self.page()
            pg.sel = ("clips", 1)
            pg.reorder(-1)
            self.assertEqual(self.names(pg), ["b", "a", "c"])
            self.assertEqual(pg.sel, ("clips", 0))
            self.assertEqual(len(pg.undo), 1)


if __name__ == "__main__":
    unittest.main()
