# -*- coding: utf-8 -*-
"""✨ Tự dựng (2.6.30): phụ đề ngắn không tràn khung dọc, cảnh nối liền khớp giọng, zoom chuyển động giống nhau ở khung xem và bản xuất."""
import os, shutil, subprocess, tempfile, unittest
from types import SimpleNamespace

import edit_autoedit as AE
import edit_render as core
import tools


def words(text, t0=0., step=.32):
    out = []
    for w in text.split():
        out.append(dict(w=w, s=round(t0, 3), e=round(t0 + step - .04, 3)))
        t0 += step
    return out


class Captions(unittest.TestCase):
    def test_short_lines_and_no_lonely_word(self):
        ws = words("Tháng mười năm một nghìn chín trăm sáu mươi lăm, trại Plei Mê bị vây giữa rừng Tây Nguyên.")
        cues = AE.caption_chunks(ws, 3)
        self.assertTrue(all(len(c["text"].split()) <= 4 for c in cues))
        self.assertNotIn("lăm", [c["text"] for c in cues])                 # từ cuối cụm không đứng lẻ một dòng
        self.assertTrue(any(c["text"].endswith("lăm") for c in cues))
        for a, b in zip(cues, cues[1:]):
            self.assertLessEqual(a["end"], b["start"] + 1e-6)              # không chồng nhau
            self.assertLess(b["start"] - a["end"], .5)                      # không chớp tắt giữa hai dòng sát nhau

    def test_pause_breaks_line(self):
        ws = words("một hai") + words("ba bốn", 3.)
        self.assertEqual([c["text"] for c in AE.caption_chunks(ws, 4)], ["một hai", "ba bốn"])

    def test_vertical_caption_fits_frame(self):
        W, H = core.SIZES["1080 × 1920"]
        long = "Chiến thắng quyết định của đại đội thứ ba"
        lay = AE.caption_layers([dict(text=long, start=0, end=2)], W, H)[0]
        self.assertTrue(lay["sub"] and lay["wrap_width"] <= .9)
        wrapped = core.wrapped_text(lay, W, H)
        face = core._wrap_face(lay["font_file"], lay["font"], round(lay["size"] * H))
        widest = max(face.getlength(line) for line in wrapped.split("\n"))
        self.assertLess(widest, W * .92, wrapped)                           # không tràn mép khung dọc
        self.assertGreater(wrapped.count("\n"), 0)

    def test_emphasis_yellow(self):
        lay = AE.caption_layers([dict(text="dưới làn đạn!", start=0, end=1), dict(text="bình thường", start=1, end=2)], 1080, 1920)
        self.assertEqual(lay[0]["look"], "Vàng nổi")                  # không có mốc từng từ: tô cả dòng
        self.assertEqual(lay[1]["look"], core.LOOKS[0])

    def test_karaoke_words(self):
        ws = words("một hai ba bốn năm", 1.)
        cues = AE.caption_chunks(ws, 3)
        self.assertEqual(cues[0]["kara"][0], 0.)
        self.assertEqual(len(cues[0]["kara"]), len(cues[0]["text"].split()))
        lay = AE.caption_layers(cues, 1080, 1920)[0]
        self.assertTrue(lay["kara"] and lay["hl"].startswith("#"))
        ass = core.kara_ass(lay, core.wrapped_text(lay, 1080, 1920))
        self.assertIn(r"\k", ass)
        self.assertEqual(ass.count(r"\k"), len(lay["kara"]))
        self.assertEqual(core.kara_spoken(lay, lay["start"] + lay["kara"][1] + .01), 2)
        self.assertIsNone(core.kara_ass(dict(lay, kara=[0.]), "hai từ"))        # số từ không khớp: chữ thường, không lỗi


