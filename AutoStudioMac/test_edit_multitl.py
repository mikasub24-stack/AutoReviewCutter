# -*- coding: utf-8 -*-
"""Trang Edit (khong can man hinh, Tk gia): nhieu dong thoi gian (moi tab giu rieng ban dung / vach phat / phong / Hoan tac, luu kem tep tu luu),
phim tat di qua bang phim gan lai duoc, menu / lop «trên phụ đề»."""
import copy, json, os, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CHILD = os.environ.get("AUTOSTUDIO_FAKE_TK") == "1"
if CHILD:
    import fake_tk  # noqa: F401
    from unittest import mock
    import test_edit_lanes_ui as L
    import edit_tab
    import edit_keys
    import edit_tabs


class Runner(unittest.TestCase):
    @unittest.skipIf(CHILD, "dang chay trong tien trinh con")
    def test_headless(self):
        env = dict(os.environ, AUTOSTUDIO_FAKE_TK="1")
        r = subprocess.run([sys.executable, "-m", "unittest", "test_edit_multitl.Timelines", "test_edit_multitl.Keys", "-v"], cwd=HERE, env=env,
                           capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])


class AudioExport(unittest.TestCase):
    """Chỉ có âm thanh (không video) vẫn xuất được mp3 / aac / wav bằng ffmpeg thật."""

    def test_export_audio_only(self):
        import shutil, wave
        ff = shutil.which("ffmpeg")
        if not ff:
            self.skipTest("không có ffmpeg")
        import edit_render as core
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "giong.wav")
            subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3", src], check=True)
            p = {"clips": [], "layers": [], "size": next(iter(core.SIZES)), "fps": 30, "source_gain": .25,
                 "audio": [dict(kind="audio", path=src, start=1., end=4., raw=3., gain=1., speed=1., pitch=False)]}
            for ext in core.AUDIO_FORMATS:
                out = os.path.join(d, "ra." + ext)
                said = []
                core.render_audio(ff, p, out, said.append, opts={"audio": "AAC 192 kbps"})
                self.assertGreater(os.path.getsize(out), 1000, ext)
                self.assertEqual(said[-1], "Xuất âm thanh 100%")
            with wave.open(os.path.join(d, "ra.wav")) as w:
                self.assertAlmostEqual(w.getnframes() / w.getframerate(), 4., delta=.05)     # 1 s im lặng đầu + 3 s tiếng
            self.assertEqual(sorted(os.listdir(d)), ["giong.wav", "ra.aac", "ra.mp3", "ra.wav"])      # không để sót thư mục tạm
            with self.assertRaises(ValueError):
                core.render_audio(ff, dict(p, audio=[]), os.path.join(d, "rong.mp3"))