class Layout(unittest.TestCase):
    def session(self):
        S = SimpleNamespace(files=["a.mp4", "b.mp4"], total=10.,
                            clips=[dict(v=0, start=5., l=2.5, t=0.1, k=0), dict(v=1, start=1., l=3., t=2.6, k=1), dict(v=0, start=58.5, l=3., t=5.6, k=2)],
                            words=[], sents=[], info={})
        return S

    def probe(self, path):
        return dict(dur=60., size=(1920, 1080), audio=True)

    def test_clips_are_contiguous_and_follow_voice(self):
        clips = AE.lay_clips(self.session(), self.probe, 1080, 1920)
        starts, t = [], 0.
        for c in clips:
            starts.append(t)
            t += core.amount(c)
        self.assertAlmostEqual(t, 10., places=2)                           # phủ kín giọng
        self.assertAlmostEqual(starts[1], 2.6, places=2)                    # cảnh 2 bắt đầu đúng lúc lời của nó
        self.assertAlmostEqual(starts[2], 5.6, places=2)
        self.assertLessEqual(clips[2]["out"], 60.)                          # cảnh sát cuối video: lùi điểm vào, không vượt độ dài
        self.assertAlmostEqual(core.amount(clips[2]), 4.4, places=2)

    def test_fill_and_motion(self):
        clips = AE.lay_clips(self.session(), self.probe, 1080, 1920, "mid")
        self.assertAlmostEqual(clips[0]["zoom"], (16 / 9) / (9 / 16), places=3)   # ngang -> dọc: lấp kín khung
        self.assertNotIn("punch", clips[0])
        self.assertTrue(any("punch" in c for c in clips[1:]))
        self.assertTrue(all("push" in c or "pan" in c for c in clips))
        off = AE.lay_clips(self.session(), self.probe, 1920, 1080, "off")
        self.assertTrue(all("push" not in c and "punch" not in c and "zoom" not in c for c in off))

    def test_zoom_default_off_and_accent(self):
        """Không phải video nào cũng cần zoom: mặc định không zoom; «Chỉ ở câu nhấn mạnh» chỉ giật nhẹ, thưa."""
        self.assertEqual(AE.MOTIONS[0][1], "off")
        self.assertEqual(AE.FRAMES[0][1], "1920 × 1080")
        plain = AE.lay_clips(self.session(), self.probe, 1920, 1080)
        self.assertFalse(any(core.has_motion(c) for c in plain))
        acc = AE.lay_clips(self.session(), self.probe, 1920, 1080, "accent")
        self.assertFalse(any(core.has_motion(c) for c in acc))                    # không phóng / giật / lia ở mỗi cú cắt
        cues = [dict(start=t, end=t + .8, text=x) for t, x in ((.6, "năm 1965!"), (1.4, "lại 3 lần"), (3.2, "bình thường"), (6.8, "còn 200 người!"))]
        AE.add_beats(acc, cues, gentle=True)
        beats = [(i, b) for i, c in enumerate(acc) for b in c.get("beats", [])]
        self.assertEqual(len(beats), 2)                                           # 0,6 s và 6,8 s (1,4 s quá gần cái trước)
        self.assertTrue(all(abs(b[1] - AE.ACCENT_KICK) < 1e-9 for _, b in beats))
        self.assertTrue(all(len(c.get("beats", [])) <= 1 for c in acc))

    def test_find_inputs(self):
        p = dict(clips=[dict(path="x.mp4"), dict(path="x.mp4"), dict(path="logo.png"), dict(gap=True, path=""), dict(path="y.mov")],
                 audio=[dict(path="g.mp3", start=0, end=5, raw=5), dict(path="n.wav", role="bgm", start=0, end=5, raw=5)])
        v, vids = AE.find_inputs(p)
        self.assertEqual([a["path"] for a in v], ["g.mp3"])
        self.assertEqual(vids, ["x.mp4", "y.mov"])
        self.assertEqual(AE.plain_voice(v), "g.mp3")
        self.assertIsNone(AE.plain_voice([dict(path="g.mp3", start=1., end=5, raw=4)]))


class Extras(unittest.TestCase):
    def test_repeats(self):
        cl = [dict(v=0, start=10., l=3.), dict(v=1, start=0., l=3.), dict(v=0, start=11., l=3.), dict(v=0, start=40., l=3.)]
        self.assertEqual(AE.repeats(cl), [2])

    def test_duck_bgm(self):
        lay = [dict(kind="audio", path="m.wav", start=0., end=20., raw=20., gain=.1, role="bgm")]
        out = AE.duck_bgm(lay, [[1., 8.], [12., 18.]], .1, .24)
        self.assertAlmostEqual(sum(o["end"] - o["start"] for o in out), 20., places=3)
        loud = [o for o in out if o["gain"] > .1]
        self.assertEqual([(o["start"], o["end"]) for o in loud], [(0., 1.), (8., 12.), (18., 20.)])
        self.assertEqual(out[1]["in"], 1.)                              # nhạc chạy tiếp, không quay lại đầu
        self.assertIn("fade_in", out[1])

    def test_speed(self):
        mots = [1., 2., 3., 4., 5., 6., 7., 8., 9., 12.]
        self.assertEqual(AE.speed_for(dict(_mot=12.), mots), .7)
        self.assertEqual(AE.speed_for(dict(_mot=1.), mots), 1.35)
        self.assertEqual(AE.speed_for(dict(_mot=5.), mots), 1.)

    def test_subject_window(self):
        import numpy as np
        import edit_autoframe as AF
        fr = np.zeros((6, 90, 160), np.uint8)
        for k in range(6):
            fr[k, 30:70, 120 + k:132 + k] = 255                          # vật chuyển động ở bên phải
        cx, _ = AF.subject_x(fr, .3)
        self.assertGreater(cx, .65)
        self.assertEqual(AF.subject_x(fr, .3, .2)[0], .2)              # có khuôn mặt thì theo khuôn mặt


class Motion(unittest.TestCase):
    def test_factor(self):
        c = dict(push=.08, punch=.12)
        self.assertAlmostEqual(core.motion_factor(c, 0, 3), 1.12, places=3)
        self.assertAlmostEqual(core.motion_factor(c, 3, 3), 1.08, places=3)
        self.assertAlmostEqual(core.motion_factor(dict(push=-.08), 0, 3), 1.08, places=3)
        self.assertAlmostEqual(core.motion_factor(dict(push=-.08), 3, 3), 1., places=3)
        self.assertFalse(core.has_motion(dict(gap=True, push=.1)))
        self.assertFalse(core.has_motion(dict()))
        self.assertAlmostEqual(core.motion_factor(dict(beats=[[1., .1]]), 1., 3), 1.1, places=3)   # giật zoom theo chữ
        self.assertAlmostEqual(core.motion_factor(dict(beats=[[1., .1]]), .9, 3), 1., places=3)
        self.assertEqual(core.clip_focus(dict(fx=.3, pan=.4), 1.)[0], .5)
        self.assertEqual(core.trans_alpha(dict(tr="flash"), 0)[1], 1.)
        self.assertEqual(core.trans_alpha(dict(tr="flash"), .5)[1], 0.)

    def test_export_keeps_size_and_length(self):
        ff = tools.find_ffmpeg() or shutil.which("ffmpeg")
        if not ff:
            self.skipTest("no ffmpeg")
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "src.mp4")
            subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=6", "-pix_fmt", "yuv420p", src], check=True)
            p = dict(size="1080 × 1920", fps=30, source_gain=0., audio=[], layers=[],
                     clips=[dict(path=src, **{"in": 0., "out": 2.}, max=6., audio=False, zoom=3.1605, push=.085, ox=.4, flt="Điện ảnh", br=10, fxvig=18),
                            dict(path=src, **{"in": 3., "out": 5.}, max=6., audio=False, zoom=3.1605, push=-.07, punch=.11, tr="flash", beats=[[1., .12]]),
                            dict(path=src, **{"in": 1., "out": 2.4}, max=6., audio=False, speed=.7, bg="blur", tr="black"),
                            dict(path=src, **{"in": 2., "out": 4.}, max=6., audio=False, zoom=3.1605, pan=.7, zb=.12, fx=.3)])
            out = os.path.join(d, "o.mp4")
            core.render(ff, p, out, False, lambda s: None, None, {})
            r = subprocess.run([ff, "-hide_banner", "-i", out], capture_output=True)
            info = core.probe(ff, out)
            self.assertEqual(info["size"], (1080, 1920))
            self.assertAlmostEqual(info["dur"], 8., delta=.2)

    def test_zoom_aims_at_subject(self):
        """Phóng phải hướng về chủ thể (fx), không bị kéo về góc trên trái ở bản xuất (lỗi crop sau scale eval=frame)."""
        ff = tools.find_ffmpeg() or shutil.which("ffmpeg")
        if not ff:
            self.skipTest("no ffmpeg")
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "src.mp4")             # nửa trái đen, nửa phải trắng
            subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=3",
                            "-vf", "drawbox=x=320:y=0:w=320:h=360:color=white:t=fill", "-pix_fmt", "yuv420p", src], check=True)
            means = {}
            for fx in (1., 0.):
                p = dict(size="1920 × 1080", fps=30, source_gain=0., audio=[], layers=[],
                         clips=[dict(path=src, **{"in": 0., "out": 2.}, max=3., audio=False, push=1., fx=fx, fy=.5)])
                out = os.path.join(d, f"o{int(fx)}.mp4")
                core.render(ff, p, out, False, lambda s: None, None, {})
                r = subprocess.run([ff, "-v", "error", "-sseof", "-0.1", "-i", out, "-frames:v", "1", "-vf", "scale=32:18,format=gray",
                                    "-f", "rawvideo", "-"], capture_output=True, check=True)
                means[fx] = sum(r.stdout) / max(1, len(r.stdout))
            # push tối đa 0,5 -> cuối cảnh phóng 1,5 lần: về bên phải thấy ~3/4 trắng, về bên trái ~1/4 trắng (lỗi cũ: cả hai ~1/4)
            self.assertGreater(means[1.], 150)
            self.assertLess(means[0.], 100)