if CHILD:
    def page():
        pg = L.make()
        pg.keys = edit_keys.KeyMap()
        pg.tl_tabs = [edit_tabs.new_tab(edit_tabs.BASE + " 1")]
        pg.tl_i = 0
        pg.tl_strip = None
        pg.src_path = None
        pg.rendering = pg.aligning = False
        pg.scan_token = None
        pg.frame = pg.frame_key = pg._ctab = None
        pg._stop_streams = lambda: None
        pg._auto_ready = False
        pg.winfo_viewable = lambda: True
        pg.winfo_toplevel = lambda: "root"
        pg.timeline.winfo_toplevel = pg.preview.winfo_toplevel = lambda: "root"
        return pg

    class Timelines(unittest.TestCase):
        def test_new_switch_keeps_each_timeline_separate(self):
            pg = page()
            pg.t, pg.tzoom = 3.0, 2.0
            n0 = len(pg.p["clips"])
            pg.checkpoint()
            pg.p["clips"].pop()
            pg.tl_new()
            self.assertEqual(pg.tl_i, 1)
            self.assertEqual(pg.p["clips"], [])                         # tab moi trong
            self.assertEqual(pg.undo, [])                                # Hoan tac rieng
            self.assertEqual(pg.t, 0.)
            pg.tl_switch(0)
            self.assertEqual(len(pg.p["clips"]), n0 - 1)
            self.assertEqual((pg.t, pg.tzoom), (3.0, 2.0))
            self.assertEqual(len(pg.undo), 1)
            pg.do_undo()
            self.assertEqual(len(pg.p["clips"]), n0)
            self.assertIsNone(pg.tl_tabs[0]["p"])                       # tab dang mo khong giu ban sao
            self.assertIsNotNone(pg.tl_tabs[1]["p"])

        def test_duplicate_pin_close_and_close_unpinned(self):
            pg = page()
            pg.tl_duplicate(0)
            self.assertEqual(len(pg.tl_tabs), 2)
            self.assertEqual(len(pg.p["clips"]), 2)
            pg.tl_new()
            pg.tl_pin(1)
            with mock.patch.object(edit_tab.messagebox, "askyesno", return_value=True):
                pg.tl_close(1)                                          # ghim: khong dong
                self.assertEqual(len(pg.tl_tabs), 3)
                pg.tl_close_unpinned()                                  # dong tab 0 (chua ghim), giu tab dang mo (2) va tab ghim (1)
            self.assertEqual(len(pg.tl_tabs), 2)
            self.assertTrue(pg.tl_tabs[0]["pinned"])
            self.assertEqual(pg.tl_i, 1)

        def test_busy_blocks_switching(self):
            pg = page()
            pg.tl_new()
            pg.rendering = True
            pg.tl_switch(0)
            self.assertEqual(pg.tl_i, 1)

        def test_autosave_file_keeps_all_timelines_and_restores_them(self):
            pg = page()
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "a.autoedit.json"
                pg.autosave_file = lambda: f
                pg._auto_ready = True
                pg.tl_new()
                pg.p["clips"].append(dict(path="/x/c.mp4", **{"in": 0., "out": 2.}, max=3., audio=False))
                self.assertTrue(pg.autosave_now())
                d1 = json.loads(f.read_text(encoding="utf-8"))
                self.assertEqual(len(d1["timelines"]), 2)
                self.assertEqual(len(d1["clips"]), 1)
                pg2 = page()
                pg2.p = {"clips": [], "audio": [], "layers": [], "size": pg.p["size"], "fps": 30, "source_gain": .25}
                pg2.autosave_file = lambda: f
                pg2._auto_zoom = lambda: None
                self.assertTrue(pg2.restore_autosave())
                self.assertEqual(len(pg2.tl_tabs), 2)
                self.assertEqual(pg2.tl_i, 1)
                self.assertEqual(len(pg2.p["clips"]), 1)
                pg2.tl_switch(0)
                self.assertEqual(len(pg2.p["clips"]), 2)

        def test_empty_active_tab_does_not_delete_autosave_with_other_tabs(self):
            pg = page()
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / "a.autoedit.json"
                pg.autosave_file = lambda: f
                pg._auto_ready = True
                pg.autosave_now()
                pg.tl_new()                                             # tab moi trong
                pg.autosave_now()
                self.assertTrue(f.is_file())

    class Keys(unittest.TestCase):
        def ev(self, keysym, char=None, state=0):
            return mock.Mock(keysym=keysym, char=keysym if char is None else char, state=state, keycode=None)

        def test_canvas_keys_run_through_the_map(self):
            pg = page()
            pg.focus_get = lambda: pg.timeline
            calls = []
            pg.cut_at_playhead = lambda m: calls.append(m)
            pg.toggle_play = lambda e=None: calls.append("play")
            self.assertEqual(pg._global_key(self.ev("s")), "break")
            pg._global_key(self.ev("b", "\x02", 4))                      # Ctrl+B kieu CapCut
            pg._global_key(self.ev("space", " "))
            self.assertEqual(calls, ["split", "split", "play"])

        def test_play_works_with_audio_only(self):
            pg = page()
            pg.p["clips"], pg.p["layers"] = [], []
            pg.p["audio"] = []
            pg.play_token = pg.play_start = None
            pg.t = 0.
            pg.play, pg.message = mock.Mock(), mock.Mock()
            pg.toggle_play()
            self.assertIsNone(pg.play_token)                              # trong trơn: không làm gì
            pg.p["audio"] = [dict(kind="audio", path="a.mp3", start=0., end=9., raw=9., gain=1., speed=1.)]
            pg.ff = lambda: "ffmpeg"
            with mock.patch.object(edit_tab.core, "mix_audio", lambda ff, p, dest, start=0., span=600., cancel=None: 9.):
                pg.toggle_play()
                self.assertIsNotNone(pg.play_token)
            pg.on_hide()

        def _playing(self):
            pg = page()
            pg.p["clips"], pg.p["layers"] = [], []
            pg.p["audio"] = [dict(kind="audio", path="a.mp3", start=0., end=600., raw=600., gain=1., speed=1.)]
            pg.play, pg.message = mock.Mock(), mock.Mock()
            pg.seek.cget = lambda k: 600.
            pg.__dict__.pop("on_hide", None)                            # dùng on_hide thật (khung thử mặc định bỏ qua)
            pg.play_token, pg.play_start, pg.play_from = threading.Event(), time.monotonic(), 1.
            pg.play_end, pg.play_next, pg.play_mixing = None, None, False
            pg.tzoom, pg.tleft, pg.t, pg.drag = 8., 0., 1., None
            return pg

        def test_scrollbar_keeps_playing_and_view_stays(self):
            pg = self._playing()
            pg._hbar = (edit_tab.TL_X, 200, edit_tab.TL_X + 600, 212, edit_tab.TL_X, edit_tab.TL_X + 80)
            pg.draw_timeline = pg.draw = pg.draw_playhead = lambda *a: None
            pg.t_press(mock.Mock(x=edit_tab.TL_X + 400, y=205, state=0))
            self.assertIsNotNone(pg.play_token)                          # vẫn đang phát
            self.assertEqual(pg.drag[0], "hbar")
            left = pg.tleft
            self.assertGreater(left, 100)
            pg.release(mock.Mock(x=edit_tab.TL_X + 400, y=205))
            pg.clock()
            self.assertEqual(pg.tleft, left)                             # không bị kéo ngược về vạch phát
            self.assertIsNotNone(pg.play_start)
            pg.on_hide()

        def test_view_follows_playhead_while_it_is_visible(self):
            pg = self._playing()
            pg.draw_timeline = pg.draw = pg.draw_playhead = lambda *a: None
            span = pg._t_window()[1]
            pg.t = span - .1
            pg.play_from = span + 5.
            pg.clock()
            self.assertGreater(pg.tleft, 0)
            pg.on_hide()

        def test_seek_bar_drag_while_playing_resumes(self):
            pg = self._playing()
            pg.draw_timeline = pg.draw = lambda *a: None
            calls = []
            pg.toggle_play = lambda e=None: calls.append(pg.t)
            pg.scrub(100.)
            pg.scrub(120.)
            self.assertIsNone(pg.play_start)
            pg._seek_release()
            pg._seek_release()
            self.assertEqual(calls, [120.])

        def test_canvas_keys_do_nothing_outside_the_canvases(self):
            pg = page()
            pg.focus_get = lambda: L.W("Button")
            calls = []
            pg.cut_at_playhead = lambda m: calls.append(m)
            self.assertIsNone(pg._global_key(self.ev("s")))
            self.assertEqual(calls, [])

        def test_reassigned_key(self):
            pg = page()
            pg.focus_get = lambda: pg.timeline
            pg.keys.set("split", ["B"])
            calls = []
            pg.cut_at_playhead = lambda m: calls.append(m)
            pg._global_key(self.ev("s"))
            pg._global_key(self.ev("b"))
            self.assertEqual(calls, ["split"])
            self.assertIn("B   Cắt đôi", pg.keys_text())

        def test_ctrl_z_undoes_once(self):
            pg = page()
            pg.focus_get = lambda: pg.preview
            pg.checkpoint()
            pg.p["layers"].pop()
            n = len(pg.p["layers"])
            pg._global_key(self.ev("z", "\x1a", 4))
            self.assertEqual(len(pg.p["layers"]), n + 1)

        def test_top_toggle(self):
            pg = page()
            pg.sel = ("layers", 1)                                      # anh logo
            pg.toggle_top()
            self.assertTrue(pg.p["layers"][1]["top"])
            pg.toggle_top()
            self.assertNotIn("top", pg.p["layers"][1])


if __name__ == "__main__":
    unittest.main()