if __name__ == "__main__":
    unittest.main()


class Child(unittest.TestCase):
    """Phần tính chạy trong tiến trình riêng: tiến trình chết thì app vẫn sống, biết bước cuối."""
    def test_crash_and_result(self):
        import sys, json, tempfile
        try:
            import edit_autoedit_ui as UI
        except Exception as e:                                           # máy không có Tk
            self.skipTest(str(e))
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "ra.json")
            code = ("import os,sys;open(sys.argv[1]+'.prog','w',encoding='utf-8').write('42 Xem kỹ cảnh');"
                    "os.abort() if sys.argv[2]=='crash' else open(sys.argv[1],'w').write('{\"plan\": 1, \"rep\": 2}')")
            seen = []
            got, rc, last = UI.run_child([sys.executable, "-c", code, out, "crash"], out, lambda t, p=None: seen.append((t, p)), lambda: False, poll=.05)
            self.assertIsNone(got)
            self.assertNotEqual(rc, 0)
            self.assertEqual(last, "Xem kỹ cảnh")
            got, rc, last = UI.run_child([sys.executable, "-c", code, out, "ok"], out, lambda t, p=None: None, lambda: False, poll=.05)
            self.assertEqual((got, rc), ({"plan": 1, "rep": 2}, 0))

    def test_stop_kills_whole_tree(self):
        """Bấm Dừng: tiến trình tính và tiến trình con của nó (ffmpeg) đều tắt, không chạy ngầm."""
        import sys, tempfile, time
        try:
            import edit_autoedit_ui as UI
        except Exception as e:
            self.skipTest(str(e))
        if os.name == "nt":
            self.skipTest("posix only")
        with tempfile.TemporaryDirectory() as d:
            out, pidf = os.path.join(d, "ra.json"), os.path.join(d, "pid")
            code = ("import subprocess,sys,time;q=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
                    "open(sys.argv[2],'w').write(str(q.pid));time.sleep(60)")
            t0 = time.monotonic()
            stop = lambda: os.path.exists(pidf) and time.monotonic() - t0 > .5
            got, rc, last = UI.run_child([sys.executable, "-c", code, out, pidf], out, lambda t, p=None: None, stop, poll=.05)
            self.assertEqual((got, rc), (None, -1))
            gp = int(open(pidf).read())
            time.sleep(.3)
            try:
                os.kill(gp, 0)
                alive = open(f"/proc/{gp}/stat").read().split()[2] != "Z"
            except (OSError, FileNotFoundError):
                alive = False
            self.assertFalse(alive)
